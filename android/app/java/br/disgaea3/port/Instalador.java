package br.disgaea3.port;

import android.content.Context;
import android.content.res.AssetManager;
import android.os.StatFs;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * Os dados do jogo no aparelho. Do arquivo do usuario saem app0/ e, se houver, texturas/; do proprio APK saem as imagens do
 * programa (recomp/*.img) e a traducao, que e montada sobre o START.dat do usuario (traducao/START_pt.dat).
 * assets/dados.txt (construir_apk.py): uma linha "tamanho crc32 caminho" por arquivo de app0.
 */
class Instalador {
    /** Um problema que o usuario pode resolver: a chave do texto a mostrar (Textos). */
    static class Aviso extends IOException { final String chave, extra; Aviso(String c, String e) { super(c + " " + e); chave = c; extra = e; } }
    interface Progresso { void passo(String nome, long feito, long total); }
    static class Arq { String nome; long tam, crc; boolean obrig; }

    final Context ctx; final File raiz; final List<Arq> dados = new ArrayList<>(); String versao = "";
    volatile boolean cancelar;

    Instalador(Context c) throws IOException {
        ctx = c; raiz = c.getExternalFilesDir(null); if (raiz == null) throw new Aviso("e_armazenamento", "");
        try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getAssets().open("dados.txt"), StandardCharsets.UTF_8))) {
            for (String l; (l = r.readLine()) != null; ) {
                String[] p = l.split(" ", 3);
                if (p[0].equals("versao")) { versao = p[1]; continue; }
                Arq a = new Arq(); a.tam = Long.parseLong(p[0]); a.crc = Long.parseLong(p[1], 16); a.nome = p[2]; a.obrig = a.nome.startsWith("Data/"); dados.add(a);
            }
        }
    }

    File arq(String rel) { return new File(raiz, rel); }
    boolean jogoOk() { for (Arq a : dados) if (a.obrig && arq("app0/" + a.nome).length() != a.tam) return false; return true; }
    long tamJogo() { long t = 0; for (Arq a : dados) t += a.tam; return t; }
    int texturas(String sub) { String[] l = arq("texturas/" + sub).list(); int n = 0; if (l != null) for (String s : l) if (s.endsWith(".png")) n++; return n; }

    boolean partesOk() {
        try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(arq("partes.txt")), StandardCharsets.UTF_8))) {
            return versao.equals(r.readLine()) && arq("recomp/game.img").length() > 0 && arq("traducao/START_pt.dat").length() > 0;
        } catch (IOException e) { return false; }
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
        int tex = 0;
        for (Fonte.Item i : f.itens) for (String sub : new String[] { "hd", "pixel_perfeito" }) {
            String n = i.nome, k = "texturas/" + sub + "/"; int q = n.toLowerCase(Locale.ROOT).lastIndexOf(k);
            if (q < 0 || q > 0 && n.charAt(q - 1) != '/' || !n.endsWith(".png") || n.indexOf('/', q + k.length()) >= 0) continue;
            tex++; String d = k + n.substring(q + k.length());
            if (arq(d).length() != i.tam) { fila.add(new Object[] { i, d, -1L, i.tam }); total += i.tam; }
        }
        if (base == null && tex == 0) throw new Aviso("e_nada", "");
        if (new StatFs(raiz.getPath()).getAvailableBytes() < total + (150L << 20)) throw new Aviso("e_espaco", String.format(Locale.ROOT, "%.1f GB", (total + (150L << 20)) / 1e9));
        long feito = 0; byte[] buf = new byte[1 << 20];
        for (Object[] o : fila) {
            String d = (String) o[1]; long crc = (Long) o[2], tam = (Long) o[3];
            try (InputStream s = f.abre((Fonte.Item) o[0])) { long c = copia(s, d, tam, buf, p, feito, total); if (crc >= 0 && c != crc) { arq(d + ".parte").delete(); throw new Aviso("e_corrompido", d); } }
            troca(d); feito += tam;
        }
        if (jogoOk()) partes(p);
    }

    /** O que vem no APK: na primeira vez e a cada versao nova do app. */
    void partes(Progresso p) throws IOException {
        if (partesOk()) return;
        cancelar = false; arq("partes.txt").delete(); byte[] buf = new byte[1 << 20]; Map<String, byte[]> pt = new HashMap<>(); long crcPt = -1;
        p.passo("", 0, 0);
        try (ZipInputStream z = new ZipInputStream(ctx.getAssets().open("partes.zip", AssetManager.ACCESS_STREAMING))) {
            for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
                String n = e.getName();
                if (n.startsWith("recomp/")) { copia(z, n, -1, buf, null, 0, 0); troca(n); continue; }
                java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream(); for (int r; (r = z.read(buf)) > 0; ) b.write(buf, 0, r);
                if (n.equals("pt/crc")) crcPt = Long.parseLong(b.toString("US-ASCII").trim(), 16); else pt.put(n.substring(3), b.toByteArray());
            }
        }
        traducao(pt, crcPt, buf); byte[] v = (versao + "\n").getBytes(StandardCharsets.UTF_8);
        try (OutputStream o = new FileOutputStream(arq("partes.txt"))) { o.write(v); }
    }

    /** START_pt.dat: o NISPACK do START.dat com as entradas traduzidas no lugar (traduzir.py, nispack_build). */
    private void traducao(Map<String, byte[]> pt, long crcEsperado, byte[] buf) throws IOException {
        String d = "traducao/START_pt.dat"; File t = arq(d + ".parte"); t.getParentFile().mkdirs(); CRC32 crc = new CRC32();
        try (RandomAccessFile s = new RandomAccessFile(arq("app0/Data/START.dat"), "r"); OutputStream o = new FileOutputStream(t)) {
            byte[] h = new byte[16]; s.readFully(h); int n = Fonte.bb(h).getInt(12); if (n < 1 || n > 4096) throw new Aviso("e_corrompido", "Data/START.dat");
            byte[] tab = new byte[n * 0x2c]; s.readFully(tab); java.nio.ByteBuffer b = Fonte.bb(tab); long[] ini = new long[n]; int[] tam = new int[n]; byte[][] novo = new byte[n][]; long pos = 16 + tab.length;
            for (int i = 0; i < n; i++) {
                int e = i * 0x2c, f = 0; while (f < 32 && tab[e + f] != 0) f++;
                novo[i] = pt.get(new String(tab, e, f, StandardCharsets.US_ASCII)); ini[i] = b.getInt(e + 32) & 0xffffffffL; tam[i] = b.getInt(e + 36);
                pos = (pos + 0x7ff) / 0x800 * 0x800; b.putInt(e + 32, (int) pos); b.putInt(e + 36, novo[i] != null ? novo[i].length : tam[i]); pos += novo[i] != null ? novo[i].length : tam[i];
            }
            o.write(h); crc.update(h); o.write(tab); crc.update(tab); pos = 16 + tab.length;
            for (int i = 0; i < n; i++) {
                byte[] z = new byte[(int) ((0x800 - pos % 0x800) % 0x800)]; o.write(z); crc.update(z); pos += z.length;
                if (novo[i] != null) { o.write(novo[i]); crc.update(novo[i]); pos += novo[i].length; continue; }
                s.seek(ini[i]); for (int f = tam[i]; f > 0; ) { int r = s.read(buf, 0, Math.min(f, buf.length)); if (r <= 0) throw new Aviso("e_corrompido", "Data/START.dat"); o.write(buf, 0, r); crc.update(buf, 0, r); f -= r; }
                pos += tam[i];
            }
        }
        if (crc.getValue() != crcEsperado) { t.delete(); throw new Aviso("e_corrompido", "Data/START.dat"); }
        troca(d);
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
