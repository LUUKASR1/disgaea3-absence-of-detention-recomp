package br.disgaea3.port;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;
import java.io.ByteArrayOutputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * As novidades de cada versao e o aviso de atualizacao. android/novidades.json vem dentro do app, e a copia do repositorio diz se ja ha
 * uma versao mais nova. So um arquivo de texto e lido da internet, sem enviar nada do aparelho; o APK nunca e baixado, porque cada
 * pessoa o monta no PC com a propria copia do jogo.
 */
final class Novidades {
    static final String REPO = "LUUKASR1/disgaea3-absence-of-detention-recomp", PAGINA = "https://github.com/" + REPO + "/tree/main/android";
    private static final String URL_JSON = "https://raw.githubusercontent.com/" + REPO + "/main/android/novidades.json";
    private static final long DIA = 24L * 3600 * 1000;

    static final class Versao { String nome, data; int codigo; List<String> notas = new ArrayList<>(); }

    private final Context c; private final SharedPreferences p; final int instalada;
    static volatile boolean procurando;

    Novidades(Context c) {
        this.c = c.getApplicationContext(); p = c.getSharedPreferences("novidades", Context.MODE_PRIVATE); int v = 0;
        try { v = c.getPackageManager().getPackageInfo(c.getPackageName(), 0).versionCode; } catch (Exception e) { /* e o proprio app */ }
        instalada = v;
    }

    boolean aoAbrir() { return p.getBoolean("ao_abrir", true); }
    void aoAbrir(boolean v) { p.edit().putBoolean("ao_abrir", v).apply(); }
    long ultima() { return p.getLong("ultima", 0); }
    boolean naHora() { long d = System.currentTimeMillis() - p.getLong("tentativa", 0); return aoAbrir() && (d < 0 || d > DIA); }   // uma vez por dia, no maximo

    /** As versoes, da mais nova para a mais antiga: as do repositorio, se ja lidas e mais novas que as do app. */
    List<Versao> lista() {
        List<Versao> app = new ArrayList<>(), rede = new ArrayList<>();
        try (InputStream i = c.getAssets().open("novidades.json")) { app = le(tudo(i)); } catch (IOException | JSONException e) { Log.e("Disgaea3", "novidades", e); }
        String s = p.getString("json", null); if (s != null) try { rede = le(s); } catch (JSONException e) { /* fica a do app */ }
        return !rede.isEmpty() && (app.isEmpty() || rede.get(0).codigo > app.get(0).codigo) ? rede : app;
    }
    /** A versao mais nova que a instalada, ou null. */
    Versao nova() { List<Versao> l = lista(); return !l.isEmpty() && l.get(0).codigo > instalada ? l.get(0) : null; }

    /** Le o repositorio; fora da thread da interface. */
    void procura() throws IOException {
        p.edit().putLong("tentativa", System.currentTimeMillis()).apply();
        HttpURLConnection h = (HttpURLConnection) new URL(URL_JSON).openConnection();
        try {
            h.setConnectTimeout(8000); h.setReadTimeout(8000); h.setUseCaches(false); int r = h.getResponseCode();
            if (r == 404) throw new FileNotFoundException(); if (r != 200) throw new IOException("HTTP " + r);
            String s; try (InputStream i = h.getInputStream()) { s = tudo(i); }
            if (le(s).isEmpty()) throw new IOException("novidades.json");
            p.edit().putString("json", s).putLong("ultima", System.currentTimeMillis()).apply();
        } catch (JSONException e) { throw new IOException("novidades.json"); }
        finally { h.disconnect(); }
    }

    private static List<Versao> le(String s) throws JSONException {
        List<Versao> l = new ArrayList<>(); JSONArray a = new JSONObject(s).getJSONArray("versoes");
        for (int i = 0; i < a.length() && i < 50; i++) {
            JSONObject o = a.getJSONObject(i), n = o.getJSONObject("notas"); Versao v = new Versao(); v.nome = o.getString("versao"); v.codigo = o.getInt("codigo"); v.data = o.optString("data");
            JSONArray t = n.optJSONArray(Textos.IDS[Textos.idioma]); if (t == null) t = n.optJSONArray("en"); if (t != null) for (int j = 0; j < t.length(); j++) v.notas.add(t.getString(j));
            l.add(v);
        }
        l.sort((x, y) -> Integer.compare(y.codigo, x.codigo)); return l;
    }
    private static String tudo(InputStream i) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[8192];
        for (int r; (r = i.read(b)) > 0; ) { o.write(b, 0, r); if (o.size() > 256 << 10) throw new IOException("novidades.json"); }
        return new String(o.toByteArray(), StandardCharsets.UTF_8);
    }
}
