package br.disgaea3.port;

import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import javax.crypto.Cipher;
import javax.crypto.Mac;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/**
 * Uma copia ainda criptografada (sce_pfs/files.db e unicv.db, como a do NoNpDrm), aberta com a licenca do proprio jogo (work.bin ou
 * .rif). Para o resto do app e uma Fonte como as outras, com os mesmos nomes e tamanhos: cada arquivo e aberto enquanto e lido, em
 * setores de 32 KB, sem copia no meio do caminho. E o pfs.py do Project Nativ (GPL), em Java; cada setor e conferido com a assinatura
 * dele no unicv.db, entao uma licenca errada ou um arquivo estragado aparece na hora.
 * As constantes do formato vem de assets/formatos.txt, que o construir_apk.py tira do Nativ.
 */
final class Cofre extends Fonte {
    static final int PAGINA = 0x400, SETOR = 0x8000, RIF = 512;
    /** Constantes do formato, por nome: hmac0, hmac1, iv0, contrato, pkg2, pkg3, pkg4. */
    static final Map<String, byte[]> K = new HashMap<>();

    /** Um conjunto protegido: o jogo (app) ou a atualizacao (patch), cada um com os proprios indices. */
    private static class Raiz { String base; byte[] chave; int sal; final Map<String, Integer> tipo = new HashMap<>(); final List<Tabela> tabelas = new ArrayList<>(); }
    private static class Tabela { int sal, setores; byte[] semente, assina, segredo; }
    private static class No extends Item { Item cru; Raiz raiz; String rel; }

    private final Fonte crua;
    private Cofre(Fonte f) { crua = f; }

    /** As licencas (512 bytes) que vieram no arquivo; o work.bin do NoNpDrm pode ter 1024, com a licenca no comeco. */
    static List<byte[]> licencas(Fonte f) throws IOException {
        List<byte[]> r = new ArrayList<>();
        for (Item i : f.itens) { String n = i.nome.toLowerCase(Locale.ROOT); if ((n.endsWith("work.bin") || n.endsWith(".rif")) && (i.tam == RIF || i.tam == 2 * RIF)) { byte[] b = tudo(f, i, 2 * RIF); if (tituloDaLicenca(b) != null) r.add(java.util.Arrays.copyOf(b, RIF)); } }
        return r;
    }
    /** PCSE00022, PCSB00098, o de outro jogo, ou null quando nao e uma licenca. */
    static String tituloDaLicenca(byte[] b) {
        if (b.length != RIF && b.length != 2 * RIF) return null;
        String s = new String(b, 16, 48, StandardCharsets.ISO_8859_1); return s.matches("(?s)[A-Z]{2}\\d{4}-[A-Z]{4}\\d{5}_.*") ? s.substring(7, 16) : null;
    }

    /** f, ou ela aberta com uma das licencas. Uma copia ja descriptografada que guardou a pasta sce_pfs passa como esta. */
    static Fonte abre(Fonte f, List<byte[]> licencas) throws IOException {
        Map<String, Item> por = new HashMap<>(); List<Raiz> raizes = new ArrayList<>(); for (Item i : f.itens) por.put(i.nome.toLowerCase(Locale.ROOT), i);
        for (Map.Entry<String, Item> e : por.entrySet()) {
            if (!e.getKey().endsWith("sce_pfs/files.db")) continue;
            String base = e.getKey().substring(0, e.getKey().length() - 16); Item uni = por.get(base + "sce_pfs/unicv.db");
            if (!(base.isEmpty() || base.endsWith("/")) || uni == null || !fechada(f, por, base)) continue;
            byte[] db = tudo(f, e.getValue(), 64 << 20); Raiz r = new Raiz(); r.base = base;
            try {
                for (byte[] l : licencas) { byte[] k = java.util.Arrays.copyOfRange(l, 0x50, 0x60); if (serve(db, k)) { r.chave = k; break; } }
                if (r.chave == null) throw new Instalador.Aviso(licencas.isEmpty() ? "e_licenca" : "e_licenca_outra", "");
                r.sal = bb(db).getInt(0x1c); arvore(db, r); tabelas(tudo(f, uni, 64 << 20), r);
            } catch (GeneralSecurityException x) { throw new IOException(x); }
            catch (IndexOutOfBoundsException | java.nio.BufferUnderflowException x) { throw new Instalador.Aviso("e_corrompido", e.getValue().nome); }
            raizes.add(r);
        }
        if (raizes.isEmpty()) return f;
        Cofre c = new Cofre(f);
        for (Item i : f.itens) {
            String n = i.nome.toLowerCase(Locale.ROOT); Raiz r = null; for (Raiz x : raizes) if (n.startsWith(x.base) && (r == null || x.base.length() > r.base.length())) r = x;
            String rel = r == null ? null : n.substring(r.base.length());
            if (rel == null || rel.startsWith("sce_pfs/") || rel.startsWith("sce_sys/package/") || !r.tipo.containsKey(rel) || i.tam == 0) { c.itens.add(i); continue; }
            No o = new No(); o.nome = i.nome; o.tam = i.tam; o.cru = i; o.raiz = r; o.rel = rel; c.itens.add(o);
        }
        return c;
    }

    /** Pelo conteudo: o START.dat aberto comeca com NISPACK, e o executavel aberto, com SCE ou ELF. */
    private static boolean fechada(Fonte f, Map<String, Item> por, String base) throws IOException {
        for (String n : new String[] { "data/start.dat", "eboot.bin", "sce_module/libc.suprx" }) {
            Item i = por.get(base + n); if (i == null || i.tam < 8) continue;
            byte[] m = new byte[7]; try (InputStream s = f.abre(i)) { Instalador.cheio(s, m); } String t = new String(m, StandardCharsets.ISO_8859_1);
            return !(t.equals("NISPACK") || t.startsWith("SCE\0") || t.startsWith("\177ELF"));
        }
        return false;
    }
    static byte[] tudo(Fonte f, Item i, int max) throws IOException {
        if (i.tam > max) throw new Instalador.Aviso("e_corrompido", i.nome); byte[] b = new byte[(int) i.tam]; try (InputStream s = f.abre(i)) { Instalador.cheio(s, b); } return b;
    }

    // ---- chaves
    static byte[] hmac(byte[] k, byte[]... d) throws GeneralSecurityException { Mac m = Mac.getInstance("HmacSHA1"); m.init(new SecretKeySpec(k, "HmacSHA1")); for (byte[] x : d) m.update(x); return m.doFinal(); }
    static byte[] ecb(boolean cifra, byte[] k, byte[] b) throws GeneralSecurityException { Cipher c = Cipher.getInstance("AES/ECB/NoPadding"); c.init(cifra ? Cipher.ENCRYPT_MODE : Cipher.DECRYPT_MODE, new SecretKeySpec(k, "AES")); return c.doFinal(b); }
    private static byte[] le32(int v) { return new byte[] { (byte) v, (byte) (v >> 8), (byte) (v >> 16), (byte) (v >> 24) }; }
    private static byte[] sais(int a, int b) { if (a == 0) return le32(b); return ByteBuffer.allocate(8).put(le32(a)).put(le32(b)).array(); }
    /** derive_secret: 20 bytes, o bloco de 16 em CBC e a sobra de 4 com o ultimo bloco cifrado de novo. */
    static byte[] segredo(byte[] chave, int sal, int salIcv) throws GeneralSecurityException {
        byte[] m = hmac(K.get("hmac1"), sais(sal, salIcv)), k = ecb(false, K.get("contrato"), chave), iv = K.get("iv0"), b = new byte[16], r = new byte[20];
        for (int i = 0; i < 16; i++) b[i] = (byte) (m[i] ^ iv[i]);
        b = ecb(true, k, b); System.arraycopy(b, 0, r, 0, 16); b = ecb(true, k, b); for (int i = 0; i < 4; i++) r[16 + i] = (byte) (m[16 + i] ^ b[i]);
        return r;
    }
    /** O cabecalho do files.db e assinado com um segredo que sai da licenca: so a certa confere. */
    private static boolean serve(byte[] db, byte[] chave) throws IOException, GeneralSecurityException {
        ByteBuffer b = bb(db); int esp = b.getShort(12);
        if (db.length < 2 * PAGINA || !new String(db, 0, 8, StandardCharsets.ISO_8859_1).equals("SCENGPFS") || b.getInt(16) != PAGINA || esp != 1 && esp != 4) throw new Instalador.Aviso("e_corrompido", "files.db");
        byte[] c = java.util.Arrays.copyOf(db, 0x160); java.util.Arrays.fill(c, 76, 352, (byte) 0);
        return java.util.Arrays.equals(hmac(segredo(chave, b.getInt(0x1c), 0), c), java.util.Arrays.copyOfRange(db, 76, 96));
    }

    // ---- files.db: uma arvore B em paginas de 1 KB; os nomes e tipos estao nas folhas
    private static void arvore(byte[] db, Raiz r) throws IOException {
        ByteBuffer b = bb(db); Set<Integer> pais = new HashSet<>(); Map<Integer, Object[]> nos = new HashMap<>();   // indice: {pai, nome, tipo}
        for (int p = PAGINA; p + PAGINA <= db.length; p += PAGINA) pais.add(b.getInt(p));
        for (int p = PAGINA; p + PAGINA <= db.length; p += PAGINA) {
            if (pais.contains(p / PAGINA - 1)) continue; int n = b.getInt(p + 8); if (n < 0 || n > 9) throw new Instalador.Aviso("e_corrompido", "files.db");
            for (int i = 0; i < n; i++) {
                int e = p + 16 + 72 * i, inf = p + 16 + 9 * 72 + 16 * i, id = b.getInt(inf), fim = e + 4; if (id == -1) continue;
                while (fim < e + 72 && db[fim] != 0) fim++;
                nos.put(id, new Object[] { b.getInt(e), new String(db, e + 4, fim - e - 4, StandardCharsets.UTF_8), b.getShort(inf + 4) & 0xffff });
            }
        }
        for (Map.Entry<Integer, Object[]> e : nos.entrySet()) {
            int t = (Integer) e.getValue()[2]; if ((t & 0x8000) != 0) continue; String nome = null; int k = e.getKey();
            for (int v = 0; k != 0; v++) { Object[] o = nos.get(k); if (o == null || v > 64) throw new Instalador.Aviso("e_corrompido", "files.db"); nome = nome == null ? (String) o[1] : o[1] + "/" + nome; k = (Integer) o[0]; }
            if (nome != null) r.tipo.put(nome.toLowerCase(Locale.ROOT), t);
        }
    }
    // ---- unicv.db: por arquivo, uma assinatura de cada setor. Nao diz de que arquivo e cada tabela: quem casa e a do primeiro setor
    private static void tabelas(byte[] u, Raiz r) throws IOException, GeneralSecurityException {
        ByteBuffer b = bb(u); if (!new String(u, 0, 8, StandardCharsets.ISO_8859_1).equals("SCEIRODB")) throw new Instalador.Aviso("e_corrompido", "unicv.db");
        for (int p = PAGINA; p + PAGINA <= u.length; ) {
            if (b.getLong(p) == 0) { p += PAGINA; continue; }
            if (!new String(u, p, 8, StandardCharsets.ISO_8859_1).equals("SCEIFTBL") || b.getInt(p + 24) != SETOR) throw new Instalador.Aviso("e_corrompido", "unicv.db");
            Tabela t = new Tabela(); t.setores = b.getInt(p + 20); t.sal = p / PAGINA; if (b.getInt(p + 8) == 2) t.semente = java.util.Arrays.copyOfRange(u, p + 52, p + 72);
            if (t.setores < 0 || t.setores > u.length / 20) throw new Instalador.Aviso("e_corrompido", "unicv.db");
            p += PAGINA; t.assina = new byte[t.setores * 20];
            for (int i = 0; i < t.setores; i += 50) { System.arraycopy(u, p + 16, t.assina, i * 20, Math.min(50, t.setores - i) * 20); p += PAGINA; }
            if (t.setores > 0) { t.segredo = segredo(r.chave, r.sal, t.sal); r.tabelas.add(t); }
        }
    }
    private static boolean confere(Tabela t, int setor, byte[] d) throws GeneralSecurityException {
        byte[] h = hmac(hmac(t.segredo, le32(setor)), d); for (int i = 0; i < 20; i++) if (h[i] != t.assina[setor * 20 + i]) return false; return true;
    }

    @Override InputStream abre(Item it) throws IOException {
        if (!(it instanceof No)) return crua.abre(it);
        No i = (No) it; InputStream s = crua.abre(i.cru);
        try { return new Setores(s, i); } catch (GeneralSecurityException e) { s.close(); throw new IOException(e); } catch (IOException e) { s.close(); throw e; }
    }

    private static class Setores extends InputStream {
        final InputStream s; final No i; Tabela t; byte[] drv, mistura; byte[] b = new byte[0]; int p, setor; long falta;
        Setores(InputStream s, No i) throws IOException, GeneralSecurityException {
            this.s = s; this.i = i; falta = i.tam; byte[] d = proximo(); int n = (int) ((i.tam + SETOR - 1) / SETOR);
            for (Tabela x : i.raiz.tabelas) if (x.setores == n && confere(x, 0, d)) { t = x; break; }
            if (t == null) throw new Instalador.Aviso("e_corrompido", i.nome);
            if ((i.raiz.tipo.get(i.rel) & 0x4000) == 0) { drv = ecb(false, K.get("contrato"), i.raiz.chave); mistura = hmac(K.get("hmac0"), t.semente != null ? t.semente : sais(i.raiz.sal, t.sal)); }
            b = claro(d);
        }
        private byte[] proximo() throws IOException { byte[] d = new byte[(int) Math.min(SETOR, falta)]; Instalador.cheio(s, d); falta -= d.length; return d; }
        private byte[] claro(byte[] d) throws GeneralSecurityException {
            if (drv == null) { setor++; return d; }
            byte[] iv = new byte[16]; long v = (long) setor++ * SETOR; for (int k = 0; k < 16; k++) iv[k] = (byte) (mistura[k] ^ (k < 8 ? (int) (v >> 8 * k) : 0));
            int n = d.length & ~15; byte[] r = new byte[d.length], ult = iv;
            if (n > 0) { Cipher c = Cipher.getInstance("AES/CBC/NoPadding"); c.init(Cipher.DECRYPT_MODE, new SecretKeySpec(drv, "AES"), new IvParameterSpec(iv)); byte[] x = c.doFinal(d, 0, n); System.arraycopy(x, 0, r, 0, n); ult = java.util.Arrays.copyOfRange(d, n - 16, n); }
            if (n < d.length) { byte[] m = ecb(true, drv, ult); for (int k = n; k < d.length; k++) r[k] = (byte) (d[k] ^ m[k - n]); }
            return r;
        }
        @Override public int read() throws IOException { byte[] x = new byte[1]; return read(x, 0, 1) < 0 ? -1 : x[0] & 255; }
        @Override public int read(byte[] o, int q, int n) throws IOException {
            if (n == 0) return 0;
            if (p == b.length) {
                if (falta == 0) return -1;
                try { byte[] d = proximo(); if (!confere(t, setor, d)) throw new Instalador.Aviso("e_corrompido", i.nome); b = claro(d); p = 0; } catch (GeneralSecurityException e) { throw new IOException(e); }
            }
            n = Math.min(n, b.length - p); System.arraycopy(b, p, o, q, n); p += n; return n;
        }
        @Override public void close() throws IOException { s.close(); }
    }

    /** Um .pkg oficial (o da atualizacao 1.01, por exemplo): a lista de arquivos e cada um, ainda com a protecao de cima (Cofre.abre). */
    static final class Pkg extends Fonte {
        static class No extends Item { long pos; }
        final java.nio.channels.FileChannel c; final long dados; final byte[] chave, iv;
        Pkg(java.nio.channels.FileChannel c) throws IOException {
            this.c = c; ByteBuffer h = ByteBuffer.wrap(le(c, 0, 0x100)); long info = h.getInt(8) & 0xffffffffL; int nInfo = h.getInt(12), n = h.getInt(20); dados = h.getLong(32); iv = new byte[16]; h.position(0x70); h.get(iv);
            byte[] k = K.get("pkg" + (h.getInt(0xc0 + 36) & 7)); long itens = 0; int tipo = 0;
            if (h.getInt(0xc0) != 0x7f657874 || k == null || h.getLong(24) > c.size() || nInfo > 64 || n < 0 || n > 100000) throw new Instalador.Aviso("e_corrompido", ".pkg");
            for (int i = 0; i < nInfo; i++) { ByteBuffer b = ByteBuffer.wrap(le(c, info, 16)); if (b.getInt(0) == 2) tipo = b.getInt(8); if (b.getInt(0) == 13) itens = b.getInt(8) & 0xffffffffL; info += 8 + (b.getInt(4) & 0xffffffffL); }
            if (tipo != 0x15) throw new Instalador.Aviso("e_nada", "");
            try { chave = ecb(true, k, iv); } catch (GeneralSecurityException e) { throw new IOException(e); }
            ByteBuffer t = ByteBuffer.wrap(trecho(itens, n * 32));
            for (int i = 0; i < n; i++) {
                int nl = t.getInt(i * 32 + 4), f = t.getInt(i * 32 + 24) & 255; if (nl <= 0 || nl > 1024) throw new Instalador.Aviso("e_corrompido", ".pkg"); if (f == 4 || f == 18) continue;
                No o = new No(); o.nome = new String(trecho(t.getInt(i * 32) & 0xffffffffL, nl), StandardCharsets.UTF_8); o.pos = t.getLong(i * 32 + 8); o.tam = t.getLong(i * 32 + 16); if (!o.nome.contains("..")) this.itens.add(o);
            }
        }
        private byte[] trecho(long pos, int n) throws IOException { byte[] b = new byte[n]; try (InputStream s = fluxo(pos, n)) { Instalador.cheio(s, b); } return b; }
        /** AES em modo contador, a partir do bloco em que o trecho comeca (sempre alinhado em 16). */
        private InputStream fluxo(long pos, long n) throws IOException {
            byte[] v = iv.clone(); long soma = pos / 16; for (int i = 15; i >= 0 && soma != 0; i--) { soma += v[i] & 255; v[i] = (byte) soma; soma >>>= 8; }
            try { Cipher x = Cipher.getInstance("AES/CTR/NoPadding"); x.init(Cipher.DECRYPT_MODE, new SecretKeySpec(chave, "AES"), new IvParameterSpec(v)); return new javax.crypto.CipherInputStream(new Trecho(c, new long[] { dados + pos }, new long[] { n }), x); }
            catch (GeneralSecurityException e) { throw new IOException(e); }
        }
        @Override InputStream abre(Item i) throws IOException { return fluxo(((No) i).pos, i.tam); }
    }
}
