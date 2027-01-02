package org.mirrorsedge.research;

import android.content.Context;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Locale;

/** Interface language: the Russian source text is the key into res/raw/i18n_<lang>.txt (android/i18n). */
final class Tr {
    private static volatile HashMap<String, String> map = new HashMap<>();

    private static volatile String current = "en";

    static String code() { return current; }

    private Tr() {}

    private static String unescape(String s) {
        return s.replace("\\\\", "\u0001").replace("\\n", "\n").replace("\u0001", "\\");
    }

    static String defaultGameLanguage() {
        switch (Locale.getDefault().getLanguage()) {
            case "ru": return "rus";
            case "de": return "deu";
            case "fr": return "fra";
            case "es": return "esn";
            case "pt": return "por";
            case "pl": return "pol";
            case "zh": return "Hant".equals(Locale.getDefault().getScript()) ||
                "TW".equals(Locale.getDefault().getCountry()) || "HK".equals(Locale.getDefault().getCountry()) ? "cht" : "chs";
            default: return "int";
        }
    }

    private static String language(String game) {
        switch (game) {
            case "rus": return "ru";
            case "deu": return "de";
            case "fra": return "fr";
            case "esn": return "es";
            case "por": return "pt";
            case "pol": return "pl";
            case "chs": case "cht": return "zh";
            default: return "en";
        }
    }

    static void init(Context c) {
        android.content.SharedPreferences prefs = c.getSharedPreferences("pc", Context.MODE_PRIVATE);
        // Keep the previous UI language on upgrade. Later game choices never affect the UI.
        if (!prefs.contains("uiLanguage")) {
            String previous = prefs.getString("lang", null);
            prefs.edit().putString("uiLanguage", previous == null ? "auto" : language(previous)).apply();
        }
        String lang = prefs.getString("uiLanguage", "auto");
        if ("auto".equals(lang)) lang = language(defaultGameLanguage());
        HashMap<String, String> m = new HashMap<>();
        if (!lang.equals("ru")) {
            overlay(c, "en", m);
            if (!lang.equals("en")) overlay(c, lang, m);
        }
        map = m;
        current = lang;
    }

    private static void overlay(Context c, String lang, HashMap<String,String> m) {
        try {
            // aapt2 --rename-manifest-package keeps the original resources namespace.
            int id = c.getResources().getIdentifier("i18n_" + lang, "raw", "org.mirrorsedge.research");
            if (id == 0) id = c.getResources().getIdentifier("i18n_" + lang, "raw", c.getPackageName());
            if (id == 0) return;
            try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getResources().openRawResource(id), StandardCharsets.UTF_8))) {
                for (String line; (line = r.readLine()) != null; ) {
                    int tab = line.indexOf('\t');
                    if (tab > 0) m.put(unescape(line.substring(0, tab)), unescape(line.substring(tab + 1)));
                }
            }
        } catch (Exception e) {
            android.util.Log.i("me_pc", "translations: " + e);
        }
    }

    /** The translation of a Russian interface string, or the string itself. */
    static String t(String source) {
        String v = map.get(source);
        return v != null ? v : source;
    }
}
