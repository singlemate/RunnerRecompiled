"""Exercise the Android translator with a mobile package and original resource namespace."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class LanguageTest(unittest.TestCase):
    def test_mobile(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work/'Context.java').write_text("""
package android.content;
public class Context {
    public static final int MODE_PRIVATE=0;
    public String lang;
    public SharedPreferences prefs=new SharedPreferences(this);
    public SharedPreferences getSharedPreferences(String name, int mode) { return prefs; }
    public Context getResources() { return this; }
    public String getPackageName() { return "org.mirrorsedge.research.mobile"; }
    public int getIdentifier(String name, String type, String pkg) {
        if (!pkg.equals("org.mirrorsedge.research")) return 0;
        return name.equals("i18n_en") ? 1 : name.equals("i18n_de") ? 2 : 0;
    }
    public java.io.InputStream openRawResource(int id) throws Exception {
        return new java.io.FileInputStream("android/res/raw/i18n_"+(id==1?"en":"de")+".txt");
    }
}
""", encoding="utf8")
            (work/'SharedPreferences.java').write_text("""
package android.content;
public class SharedPreferences {
    private Context context;
    public String ui;
    SharedPreferences(Context c) { context=c; }
    public boolean contains(String key) { return ui != null; }
    public SharedPreferences edit() { return this; }
    public SharedPreferences putString(String k, String value) { ui=value; return this; }
    public void apply() {}
    public String getString(String key, String fallback) {
        String value = key.equals("lang") ? context.lang : ui;
        return value == null ? fallback : value;
    }
}
""", encoding="utf8")
            (work/'Log.java').write_text("""
package android.util;
public class Log { public static void i(String tag,String message) { throw new AssertionError(message); } }
""", encoding="utf8")
            (work/'Check.java').write_text("""
package org.mirrorsedge.research;
public class Check {
    public static void main(String[] args) {
        android.content.Context c=new android.content.Context();
        java.util.Locale.setDefault(java.util.Locale.GERMAN);
        Tr.init(c);
        assert Tr.t("Играть").equals("Spielen");
        assert Tr.t("Проверить обновления").equals("Nach Updates suchen");
        assert Tr.defaultGameLanguage().equals("deu");
        c.lang="rus"; Tr.init(c);
        assert Tr.t("Играть").equals("Spielen");
        c.prefs.ui=null; Tr.init(c);
        assert Tr.t("Играть").equals("Играть");
        c.prefs.ui="en"; Tr.init(c);
        assert c.lang.equals("rus");
        assert Tr.t("Настройки").equals("Settings");
        assert Tr.t("Не удалось запустить DXVK").equals("Could not start DXVK");
        c.prefs.ui="auto"; java.util.Locale.setDefault(new java.util.Locale("ru")); Tr.init(c);
        assert Tr.t("Играть").equals("Играть");
    }
}
""", encoding="utf8")
            subprocess.run([os.environ.get("JAVAC", "javac"), "-encoding", "UTF-8", "-d", tmp,
                            *work.glob("*.java"), ROOT/"android/src/org/mirrorsedge/research/Tr.java"], check=True)
            subprocess.run([os.environ.get("JAVA", "java"), "-ea", "-cp", tmp, "org.mirrorsedge.research.Check"],
                           cwd=ROOT, check=True)
