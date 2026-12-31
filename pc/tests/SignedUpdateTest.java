package org.mirrorsedge.research;

import java.nio.file.*;
import java.util.regex.*;

public final class SignedUpdateTest {
    static String field(String json,String name) {
        Matcher m=Pattern.compile("\""+name+"\"\\s*:\\s*\"([^\"]+)\"").matcher(json);
        if (!m.find()) throw new AssertionError(name);
        return m.group(1);
    }
    public static void main(String[] args) throws Exception {
        String key=Files.readString(Paths.get(args[0])).trim();
        String envelope=Files.readString(Paths.get(args[1]));
        String data=field(envelope,"data"), sig=field(envelope,"signature");
        String payload=new String(SignedUpdate.verify(key,data,sig),"UTF-8");
        if (!field(payload,"platform").equals("android") || !field(payload,"buildId").equals(args[2]))
            throw new AssertionError("Wrong Android build");
        try {
            SignedUpdate.verify(key,(data.startsWith("A")?"B":"A")+data.substring(1),sig);
            throw new AssertionError("Accepted modified payload");
        } catch (SecurityException expected) { System.out.println("OK Android RSA signature, identity and rejection of modified data"); }
    }
}
