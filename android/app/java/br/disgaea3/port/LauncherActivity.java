package br.disgaea3.port;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.ColorStateList;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.util.Log;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.text.DateFormat;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

/** O launcher: jogar, instalar os dados (ISO, ZIP/VPK ou pasta), configurar e cuidar dos saves. Toque ou controle. */
public class LauncherActivity extends Activity {
    // paleta gotica obsidian / prata / ouro / carmesim (mesma identidade do Disgaea D2 v1.0.64)
    static final int FUNDO = 0xff0a0c12, PAINEL = 0xe611141e, PAINEL2 = 0xff161a26, BORDA = 0xff3e4554, TXT = 0xfff2eee4, SUAVE = 0xffb5bdcb,
        CARMIM = 0xffc83246, CARMIM2 = 0xff7c1828, CARMIM_SEL = 0xffa32638, CARMIM_SEL2 = 0xff5f1320, OURO = 0xffd9a648, OURO2 = 0xfff0c35e,
        CIANO = 0xff38bdf8, VERDE = 0xff4ade80;
    static final int P_ARQUIVO = 1, P_PASTA = 2, P_BACKUP = 3, P_RESTAURA = 4, P_PUP = 5, P_RELATORIO = 6;
    static volatile boolean emJogo;

    /** O trabalho em andamento fica fora da Activity: girar a tela ou abrir o seletor nao o interrompe. */
    static volatile Thread trabalho; static volatile String passo = ""; static volatile long feito, total; static LauncherActivity viva;
    static String recado; static boolean recadoErro;

    Instalador inst; Montagem mont; String erroInicial; String pagina = "opcoes"; boolean pronto; Novidades nov;
    FrameLayout corpo; LinearLayout menu, conteudo; TextView estado, principal, progTxt, progArq; ProgressBar barra;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b); viva = this;
        emJogo = getIntent().getBooleanExtra("em_jogo", false);
        getWindow().setStatusBarColor(FUNDO); getWindow().setNavigationBarColor(FUNDO);
        try { abreTitulo(prefs().getString("titulo", Instalador.EU)); } catch (IOException e) { erroInicial = e.toString(); Log.e("Disgaea3", "launcher", e); }
        String l = ini("ui_lang", null); if (l == null) { String s = Locale.getDefault().getLanguage(); l = s.equals("pt") ? "pt-BR" : s; }
        Textos.idioma = 1; for (int i = 0; i < 4; i++) if (Textos.IDS[i].equals(l)) Textos.idioma = i;
        if (b != null) pagina = b.getString("pagina", pagina); else if (inst == null || !tudoPronto()) pagina = "dados";
        nov = new Novidades(this); monta(true); if (nov.naHora()) procura(false);
    }
    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent); setIntent(intent);
        emJogo = intent.getBooleanExtra("em_jogo", false);   // sem a marca, o jogo terminou (Disgaea3Activity.voltaAoLauncher)
        if (inst != null) monta(true);
    }
    @Override protected void onSaveInstanceState(Bundle b) { super.onSaveInstanceState(b); b.putString("pagina", pagina); }
    @Override protected void onResume() { super.onResume(); viva = this; telaCheia(); atualiza(); mostra(); }
    @Override protected void onDestroy() { if (viva == this) viva = null; super.onDestroy(); }
    @Override public void onWindowFocusChanged(boolean f) { super.onWindowFocusChanged(f); if (f) telaCheia(); }
    @SuppressWarnings("deprecation") void telaCheia() { telaCheia(getWindow()); }
    @SuppressWarnings("deprecation") static void telaCheia(android.view.Window w) {
        w.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }
    String txtVoltarJogo() {
        switch (Textos.idioma) { case 0: return "VOLTAR"; case 2: return "再開"; case 3: return "VOLVER"; default: return "RESUME"; }
    }
    @Override public boolean onKeyDown(int k, KeyEvent e) {
        if (k == KeyEvent.KEYCODE_BUTTON_START && trabalho == null && e.getRepeatCount() == 0) { principal.performClick(); return true; }
        if ((k == KeyEvent.KEYCODE_BUTTON_B || k == KeyEvent.KEYCODE_BACK) && emJogo && pronto && trabalho == null && e.getRepeatCount() == 0) { joga(); return true; }
        if ((k == KeyEvent.KEYCODE_BUTTON_L1 || k == KeyEvent.KEYCODE_BUTTON_R1) && trabalho == null) {
            String[] p = { "opcoes", "saves", "dados", "novidades", "sobre" }; int i = 0; while (!p[i].equals(pagina)) i++;
            pagina = p[(i + (k == KeyEvent.KEYCODE_BUTTON_R1 ? 1 : p.length - 1)) % p.length]; monta(false); return true;
        }
        return super.onKeyDown(k, e);
    }

    // ---- a versao do jogo: europeia ou americana, cada uma com os proprios dados, programa e saves
    android.content.SharedPreferences prefs() { return getSharedPreferences("launcher", MODE_PRIVATE); }
    void abreTitulo(String t) throws IOException {
        if (Cofre.K.isEmpty()) try (BufferedReader r = new BufferedReader(new InputStreamReader(getAssets().open("formatos.txt"), StandardCharsets.US_ASCII))) { for (String l; (l = r.readLine()) != null; ) { String[] p = l.split(" "); byte[] b = new byte[p[1].length() / 2]; for (int k = 0; k < b.length; k++) b[k] = (byte) Integer.parseInt(p[1].substring(2 * k, 2 * k + 2), 16); Cofre.K.put(p[0], b); } }
        Instalador i = new Instalador(this, t); if (inst != null) i.cancelar = inst.cancelar; mont = new Montagem(this, i); inst = i; if (emUso != null) emUso = i;
    }
    /** Troca de versao. As configuracoes da outra vao junto na primeira vez, para nao comecar do zero. */
    void usaTitulo(String t) throws IOException {
        if (t.equals(inst.titulo)) return; if (emJogo) throw new Instalador.Aviso("e_emjogo", "");
        Instalador antes = inst; abreTitulo(t); prefs().edit().putString("titulo", t).apply();
        for (String n : new String[] { "recomp/settings.ini", "settings_shared.ini" }) { File de = antes.arq(n), para = inst.arq(n); if (!de.isFile() || para.exists()) continue; para.getParentFile().mkdirs(); try (InputStream s = new FileInputStream(de); OutputStream o = new FileOutputStream(para)) { byte[] b = new byte[8192]; for (int r; (r = s.read(b)) > 0; ) o.write(b, 0, r); } }
    }
    private TextView versaoTxt;
    String subtitulo() { return "Absence of Detention  •  " + (inst == null ? Instalador.EU : inst.titulo) + " 1.01"; }

    // ---- telas
    int dp(float v) { return Math.round(v * getResources().getDisplayMetrics().density * escala()); }
    float escala() { float h = Math.min(getResources().getDisplayMetrics().heightPixels, getResources().getDisplayMetrics().widthPixels) / getResources().getDisplayMetrics().density; return Math.max(0.85f, Math.min(1.5f, h / 400f)); }
    float largDp() { int w = Math.max(getResources().getDisplayMetrics().widthPixels, getResources().getDisplayMetrics().heightPixels); return w / (getResources().getDisplayMetrics().density * escala()); }

    void monta(boolean focoPrincipal) {
        pronto = tudoPronto();
        FrameLayout r = new FrameLayout(this); r.setBackground(new GradientDrawable(GradientDrawable.Orientation.TL_BR, new int[] { 0xff141824, FUNDO, 0xff1e131d }));
        Bitmap arte = arte();
        if (arte != null) {
            ImageView f = new ImageView(this); f.setScaleType(ImageView.ScaleType.CENTER_CROP); f.setImageBitmap(arte); f.setAlpha(0.72f); r.addView(f, new FrameLayout.LayoutParams(-1, -1));
            View s = new View(this); s.setBackground(new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[] { 0xe80a0c12, 0x880a0c12, 0xc00a0c12 })); r.addView(s, new FrameLayout.LayoutParams(-1, -1));
        }
        LinearLayout tudo = col(); tudo.setPadding(dp(12), dp(10), dp(12), dp(10)); r.addView(tudo, new FrameLayout.LayoutParams(-1, -1));

        LinearLayout topo = lin(); topo.setGravity(Gravity.CENTER_VERTICAL);
        ImageView ic = new ImageView(this); Bitmap icBmp = iconeJogo();
        if (icBmp != null) ic.setImageBitmap(icBmp); else ic.setImageResource(R.mipmap.icone);
        ic.setBackground(caixa(0xff0a0c12, OURO, 2, 8)); int m = dp(3); ic.setPadding(m, m, m, m); topo.addView(ic, new LinearLayout.LayoutParams(dp(50), dp(50)));
        LinearLayout nomes = col(); nomes.setPadding(dp(12), 0, 0, 0);
        TextView t = txt("DISGAEA 3", 21, TXT); t.setTypeface(Typeface.create("sans-serif-black", Typeface.NORMAL)); t.setLetterSpacing(0.06f); nomes.addView(t);
        View barraOuro = new View(this); barraOuro.setBackground(new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[] { OURO2, CARMIM, 0x00c83246 }));
        LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(dp(150), dp(2)); blp.topMargin = dp(2); blp.bottomMargin = dp(2); nomes.addView(barraOuro, blp);
        TextView sub = txt(subtitulo(), 11.5f, OURO2); versaoTxt = sub; sub.setSingleLine(true); nomes.addView(sub); topo.addView(nomes, new LinearLayout.LayoutParams(0, -2, 1));
        estado = txt("", 11.5f, TXT); estado.setSingleLine(true); estado.setPadding(dp(12), dp(5), dp(12), dp(5)); estado.setBackground(caixa(0xdd0a0c12, OURO, 1, 16)); topo.addView(estado); tudo.addView(topo);

        LinearLayout meio = lin(); LinearLayout.LayoutParams ml = new LinearLayout.LayoutParams(-1, 0, 1); ml.topMargin = dp(10); tudo.addView(meio, ml);
        menu = col(); menu.setBackground(caixa(0xe60a0c12, BORDA, 1, 12)); menu.setPadding(dp(8), dp(8), dp(8), dp(8)); meio.addView(menu, new LinearLayout.LayoutParams(dp(largDp() < 600 ? 150 : 184), -1));
        View div = new View(this); div.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[] { 0x00d9a648, OURO, CARMIM, 0x00c83246 }));
        LinearLayout.LayoutParams dlp = new LinearLayout.LayoutParams(dp(2), -1); dlp.leftMargin = dp(6); dlp.rightMargin = dp(6); meio.addView(div, dlp);
        String acao = proximo();
        principal = botao(pronto && emJogo ? txtVoltarJogo() : Textos.t(acao), true);
        principal.setTextSize(px(pronto ? 17.5f : 13.5f)); principal.setSingleLine(true); principal.setMinimumHeight(dp(48));
        principal.setOnClickListener(v -> { if (pronto) joga(); else if (!pagina.equals("dados")) { pagina = "dados"; monta(false); } else if (acao.equals("montar")) montaJogo(); else if (acao.equals("a_firmware")) escolhePup(); else escolheArquivo(); });
        menu.addView(principal, new LinearLayout.LayoutParams(-1, -2)); espaco(menu, 8);
        String[][] ps = { { "opcoes", "m_opcoes" }, { "saves", "m_saves" }, { "dados", "m_dados" }, { "novidades", "m_novidades" }, { "sobre", "m_sobre" } }; View atual = null;
        for (String[] p : ps) {
            TextView b = botao(Textos.t(p[1]) + (p[0].equals("novidades") && nov.nova() != null ? "  ●" : ""), false); boolean sel = p[0].equals(pagina); b.setSelected(sel); b.setGravity(Gravity.CENTER_VERTICAL); b.setSingleLine(true); b.setTextSize(px(13f)); b.setPadding(dp(11), dp(8), dp(11), dp(8)); b.setMinimumHeight(dp(36)); if (sel) { b.setTextColor(OURO2); atual = b; }
            b.setOnClickListener(v -> { pagina = p[0]; monta(false); }); menu.addView(b, new LinearLayout.LayoutParams(-1, -2)); espaco(menu, 5);
        }
        corpo = new FrameLayout(this); corpo.setBackground(caixa(PAINEL, BORDA, 1, 12)); meio.addView(corpo, new LinearLayout.LayoutParams(0, -1, 1));
        setContentView(r); telaCheia(); preenche(); atualiza();
        View foco = focoPrincipal || atual == null ? principal : atual; foco.requestFocus();
    }

    void licencas() {
        TextView b = botao(Textos.t("licencas"), false); conteudo.addView(b, new LinearLayout.LayoutParams(-1, -2));
        b.setOnClickListener(v -> {   // 600 KB de texto: numa lista, um paragrafo por linha
            List<String> l = new ArrayList<>(); try (BufferedReader r = new BufferedReader(new InputStreamReader(getAssets().open("licencas.txt"), StandardCharsets.UTF_8))) { StringBuilder s = new StringBuilder(); for (String x; (x = r.readLine()) != null; ) if (x.trim().isEmpty()) { if (s.length() > 0) l.add(s.toString()); s.setLength(0); } else s.append(s.length() > 0 ? "\n" : "").append(x.startsWith("====") ? "" : x); if (s.length() > 0) l.add(s.toString()); } catch (IOException e) { l.add(String.valueOf(e.getMessage())); }
            android.widget.ListView lv = new android.widget.ListView(this); lv.setAdapter(new android.widget.ArrayAdapter<>(this, android.R.layout.simple_list_item_1, l)); new AlertDialog.Builder(this).setView(lv).setPositiveButton("OK", null).show();
        });
    }

    boolean tudoPronto() { return inst != null && inst.jogoOk() && mont.pronta(); }
    /** O que falta, na ordem: os dados do jogo (com o executavel), o firmware e a montagem. */
    String proximo() { return pronto ? "jogar" : inst == null || !inst.jogoOk() || !mont.pronta() && !mont.temExecutavel() ? "instalar" : !mont.pronta() && !mont.temFirmware() ? "a_firmware" : "montar"; }

    Bitmap arte() {   // a arte do proprio jogo instalado; antes disso, so o fundo em degrade
        if (inst == null) return null; File f = inst.arq("app0/sce_sys/pic0.png"); return f.isFile() ? BitmapFactory.decodeFile(f.getPath()) : null;
    }
    Bitmap iconeJogo() {
        if (inst == null) return null; File f = inst.arq("app0/sce_sys/icon0.png"); return f.isFile() ? BitmapFactory.decodeFile(f.getPath()) : null;
    }

    void preenche() {
        corpo.removeAllViews(); progTxt = null; ScrollView s = new ScrollView(this); s.setFocusable(false); conteudo = col(); int padH = largDp() < 600 ? 12 : 18; conteudo.setPadding(dp(padH), dp(12), dp(padH), dp(14)); s.addView(conteudo); corpo.addView(s, new FrameLayout.LayoutParams(-1, -1));
        if (trabalho != null) { progresso(); return; }
        if (inst == null) { conteudo.addView(txt(Textos.t("e_geral", erroInicial), 14, CARMIM2)); return; }
        switch (pagina) { case "saves": saves(); break; case "dados": dados(); break; case "novidades": novidades(); break; case "sobre": titulo("m_sobre"); conteudo.addView(txt(Textos.t("sobre", versaoApp()), 14, TXT)); espaco(conteudo, 8); licencas(); break; default: opcoes(); }
    }

    void opcoes() {
        titulo("m_opcoes");
        opcao("g_idioma", Textos.NOMES, Textos.IDS, Textos.IDS[Textos.idioma], v -> { for (int i = 0; i < 4; i++) if (Textos.IDS[i].equals(v)) Textos.idioma = i; grava("ui_lang", v); monta(false); });
        opcao("g_texto", new String[] { "Português (BR)", "English" }, new String[] { "pt-BR", "en" }, ini("game_text", "pt-BR"), v -> grava("game_text", v));
        opcao("g_res", new String[] { "1×\n960×544", "2×\n1920×1088", "3×\n2880×1632", "4×\n3840×2176" }, new String[] { "1", "2", "3", "4" }, ini("render_scale", "2"), v -> grava("render_scale", v));
        String tex = ini("tex_nearest", "0").equals("1") ? "pp" : ini("hd_textures", "1").equals("1") ? "hd" : "orig";
        opcao("g_tex", new String[] { "HD", Textos.t("tm_pp"), "Original" }, new String[] { "hd", "pp", "orig" }, tex, v -> grava("tex_nearest", v.equals("pp") ? "1" : "0", "hd_textures", v.equals("orig") ? "0" : "1"));
        opcao("g_fps", new String[] { "60", "30" }, new String[] { "60", "30" }, ini("frame_rate", "60"), v -> grava("frame_rate", v));
        opcao("g_ws", new String[] { "4:3", "16:9", "21:9", Textos.t("ws_tela") }, new String[] { "4:3", "native", "21:9", "window" }, ini("aspect_ratio", "native"), v -> grava("aspect_ratio", v));
        opcao("g_fit", new String[] { Textos.t("fit_fit"), Textos.t("fit_stretch"), Textos.t("fit_fill") }, new String[] { "fit", "stretch", "fill" }, ini("aspect", "fit"), v -> grava("aspect", v));
        opcao("g_toque", new String[] { Textos.t("t_auto"), Textos.t("t_sempre"), Textos.t("t_nunca") }, new String[] { "auto", "always", "never" }, ini("touch_buttons", "auto"), v -> grava("touch_buttons", v));
        opcao("g_toque_tam", new String[] { Textos.t("t_p"), Textos.t("t_m"), Textos.t("t_g") }, new String[] { "s", "m", "l" }, ini("touch_size", "m"), v -> grava("touch_size", v));
        opcao("g_abertura", new String[] { Textos.t("ver"), Textos.t("pular") }, new String[] { "0", "1" }, ini("skip_movies", "0"), v -> grava("skip_movies", v));
        nota("g_nota"); nota("t_nota");
    }

    interface Escolha { void muda(String v); }
    void opcao(String chave, String[] nomes, String[] vals, String atual, Escolha e) {
        boolean estreito = largDp() < 600;
        LinearLayout l = lin(); l.setGravity(Gravity.CENTER_VERTICAL);
        TextView lab = txt(Textos.t(chave), estreito ? 12.5f : 13.5f, TXT); lab.setPadding(0, 0, dp(6), 0);
        l.addView(lab, new LinearLayout.LayoutParams(0, -2, estreito ? 0.28f : 0.34f));
        LinearLayout g = lin(); List<TextView> bs = new ArrayList<>();
        for (int i = 0; i < vals.length; i++) {
            String v = vals[i]; TextView b = botao(nomes[i], false);
            boolean multi = nomes[i].indexOf('\n') >= 0;
            float sz = multi ? (estreito ? 9.5f : 10.5f) : (vals.length >= 4 ? (estreito ? 10f : 11.5f) : (estreito ? 11.5f : 12.5f));
            b.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX, dp(sz));
            b.setIncludeFontPadding(false);
            b.setLineSpacing(0, 1.05f);
            if (!multi) {
                b.setSingleLine(true);
                b.setAutoSizeTextTypeUniformWithConfiguration(dp(8), dp(sz), 1, android.util.TypedValue.COMPLEX_UNIT_PX);
            } else {
                b.setMaxLines(2);
            }
            b.setMinimumHeight(dp(multi ? 38 : 34));
            b.setPadding(dp(3), dp(6), dp(3), dp(6));
            b.setSelected(v.equals(atual)); b.setTextColor(v.equals(atual) ? OURO2 : SUAVE); bs.add(b);
            b.setOnClickListener(x -> { for (TextView o : bs) { o.setSelected(o == b); o.setTextColor(o == b ? OURO2 : SUAVE); } e.muda(v); });
            LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, -1, 1); if (i > 0) p.leftMargin = dp(4); g.addView(b, p);
        }
        l.addView(g, new LinearLayout.LayoutParams(0, -2, estreito ? 0.72f : 0.66f)); LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2); p.bottomMargin = dp(5); conteudo.addView(l, p);
    }

    File pastaSaves() { return inst.arq("recomp/fs/savedata0"); }
    boolean temSaves() { File[] l = pastaSaves().listFiles(); if (l != null) for (File f : l) if (f.isFile()) return true; return false; }
    void saves() {
        titulo("m_saves"); conteudo.addView(txt(Textos.t("s_lista"), 13, SUAVE)); espaco(conteudo, 6); int n = 0; DateFormat df = DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT);
        for (int i = 0; i < 100; i++) {
            File f = new File(pastaSaves(), String.format(Locale.ROOT, "data%04d_0.bin", i));
            File sm = new File(pastaSaves(), ".slot" + i);
            if (f.isFile() || sm.isFile()) {
                long lm = f.isFile() ? f.lastModified() : sm.lastModified();
                linha(Textos.t("s_espaco", i + 1), df.format(new Date(lm)), TXT); n++;
            }
        }
        if (n == 0) conteudo.addView(txt(Textos.t("s_vazio"), 14, TXT));
        espaco(conteudo, 10); TextView a = botao(Textos.t("s_backup"), false); a.setEnabled(n > 0); a.setAlpha(n > 0 ? 1 : 0.4f);
        a.setOnClickListener(v -> abreSeletor(new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/zip").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE, "Disgaea3_saves_" + agora() + ".zip"), P_BACKUP));
        TextView r = botao(Textos.t("s_restaura"), false); r.setOnClickListener(v -> { if (emJogo) caixaDialogo(Textos.t("e_emjogo"), null); else abreSeletor(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE), P_RESTAURA); }); dupla(a, r); nota("s_nota");
        espaco(conteudo, 10); int t = trofeus(); linha(Textos.t("tr_titulo"), Textos.t("tr_n", t), t > 0 ? OURO2 : SUAVE);
        TextView z = botao(Textos.t("tr_redefinir"), false); z.setEnabled(t > 0); z.setAlpha(t > 0 ? 1 : 0.4f); conteudo.addView(z, new LinearLayout.LayoutParams(-1, -2));
        z.setOnClickListener(v -> { if (emJogo) caixaDialogo(Textos.t("e_emjogo"), null); else caixaDialogo(Textos.t("tr_confirma", trofeus()), () -> trabalha(() -> { redefineTrofeus(); return Textos.t("tr_feito"); })); }); nota("tr_nota");
    }

    // ---- trofeus conquistados: um por linha em nativ_trophies.txt; o jogo cria o arquivo de novo
    File[] arqTrofeus() { File[] l = inst.arq("recomp/fs/ux0/user/00/trophy/data").listFiles(); List<File> r = new ArrayList<>(); if (l != null) for (File f : l) { File t = new File(f, "nativ_trophies.txt"); if (t.isFile()) r.add(t); } return r.toArray(new File[0]); }
    static String texto(File f) throws IOException { byte[] b = new byte[(int) Math.min(f.length(), 4 << 20)]; try (InputStream s = new FileInputStream(f)) { Instalador.cheio(s, b); } return new String(b, StandardCharsets.UTF_8); }
    int trofeus() { int n = 0; for (File f : arqTrofeus()) try { for (String l : texto(f).split("\n")) if (!l.trim().isEmpty()) n++; } catch (IOException e) { /* conta os outros */ } return n; }
    // no backup dos saves, em trofeus/<NPWR>/; restaurar so soma (o mesmo do launcher do PC: junta_trofeus, iniciar.py)
    String npwr() { return inst.us ? "NPWR02978_00" : "NPWR02979_00"; }
    File arqTrofeusDaqui() { return inst.arq("recomp/fs/ux0/user/00/trophy/data/" + npwr() + "/nativ_trophies.txt"); }
    static java.util.TreeMap<Integer, Long> leTrofeus(String s) {
        java.util.TreeMap<Integer, Long> m = new java.util.TreeMap<>();
        for (String l : s.split("\n")) { l = l.trim(); if (l.matches("\\d{1,3} \\d{1,18}")) { int i = l.indexOf(' '), id = Integer.parseInt(l.substring(0, i)); if (id < 128) m.put(id, Long.parseLong(l.substring(i + 1))); } }
        return m;
    }
    static String juntaTrofeus(String daqui, String doZip) {   // nos dois: vale a data mais antiga
        java.util.TreeMap<Integer, Long> m = leTrofeus(daqui); for (Map.Entry<Integer, Long> e : leTrofeus(doZip).entrySet()) { Long t = m.get(e.getKey()); m.put(e.getKey(), t == null ? e.getValue() : Long.valueOf(Math.min(t, e.getValue()))); }
        StringBuilder s = new StringBuilder(); for (Map.Entry<Integer, Long> e : m.entrySet()) s.append(e.getKey()).append(' ').append(e.getValue()).append('\n'); return s.toString();
    }
    void redefineTrofeus() throws IOException {   // com uma copia antes, conferida, em saves_backup/trofeus
        for (File f : arqTrofeus()) {
            String t = texto(f); File c = inst.arq("saves_backup/trofeus/" + f.getParentFile().getName() + "_" + agora() + ".txt"); c.getParentFile().mkdirs();
            try (OutputStream o = new FileOutputStream(c)) { o.write(t.getBytes(StandardCharsets.UTF_8)); }
            if (!texto(c).equals(t) || !f.delete()) throw new IOException(c.getPath());
        }
    }

    void dados() {
        titulo("m_dados");
        opcao("d_versao", new String[] { Textos.t("d_eu") + "\nPCSB00098", Textos.t("d_us") + "\nPCSE00022" }, new String[] { Instalador.EU, Instalador.US }, inst.titulo, v -> { try { usaTitulo(v); monta(false); } catch (Instalador.Aviso e) { monta(false); caixaDialogo(Textos.t(e.chave, e.extra), null); } catch (IOException e) { caixaDialogo(Textos.t("e_geral", e.getMessage()), null); } });
        int hd = inst.texturas("hd"), pp = inst.texturas("pixel_perfeito");
        boolean jogo = inst.jogoOk(), prog = mont.pronta(), exe = prog || mont.temExecutavel(), fw = prog || mont.temFirmware();
        linha("1.  " + Textos.t("d_jogo", inst.titulo), Textos.t(!jogo ? "ausente" : exe ? "instalado" : "d_semexe"), jogo && exe ? VERDE : CARMIM2);
        linha("2.  " + Textos.t("d_fw"), Textos.t(fw ? "instalado" : "ausente"), fw ? VERDE : CARMIM2);
        linha("3.  " + Textos.t("d_prog"), Textos.t(prog ? "d_montado" : "d_amontar"), prog ? VERDE : jogo && exe && fw ? OURO : SUAVE);
        linha(Textos.t("d_hd"), hd > 0 ? Textos.t("n_arq", hd) : Textos.t("opcional"), hd > 0 ? VERDE : SUAVE);
        linha(Textos.t("tm_pp"), pp > 0 ? Textos.t("n_arq", pp) : Textos.t("opcional"), pp > 0 ? VERDE : SUAVE);
        espaco(conteudo, 8);
        if (!prog && jogo && exe && fw) { TextView b = botao(Textos.t("montar"), true); b.setOnClickListener(v -> montaJogo()); conteudo.addView(b, new LinearLayout.LayoutParams(-1, -2)); nota("d_montar_nota"); espaco(conteudo, 8); }
        List<File> l = new ArrayList<>(); for (File d : inst.us ? new File[] { inst.ext, inst.raiz } : new File[] { inst.ext }) { File[] x = d.listFiles(); if (x != null) l.addAll(java.util.Arrays.asList(x)); }   // um arquivo deixado na pasta do app entra direto, sem passar pelo seletor
        for (File f : l) if (f.isFile() && f.getName().toLowerCase(Locale.ROOT).matches(".*\\.(iso|zip|vpk|pup|pkg|rif)|work\\.bin")) { TextView b = botao(Textos.t("d_achado", f.getName()), true); b.setOnClickListener(v -> instala(java.util.Collections.singletonList(new Escolha1(f.getName(), () -> new FileInputStream(f).getChannel())), null)); conteudo.addView(b, new LinearLayout.LayoutParams(-1, -2)); espaco(conteudo, 6); }
        TextView a = botao(Textos.t("d_arquivo"), !pronto); a.setOnClickListener(v -> escolheArquivo());
        TextView p = botao(Textos.t("d_pasta"), false); p.setOnClickListener(v -> abreSeletor(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), P_PASTA)); dupla(a, p);
        TextView w = botao(Textos.t("d_pup"), !fw && jogo); w.setOnClickListener(v -> escolhePup()); conteudo.addView(w, new LinearLayout.LayoutParams(-1, -2)); espaco(conteudo, 6);
        if (jogo) { TextView v = botao(Textos.t("d_verifica"), false); v.setOnClickListener(x -> trabalha(() -> { List<String> r = inst.verifica(LauncherActivity::anota); if (r.isEmpty()) return Textos.t("f_verifica"); throw new Instalador.Aviso("f_ruins", "" + r.size()); })); conteudo.addView(v, new LinearLayout.LayoutParams(-1, -2)); espaco(conteudo, 6); }
        TextView rel = botao(Textos.t("r_criar"), false); rel.setOnClickListener(v -> abreSeletor(new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/zip").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE, "Disgaea3_relatorio_" + agora() + ".zip"), P_RELATORIO)); conteudo.addView(rel, new LinearLayout.LayoutParams(-1, -2));
        nota("d_nota"); nota("r_nota");
    }

    void novidades() {
        titulo("m_novidades"); Novidades.Versao n = nov.nova();
        linha(Textos.t("v_instalada"), versaoApp(), TXT);
        linha(Textos.t("v_situacao"), Novidades.procurando ? Textos.t("v_procurando") : n != null ? Textos.t("v_nova", n.nome) : nov.ultima() > 0 ? Textos.t("v_emdia", DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT).format(new Date(nov.ultima()))) : Textos.t("v_nunca"), Novidades.procurando || n != null ? OURO : nov.ultima() > 0 ? VERDE : SUAVE);
        espaco(conteudo, 6); if (n != null) { nota("v_como"); espaco(conteudo, 8); }
        TextView b = botao(Textos.t("v_procurar"), false); b.setOnClickListener(v -> procura(true));
        TextView g = botao(Textos.t("v_pagina"), n != null); g.setOnClickListener(v -> { try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(Novidades.PAGINA))); } catch (Exception e) { caixaDialogo(Novidades.PAGINA, null); } }); dupla(b, g);
        opcao("v_abrir", new String[] { Textos.t("sim"), Textos.t("nao") }, new String[] { "1", "0" }, nov.aoAbrir() ? "1" : "0", v -> nov.aoAbrir(v.equals("1")));
        for (Novidades.Versao v : nov.lista()) {
            TextView t = txt(v.nome + "   " + v.data + (v.codigo > nov.instalada ? "   " + Textos.t("v_selo") : ""), 15, OURO); t.setTypeface(Typeface.DEFAULT_BOLD); t.setPadding(0, dp(12), 0, dp(4)); conteudo.addView(t);
            for (String s : v.notas) { TextView i = txt("•  " + s, 13.5f, TXT); i.setPadding(dp(6), dp(2), 0, dp(2)); conteudo.addView(i); }
        }
        focavel();
    }
    /** So texto no fim da pagina: com o controle, a lista precisa receber o foco para rolar. */
    void focavel() { TextView f = (TextView) conteudo.getChildAt(conteudo.getChildCount() - 1); f.setFocusable(true); }

    /** pedido: o jogador apertou o botao, entao diz o resultado; ao abrir o app, so aparece se houver versao nova. */
    void procura(boolean pedido) {
        if (Novidades.procurando) return; Novidades.procurando = true; if (pagina.equals("novidades") && trabalho == null) preenche(); Novidades n = nov;
        new Thread(() -> {
            String r = null;
            try { n.procura(); } catch (java.io.FileNotFoundException e) { r = Textos.t("v_semlista"); } catch (Exception e) { r = Textos.t("v_falhou"); Log.w("Disgaea3", "novidades: " + e); }
            String m = r; Novidades.procurando = false; LauncherActivity a = viva; if (a == null) return;
            a.runOnUiThread(() -> {
                if (a.isFinishing() || trabalho != null) return; if (a.pagina.equals("novidades") || a.nov.nova() != null) a.monta(!a.pagina.equals("novidades"));
                if (pedido) { Novidades.Versao v = a.nov.nova(); a.caixaDialogo(m != null ? m : v != null ? Textos.t("v_nova", v.nome) + "\n\n" + Textos.t("v_como") : Textos.t("v_ultima"), null); }
            });
        }, "novidades").start();
    }

    void progresso() {
        progTxt = txt("", 18, TXT); progTxt.setPadding(0, dp(30), 0, dp(12)); conteudo.addView(progTxt);
        barra = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal); barra.setMax(1000); barra.setProgressTintList(ColorStateList.valueOf(CARMIM)); barra.setIndeterminateTintList(ColorStateList.valueOf(OURO)); barra.setProgressBackgroundTintList(ColorStateList.valueOf(BORDA)); barra.setScaleY(2.2f); conteudo.addView(barra, new LinearLayout.LayoutParams(-1, dp(18)));
        progArq = txt("", 12, SUAVE); progArq.setPadding(0, dp(10), 0, dp(18)); conteudo.addView(progArq);
        TextView c = botao(Textos.t("cancelar"), false); c.setOnClickListener(v -> { if (inst != null) inst.cancelar = true; Instalador e = emUso; if (e != null) e.cancelar = true; }); conteudo.addView(c, new LinearLayout.LayoutParams(dp(180), -2)); c.requestFocus();
    }

    // ---- acoes
    void joga() {
        if (trabalho != null) return;
        if (tudoPronto()) startActivity(new Intent(this, Disgaea3Activity.class).putExtra("titulo", inst.titulo).addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT));
        else { pagina = "dados"; monta(true); }
    }
    static volatile Instalador emUso;
    /** Demora varios minutos; a tela fica acesa. Fechado no meio, continua de onde parou. */
    void montaJogo() { Montagem m = mont; trabalha(() -> { m.monta(LauncherActivity::anota); return montado(m); }); }
    static String montado(Montagem m) { return Textos.t("f_montado") + (m.inst.arq("traducao/sem_ptbr.txt").exists() ? "\n\n" + Textos.t("f_sem_ptbr") : ""); }
    void escolhePup() { abreSeletor(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE), P_PUP); }

    interface Tarefa { String faz() throws IOException; }
    interface Abre { java.nio.channels.FileChannel canal() throws IOException; }
    static void anota(String nome, long f, long t) { passo = nome; feito = f; total = t; }

    void trabalha(Tarefa t) {
        if (trabalho != null) return;
        anota(null, 0, 0); emUso = inst; getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        trabalho = new Thread(() -> {
            String fim; boolean erro = false;
            try { fim = t.faz(); }
            catch (Instalador.Aviso e) { fim = Textos.t(e.chave, e.extra, inst == null ? "" : inst.titulo); erro = true; Log.w("Disgaea3", "launcher: " + e.getMessage()); }
            catch (Exception e) { fim = Textos.t("e_geral", e.getMessage()); erro = true; Log.e("Disgaea3", "launcher", e); }
            recado = fim; recadoErro = erro; trabalho = null; emUso = null; LauncherActivity a = viva; if (a != null) a.runOnUiThread(a::acabou);
        }, "instalador");
        trabalho.start(); menuLigado(false); preenche(); atualiza(); mostra();
    }
    void acabou() { getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); monta(true); mostraRecado(); }
    void mostraRecado() { String r = recado; recado = null; if (r != null && !isFinishing()) caixaDialogo(r, null); }
    void menuLigado(boolean l) { for (int i = 0; i < menu.getChildCount(); i++) { View v = menu.getChildAt(i); v.setEnabled(l); v.setFocusable(l); v.setAlpha(l ? 1 : 0.4f); } }

    void mostra() {   // repete enquanto houver trabalho
        if (trabalho == null) { if (recado != null) acabou(); return; }
        if (progTxt == null) preenche(); menuLigado(false); if (versaoTxt != null) versaoTxt.setText(subtitulo());   // a instalacao pode trocar de versao no meio
        long f = feito, t = total; String p = passo;
        if (p == null) { progTxt.setText(Textos.t("lendo")); barra.setIndeterminate(true); progArq.setText(""); }
        else if (p.startsWith("montar:")) { barra.setIndeterminate(f <= 0); barra.setProgress((int) f); progTxt.setText(Textos.t("montando") + (f > 0 ? String.format(Locale.ROOT, "   %.0f%%", f / 10.0) : "")); progArq.setText(Textos.t("fase_" + p.substring(7)) + "\n\n" + Textos.t("montando_nota")); }
        else if (t <= 0) { progTxt.setText(Textos.t("preparando")); barra.setIndeterminate(true); progArq.setText(""); }
        else { barra.setIndeterminate(false); barra.setProgress((int) (f * 1000 / t)); progTxt.setText(String.format("%d%%   %.2f / %.2f GB", f * 100 / t, f / 1e9, t / 1e9)); progArq.setText(p); }
        progTxt.removeCallbacks(rep); progTxt.postDelayed(rep, 200);
    }
    final Runnable rep = this::mostra;

    void atualiza() {
        boolean tr = trabalho != null; estado.setText(tr ? "●  " + Textos.t("verificando") : "●  " + Textos.t(pronto ? "pronto" : inst != null && inst.jogoOk() ? "a_montar" : "faltam")); if (tr) estado.setText("●  …"); estado.setTextColor(tr ? OURO : pronto ? VERDE : CARMIM2);
        if (!tr && inst != null && tudoPronto() != pronto) monta(true);
    }

    /** Um arquivo escolhido: o nome, para os avisos, e como abri-lo. */
    static class Escolha1 { final String nome; final Abre abre; java.nio.channels.FileChannel c; Fonte f; Escolha1(String n, Abre a) { nome = n; abre = a; } }

    /** Instalacao rapida: reconhece cada arquivo pelo conteudo (jogo, atualizacao, licenca, firmware, texturas), poe tudo na ordem certa e monta o jogo. */
    void instala(List<Escolha1> l, Uri pasta) {
        trabalha(() -> {
            inst.cancelar = false; List<byte[]> lic = new ArrayList<>(); List<Escolha1> fontes = new ArrayList<>(), pups = new ArrayList<>(); StringBuilder fora = new StringBuilder(); boolean soLicenca = false;
            try {
                if (pasta != null) { Escolha1 e = new Escolha1("", null); e.f = new Fonte.Pasta(getContentResolver(), pasta); fontes.add(e); }
                for (Escolha1 e : l) {
                    e.c = e.abre.canal(); long n = e.c.size(); byte[] m = Fonte.le(e.c, 0, (int) Math.min(n, 2 * Cofre.RIF)); String s = new String(m, StandardCharsets.ISO_8859_1), t = n == m.length ? Cofre.tituloDaLicenca(m) : null;
                    if (s.startsWith("SCEUF")) pups.add(e);
                    else if (t != null) { if (t.equals(Instalador.EU) || t.equals(Instalador.US)) { lic.add(java.util.Arrays.copyOf(m, Cofre.RIF)); soLicenca = true; } else fora.append("\n\n").append(e.nome).append(": ").append(Textos.t("e_licenca_outra")); }
                    else if ((e.f = Fonte.de(e.c)) != null) fontes.add(e);
                    else fora.append("\n\n").append(e.nome).append(": ").append(Textos.t(s.startsWith("Rar!") || s.startsWith("7z\u00bc\u00af") ? "e_compactado" : "e_formato"));
                }
                if (fontes.isEmpty() && pups.isEmpty() && lic.isEmpty()) throw new Instalador.Aviso("e_nenhum", fora.toString());
                for (Escolha1 e : fontes) lic.addAll(Cofre.licencas(e.f)); List<byte[]> novas = new ArrayList<>(lic);
                for (String t : new String[] { Instalador.EU, Instalador.US }) { File g = Montagem.licenca(this, t); if (g.length() == Cofre.RIF) try (InputStream s = new FileInputStream(g)) { byte[] b = new byte[Cofre.RIF]; Instalador.cheio(s, b); lic.add(b); } }   // a de uma escolha anterior serve para a atualizacao
                for (Escolha1 e : fontes) e.f = Cofre.abre(e.f, lic);
                java.util.Collections.reverse(novas); for (byte[] x : novas) Montagem.guardaLicenca(this, x);   // so depois de tudo abrir: uma errada nao troca a boa
                if (fontes.isEmpty() && soLicenca) usaTitulo(Cofre.tituloDaLicenca(lic.get(0)));
                java.util.Collections.sort(fontes, (x, y) -> Boolean.compare(temJogo(y.f), temJogo(x.f)));   // o jogo antes da atualizacao: e ele que diz a versao
                java.util.Set<String> limpos = new java.util.HashSet<>();
                for (Escolha1 e : fontes) { String t = Instalador.titulo(e.f); if (t != null) usaTitulo(t); inst.instala(e.f, LauncherActivity::anota); if (mont.guarda(e.f, !limpos.contains(inst.titulo), LauncherActivity::anota)) limpos.add(inst.titulo); }
                for (Escolha1 e : pups) mont.guardaPup(java.nio.channels.Channels.newInputStream(e.c.position(0)), e.c.size(), LauncherActivity::anota);
            } finally { for (Escolha1 e : l) if (e.c != null) try { e.c.close(); } catch (IOException x) { /* so leitura */ } }
            String r;
            if (fontes.isEmpty() && pups.isEmpty() && soLicenca && !inst.jogoOk()) r = Textos.t("f_licenca");
            else if (!inst.jogoOk()) r = Textos.t(fontes.isEmpty() || mont.temExecutavel() ? "f_falta_jogo" : "f_tex");
            else if (mont.pronta()) r = Textos.t("f_instala");
            else if (!mont.temExecutavel()) r = Textos.t("e_sem_exe"); else if (!mont.temFirmware()) r = Textos.t("e_sem_pup");
            else { mont.monta(LauncherActivity::anota); r = montado(mont); }
            return r + fora;
        });
    }
    private static boolean temJogo(Fonte f) { for (Fonte.Item i : f.itens) { String n = i.nome.toLowerCase(Locale.ROOT); if (n.equals("data/start.dat") || n.endsWith("/data/start.dat")) return true; } return false; }

    void escolheArquivo() { abreSeletor(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true), P_ARQUIVO); }
    void abreSeletor(Intent i, int codigo) {   // comeca na pasta Download: em "Recentes" as ISOs nao aparecem
        i.putExtra(android.provider.DocumentsContract.EXTRA_INITIAL_URI, android.provider.DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", "primary:Download"));
        try { startActivityForResult(i, codigo); } catch (Exception e) { caixaDialogo(Textos.t("e_geral", e.getMessage()), null); }
    }

    @Override protected void onActivityResult(int cod, int res, Intent d) {
        if (res != RESULT_OK || d == null) return; List<Uri> us = new ArrayList<>(); android.content.ClipData varios = d.getClipData();   // mais de um: vem so no ClipData
        if (varios != null) for (int i = 0; i < varios.getItemCount(); i++) { Uri x = varios.getItemAt(i).getUri(); if (x != null && !us.contains(x)) us.add(x); }
        if (us.isEmpty() && d.getData() != null) us.add(d.getData()); if (us.isEmpty()) return; Uri u = us.get(0);
        if (cod == P_PASTA) instala(new ArrayList<>(), u);
        else if (cod == P_ARQUIVO || cod == P_PUP) {
            List<Escolha1> l = new ArrayList<>(); for (Uri x : us) l.add(new Escolha1(nomeDe(x), () -> { ParcelFileDescriptor p = getContentResolver().openFileDescriptor(x, "r"); if (p == null) throw new IOException("" + x); return new ParcelFileDescriptor.AutoCloseInputStream(p).getChannel(); }));
            instala(l, null);
        }
        else if (cod == P_RELATORIO) trabalha(() -> { try (OutputStream o = getContentResolver().openOutputStream(u, "wt")) { relatorio(o); } return Textos.t("r_feito"); });
        else if (cod == P_BACKUP) trabalha(() -> { try (OutputStream o = getContentResolver().openOutputStream(u, "wt")) { zipa(o); } return Textos.t("f_backup"); });
        else if (cod == P_RESTAURA) {
            if (!temSaves()) trabalha(() -> restaura(u, false));
            else caixaSave(Textos.t("s_confirma"), () -> trabalha(() -> restaura(u, true)), () -> trabalha(() -> restaura(u, false)));
        }
    }

    void zipa(OutputStream o) throws IOException {
        File[] l = pastaSaves().listFiles(); byte[] b = new byte[1 << 16];
        try (ZipOutputStream z = new ZipOutputStream(o)) { if (l != null) for (File f : l) if (f.isFile()) { ZipEntry e = new ZipEntry(f.getName()); e.setTime(f.lastModified()); z.putNextEntry(e); try (InputStream s = new FileInputStream(f)) { for (int r; (r = s.read(b)) > 0; ) z.write(b, 0, r); } z.closeEntry(); }
            File t = arqTrofeusDaqui(); if (t.isFile()) { ZipEntry e = new ZipEntry("trofeus/" + t.getParentFile().getName() + "/" + t.getName()); e.setTime(t.lastModified()); z.putNextEntry(e); z.write(texto(t).getBytes(StandardCharsets.UTF_8)); z.closeEntry(); } }
    }
    String nomeDe(Uri u) {
        try (Cursor c = getContentResolver().query(u, new String[] { android.provider.OpenableColumns.DISPLAY_NAME }, null, null, null)) { if (c != null && c.moveToFirst() && c.getString(0) != null) return c.getString(0); } catch (Exception e) { /* sem nome: o fim do endereco serve */ }
        return String.valueOf(u.getLastPathSegment());
    }
    /** Os registros e as configuracoes, para mandar junto com um aviso de problema. Nada do jogo nem dos saves, e nada sai do aparelho sozinho. */
    void relatorio(OutputStream o) throws IOException {
        android.app.ActivityManager.MemoryInfo m = new android.app.ActivityManager.MemoryInfo(); ((android.app.ActivityManager) getSystemService(ACTIVITY_SERVICE)).getMemoryInfo(m); StringBuilder s = new StringBuilder("Disgaea 3 Android " + versaoApp() + "\n");
        s.append("aparelho: " + android.os.Build.MANUFACTURER + " " + android.os.Build.MODEL + " (" + android.os.Build.DEVICE + "), " + (android.os.Build.VERSION.SDK_INT >= 31 ? android.os.Build.SOC_MANUFACTURER + " " + android.os.Build.SOC_MODEL : android.os.Build.HARDWARE) + "\nAndroid " + android.os.Build.VERSION.RELEASE + " (API " + android.os.Build.VERSION.SDK_INT + "), tela " + getResources().getDisplayMetrics().widthPixels + "x" + getResources().getDisplayMetrics().heightPixels + "\n");
        s.append(String.format(Locale.ROOT, "memoria: %.1f GB, %.1f livres; espaco livre: %.1f GB\n", m.totalMem / 1e9, m.availMem / 1e9, new android.os.StatFs(inst.raiz.getPath()).getAvailableBytes() / 1e9)); String atual = inst.titulo;
        try (ZipOutputStream z = new ZipOutputStream(o)) {
            for (String t : new String[] { Instalador.EU, Instalador.US }) {
                Instalador i = t.equals(atual) ? inst : new Instalador(this, t); Montagem g = new Montagem(this, i);
                s.append("\n" + t + (t.equals(atual) ? " (em uso)" : "") + ": dados " + (i.jogoOk() ? "ok" : "faltam") + ", executavel " + g.temExecutavel() + ", firmware " + g.temFirmware() + ", montado " + g.pronta() + ", chave " + i.versao + "\n");
                for (String n : new String[] { "recomp/session.log", "recomp/session.prev.log", "montagem.log", "recomp/settings.ini", "settings_shared.ini", "env.txt" }) {
                    File f = i.arq(n); if (!f.isFile()) continue; z.putNextEntry(new ZipEntry(t + "/" + n.substring(n.lastIndexOf('/') + 1))); long n0 = Math.max(0, f.length() - (8L << 20)); byte[] b = new byte[1 << 16];   // de um registro enorme, o fim
                    try (FileInputStream x = new FileInputStream(f)) { x.getChannel().position(n0); for (int r; (r = x.read(b)) > 0; ) z.write(b, 0, r); } z.closeEntry();
                }
            }
            s.append("\ntexturas: hd " + inst.texturas("hd") + ", pixel perfeito " + inst.texturas("pixel_perfeito") + "\n"); z.putNextEntry(new ZipEntry("resumo.txt")); z.write(s.toString().getBytes(StandardCharsets.UTF_8)); z.closeEntry();
        }
    }
    static boolean saveCriptografado(byte[] data) {
        int n = Math.min(data.length, 65536); if (n < 1024) return false;
        int[] freq = new int[256]; for (int i = 0; i < n; i++) freq[data[i] & 255]++;
        if (freq[0] / (double) n >= 0.10) return false;
        double ent = 0; for (int c : freq) if (c > 0) { double p = c / (double) n; ent -= p * (Math.log(p) / Math.log(2)); }
        return ent > 7.0;
    }
    static byte[] geraSlotParam(int slotId, long totalBytes, long whenMs) {
        byte[] b = new byte[0x34c];
        byte[] title = "Disgaea 3: Absence of Detention".getBytes(StandardCharsets.UTF_8);
        byte[] sub = ("Slot " + (slotId + 1)).getBytes(StandardCharsets.UTF_8);
        byte[] det = "Save importado\n".getBytes(StandardCharsets.UTF_8);
        byte[] icon = "app0:/Data/savedata/ICON00.PNG".getBytes(StandardCharsets.UTF_8);
        System.arraycopy(title, 0, b, 0x04, Math.min(title.length, 63));
        System.arraycopy(sub, 0, b, 0x44, Math.min(sub.length, 127));
        System.arraycopy(det, 0, b, 0xc4, Math.min(det.length, 511));
        System.arraycopy(icon, 0, b, 0x2c4, Math.min(icon.length, 63));
        long kb = Math.max(3168L, totalBytes / 1024L + 96L);
        java.nio.ByteBuffer bb = java.nio.ByteBuffer.wrap(b).order(java.nio.ByteOrder.LITTLE_ENDIAN);
        bb.putInt(0x304, 0); bb.putInt(0x308, (int) kb);
        java.util.Calendar cal = java.util.Calendar.getInstance(); if (whenMs > 0) cal.setTimeInMillis(whenMs);
        bb.putShort(0x30c, (short) cal.get(java.util.Calendar.YEAR));
        bb.putShort(0x30e, (short) (cal.get(java.util.Calendar.MONTH) + 1));
        bb.putShort(0x310, (short) cal.get(java.util.Calendar.DAY_OF_MONTH));
        bb.putShort(0x312, (short) cal.get(java.util.Calendar.HOUR_OF_DAY));
        bb.putShort(0x314, (short) cal.get(java.util.Calendar.MINUTE));
        bb.putShort(0x316, (short) cal.get(java.util.Calendar.SECOND));
        return b;
    }
    /** Devolve a mensagem do fim: os saves restaurados e, se o ZIP trouxe trofeus, quantos entraram. */
    String restaura(Uri u, boolean mesclar) throws IOException {
        String trofeusZip = null; boolean trofeusDeOutra = false;
        Map<String, byte[]> m = new LinkedHashMap<>(); Map<String, Long> datas = new LinkedHashMap<>(); Map<Integer, Long> tamSlot = new LinkedHashMap<>();
        boolean ok = false; long soma = 0; byte[] b = new byte[1 << 16];
        try (ZipInputStream z = new ZipInputStream(getContentResolver().openInputStream(u))) {
            for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
                if (e.isDirectory()) continue;
                String raw = e.getName().replace('\\', '/'), rawL = raw.toLowerCase(Locale.ROOT);
                if (raw.contains("..") || raw.contains("__MACOSX/") || ("/" + rawL).contains("/sce_sys/")) continue;
                String n = raw.substring(raw.lastIndexOf('/') + 1);
                if (("/" + raw).matches(".*/trofeus/NPWR\\d{5}_\\d\\d/nativ_trophies\\.txt")) {
                    java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream(); for (int r; (r = z.read(b)) > 0 && o.size() < 1 << 16; ) o.write(b, 0, r);
                    String t = new String(o.toByteArray(), StandardCharsets.UTF_8); if (raw.contains("/" + npwr() + "/")) trofeusZip = t; else trofeusDeOutra |= !leTrofeus(t).isEmpty(); continue;
                }
                if (!n.matches("data\\d{4}_\\d+\\.bin|\\.slot\\d+")) continue;
                java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
                for (int r; (r = z.read(b)) > 0; ) { o.write(b, 0, r); if ((soma += r) > 400L << 20) throw new Instalador.Aviso("s_ruim", ""); }
                byte[] dados = o.toByteArray();
                if (n.matches("data\\d{4}_0\\.bin") && saveCriptografado(dados)) throw new Instalador.Aviso("s_cripto", "");
                if (n.matches("data\\d{4}_\\d+\\.bin")) {
                    int sid = Integer.parseInt(n.substring(4, 8));
                    tamSlot.put(sid, (tamSlot.containsKey(sid) ? tamSlot.get(sid) : 0L) + dados.length);
                    ok = true;
                }
                m.put(n, dados); datas.put(n, e.getTime());
            }
        } catch (java.util.zip.ZipException e) { throw new Instalador.Aviso("s_ruim", ""); }
        if (!ok) throw new Instalador.Aviso("s_ruim", "");
        for (Map.Entry<Integer, Long> se : tamSlot.entrySet()) {
            String sn = ".slot" + se.getKey();
            if (!m.containsKey(sn)) {
                String p0 = String.format(Locale.ROOT, "data%04d_0.bin", se.getKey());
                long t = datas.containsKey(p0) ? datas.get(p0) : 0L;
                m.put(sn, geraSlotParam(se.getKey(), se.getValue(), t)); datas.put(sn, t);
            }
        }
        File d = pastaSaves(); File[] l = d.listFiles(); d.mkdirs();
        if (l != null && l.length > 0) { File s = inst.arq("saves_backup"); s.mkdirs(); zipa(new FileOutputStream(new File(s, "antes_de_restaurar_" + agora() + ".zip"))); }
        for (Map.Entry<String, byte[]> e : m.entrySet()) { File t = new File(d, e.getKey() + ".parte"); try (OutputStream o = new FileOutputStream(t)) { o.write(e.getValue()); } }   // tudo gravado antes de trocar qualquer um
        if (!mesclar && l != null) for (File f : l) if (f.isFile()) f.delete();
        for (String n : m.keySet()) { File x = new File(d, n); if (!new File(d, n + ".parte").renameTo(x)) throw new IOException(n); if (datas.get(n) > 0) x.setLastModified(datas.get(n)); }
        String fim = Textos.t("f_restaura"); if (trofeusZip == null) return trofeusDeOutra ? fim + "\n" + Textos.t("tr_outra") : fim;
        File tr = arqTrofeusDaqui(); String tinha = tr.isFile() ? texto(tr) : "", juntos = juntaTrofeus(tinha, trofeusZip); int mais = leTrofeus(juntos).size() - leTrofeus(tinha).size();
        if (!leTrofeus(juntos).equals(leTrofeus(tinha))) {
            tr.getParentFile().mkdirs(); File t = new File(tr.getPath() + ".parte"); try (OutputStream o = new FileOutputStream(t)) { o.write(juntos.getBytes(StandardCharsets.UTF_8)); } if (!t.renameTo(tr)) throw new IOException(tr.getPath());
        }
        return mais > 0 ? fim + "\n" + Textos.t("tr_mais", mais) : fim;
    }

    // ---- recomp/settings.ini: o do jogo; o que faltar nele vem do settings_shared.ini (runtime/core/settings.h)
    static Map<String, String> leIni(File f) {
        Map<String, String> m = new LinkedHashMap<>();
        try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(f), StandardCharsets.UTF_8))) {
            for (String l; (l = r.readLine()) != null; ) { l = l.trim(); int i = l.indexOf('='); if (!l.startsWith("#") && i > 0) m.put(l.substring(0, i).trim(), l.substring(i + 1).trim()); }
        } catch (IOException e) { /* ainda nao existe */ }
        return m;
    }
    String ini(String k, String padrao) {
        if (inst == null) return padrao; String v = leIni(inst.arq("recomp/settings.ini")).get(k); if (v == null) v = leIni(inst.arq("settings_shared.ini")).get(k); return v == null ? padrao : v;
    }
    void grava(String... kv) {
        File f = inst.arq("recomp/settings.ini"); Map<String, String> m = leIni(f);
        if (m.isEmpty()) { String[] p = { "fullscreen", "1", "render_scale", "2", "game_language", "english_us", "ui_lang", Textos.IDS[Textos.idioma], "game_text", "pt-BR", "hd_textures", "1", "skip_movies", "0", "touch_intro_shown", "1" }; for (int i = 0; i < p.length; i += 2) m.put(p[i], p[i + 1]); }
        for (int i = 0; i < kv.length; i += 2) m.put(kv[i], kv[i + 1]);
        StringBuilder s = new StringBuilder("# Disgaea 3 (launcher do Android)\n"); for (Map.Entry<String, String> e : m.entrySet()) s.append(e.getKey()).append(" = ").append(e.getValue()).append('\n');
        f.getParentFile().mkdirs(); File t = new File(f.getPath() + ".parte");
        try (OutputStream o = new FileOutputStream(t)) { o.write(s.toString().getBytes(StandardCharsets.UTF_8)); } catch (IOException e) { caixaDialogo(Textos.t("e_geral", e.getMessage()), null); return; }
        if (!t.renameTo(f)) { f.delete(); t.renameTo(f); }
    }

    // ---- pecas
    static String agora() { return new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new Date()); }
    String versaoApp() { try { return getPackageManager().getPackageInfo(getPackageName(), 0).versionName; } catch (Exception e) { return "?"; } }
    float px(float sp) { return sp * escala(); }
    LinearLayout lin() { return new LinearLayout(this); }
    LinearLayout col() { LinearLayout l = new LinearLayout(this); l.setOrientation(LinearLayout.VERTICAL); return l; }
    TextView txt(String s, float sp, int cor) { TextView t = new TextView(this); t.setText(s); t.setTextSize(px(sp)); t.setTextColor(cor); return t; }
    void espaco(LinearLayout l, int d) { l.addView(new View(this), new LinearLayout.LayoutParams(-1, dp(d))); }
    void titulo(String k) { TextView t = txt(Textos.t(k), 17.5f, TXT); t.setTypeface(Typeface.DEFAULT_BOLD); t.setPadding(0, 0, 0, dp(8)); conteudo.addView(t); }
    void nota(String k) { TextView t = txt(Textos.t(k), 12, SUAVE); t.setPadding(0, dp(6), 0, 0); t.setLineSpacing(0, 1.15f); conteudo.addView(t); }
    void linha(String a, String b, int cor) { LinearLayout l = lin(); l.setPadding(0, dp(4), 0, dp(4)); l.addView(txt(a, 14, TXT), new LinearLayout.LayoutParams(0, -2, 1)); l.addView(txt(b, 14, cor)); conteudo.addView(l); }
    void dupla(View a, View b) { LinearLayout l = lin(); l.addView(a, new LinearLayout.LayoutParams(0, -1, 1)); LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, -1, 1); p.leftMargin = dp(8); l.addView(b, p); conteudo.addView(l, new LinearLayout.LayoutParams(-1, -2)); espaco(conteudo, 6); }
    GradientDrawable caixa(int cor, int borda, int larg, int raio) { GradientDrawable g = new GradientDrawable(); g.setColor(cor); g.setCornerRadius(dp(raio)); if (larg > 0) g.setStroke(dp(larg), borda); return g; }
    GradientDrawable caixaGrad(int c1, int c2, int borda, int larg, int raio) {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[] { c1, c2 });
        g.setCornerRadius(dp(raio)); if (larg > 0) g.setStroke(dp(larg), borda); return g;
    }
    TextView botao(String s, boolean forte) {
        TextView b = txt(s, 14.5f, TXT); b.setGravity(Gravity.CENTER); b.setTypeface(forte ? Typeface.DEFAULT_BOLD : Typeface.create("sans-serif-medium", Typeface.NORMAL)); b.setPadding(dp(14), dp(10), dp(14), dp(10)); b.setMinimumHeight(dp(40)); b.setClickable(true); b.setFocusable(true);
        StateListDrawable e = new StateListDrawable();
        e.addState(new int[] { android.R.attr.state_focused }, caixaGrad(forte ? 0xffe03e54 : 0xff2b3042, forte ? 0xff941c2e : 0xff191c26, OURO2, 2, 9));
        e.addState(new int[] { android.R.attr.state_selected }, caixaGrad(CARMIM_SEL, CARMIM_SEL2, OURO, 1, 9));
        e.addState(new int[0], caixaGrad(forte ? CARMIM : 0xff222631, forte ? CARMIM2 : 0xff151821, forte ? OURO : BORDA, 1, 9));
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x33f0c35e), e, null)); return b;
    }
    void caixaSave(String msg, Runnable mesclar, Runnable substituir) {
        LinearLayout l = col(); l.setBackground(caixa(PAINEL2, OURO, 1, 14)); l.setPadding(dp(22), dp(20), dp(22), dp(16)); TextView t = txt(msg, 15, TXT); t.setPadding(0, 0, 0, dp(16)); l.addView(t); LinearLayout bs = lin(); bs.setGravity(Gravity.END); l.addView(bs);
        AlertDialog d = new AlertDialog.Builder(this).setView(l).create(); if (d.getWindow() != null) d.getWindow().setBackgroundDrawable(new ColorDrawable(0));
        TextView c = botao(Textos.t("cancelar"), false); c.setOnClickListener(v -> d.dismiss()); bs.addView(c); bs.addView(new View(this), new LinearLayout.LayoutParams(dp(8), 1));
        TextView s = botao(Textos.t("s_substituir"), false); s.setOnClickListener(v -> { d.dismiss(); substituir.run(); }); bs.addView(s); bs.addView(new View(this), new LinearLayout.LayoutParams(dp(8), 1));
        TextView m = botao(Textos.t("s_mesclar"), true); m.setOnClickListener(v -> { d.dismiss(); mesclar.run(); }); bs.addView(m); d.setOnShowListener(x -> m.requestFocus());
        if (d.getWindow() != null) { d.getWindow().setFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE); telaCheia(d.getWindow()); }
        d.show(); if (d.getWindow() != null) d.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
    }
    void caixaDialogo(String msg, Runnable sim) {
        LinearLayout l = col(); l.setBackground(caixa(PAINEL2, OURO, 1, 14)); l.setPadding(dp(22), dp(20), dp(22), dp(16)); TextView t = txt(msg, 15, TXT); t.setPadding(0, 0, 0, dp(16)); l.addView(t); LinearLayout bs = lin(); bs.setGravity(Gravity.END); l.addView(bs);
        AlertDialog d = new AlertDialog.Builder(this).setView(l).create(); if (d.getWindow() != null) d.getWindow().setBackgroundDrawable(new ColorDrawable(0));
        if (sim != null) { TextView n = botao(Textos.t("cancelar"), false); n.setOnClickListener(v -> d.dismiss()); bs.addView(n); View s = new View(this); bs.addView(s, new LinearLayout.LayoutParams(dp(8), 1)); }
        TextView o = botao(Textos.t(sim != null ? "sim" : "ok"), true); o.setOnClickListener(v -> { d.dismiss(); if (sim != null) sim.run(); }); bs.addView(o, new LinearLayout.LayoutParams(dp(110), -2)); d.setOnShowListener(x -> o.requestFocus());
        if (d.getWindow() != null) { d.getWindow().setFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE); telaCheia(d.getWindow()); }   // sem isto a caixa traz de volta as barras do Android
        d.show(); if (d.getWindow() != null) d.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
    }
}
