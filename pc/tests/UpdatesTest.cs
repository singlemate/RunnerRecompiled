// Compile alongside RunnerBuilder.cs and Updates.cs with /main:UpdatesTest.
using System;
using System.IO;
using System.Threading;
using System.Security.Cryptography;
using System.Web.Script.Serialization;

class UpdatesTest {
    static void Expect(bool b) { if (!b) throw new Exception("Test failed"); }
    static void Reject(Action a) {
        try { a(); } catch (CryptographicException) { return; } catch (InvalidDataException) { return; }
        throw new Exception("Accepted invalid update");
    }
    static void Main(string[] args) {
        if (args[0]=="--updated") {
            if (File.Exists("fail-start")) return;
            using (var signal=EventWaitHandle.OpenExisting("Local\\RunnerBuilder-"+args[1])) signal.Set();
            Thread.Sleep(500);
            return;
        }
        if (args[0]=="--rolled-back") { File.WriteAllText("rollback","ok"); return; }
        var body=File.ReadAllText(args[0]);
        var channel=args.Length>3 ? args[3] : "prerelease";
        var u=UpdateInfo.Read(body,channel);
        Expect(u.versionCode==BuilderForm.VersionCode && u.Valid(args[1]));
        Expect(u.buildId==UpdateInfo.Resource("build-id"));
        Reject(delegate { UpdateInfo.Read(body,channel=="stable" ? "prerelease" : "stable"); });
        Reject(delegate { UpdateInfo.Read(File.ReadAllText(args[2]),channel); });
        var json=new JavaScriptSerializer();
        var e=json.Deserialize<UpdateInfo.Envelope>(body);
        e.data=(e.data[0]=='A'?"B":"A")+e.data.Substring(1);
        Reject(delegate { UpdateInfo.Read(json.Serialize(e),channel); });
        Console.WriteLine("OK signed feed, asset hash, platform, channel, tamper rejection");
        u.size=4;
        using (var output=new MemoryStream()) {
            output.WriteByte(1);
            output.WriteByte(2);
            var input=new MemoryStream(new byte[] {3,4});
            Reject(delegate { u.Append(output,input,System.Net.HttpStatusCode.PartialContent,"bytes 1-3/4",x=>{}); });
            u.Append(output,input,System.Net.HttpStatusCode.PartialContent,"bytes 2-3/4",x=>{});
            Expect(BitConverter.ToString(output.ToArray())=="01-02-03-04");
            input=new MemoryStream(new byte[] {9,8,7,6});
            u.Append(output,input,System.Net.HttpStatusCode.OK,null,x=>{});
            Expect(BitConverter.ToString(output.ToArray())=="09-08-07-06");
        }
        Console.WriteLine("OK resume, wrong range rejection, restart when range ignored");
        var dir=Directory.CreateDirectory(Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N")));
        string old=Environment.CurrentDirectory;
        Environment.CurrentDirectory=dir.FullName;
        try {
            var candidate=System.Reflection.Assembly.GetExecutingAssembly().Location;
            u.size=new FileInfo(candidate).Length;
            using (var h=SHA256.Create())
            using (var stream=File.OpenRead(candidate))
                u.sha256=BitConverter.ToString(h.ComputeHash(stream)).Replace("-","").ToLowerInvariant();

            string target=Path.Combine(dir.FullName,"RunnerBuilder.exe");
            File.Copy(candidate,target);
            File.AppendAllText(target,"OLD");
            long oldSize=new FileInfo(target).Length;
            Expect(!u.Valid(target));
            File.WriteAllText("fail-start","1");
            UpdateSwap.Replace(target,u,candidate);
            for (int i=0;i<60 && !File.Exists("rollback");i++) Thread.Sleep(100);
            Expect(File.Exists("rollback") && new FileInfo(target).Length==oldSize);
            Thread.Sleep(350);
            File.Delete("fail-start");
            UpdateSwap.Replace(target,u,candidate);
            Expect(u.Valid(target) && new FileInfo(target+".previous").Length==oldSize);
            Console.WriteLine("OK failed-start rollback and successful restart");
            Thread.Sleep(800);
        } finally {
            Environment.CurrentDirectory=old;
            dir.Delete(true);
        }
    }
}
