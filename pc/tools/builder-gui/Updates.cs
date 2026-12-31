using System;
using System.IO;
using System.Net;
using System.Text;
using System.Security.Cryptography;
using System.Reflection;
using System.Text.RegularExpressions;
using System.Threading;
using System.Diagnostics;
using System.Windows.Forms;
using System.Web.Script.Serialization;

sealed class UpdateInfo {
    public string platform { get; set; }
    public string channel { get; set; }
    public string tag { get; set; }
    public string file { get; set; }
    public string versionName { get; set; }
    public string sha256 { get; set; }
    public string notes { get; set; }
    public string notesRu { get; set; }
    public string buildId { get; set; }
    public int versionCode { get; set; }
    public long size { get; set; }
    internal const string Feed = "https://raw.githubusercontent.com/singlemate/RunnerRecompiled/runner-updates/windows-";
    internal const string Release = "https://github.com/singlemate/RunnerRecompiled/releases/download/";
    internal static readonly string Folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"RunnerBuilder","updates");
    internal string Part { get { return Path.Combine(Folder,sha256+".part"); } }
    internal class Envelope { public string data { get; set; } public string signature { get; set; } }

    internal static string Resource(string name) {
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
        using (var r = new StreamReader(stream)) return r.ReadToEnd();
    }

    internal static UpdateInfo Read(string text, string expected) {
        var json = new JavaScriptSerializer { MaxJsonLength = 65536 };
        var e = json.Deserialize<Envelope>(text);
        byte[] raw = Convert.FromBase64String(e.data);
        using (var rsa = new RSACryptoServiceProvider(new CspParameters(24))) {
            rsa.PersistKeyInCsp = false;
            rsa.ImportParameters(new RSAParameters { Modulus = Convert.FromBase64String(Resource("update-key")),
                                                     Exponent = new byte[] {1,0,1} });
            if (!rsa.VerifyData(raw, "SHA256", Convert.FromBase64String(e.signature))) throw new CryptographicException();
        }
        var u = json.Deserialize<UpdateInfo>(Encoding.UTF8.GetString(raw));
        if (u.platform!="windows" || u.channel!=expected || u.file!="RunnerBuilder.exe" ||
            !Regex.IsMatch(u.tag,@"\A[a-zA-Z0-9._-]+\z") || !Regex.IsMatch(u.sha256,@"\A[a-f0-9]{64}\z") ||
            u.size<=0 || u.size>1073741824 || String.IsNullOrEmpty(u.buildId)) throw new InvalidDataException();
        return u;
    }

    internal static HttpWebRequest Request(string url) {
        var req = (HttpWebRequest)WebRequest.Create(url);
        req.UserAgent = "RunnerBuilder/"+BuilderForm.VersionName;
        req.Timeout = 20000;
        req.ReadWriteTimeout = 45000;
        return req;
    }
    internal static string Fetch(string channel) {
        using (var response=Request(Feed+channel+".json").GetResponse())
        using (var input=response.GetResponseStream())
        using (var buf=new MemoryStream()) {
            var bytes=new byte[4096];
            int n;
            while ((n=input.Read(bytes,0,bytes.Length))>0) {
                if (buf.Length+n>65536) throw new InvalidDataException();
                buf.Write(bytes,0,n);
            }
            return Encoding.UTF8.GetString(buf.ToArray());
        }
    }

    internal bool Valid(string path) {
        if (!File.Exists(path) || new FileInfo(path).Length!=size) return false;
        using (var h=SHA256.Create())
        using (var input=File.OpenRead(path))
            return BitConverter.ToString(h.ComputeHash(input)).Replace("-","").ToLowerInvariant()==sha256;
    }

    internal void Append(Stream output,Stream input,HttpStatusCode status,string range,Action<int> progress) {
        long offset=output.Length;
        if (status==HttpStatusCode.OK) output.SetLength(0);
        else if (status!=HttpStatusCode.PartialContent ||
                 range!="bytes "+offset+"-"+(size-1)+"/"+size)
            throw new InvalidDataException();
        output.Position=output.Length;
        var buffer=new byte[131072];
        int last=-1, n;
        while ((n=input.Read(buffer,0,buffer.Length))>0) {
            if (output.Position+n>size) throw new InvalidDataException();
            output.Write(buffer,0,n);
            int pct=(int)(output.Position*100/size);
            if (pct!=last) { last=pct; progress(pct); }
        }
    }

    internal void Download(Action<int> progress) {
        Directory.CreateDirectory(Folder);
        using (var output=new FileStream(Part,FileMode.OpenOrCreate,FileAccess.Write,FileShare.None)) {
            long offset=output.Length;
            if (offset>size) { offset=0; output.SetLength(0); }
            if (offset<size) {
                var req=Request(Release+tag+"/"+file);
                if (offset>0) req.AddRange(offset);
                using (var response=(HttpWebResponse)req.GetResponse())
                using (var input=response.GetResponseStream()) {
                    Append(output,input,response.StatusCode,response.Headers["Content-Range"],progress);
                }
            }
        }
        if (!Valid(Part)) {
            if (new FileInfo(Part).Length>=size) File.Delete(Part);
            throw new InvalidDataException();
        }
    }
}

// A copy of the running executable waits for the UI to exit. No target path
// is accepted on the command line. The staged content is verified again here.
static class UpdateSwap {
    const string Suffix=".runner-update.apply.exe";
    static string Self { get { return Application.ExecutablePath; } }
    static void CheckPreviousFeed(string helper) {
        string feed=File.ReadAllText(helper+".json");
        try { UpdateInfo.Read(feed,"stable"); }
        catch (InvalidDataException) { UpdateInfo.Read(feed,"prerelease"); }
    }
    internal static void Start(UpdateInfo u, string envelope) {
        string helper=Self+Suffix;
        // Never overwrite unrelated files next to a portable installation.
        if (File.Exists(helper)) {
            if (!File.Exists(helper+".json")) throw new IOException(helper);
            CheckPreviousFeed(helper);
            File.Delete(helper);
            File.Delete(helper+".json");
        }
        File.Copy(Self,helper);
        using (var stream=new FileStream(helper+".json",FileMode.CreateNew,FileAccess.Write))
        using (var text=new StreamWriter(stream)) text.Write(envelope);
        Process.Start(new ProcessStartInfo(helper,"--apply "+Process.GetCurrentProcess().Id+" "+u.channel) { UseShellExecute=false });
    }

    internal static bool Run(string[] args) {
        if (args.Length==0 || args[0]!="--apply") return false;
        if (!Self.EndsWith(Suffix,StringComparison.OrdinalIgnoreCase) || args.Length!=3) return true;
        string target=Self.Substring(0,Self.Length-Suffix.Length);
        if (!target.EndsWith(".exe",StringComparison.OrdinalIgnoreCase)) return true;
        try {
            var u=UpdateInfo.Read(File.ReadAllText(Self+".json"),args[2]);
            if (u.versionCode<=BuilderForm.VersionCode || !u.Valid(u.Part)) throw new InvalidDataException();
            try {
                using (var parent=Process.GetProcessById(int.Parse(args[1]))) {
                    if (!parent.WaitForExit(60000)) throw new TimeoutException();
                }
            } catch (ArgumentException) { /* already exited */ }
            using (var h=SHA256.Create())
            using (var self=File.OpenRead(Self))
            using (var old=File.OpenRead(target))
                if (Convert.ToBase64String(h.ComputeHash(self))!=Convert.ToBase64String(h.ComputeHash(old)))
                    throw new InvalidDataException();
            Replace(target,u,u.Part);
        } catch (Exception e) {
            MessageBox.Show(e.Message,"RunnerBuilder",MessageBoxButtons.OK,MessageBoxIcon.Error);
        }
        return true;
    }

    internal static void Replace(string target,UpdateInfo u,string source) {
        string token=Guid.NewGuid().ToString("N");
        string staged=target+"."+token+".new", backup=target+".previous";
        File.Copy(source,staged);
        try {
            if (!u.Valid(staged)) throw new InvalidDataException();
            File.Replace(staged,target,backup);
        } finally { if (File.Exists(staged)) File.Delete(staged); }
        Process child=null;
        try {
            using (var ready=new EventWaitHandle(false,EventResetMode.ManualReset,"Local\\RunnerBuilder-"+token)) {
                child=Process.Start(new ProcessStartInfo(target,"--updated "+token) { UseShellExecute=false });
                for (int i=0;i<180 && !child.HasExited;i++) {
                    if (ready.WaitOne(250)) return;
                }
                throw new TimeoutException();
            }
        } catch {
            if (child!=null && !child.HasExited) { child.Kill(); child.WaitForExit(); }
            File.Replace(backup,target,null);
            Process.Start(new ProcessStartInfo(target,"--rolled-back") { UseShellExecute=false });
        }
    }
}

sealed partial class BuilderForm {
    sealed class Options {
        public bool startup=true, download=true, preview=false, install=false;
        public int skipped;
        public string gamePath, outputPath;
        public string Channel { get { return preview ? "prerelease" : "stable"; } }
    }
    readonly Button showUpdates=new Button();
    Options options=new Options();
    string settingsFile=Path.Combine(UpdateInfo.Folder,"settings.json");
    string signedFeed, message="";
    UpdateInfo pending;
    bool updating, waiting;
    static string U(string ru,string en) { return Lang.Code=="ru"?ru:en; }
    void SaveUpdates() {
        try {
            Directory.CreateDirectory(UpdateInfo.Folder);
            options.gamePath=game.Text;
            options.outputPath=output.Text;
            File.WriteAllText(settingsFile,new JavaScriptSerializer().Serialize(options));
        } catch (Exception) { message=U("Не удалось сохранить настройки","Cannot save settings"); }
    }
    void InitUpdates(Panel header,string[] args) {
        if (args.Length>0 && args[0]=="--auto") return;
        try {
            options=new JavaScriptSerializer().Deserialize<Options>(File.ReadAllText(settingsFile)) ?? new Options();
            if (options.gamePath!=null) game.Text=options.gamePath;
            if (options.outputPath!=null) output.Text=options.outputPath;
        } catch (Exception) { options=new Options(); }
        showUpdates.Text=U("Обновления","Updates");
        showUpdates.SetBounds(header.Width-Ui.D(217),Ui.D(23),Ui.D(146),Ui.D(35));
        showUpdates.Anchor=AnchorStyles.Top|AnchorStyles.Right;
        Flat(showUpdates,false);
        showUpdates.AutoSize=false;
        showUpdates.Click+=delegate { SettingsDialog(); };
        header.Controls.Add(showUpdates);
        FormClosed+=delegate { SaveUpdates(); };
        tick.Tick+=delegate {
            if (waiting && pending!=null && start.Enabled && Enabled && running==null && !updating) {
                try { Offer(pending.Valid(pending.Part),false); }
                catch (IOException e) { waiting=false; message=e.Message; }
            }
        };
        Shown+=delegate {
            if (args.Length==2 && args[0]=="--updated" && Regex.IsMatch(args[1],"^[a-f0-9]{32}$")) {
                using (var signal=EventWaitHandle.OpenExisting("Local\\RunnerBuilder-"+args[1])) {
                    UnpackPayload(Home);
                    signal.Set();
                }
                return;
            }
            if (args.Length==1 && args[0]=="--rolled-back") {
                options.install=false;
                MessageBox.Show(this,U("Запуск обновления не удался. Возвращена предыдущая версия.",
                    "Update failed to start. Restored the previous version."),Text);
                return;
            }
            if (options.startup) CheckUpdates(false);
        };
    }

    void SettingsDialog() {
        using (var f=new Form { Text=U("Обновления","Updates"),StartPosition=FormStartPosition.CenterParent,
            FormBorderStyle=FormBorderStyle.FixedDialog, MaximizeBox=false,MinimizeBox=false, Font=Font,
            ClientSize=new System.Drawing.Size(Ui.D(420),Ui.D(260)) }) {
            var labels=new[]{U("Проверять при запуске","Check at startup"),U("Скачивать автоматически","Download automatically"),
                U("Устанавливать автоматически","Install automatically"),U("Предварительные версии","Pre-release channel")};
            var flags=new[]{options.startup,options.download,options.install,options.preview};
            CheckBox[] fields=new CheckBox[4];
            for (int i=0;i<4;i++) {
                fields[i]=new CheckBox { Text=labels[i],Checked=flags[i],AutoSize=true,Left=Ui.D(18),Top=Ui.D(15+32*i) };
                f.Controls.Add(fields[i]);
            }
            var info=new Label {Text=message,AutoEllipsis=true};
            info.SetBounds(Ui.D(18),Ui.D(147),Ui.D(392),Ui.D(53));
            f.Controls.Add(info);
            var check=new Button {Text=U("Проверить","Check now"),DialogResult=DialogResult.Yes};
            var save=new Button {Text=U("Сохранить","Save"),DialogResult=DialogResult.OK};
            check.SetBounds(Ui.D(18),Ui.D(205),Ui.D(180),Ui.D(38));
            save.SetBounds(Ui.D(214),Ui.D(205),Ui.D(180),Ui.D(38));
            f.Controls.Add(check); f.Controls.Add(save);
            var result=f.ShowDialog(this);
            if (result==DialogResult.Cancel) return;
            options.startup=fields[0].Checked; options.download=fields[1].Checked; options.install=fields[2].Checked;
            if (options.preview!=fields[3].Checked) { options.skipped=0; pending=null; waiting=false; }
            options.preview=fields[3].Checked;
            SaveUpdates();
            if (result==DialogResult.Yes) CheckUpdates(true);
        }
    }

    void Background(Action work) {
        updating=true;
        showUpdates.Enabled=false;
        showUpdates.Text=U("Проверка…","Checking…");
        new Thread(delegate() {
            try { work(); }
            catch (Exception e) {
                Post(delegate {
                    var error=e as WebException;
                    var response=error==null ? null : error.Response as HttpWebResponse;
                    message=response!=null && response.StatusCode==HttpStatusCode.NotFound ?
                        U("В канале ещё нет публикаций","No releases in this channel yet") :
                        U("Ошибка обновления","Update failed")+" · "+e.Message;
                    if (response!=null) response.Dispose();
                    showUpdates.Text=U("Обновления","Updates");
                });
            } finally { Post(delegate { updating=false; showUpdates.Enabled=true; }); }
        }) { IsBackground=true }.Start();
    }
    void Post(Action callback) {
        try { if (!IsDisposed) BeginInvoke(callback); } catch (InvalidOperationException) {}
    }
    void CheckUpdates(bool manual) {
        if (updating) return;
        string channel=options.Channel;
        Background(delegate {
            string body=UpdateInfo.Fetch(channel);
            UpdateInfo u=UpdateInfo.Read(body,channel);
            bool available=u.versionCode>VersionCode && (manual || options.skipped!=u.versionCode);
            if (available && options.download) DownloadUpdate(u);
            bool ready=available && u.Valid(u.Part);
            Post(delegate {
                showUpdates.Text=U("Обновления","Updates");
                if (!available) {
                    message=U("Нет новых версий","Up to date");
                    if (manual) MessageBox.Show(this,message,Text);
                    return;
                }
                pending=u;
                signedFeed=body;
                Offer(ready,manual);
            });
        });
    }
    void DownloadUpdate(UpdateInfo u) {
        u.Download(delegate(int pct) { Post(delegate { showUpdates.Text=pct+"%"; }); });
    }
    void Offer(bool ready,bool manual) {
        var u=pending;
        if (u==null) return;
        if (!Enabled || !start.Enabled || running!=null) {
            waiting=true;
            message=U("Обновление после сборки","Update pending until build finishes");
            return;
        }
        waiting=false;
        string current=UpdateInfo.Resource("build-id");
        string rebuild=u.buildId==current?U("Игровой модуль не изменился.","Game runtime unchanged."):
            u.buildId.Split('/')[0]==current.Split('/')[0]?U("Пересоберите игру с кешем.","Rebuild using cached modules."):
            U("Нужна полная пересборка.","Full rebuild required.");
        message=u.versionName+" · "+(u.size/1048576)+" MiB\n"+rebuild;
        if (!ready || !options.install || manual) {
            string question=ready?U("Установить и перезапустить?","Install and restart?"):U("Скачать?","Download?");
            var choice=MessageBox.Show(this,message+"\n"+(Lang.Code=="ru"?u.notesRu??u.notes:u.notes)+"\n\n"+question+
                U("\nНет — позже. Отмена — пропустить версию.","\nNo = later. Cancel = skip this version."),Text,
                MessageBoxButtons.YesNoCancel,MessageBoxIcon.Information);
            if (choice==DialogResult.Cancel) { options.skipped=u.versionCode; SaveUpdates(); }
            if (choice!=DialogResult.Yes) return;
            options.skipped=0;
        }
        if (!ready) {
            Background(delegate {
                DownloadUpdate(u);
                Post(delegate { showUpdates.Text=U("Обновления","Updates"); Offer(true,manual); });
            });
            return;
        }
        try { SaveUpdates(); UpdateSwap.Start(u,signedFeed); Close(); }
        catch (Exception e) { MessageBox.Show(this,e.Message,Text); }
    }
}
