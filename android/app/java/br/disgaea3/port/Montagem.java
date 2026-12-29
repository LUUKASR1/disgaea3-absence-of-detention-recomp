package br.disgaea3.port;

import android.content.Context;
import android.content.res.AssetManager;
import android.os.StatFs;
import android.util.Log;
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
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * O programa do jogo, montado no aparelho: o APK nao leva nada do Disgaea 3. Na primeira vez, o conversor do Project Nativ e um
 * compilador (assets/ferramentas.zip, aparelho/montar.py) transformam o executavel da copia do usuario na libjogo.so.
 *
 * Tudo na pasta interna do app, porque o Android nao carrega bibliotecas do cartao: ferramentas/ (some no fim), obra/ (o meio do
 * caminho; no fim ficam so os executaveis conferidos, 5 MB, para uma versao nova do app nao pedir a ISO de novo) e jogo/.
 * A americana tem obra/ e jogo/ proprios, dentro de PCSE00022/.
 */
class Montagem {
    static final long ESPACO = 1100L << 20;
    /** Os executaveis que interessam numa copia do jogo. Quais valem, o montar.py decide pelo conteudo. */
    static final String[] EXES = { "eboot.bin", "eboot_origin.bin", "libc.suprx", "libfios2.suprx", "eboot.bin.elf", "eboot_origin.bin.elf", "libc.suprx.elf", "libfios2.suprx.elf" }, FIRMWARE = { "libgxm_es4", "libgpu_es4", "libscemp4", "libsceavplayer" };

    final Context ctx; final File base, obra, entrada, jogo, ferr; final Instalador inst; private Process proc;

    Montagem(Context c, Instalador i) { ctx = c; inst = i; base = i.us ? new File(c.getFilesDir(), Instalador.US) : c.getFilesDir(); base.mkdirs(); obra = new File(base, "obra"); entrada = new File(obra, "entrada"); jogo = new File(base, "jogo"); ferr = new File(c.getFilesDir(), "ferramentas"); }

    boolean pronta() {
        for (String f : new String[] { "recomp/game.img", "traducao/START_pt.dat" }) if (inst.arq(f).length() <= 0) return false;
        return inst.versao.equals(linha(new File(jogo, "chave.txt"))) && new File(jogo, "libjogo.so").length() > 0;
    }
    private static String linha(File f) { try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(f), StandardCharsets.UTF_8))) { return r.readLine(); } catch (IOException e) { return null; } }

    File pup() { return new File(entrada, "PSVUPDAT.PUP"); }
    boolean temFirmware() { return pup().length() > 0 || doFirmware(obra) || doFirmware(outra()); }
    private static boolean doFirmware(File obra) { for (String m : FIRMWARE) if (new File(obra, "elf/" + m + ".suprx.elf").length() <= 0) return false; return true; }
    /** A obra da outra versao do jogo: os quatro modulos do firmware sao os mesmos, e nao precisam ser escolhidos de novo. */
    private File outra() { return new File(inst.us ? ctx.getFilesDir() : new File(ctx.getFilesDir(), Instalador.US), "obra"); }

    /** A licenca do jogo (work.bin), para abrir os executaveis e uma atualizacao escolhida depois. */
    static File licenca(Context c, String titulo) { return new File(titulo.equals(Instalador.US) ? new File(c.getFilesDir(), titulo) : c.getFilesDir(), "obra/licenca.bin"); }
    static void guardaLicenca(Context c, byte[] l) throws IOException {
        String t = Cofre.tituloDaLicenca(l); if (!Instalador.EU.equals(t) && !Instalador.US.equals(t)) return;
        File f = licenca(c, t); f.getParentFile().mkdirs(); try (OutputStream o = new FileOutputStream(f)) { o.write(l, 0, Cofre.RIF); }
    }
    boolean temExecutavel() { if (new File(obra, "elf/eboot.bin.elf").length() > 0) return true; String[] l = entrada.list(); if (l != null) for (String s : l) if (new File(entrada, s).isDirectory()) return true; return false; }

    static boolean interessa(String nome) { String n = nome.substring(nome.lastIndexOf('/') + 1).toLowerCase(Locale.ROOT); for (String e : EXES) if (n.equals(e)) return true; return false; }
    static boolean ehPup(String nome) { return nome.toUpperCase(Locale.ROOT).endsWith(".PUP"); }

    /** Guarda os executaveis (e o PUP, se vier junto) da copia escolhida, cada um numa pasta numerada; origem.txt diz de onde veio cada um.
        limpa: tira os de uma escolha anterior. Os de um segundo arquivo da mesma escolha (o jogo e a atualizacao) se somam. */
    boolean guarda(Fonte f, boolean limpa, Instalador.Progresso p) throws IOException {
        List<Fonte.Item> l = new ArrayList<>(); Fonte.Item pup = null;
        for (Fonte.Item i : f.itens) { if (interessa(i.nome) && i.tam > 0 && i.tam < 80L << 20 && l.size() < 40) l.add(i); else if (ehPup(i.nome) && !temFirmware()) pup = i; }
        if (!l.isEmpty() && limpa) { String[] velhas = entrada.list(); if (velhas != null) for (String s : velhas) if (!s.endsWith(".PUP")) apaga(new File(entrada, s)); }
        int k = 0; while (new File(entrada, "" + k).exists()) k++;
        for (Fonte.Item i : l) {
            String d = (k++) + "/" + i.nome.substring(i.nome.lastIndexOf('/') + 1).toLowerCase(Locale.ROOT); try (InputStream s = f.abre(i)) { copia(s, new File(entrada, d), i.tam, p); }
            try (OutputStream o = new FileOutputStream(new File(entrada, "origem.txt"), true)) { o.write((d + "\t" + i.nome.replace('\n', ' ') + "\n").getBytes(StandardCharsets.UTF_8)); }
        }
        if (pup != null) try (InputStream s = f.abre(pup)) { guardaPup(s, pup.tam, p); }
        return !l.isEmpty();
    }
    void guardaPup(InputStream s, long tam, Instalador.Progresso p) throws IOException {
        byte[] m = new byte[20]; Instalador.cheio(s, m); int v = Fonte.bb(m).getInt(16);   // o PS3 usa a mesma marca; no do Vita a versao (0x03740011) vem logo depois
        if (!new String(m, 0, 5, StandardCharsets.US_ASCII).equals("SCEUF") || v < 0x01000000 || v >= 0x04000000) throw new Instalador.Aviso("e_pup", "");
        copia(new java.io.SequenceInputStream(new java.io.ByteArrayInputStream(m), s), pup(), tam, p);
    }
    private void copia(InputStream s, File d, long tam, Instalador.Progresso p) throws IOException {
        d.getParentFile().mkdirs(); File t = new File(d.getPath() + ".parte"); byte[] b = new byte[1 << 20]; long n = 0;
        try (OutputStream o = new FileOutputStream(t)) { for (int r; (r = s.read(b)) > 0 && !inst.cancelar; ) { o.write(b, 0, r); n += r; p.passo(d.getName(), n, Math.max(tam, n)); } }
        if (inst.cancelar) { t.delete(); throw new Instalador.Aviso("e_cancelado", ""); }
        if (!t.renameTo(d)) throw new IOException("nao consegui gravar " + d);
    }

    /** andamento: nome "montar:fase", de 0 a 1000. Bloqueia ate acabar; inst.cancelar interrompe, e a proxima vez continua dali. */
    void monta(Instalador.Progresso p) throws IOException {
        if (pronta()) return;
        if (!temExecutavel()) throw new Instalador.Aviso("e_sem_exe", "");
        if (!temFirmware()) throw new Instalador.Aviso("e_sem_pup", "");
        inst.cancelar = false; p.passo("montar:ferramentas", 0, 1000);
        if (new StatFs(base.getPath()).getAvailableBytes() < ESPACO) throw new Instalador.Aviso("e_espaco", String.format(Locale.ROOT, "%.1f GB", ESPACO / 1e9));
        if (pup().length() <= 0 && !doFirmware(obra)) for (String m : FIRMWARE) { File de = new File(outra(), "elf/" + m + ".suprx.elf"); try (InputStream s = new FileInputStream(de)) { copia(s, new File(obra, "elf/" + de.getName()), de.length(), (n, f, t) -> { }); } }
        ferramentas(p); String libs = ctx.getApplicationInfo().nativeLibraryDir, conv = new File(ferr, "conversor/montar.py").getPath();
        ProcessBuilder b = new ProcessBuilder(libs + "/libd3python.so", conv, "--obra", obra.getPath(), "--raiz", inst.raiz.getPath(), "--destino", jogo.getPath(), "--clang", libs + "/libd3clang.so", "--lld", libs + "/libd3lld.so", "--libmain", libs + (inst.us ? "/libmain_us.so" : "/libmain.so"), "--titulo", inst.titulo);
        Map<String, String> e = b.environment(); e.put("LD_LIBRARY_PATH", ferr + "/lib"); e.put("LIBCAPSTONE_PATH", ferr + "/lib"); e.put("PYTHONHOME", ferr + "/python"); e.put("PYTHONDONTWRITEBYTECODE", "1"); e.put("TMPDIR", ctx.getCacheDir().getPath()); e.put("HOME", base.getPath());
        Instalador.Aviso erro = null; int cod = -1; b.redirectErrorStream(true); proc = b.start(); Process q = proc;
        Thread vigia = new Thread(() -> { try { while (!inst.cancelar) { Thread.sleep(200); } q.destroy(); } catch (InterruptedException x) { /* acabou antes */ } }); vigia.start();   // SIGTERM: o montar.py derruba os compiladores
        try (BufferedReader r = new BufferedReader(new InputStreamReader(proc.getInputStream(), StandardCharsets.UTF_8)); OutputStream reg = new FileOutputStream(inst.arq("montagem.log"))) {
            for (String l; (l = r.readLine()) != null; ) {
                if (l.startsWith("P ")) { String[] v = l.split(" "); p.passo("montar:" + v[2], Long.parseLong(v[1]), 1000); continue; }
                if (l.startsWith("E ")) { String[] v = l.split(" ", 3); erro = new Instalador.Aviso(v[1], v.length > 2 ? v[2] : ""); }
                reg.write((l + "\n").getBytes(StandardCharsets.UTF_8)); Log.i("Disgaea3", "montagem: " + l);
            }
            cod = proc.waitFor();
        } catch (InterruptedException x) { proc.destroy(); }
        catch (IOException x) { if (!inst.cancelar) throw x; }   // cancelar fecha o cano de leitura no meio de uma linha
        finally { vigia.interrupt(); proc = null; }
        if (inst.cancelar) throw new Instalador.Aviso("e_cancelado", "");
        if (erro != null) throw erro;
        if (cod != 0 || !pronta()) throw new Instalador.Aviso(cod > 128 ? "e_memoria" : "e_montagem", "codigo " + cod);
        apaga(ferr);
    }

    private void ferramentas(Instalador.Progresso p) throws IOException {
        File ok = new File(ferr, "ok.txt"); if (inst.ferramentas.equals(linha(ok))) return;
        apaga(ferr); byte[] b = new byte[1 << 18]; long n = 0; String raiz = ferr.getCanonicalPath() + "/";
        try (ZipInputStream z = new ZipInputStream(ctx.getAssets().open("ferramentas.zip", AssetManager.ACCESS_STREAMING))) {
            for (ZipEntry e; (e = z.getNextEntry()) != null; ) {
                File f = new File(ferr, e.getName()); if (!f.getCanonicalPath().startsWith(raiz)) throw new IOException(e.getName());
                f.getParentFile().mkdirs(); try (OutputStream o = new FileOutputStream(f)) { for (int r; (r = z.read(b)) > 0; ) { o.write(b, 0, r); n += r; if (inst.cancelar) throw new Instalador.Aviso("e_cancelado", ""); } }
            }
        }
        try (OutputStream o = new FileOutputStream(ok)) { o.write(inst.ferramentas.getBytes(StandardCharsets.UTF_8)); }
    }
    static void apaga(File f) { File[] l = f.listFiles(); if (l != null) for (File x : l) apaga(x); f.delete(); }
}
