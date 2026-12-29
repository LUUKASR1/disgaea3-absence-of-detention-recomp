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
 * assets/dados.txt (construir_apk.py): uma linha "tamanho crc32 caminho" por arquivo de app0, da versao europeia. A americana
 * (PCSE00022) tem os mesmos arquivos, com os mesmos tamanhos, mas nao os CRCs: o de cada um e anotado ao instalar, em conferencia.txt.
 * Ela fica numa pasta propria, com os proprios saves; so as texturas, que servem para as duas, sao divididas.
 */
class Instalador {
    /** Um problema que o usuario pode resolver: a chave do texto a mostrar (Textos). */
    static class Aviso extends IOException { final String chave, extra; Aviso(String c, String e) { super(c + " " + e); chave = c; extra = e; } }
    interface Progresso { void passo(String nome, long feito, long total); }
    static class Arq { String nome; long tam, crc; boolean obrig; }

    static final String[] FONTES = { "043449e106e8a4aa", "84a15e50ea76d480", "2d570d91152bd89d" };
    static final String EU = "PCSB00098", US = "PCSE00022";
    final Context ctx; final String titulo; final boolean us; final File ext, raiz; final List<Arq> dados = new ArrayList<>(); String versao = "", ferramentas = "";
    volatile boolean cancelar;

    Instalador(Context c, String t) throws IOException {
        ctx = c; titulo = t; us = US.equals(t); ext = c.getExternalFilesDir(null); if (ext == null) throw new Aviso("e_armazenamento", ""); raiz = us ? new File(ext, US) : ext; raiz.mkdirs();
        try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getAssets().open("dados.txt"), StandardCharsets.UTF_8))) {
            for (String l; (l = r.readLine()) != null; ) {
                String[] p = l.split(" ", 3);
                if (p[0].equals("versao") || p[0].equals("versao_us")) { if (us == p[0].equals("versao_us")) versao = p[1]; continue; } if (p[0].equals("ferramentas")) { ferramentas = p[1]; continue; }
                Arq a = new Arq(); a.tam = Long.parseLong(p[0]); a.crc = us ? -1 : Long.parseLong(p[1], 16); a.nome = us ? p[2].replace("NPWR02979", "NPWR02978") : p[2]; a.obrig = a.nome.startsWith("Data/"); dados.add(a);
            }
        }
    }

    File arq(String rel) { return new File(rel.startsWith("texturas/") ? ext : raiz, rel); }

    /** Qual versao do jogo ha em f, pelo param.sfo (o de junto do START.dat primeiro) ou pelo nome das pastas; null se nao der para saber. */
    static String titulo(Fonte f) throws IOException {
        String base = null, r = null; for (Fonte.Item i : f.itens) { String n = i.nome.toLowerCase(Locale.ROOT); if ((n.equals("data/start.dat") || n.endsWith("/data/start.dat")) && (base == null || n.length() < base.length() + 14)) base = n.substring(0, n.length() - 14); }
        for (Fonte.Item i : f.itens) {
            String n = i.nome.toLowerCase(Locale.ROOT); if (!(n.equals("sce_sys/param.sfo") || n.endsWith("/sce_sys/param.sfo")) || i.tam > 1 << 16) continue;
            String s = new String(Cofre.tudo(f, i, 1 << 16), StandardCharsets.ISO_8859_1), t = s.contains(US) ? US : s.contains(EU) ? EU : null;
            if (t != null && (r == null || n.equals(base + "sce_sys/param.sfo"))) r = t;
        }
        if (r == null) for (Fonte.Item i : f.itens) { String n = i.nome.toUpperCase(Locale.ROOT); if (n.contains(US + "/")) return US; if (n.contains(EU + "/")) r = EU; }
        return r;
    }
    private Map<String, Long> conferencia() {   // so na americana: o CRC de cada arquivo, como veio na instalacao
        Map<String, Long> m = new HashMap<>(); if (us) try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(arq("conferencia.txt")), StandardCharsets.UTF_8))) { for (String l; (l = r.readLine()) != null; ) { int i = l.indexOf(' '); if (i > 0) m.put(l.substring(i + 1), Long.parseLong(l.substring(0, i), 16)); } } catch (IOException | NumberFormatException e) { /* instalada pelo cabo USB: so o tamanho */ }
        return m;
    }
    private void anota(String nome, long crc) throws IOException { try (FileOutputStream o = new FileOutputStream(arq("conferencia.txt"), true)) { o.write(String.format(Locale.ROOT, "%08x %s\n", crc, nome).getBytes(StandardCharsets.UTF_8)); } }
    boolean jogoOk() { for (Arq a : dados) if (a.obrig && arq("app0/" + a.nome).length() != a.tam) return false; return true; }
    long tamJogo() { long t = 0; for (Arq a : dados) t += a.tam; return t; }
    int texturas(String sub) {
        String[] l = arq("texturas/" + sub).list(); int n = 0;
        if (l != null) for (String s : l) if (s.toLowerCase(Locale.ROOT).endsWith(".png")) n++;
        if (sub.equals("hd")) {
            String[] v = arq("texturas/vita3k").list();
            if (v != null) for (String s : v) if (s.toLowerCase(Locale.ROOT).endsWith(".png")) n++;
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
                if (i == null || i.tam != a.tam && (a.obrig || !us)) { if (a.obrig) falta.add(a.nome); continue; }
                if (arq("app0/" + a.nome).length() != i.tam) { fila.add(new Object[] { i, "app0/" + a.nome, a.crc, i.tam }); total += i.tam; }
            }
            if (!falta.isEmpty()) {
                if (ps3) throw new Aviso("e_ps3", "");
                throw new Aviso("e_versao", falta.get(0) + (falta.size() > 1 ? " (+" + (falta.size() - 1) + ")" : ""));
            }
            byte[] m = new byte[7]; try (InputStream s = f.abre(por.get(base + "data/start.dat"))) { cheio(s, m); }
            if (!new String(m, StandardCharsets.US_ASCII).equals("NISPACK")) throw new Aviso("e_cripto", "");
        } else if (ps3) throw new Aviso("e_ps3", "");
        int tex = 0, v3k = 0; boolean temV3kIdx = false, novoV3k = false;
        Set<String> vieramHd = new HashSet<>(), vieramV3k = new HashSet<>(), destinos = new HashSet<>();
        for (Fonte.Item i : f.itens) {
            String n = i.nome, nl = n.toLowerCase(Locale.ROOT), destino = null, subAlvo = null;
            for (String sub : new String[] { "hd", "hd_antigas", "pixel_perfeito", "vita3k" }) {
                String k = "texturas/" + sub + "/", fn = null;
                int q = nl.lastIndexOf(k);
                if (q >= 0 && (q == 0 || n.charAt(q - 1) == '/')) fn = n.substring(q + k.length());
                else if (!sub.equals("hd")) {
                    String k2 = sub + "/";
                    if (nl.startsWith(k2)) fn = n.substring(k2.length());
                    else { int q2 = nl.lastIndexOf("/" + k2); if (q2 >= 0) fn = n.substring(q2 + k2.length() + 1); }
                } else if (nl.startsWith("hd/")) fn = n.substring(3);
                if (fn == null || fn.indexOf('/') >= 0) continue;
                String fnl = fn.toLowerCase(Locale.ROOT);
                boolean ok = sub.equals("vita3k") ? (fnl.endsWith(".png") || fnl.equals("index.bin") || fnl.equals("map.txt")) : fnl.endsWith(".png");
                if (!ok) continue;
                subAlvo = sub; destino = k + (sub.equals("vita3k") ? fnl : fn);
                break;
            }
            if (destino == null && !nl.startsWith("app0/") && !nl.contains("/app0/") && !nl.contains("sce_sys/") && !nl.contains("originais/") && !nl.contains("recomp/")) {
                int sl = n.lastIndexOf('/'); String fnl = (sl >= 0 ? n.substring(sl + 1) : n).toLowerCase(Locale.ROOT);
                if (ehHex16Png(fnl)) { subAlvo = "vita3k"; destino = "texturas/vita3k/" + fnl; }
            }
            if (destino == null || !destinos.add(destino.toLowerCase(Locale.ROOT))) continue;
            String fnl = destino.substring(destino.lastIndexOf('/') + 1).toLowerCase(Locale.ROOT);
            if ("vita3k".equals(subAlvo)) {
                vieramV3k.add(fnl);
                if (fnl.equals("index.bin")) temV3kIdx = true;
                else if (fnl.endsWith(".png")) v3k++;
            } else if ("hd".equals(subAlvo)) vieramHd.add(fnl);
            tex++;
            if (arq(destino).length() != i.tam) {
                fila.add(new Object[] { i, destino, -1L, i.tam }); total += i.tam;
                if ("vita3k".equals(subAlvo)) novoV3k = true;
            }
        }
        boolean exe = false; for (Fonte.Item i : f.itens) exe |= Montagem.interessa(i.nome) || Montagem.ehPup(i.nome);
        if (base == null && tex == 0 && !exe) throw new Aviso("e_nada", "");
        if (new StatFs(raiz.getPath()).getAvailableBytes() < total + (150L << 20)) throw new Aviso("e_espaco", String.format(Locale.ROOT, "%.1f GB", (total + (150L << 20)) / 1e9));
        long feito = 0; byte[] buf = new byte[1 << 20];
        for (Object[] o : fila) {
            String d = (String) o[1]; long crc = (Long) o[2], tam = (Long) o[3];
            try (InputStream s = f.abre((Fonte.Item) o[0])) { long c = copia(s, d, tam, buf, p, feito, total); if (crc >= 0 && c != crc) { arq(d + ".parte").delete(); throw new Aviso("e_corrompido", d); } if (us && d.startsWith("app0/")) anota(d.substring(5), c); }
            troca(d); feito += tam;
        }
        if (temV3kIdx || v3k > 0) limpaTexturas(vieramHd, vieramV3k, v3k > 0, novoV3k);   // so depois da copia inteira: cancelar no meio nao perde as texturas de antes
    }

    private static boolean ehHex16Png(String s) {
        if (s.length() != 20 || !s.endsWith(".png")) return false;
        for (int i = 0; i < 16; i++) { char c = s.charAt(i); if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false; }
        return true;
    }

    /** O pack do Vita3K ocupa o lugar das texturas de hd/: ficam as fontes PT-BR (as mesmas que texpack.c reserva) e o que veio no proprio arquivo. */
    private void limpaTexturas(Set<String> vieramHd, Set<String> vieramV3k, boolean limpaV3k, boolean novoV3k) {
        File[] hds = arq("texturas/hd").listFiles();
        if (hds != null) for (File h : hds) {
            String n = h.getName().toLowerCase(Locale.ROOT); boolean fonte = false; for (String k : FONTES) fonte |= n.startsWith(k);
            if (h.isFile() && !fonte && !vieramHd.contains(n)) h.delete();
        }
        File[] v = arq("texturas/vita3k").listFiles();
        if (v != null) for (File f : v) {
            String n = f.getName().toLowerCase(Locale.ROOT);
            if (!f.isFile()) continue;
            if (novoV3k && n.startsWith("misses")) { f.delete(); continue; }
            if (limpaV3k && !vieramV3k.contains(n) && (n.endsWith(".png") || n.equals("index.bin") || n.equals("map.txt"))) f.delete();
        }
    }

    /** Le tudo de novo e compara com o CRC. Devolve os arquivos ruins, que sao apagados para a proxima instalacao repor. */
    List<String> verifica(Progresso p) throws IOException {
        cancelar = false; List<String> ruins = new ArrayList<>(); byte[] buf = new byte[1 << 20]; long feito = 0, total = tamJogo(); Map<String, Long> meus = conferencia();
        for (Arq a : dados) {
            File f = arq("app0/" + a.nome); if (!f.isFile()) { if (a.obrig) ruins.add(a.nome); feito += a.tam; continue; }
            CRC32 c = new CRC32(); long n = 0;
            try (InputStream s = new FileInputStream(f)) { for (int r; (r = s.read(buf)) > 0; ) { if (cancelar) throw new Aviso("e_cancelado", ""); c.update(buf, 0, r); n += r; p.passo(a.nome, feito + n, total); } }
            long crc = us ? meus.containsKey(a.nome) ? meus.get(a.nome) : c.getValue() : a.crc;
            if (c.getValue() != crc || a.obrig && n != a.tam) { ruins.add(a.nome); f.delete(); }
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
