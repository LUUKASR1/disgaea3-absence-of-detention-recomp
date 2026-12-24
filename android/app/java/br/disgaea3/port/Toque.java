package br.disgaea3.port;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Typeface;
import android.hardware.input.InputManager;
import android.os.Build;
import android.view.DisplayCutout;
import android.view.HapticFeedbackConstants;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.RelativeLayout;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Os botoes na tela. Cada um e uma View propria sobre a imagem do jogo: assim o Android separa os dedos, e o que cai fora deles
 * continua chegando a SDL como o toque da tela do Vita. O estado vai para nativo/d3_toque.c.
 */
final class Toque implements InputManager.InputDeviceListener {
    // a ordem PBA_* de runtime/ui/padbind.h; MENU e o de d3_toque.c
    static final int XIS = 0, O = 1, QUAD = 2, TRI = 3, L = 4, R = 5, START = 6, SELECT = 7, CIMA = 8, BAIXO = 9, ESQ = 10, DIR = 11, MENU = 16;
    static final int CRUZ = 100, CAMERA = 101;

    static native void estado(int botoes, int eixos);
    private static volatile Toque vivo;
    /** Chamado pelo d3_toque.c quando o menu do port abre ou fecha. */
    static void menu(boolean aberto) { Toque t = vivo; if (t != null) t.tela.post(() -> { t.menuAberto = aberto; t.mostra(); }); }

    private final ViewGroup tela; private final InputManager im; private final boolean sempre; private final float escala;
    private final List<Controle> cs = new ArrayList<>(); private boolean menuAberto; private int botoes, camX, camY;

    /** null quando a opcao do launcher e Nunca. */
    static Toque liga(Context c, ViewGroup tela, Map<String, String> ini) {
        String m = ini.get("touch_buttons"); if ("never".equals(m)) return null;
        String t = ini.get("touch_size"); return new Toque(c, tela, "always".equals(m), "s".equals(t) ? 0.82f : "l".equals(t) ? 1.2f : 1f);
    }

    private Toque(Context c, ViewGroup tela, boolean sempre, float escala) {
        this.tela = tela; this.sempre = sempre; this.escala = escala; vivo = this;
        for (int t : new int[] { CRUZ, CAMERA, XIS, O, QUAD, TRI, L, R, SELECT, START, MENU }) { Controle k = new Controle(c, t); cs.add(k); tela.addView(k, new RelativeLayout.LayoutParams(1, 1)); }
        tela.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> { if (r - l != or - ol || b - t != ob - ot) tela.post(this::arruma); });
        im = (InputManager) c.getSystemService(Context.INPUT_SERVICE); im.registerInputDeviceListener(this, null); arruma(); mostra();
    }
    void fecha() { im.unregisterInputDeviceListener(this); if (vivo == this) vivo = null; }

    @Override public void onInputDeviceAdded(int id) { mostra(); }
    @Override public void onInputDeviceRemoved(int id) { mostra(); }
    @Override public void onInputDeviceChanged(int id) { mostra(); }

    /** Um controle de verdade: com botoes e com direcional ou analogico (ha sensores e teclas do aparelho que se dizem controle). */
    static boolean temControle() {
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id); if (d == null || d.isVirtual() || !d.supportsSource(InputDevice.SOURCE_GAMEPAD) && !d.supportsSource(InputDevice.SOURCE_JOYSTICK)) continue;
            boolean[] k = d.hasKeys(KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_DPAD_UP); if (k[0] && (k[1] || d.getMotionRange(MotionEvent.AXIS_X) != null)) return true;
        }
        return false;
    }

    private void mostra() {
        boolean v = sempre || !temControle();
        for (Controle k : cs) { boolean q = v && (!menuAberto || k.tipo == MENU); if (!q) k.solta(); k.setVisibility(q ? View.VISIBLE : View.GONE); }
        if (v) envia();   // o primeiro envio liga o controle virtual; sem botoes na tela ele nem existe
    }
    void soltaTudo() { for (Controle k : cs) k.solta(); }

    private void envia() { estado(botoes, (camX & 255) << 16 | (camY & 255) << 24); }   // o analogico esquerdo fica parado: no jogo, o direcional anda igual e a tela fica mais livre
    private void aperta(int mascara, int valor) { int b = botoes & ~mascara | valor; if (b != botoes) { botoes = b; envia(); } }
    private void camera(int x, int y) { if (camX != x || camY != y) { camX = x; camY = y; envia(); } }

    /** Direcional e acao embaixo, com a camera ao lado, L/R logo acima deles, e os pequenos no alto. d: o diametro de um botao de acao, uns 10 mm. */
    private void arruma() {
        int w = tela.getWidth(), h = tela.getHeight(); if (w < 2 || h < 2) return;
        float dens = tela.getResources().getDisplayMetrics().density, d = Math.min(0.145f * h, 74 * dens) * escala, m = 0.22f * d, e = m, r = m;
        if (Build.VERSION.SDK_INT >= 28 && tela.getRootWindowInsets() != null) { DisplayCutout c = tela.getRootWindowInsets().getDisplayCutout(); if (c != null) { e += c.getSafeInsetLeft(); r += c.getSafeInsetRight(); } }
        float cy = h - m - 1.42f * d, ex = e + 1.42f * d, dx = w - r - 1.42f * d;
        for (Controle k : cs) switch (k.tipo) {
            case CRUZ: k.poe(ex, cy, 2.84f * d, 2.84f * d); break;
            case CAMERA: k.poe(dx - 2.35f * d, h - m - 0.7f * d, 1.4f * d, 1.4f * d); break;
            case XIS: k.poe(dx, cy + 0.92f * d, d, d); break;
            case TRI: k.poe(dx, cy - 0.92f * d, d, d); break;
            case QUAD: k.poe(dx - 0.92f * d, cy, d, d); break;
            case O: k.poe(dx + 0.92f * d, cy, d, d); break;
            case L: k.poe(e + 0.8f * d, cy - 2.0f * d, 1.6f * d, 0.72f * d); break;
            case R: k.poe(w - r - 0.8f * d, cy - 2.0f * d, 1.6f * d, 0.72f * d); break;
            case SELECT: k.poe(e + 0.62f * d, cy - 2.75f * d, 1.24f * d, 0.5f * d); break;
            case START: k.poe(w - r - 0.62f * d, cy - 2.75f * d, 1.24f * d, 0.5f * d); break;
            case MENU: k.poe(w / 2f, 0.32f * d, 0.8f * d, 0.5f * d); break;
        }
    }

    private final class Controle extends View {
        final int tipo; private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG); private final Path f = new Path();
        private int dedo = -1; private float px, py;   // px, py: o deslocamento do analogico da camera, -1..1

        Controle(Context c, int tipo) { super(c); this.tipo = tipo; setFocusable(false); }

        void poe(float cx, float cy, float w, float h) {
            RelativeLayout.LayoutParams l = new RelativeLayout.LayoutParams(Math.round(w), Math.round(h)); l.leftMargin = Math.round(cx - w / 2); l.topMargin = Math.round(cy - h / 2); setLayoutParams(l);
        }

        @Override public boolean onTouchEvent(MotionEvent e) {
            int a = e.getActionMasked();
            if (a == MotionEvent.ACTION_DOWN) {
                float x = 2 * e.getX() / getWidth() - 1, y = 2 * e.getY() / getHeight() - 1;
                if (x * x + y * y > (tipo >= CRUZ || tipo <= TRI ? 1.1f : 2f)) return false;   // no canto, fora do circulo: e do jogo
                dedo = e.getPointerId(0); performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY); move(e.getX(), e.getY()); invalidate(); return true;
            }
            if (dedo < 0) return true;
            if (a == MotionEvent.ACTION_UP || a == MotionEvent.ACTION_CANCEL || a == MotionEvent.ACTION_POINTER_UP && e.getPointerId(e.getActionIndex()) == dedo) solta();
            else if (a == MotionEvent.ACTION_MOVE) { int i = e.findPointerIndex(dedo); if (i >= 0) move(e.getX(i), e.getY(i)); }
            return true;
        }

        private void move(float ex, float ey) {
            if (tipo < CRUZ) { aperta(1 << tipo, 1 << tipo); return; }
            float x = 2 * ex / getWidth() - 1, y = 2 * ey / getHeight() - 1, m = (float) Math.hypot(x, y);
            if (tipo == CRUZ) {   // retas em 60 graus e diagonais em 30: no tabuleiro, um dedo torto ainda anda reto
                int b = 0; if (m > 0.2f) { float ax = Math.abs(x) / m, ay = Math.abs(y) / m; if (ax > 0.5f + 1e-3f && ay < 0.866f) b |= x > 0 ? 1 << DIR : 1 << ESQ; if (ay > 0.5f + 1e-3f && ax < 0.866f) b |= y > 0 ? 1 << BAIXO : 1 << CIMA; }
                int antes = botoes; aperta(15 << CIMA, b); if (botoes != antes) invalidate(); return;
            }
            float k = m > 0.72f ? 1 / m : 1 / 0.72f; px = m < 0.12f ? 0 : x * k; py = m < 0.12f ? 0 : y * k; camera(Math.round(px * 127), Math.round(py * 127)); invalidate();
        }

        void solta() {
            if (dedo < 0) return; dedo = -1; px = py = 0;
            if (tipo < CRUZ) aperta(1 << tipo, 0); else if (tipo == CRUZ) aperta(15 << CIMA, 0); else camera(0, 0);
            invalidate();
        }

        private void cor(int c, int alfa, boolean cheio, float traco) { p.setColor(c); p.setAlpha(alfa); p.setStyle(cheio ? Paint.Style.FILL : Paint.Style.STROKE); p.setStrokeWidth(traco); }

        @Override protected void onDraw(Canvas g) {
            float w = getWidth(), h = getHeight(), cx = w / 2, cy = h / 2; boolean on = dedo >= 0; int fundo = on ? 150 : 45, linha = on ? 255 : 110;   // em repouso, bem transparentes: o texto do jogo atras deles precisa ser lido
            if (tipo == CRUZ) {
                float b = w * 0.17f, l = w * 0.47f, r = w * 0.05f; f.reset(); f.addRoundRect(cx - l, cy - b, cx + l, cy + b, r, r, Path.Direction.CW); Path v = new Path(); v.addRoundRect(cx - b, cy - l, cx + b, cy + l, r, r, Path.Direction.CW); f.op(v, Path.Op.UNION);
                cor(0xff0d0a18, 45, true, 0); g.drawPath(f, p); cor(Color.WHITE, 110, false, w * 0.012f); g.drawPath(f, p);
                for (int i = 0; i < 4; i++) {   // cima, direita, baixo, esquerda
                    boolean s = (botoes >> new int[] { CIMA, DIR, BAIXO, ESQ }[i] & 1) != 0; g.save(); g.rotate(90 * i, cx, cy); f.reset(); f.moveTo(cx, cy - w * 0.39f); f.lineTo(cx - w * 0.075f, cy - w * 0.27f); f.lineTo(cx + w * 0.075f, cy - w * 0.27f); f.close();
                    cor(s ? LauncherActivity.OURO : Color.WHITE, s ? 255 : 110, true, 0); g.drawPath(f, p); g.restore();
                }
                return;
            }
            if (tipo > CRUZ) {
                float r = w * 0.47f, t = w * 0.24f; cor(0xff0d0a18, 45, true, 0); g.drawCircle(cx, cy, r, p); cor(Color.WHITE, linha, false, w * 0.02f); g.drawCircle(cx, cy, r, p);
                cor(on ? LauncherActivity.OURO : Color.WHITE, on ? 200 : 75, true, 0); g.drawCircle(cx + px * (r - t), cy + py * (r - t), t, p); return;
            }
            float t = Math.min(w, h) * 0.035f;
            if (tipo <= TRI) {
                int c = new int[] { 0xff7dbbff, 0xffff7a7a, 0xffff9ad5, 0xff7fe3b0 }[tipo]; float r = w * 0.46f, s = w * 0.19f;
                cor(on ? c : 0xff0d0a18, fundo, true, 0); g.drawCircle(cx, cy, r, p); cor(Color.WHITE, linha, false, t); g.drawCircle(cx, cy, r, p);
                cor(on ? Color.WHITE : c, on ? 255 : 170, false, w * 0.055f); p.setStrokeCap(Paint.Cap.ROUND); p.setStrokeJoin(Paint.Join.ROUND);
                if (tipo == XIS) { g.drawLine(cx - s, cy - s, cx + s, cy + s, p); g.drawLine(cx - s, cy + s, cx + s, cy - s, p); }
                else if (tipo == O) g.drawCircle(cx, cy, s * 1.1f, p);
                else if (tipo == QUAD) g.drawRect(cx - s, cy - s, cx + s, cy + s, p);
                else { f.reset(); f.moveTo(cx, cy - s * 1.25f); f.lineTo(cx - s * 1.15f, cy + s * 0.8f); f.lineTo(cx + s * 1.15f, cy + s * 0.8f); f.close(); g.drawPath(f, p); }
                return;
            }
            float b = h * 0.06f, r = h * 0.3f; cor(on ? LauncherActivity.OURO : 0xff0d0a18, fundo, true, 0); g.drawRoundRect(b, b, w - b, h - b, r, r, p); cor(Color.WHITE, linha, false, t); g.drawRoundRect(b, b, w - b, h - b, r, r, p);
            if (tipo == MENU) { cor(Color.WHITE, on ? 255 : 150, true, 0); for (int i = -1; i < 2; i++) g.drawRect(cx - w * 0.2f, cy + i * h * 0.19f - h * 0.035f, cx + w * 0.2f, cy + i * h * 0.19f + h * 0.035f, p); return; }
            String s = tipo == L ? "L" : tipo == R ? "R" : tipo == START ? "START" : "SELECT"; cor(Color.WHITE, on ? 255 : 150, true, 0); p.setTypeface(Typeface.DEFAULT_BOLD); p.setTextAlign(Paint.Align.CENTER); p.setTextSize(h * (s.length() > 1 ? 0.42f : 0.55f));
            g.drawText(s, cx, cy - (p.ascent() + p.descent()) / 2, p);
        }
    }
}
