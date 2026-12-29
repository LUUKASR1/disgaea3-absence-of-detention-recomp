package br.disgaea3.port;

import android.content.ContentResolver;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.zip.Inflater;
import java.util.zip.InflaterInputStream;

/** De onde vem o jogo: uma ISO, um ZIP/VPK ou uma pasta. Lista os arquivos e abre cada um, sem extrair nada antes. */
abstract class Fonte {
    static class Item { String nome; long tam; }

    final List<Item> itens = new ArrayList<>();
    abstract InputStream abre(Item i) throws IOException;

    /** Pelo conteudo, nao pela extensao: null quando nao e ISO, ZIP nem PKG. */
    static Fonte de(FileChannel c) throws IOException {
        long n = c.size();
        if (n > 17 * 2048) { byte[] b = le(c, 16 * 2048 + 1, 5); if (new String(b, StandardCharsets.US_ASCII).equals("CD001")) return new Iso(c); }
        if (n > 22) { byte[] b = le(c, 0, 4); if (b[0] == 'P' && b[1] == 'K' && (b[2] == 3 || b[2] == 5)) return new Zip(c); if (b[0] == 0x7f && b[1] == 'P' && b[2] == 'K' && b[3] == 'G') return new Cofre.Pkg(c); }
        return null;
    }

    static byte[] le(FileChannel c, long pos, int n) throws IOException {
        ByteBuffer b = ByteBuffer.allocate(n);
        while (b.hasRemaining()) { int r = c.read(b, pos + b.position()); if (r <= 0) throw new EOFException("arquivo cortado"); }
        return b.array();
    }
    static ByteBuffer bb(byte[] b) { return ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN); }

    /** Um ou mais trechos do arquivo, lidos em sequencia (uma ISO pode dividir um arquivo grande em extensoes). */
    static class Trecho extends InputStream {
        final FileChannel c; final long[] pos, tam; int i; long feito;
        Trecho(FileChannel c, long[] pos, long[] tam) { this.c = c; this.pos = pos; this.tam = tam; }
        @Override public int read() throws IOException { byte[] b = new byte[1]; return read(b, 0, 1) < 0 ? -1 : b[0] & 255; }
        @Override public int read(byte[] b, int o, int n) throws IOException {
            if (n == 0) return 0;
            while (i < pos.length && feito >= tam[i]) { i++; feito = 0; }
            if (i >= pos.length) return -1;
            int r = c.read(ByteBuffer.wrap(b, o, (int) Math.min(n, tam[i] - feito)), pos[i] + feito);
            if (r <= 0) throw new EOFException("arquivo cortado");
            feito += r; return r;
        }
    }

    /** ISO 9660, com os nomes longos do Joliet ou do Rock Ridge quando existem. */
    static class Iso extends Fonte {
        static class No extends Item { final List<long[]> ext = new ArrayList<>(); }
        final FileChannel c; boolean joliet;
        Iso(FileChannel c) throws IOException {
            this.c = c; long raiz = -1, n = 0;
            for (int s = 16; s < 48; s++) {
                byte[] v = le(c, s * 2048L, 2048); int tipo = v[0] & 255; if (tipo == 255 || v[1] != 'C') break;
                boolean j = tipo == 2 && v[88] == '%' && v[89] == '/' && (v[90] == '@' || v[90] == 'C' || v[90] == 'E');
                if (tipo == 1 && raiz < 0 || j) { ByteBuffer b = bb(v); raiz = b.getInt(156 + 2) & 0xffffffffL; n = b.getInt(156 + 10) & 0xffffffffL; joliet = j; if (j) break; }
            }
            if (raiz < 0) throw new IOException("ISO sem indice");
            pasta(raiz, n, "", new HashSet<Long>());
        }
        void pasta(long setor, long n, String base, Set<Long> vistas) throws IOException {
            if (!vistas.add(setor) || n > (64 << 20)) return;
            byte[] d = le(c, setor * 2048, (int) n); ByteBuffer b = bb(d); No aberto = null;
            for (int p = 0; p < d.length; ) {
                int l = d[p] & 255;
                if (l == 0) { p = (p / 2048 + 1) * 2048; continue; }   // o resto do setor e vazio
                if (l < 34 || p + l > d.length) break;
                int nl = d[p + 32] & 255, fl = d[p + 25]; long s = (b.getInt(p + 2) & 0xffffffffL) + (d[p + 1] & 255), t = b.getInt(p + 10) & 0xffffffffL;
                if (!(nl == 1 && (d[p + 33] == 0 || d[p + 33] == 1))) {
                    String nome = joliet ? new String(d, p + 33, nl, StandardCharsets.UTF_16BE) : new String(d, p + 33, nl, StandardCharsets.ISO_8859_1);
                    if (!joliet) { String r = rockRidge(d, p + 33 + nl + (nl % 2 == 0 ? 1 : 0), p + l); if (r != null) nome = r; }
                    int v = nome.lastIndexOf(';'); if (v > 0) nome = nome.substring(0, v);
                    if (nome.endsWith(".")) nome = nome.substring(0, nome.length() - 1);
                    if ((fl & 2) != 0) pasta(s, t, base + nome + "/", vistas);
                    else {
                        if (aberto == null) { aberto = new No(); aberto.nome = base + nome; }
                        aberto.ext.add(new long[] { s * 2048, t }); aberto.tam += t;
                        if ((fl & 0x80) == 0) { itens.add(aberto); aberto = null; }
                    }
                }
                p += l;
            }
        }
        static String rockRidge(byte[] d, int p, int fim) {
            StringBuilder r = null;
            while (p + 4 <= fim) {
                int l = d[p + 2] & 255; if (l < 4 || p + l > fim) break;
                if (d[p] == 'N' && d[p + 1] == 'M' && l > 5) { if (r == null) r = new StringBuilder(); r.append(new String(d, p + 5, l - 5, StandardCharsets.UTF_8)); }
                p += l;
            }
            return r == null ? null : r.toString();
        }
        @Override InputStream abre(Item i) {
            List<long[]> e = ((No) i).ext; long[] p = new long[e.size()], t = new long[e.size()];
            for (int k = 0; k < p.length; k++) { p[k] = e.get(k)[0]; t[k] = e.get(k)[1]; }
            return new Trecho(c, p, t);
        }
    }

    /** ZIP / VPK pelo indice do fim do arquivo (ZIP64 tambem), para poder conferir tudo antes de copiar. */
    static class Zip extends Fonte {
        static class No extends Item { long pos, comp; int metodo, flags; }
        final FileChannel c;
        Zip(FileChannel c) throws IOException {
            this.c = c; int n = (int) Math.min(c.size(), 65557); long ini = c.size() - n; byte[] f = le(c, ini, n); ByteBuffer b = bb(f); int e = n - 22;
            while (e >= 0 && b.getInt(e) != 0x06054b50) e--;
            if (e < 0) throw new IOException("ZIP incompleto");
            long tam = b.getInt(e + 12) & 0xffffffffL, pos = b.getInt(e + 16) & 0xffffffffL;
            if (e >= 20 && b.getInt(e - 20) == 0x07064b50) { ByteBuffer z = bb(le(c, b.getLong(e - 20 + 8), 56)); tam = z.getLong(40); pos = z.getLong(48); }
            if (tam > (256 << 20)) throw new IOException("ZIP invalido");
            byte[] d = le(c, pos, (int) tam); b = bb(d);
            for (int p = 0; p + 46 <= d.length && b.getInt(p) == 0x02014b50; ) {
                int nl = b.getShort(p + 28) & 0xffff, xl = b.getShort(p + 30) & 0xffff, cl = b.getShort(p + 32) & 0xffff; No i = new No();
                i.flags = b.getShort(p + 8); i.metodo = b.getShort(p + 10); i.comp = b.getInt(p + 20) & 0xffffffffL; i.tam = b.getInt(p + 24) & 0xffffffffL; i.pos = b.getInt(p + 42) & 0xffffffffL;
                i.nome = new String(d, p + 46, nl, StandardCharsets.UTF_8).replace('\\', '/');
                for (int x = p + 46 + nl, fim = x + xl; x + 4 <= fim; ) {
                    int id = b.getShort(x) & 0xffff, l = b.getShort(x + 2) & 0xffff, q = x + 4;
                    if (id == 1) { if (i.tam == 0xffffffffL) { i.tam = b.getLong(q); q += 8; } if (i.comp == 0xffffffffL) { i.comp = b.getLong(q); q += 8; } if (i.pos == 0xffffffffL) i.pos = b.getLong(q); }
                    x += 4 + l;
                }
                if (!i.nome.endsWith("/")) itens.add(i);
                p += 46 + nl + xl + cl;
            }
        }
        @Override InputStream abre(Item it) throws IOException {
            No i = (No) it; if ((i.flags & 1) != 0) throw new IOException("ZIP com senha");
            if (i.metodo != 0 && i.metodo != 8) throw new IOException("compressao nao suportada: " + i.metodo);
            ByteBuffer h = bb(le(c, i.pos, 30)); long p = i.pos + 30 + (h.getShort(26) & 0xffff) + (h.getShort(28) & 0xffff);
            InputStream t = new Trecho(c, new long[] { p }, new long[] { i.comp });
            return i.metodo == 0 ? t : new InflaterInputStream(t, new Inflater(true), 1 << 16);
        }
    }

    /** Uma pasta escolhida no seletor do Android. */
    static class Pasta extends Fonte {
        static class No extends Item { Uri uri; }
        final ContentResolver r;
        Pasta(ContentResolver r, Uri arvore) throws IOException { this.r = r; anda(arvore, DocumentsContract.getTreeDocumentId(arvore), "", 0); }
        void anda(Uri arvore, String id, String base, int nivel) throws IOException {
            if (nivel > 12) return;
            String[] col = { DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE, DocumentsContract.Document.COLUMN_SIZE };
            List<String[]> pastas = new ArrayList<>();
            try (Cursor q = r.query(DocumentsContract.buildChildDocumentsUriUsingTree(arvore, id), col, null, null, null)) {
                while (q != null && q.moveToNext()) {
                    if (DocumentsContract.Document.MIME_TYPE_DIR.equals(q.getString(2))) { pastas.add(new String[] { q.getString(0), q.getString(1) }); continue; }
                    No i = new No(); i.nome = base + q.getString(1); i.tam = q.getLong(3); i.uri = DocumentsContract.buildDocumentUriUsingTree(arvore, q.getString(0)); itens.add(i);
                }
            }
            for (String[] p : pastas) anda(arvore, p[0], base + p[1] + "/", nivel + 1);
        }
        @Override InputStream abre(Item i) throws IOException { return r.openInputStream(((No) i).uri); }
    }
}
