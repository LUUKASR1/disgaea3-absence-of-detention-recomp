package br.disgaea3.port;

import android.content.Context;
import android.os.StatFs;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.zip.CRC32;

/**
 * Os dados do jogo no aparelho. Do arquivo do usuario saem app0/ e, se houver, texturas/. O programa (libjogo.so, recomp/*.img) e a
 * traducao (traducao/START_pt.dat) saem dele tambem, na Montagem.
 * assets/dados.txt (construir_apk.py): uma linha "tamanho crc32 caminho" por arquivo de app0.
 */
class Instalador {
    /** Um problema que o usuario pode resolver: a chave do texto a mostrar (Textos). */
    static class Aviso extends IOException { final String chave, extra; Aviso(String c, String e) { super(c + " " + e); chave = c; extra = e; } }
    interface Progresso { void passo(String nome, long feito, long total); }
    static class Arq { String nome; long tam, crc; boolean obrig; }

    static final String[] FONTES = { "043449e106e8a4aa", "84a15e50ea76d480", "2d570d91152bd89d" };
    final Context ctx; final File raiz; final List<Arq> dados = new ArrayList<>(); String versao = "", ferramentas = "";
    volatile boolean cancelar;

    Instalador(Context c) throws IOException {
        ctx = c; raiz = c.getExternalFilesDir(null); if (raiz == null) throw new Aviso("e_armazenamento", "");
        try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getAssets().open("dados.txt"), StandardCharsets.UTF_8))) {
            for (String l; (l = r.readLine()) != null; ) {
                String[] p = l.split(" ", 3);
                if (p[0].equals("versao")) { versao = p[1]; continue; } if (p[0].equals("ferramentas")) { ferramentas = p[1]; continue; }
                Arq a = new Arq(); a.tam = Long.parseLong(p[0]); a.crc = Long.parseLong(p[1], 16); a.nome = p[2]; a.obrig = a.nome.startsWith("Data/"); dados.add(a);
            }
        }
    }

    File arq(String rel) { return new File(raiz, rel); }
    boolean jogoOk() { for (Arq a : dados) if (a.obrig && arq("app0/" + a.nome).length() != a.tam) return false; return true; }
    long tamJogo() { long t = 0; for (Arq a : dados) t += a.tam; return t; }
    int texturas(String sub) {
        String[] l = arq("texturas/" + sub).list(); int n = 0;
        if (l != null) for (String s : l) if (s.endsWith(".png")) n++;
        if (sub.equals("hd") && arq("texturas/vita3k/index.bin").isFile()) {
            String[] v = arq("texturas/vita3k").list();
            if (v != null) for (String s : v) if (s.endsWith(".png")) n++;
        }
        return n;
    }

    /** Confere o que foi escolhido e copia. Repetir continua de onde parou: o que ja esta inteiro nao e copiado de novo. */
    void instala(Fonte f, Progresso p) throws IOException {
        cancelar = false; Map<String, Fonte.Item> por = new HashMap<>(); String base = null; boolean ps3 = false;
        for (Fonte.Item i : f.itens) {
            String n = i.nome.toLowerCase(Locale.ROOT); por.put(n, i);
            if (n.startsWith("ps3_game/") || n.contains("/ps3_game/") || n.endsWith("ps3_disc.sfb")) ps3 = true;
            if ((n.equals("data/start.dat") || n.endsWith("/data/start.dat")) && (base == null || n.length() < base.length() + 14)) base = n.substring(0, n.length() - 14);
        }
        List<Object[]> fila = new ArrayList<>(); long total = 0; // {Item, destino, crc ou -1, tamanho}
        if (base != null) {
            List<String> falta = new ArrayList<>();
            for (Arq a : dados) {
                Fonte.Item i = por.get(base + a.nome.toLowerCase(Locale.ROOT));
                if (i == null || i.tam != a.tam) { if (a.obrig) falta.add(a.nome); continue; }
                if (arq("app0/" + a.nome).length() != a.tam) { fila.add(new Object[] { i, "app0/" + a.nome, a.crc, a.tam }); total += a.tam; }
            }
            if (!falta.isEmpty()) {
                if (ps3) throw new Aviso("e_ps3", "");
                throw new Aviso("e_versao", falta.get(0) + (falta.size() > 1 ? " (+" + (falta.size() - 1) + ")" : ""));
            }
            byte[] m = new byte[7]; try (InputStream s = f.abre(por.get(base + "data/start.dat"))) { cheio(s, m); }
            if (!new String(m, StandardCharsets.US_ASCII).equals("NISPACK")) throw new Aviso("e_cripto", "");
        } else if (ps3) throw new Aviso("e_ps3", "");
        int tex = 0; boolean temV3kIdx = false, novoIdx = false; Set<String> vieram = new HashSet<>();
        for (Fonte.Item i : f.itens) for (String sub : new String[] { "hd", "pixel_perfeito", "vita3k" }) {
            String n = i.nome, nl = n.toLowerCase(Locale.ROOT), fn = null;
            String k = "texturas/" + sub + "/";
            int q = nl.lastIndexOf(k);
            if (q >= 0 && (q == 0 || n.charAt(q - 1) == '/')) fn = n.substring(q + k.length());
            else if (sub.equals("vita3k")) {
                if (nl.startsWith("vita3k/")) fn = n.substring(7);
                else { int q2 = nl.lastIndexOf("/vita3k/"); if (q2 >= 0) fn = n.substring(q2 + 8); }
            }
            if (fn == null || fn.indexOf('/') >= 0) continue;
            String fnl = fn.toLowerCase(Locale.ROOT);
            boolean ok = sub.equals("vita3k") ? (fnl.endsWith(".png") || fnl.equals("index.bin") || fnl.equals("map.txt")) : fnl.endsWith(".png");
            if (!ok) continue;
            if (sub.equals("vita3k") && fnl.equals("index.bin")) temV3kIdx = true;
            tex++; String d = k + (sub.equals("vita3k") ? fnl : fn);
            if (sub.equals("hd")) vieram.add(fnl);
            if (arq(d).length() != i.tam) { fila.add(new Object[] { i, d, -1L, i.tam }); total += i.tam; if (d.endsWith("/index.bin")) novoIdx = true; }
        }
        boolean exe = false; for (Fonte.Item i : f.itens) exe |= Montagem.interessa(i.nome) || Montagem.ehPup(i.nome);
        if (base == null && tex == 0 && !exe) throw new Aviso("e_nada", "");
        if (new StatFs(raiz.getPath()).getAvailableBytes() < total + (150L << 20)) throw new Aviso("e_espaco", String.format(Locale.ROOT, "%.1f GB", (total + (150L << 20)) / 1e9));
        long feito = 0; byte[] buf = new byte[1 << 20];
        for (Object[] o : fila) {
            String d = (String) o[1]; long crc = (Long) o[2], tam = (Long) o[3];
            try (InputStream s = f.abre((Fonte.Item) o[0])) { long c = copia(s, d, tam, buf, p, feito, total); if (crc >= 0 && c != crc) { arq(d + ".parte").delete(); throw new Aviso("e_corrompido", d); } }
            troca(d); feito += tam;
        }
        if (temV3kIdx) limpaTexturas(vieram, novoIdx);   // so depois da copia inteira: cancelar no meio nao perde as texturas de antes
    }

    /** O pack do Vita3K ocupa o lugar das texturas de hd/: ficam as fontes PT-BR (as mesmas que texpack.c reserva) e o que veio no proprio arquivo. */
    private void limpaTexturas(Set<String> vieram, boolean novoIdx) {
        File[] hds = arq("texturas/hd").listFiles();
        if (hds != null) for (File h : hds) {
            String n = h.getName().toLowerCase(Locale.ROOT); boolean fonte = false; for (String k : FONTES) fonte |= n.startsWith(k);
            if (h.isFile() && !fonte && !vieram.contains(n)) h.delete();
        }
        File[] v = novoIdx ? arq("texturas/vita3k").listFiles() : null;   // "sem par" anotado com o pack antigo nao vale para o novo
        if (v != null) for (File m : v) if (m.getName().startsWith("misses")) m.delete();
    }

    /** Le tudo de novo e compara com o CRC. Devolve os arquivos ruins, que sao apagados para a proxima instalacao repor. */
    List<String> verifica(Progresso p) throws IOException {
        cancelar = false; List<String> ruins = new ArrayList<>(); byte[] buf = new byte[1 << 20]; long feito = 0, total = tamJogo();
        for (Arq a : dados) {
            File f = arq("app0/" + a.nome); if (!f.isFile()) { if (a.obrig) ruins.add(a.nome); feito += a.tam; continue; }
            CRC32 c = new CRC32(); long n = 0;
            try (InputStream s = new FileInputStream(f)) { for (int r; (r = s.read(buf)) > 0; ) { if (cancelar) throw new Aviso("e_cancelado", ""); c.update(buf, 0, r); n += r; p.passo(a.nome, feito + n, total); } }
            if (c.getValue() != a.crc) { ruins.add(a.nome); f.delete(); }
            feito += a.tam;
        }
        return ruins;
    }

    private long copia(InputStream s, String rel, long tam, byte[] buf, Progresso p, long feito, long total) throws IOException {
        File t = arq(rel + ".parte"); File m = t.getParentFile(); if (!m.isDirectory() && !m.mkdirs()) throw new IOException("nao consegui criar " + m);
        CRC32 c = new CRC32(); long n = 0;
        try (FileOutputStream o = new FileOutputStream(t)) {
            for (int r; (r = s.read(buf)) > 0; ) { if (cancelar) break; o.write(buf, 0, r); c.update(buf, 0, r); n += r; if (p != null) p.passo(rel, feito + n, total); }
            if (!cancelar && n > (1 << 20)) o.getFD().sync();   // no disco antes de valer como instalado, e sem encher a memoria de escrita pendente
        }
        if (cancelar) { t.delete(); throw new Aviso("e_cancelado", ""); }
        if (tam >= 0 && n != tam) { t.delete(); throw new Aviso("e_corrompido", rel); }
        return c.getValue();
    }
    private void troca(String rel) throws IOException {
        File t = arq(rel + ".parte"), d = arq(rel); if (!t.renameTo(d)) { d.delete(); if (!t.renameTo(d)) throw new IOException("nao consegui gravar " + d); }
    }
    static void cheio(InputStream s, byte[] b) throws IOException { for (int n = 0, r; n < b.length; n += r) if ((r = s.read(b, n, b.length - n)) < 0) throw new IOException("arquivo cortado"); }
}
