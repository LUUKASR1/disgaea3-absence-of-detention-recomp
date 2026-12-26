/* Os botoes que o jogo mostra na tela, conforme o aparelho: PlayStation (a folha do jogo, como veio), Xbox, Switch ou as teclas.
 * O jogo desenha todos de uma textura so de 256x256; texpack.c entrega a dele, ou a do pack HD, e aqui so os botoes sao
 * redesenhados, em qualquer tamanho. As letras sao tracos desta tabela: x de 0 a 4, y de 0 a 6, e | levanta a caneta. */
#include "d3_botoes.h"
#include <math.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>

static const char *const TR[] = { "A0620 46|1434", "B0600304142330333444536 06", "C4130100105163645", "D0020424426 0600", "E40000646|0333", "F400006|0333", "G413010010516364543 23", "H0006|4046|0343",
	"I2026|1030|1636", "J4045361605", "K0006|400346", "L000646", "M0600234046", "N06004640", "O103041453616050110", "P060030414233 03", "Q103041453616050110|2446", "R060030414233 03|2346",
	"S413010010213334445361605", "T0040|2026", "U000516364540", "V002640", "W0016233640", "X0046|4006", "Y002340|2326", "Z00400646", "0103041453616050110", "111 2026|1636", "201103041420646",
	"300402333444536 1605", "436300444", "540000232434536 06", "640200205163645443303", "7004016", "8103041423313020110|130405163645443 3", "943130201103041442606",
	"^2026|022042", "v2026|042644", "<0343|200326", ">0343|204326", "_03054543", "~414404|220426", "-1333", "+1434|2325", ",2516", ".2526", "=1232|1434", "/4006", ";2526|2223", "[30101636", "]10303616", "'2022" };

typedef struct { uint8_t *p; int w; float s; } Tela;
static void ponto(Tela *t, int x, int y, float a, uint32_t cor) {
	if (a <= 0 || x < 0 || y < 0 || x >= t->w || y >= t->w) return;
	if (a > 1) a = 1;
	uint8_t *d = t->p + 4 * ((size_t)y * t->w + x); const float da = d[3] / 255.0f, o = a + da * (1 - a);
	for (int i = 0; i < 3; i++) d[i] = (uint8_t)((((cor >> (16 - 8 * i)) & 255) * a + d[i] * da * (1 - a)) / o + 0.5f);
	d[3] = (uint8_t)(o * 255 + 0.5f);
}
static void apaga(Tela *t, float x, float y, float w, float h) {
	for (int b = (int)(y * t->s); b < (int)((y + h) * t->s) && b < t->w; b++) for (int a = (int)(x * t->s); a < (int)((x + w) * t->s) && a < t->w; a++) memset(t->p + 4 * ((size_t)b * t->w + a), 0, 4);
}
static uint32_t mistura(uint32_t a, uint32_t b, float k) { uint32_t r = 0; for (int i = 0; i < 24; i += 8) r |= (uint32_t)(((a >> i) & 255) * (1 - k) + ((b >> i) & 255) * k + 0.5f) << i; return r; }
/* retangulo de cantos redondos, na medida da folha (256); de cima para baixo vai de c0 a c1 */
static void caixa(Tela *t, float x, float y, float w, float h, float r, uint32_t c0, uint32_t c1) {
	const float s = t->s, cx = (x + w / 2) * s, cy = (y + h / 2) * s, hw = (w / 2 - r) * s, hh = (h / 2 - r) * s;
	for (int b = (int)(y * s) - 1; b <= (int)((y + h) * s) + 1; b++) for (int a = (int)(x * s) - 1; a <= (int)((x + w) * s) + 1; a++) {
		const float dx = fmaxf(fabsf(a + 0.5f - cx) - hw, 0), dy = fmaxf(fabsf(b + 0.5f - cy) - hh, 0), k = (b + 0.5f - y * s) / (h * s);
		ponto(t, a, b, r * s - sqrtf(dx * dx + dy * dy) + 0.5f, mistura(c0, c1, k < 0 ? 0 : k > 1 ? 1 : k));
	}
}
static const char *traco(char c) { for (size_t i = 0; i < sizeof TR / sizeof *TR; i++) if (TR[i][0] == c) return TR[i] + 1; return 0; }
/* a menor distancia ate os tracos da letra, em unidades da grade */
static float perto(const char *g, float x, float y) {
	float m = 99, ax = -1, ay = 0;
	for (; *g; g++) {
		if (*g == ' ') continue;
		if (*g == '|') { ax = -1; continue; }
		const float bx = (float)(g[0] - '0'), by = (float)(g[1] - '0'); g++;
		if (ax >= 0) { const float vx = bx - ax, vy = by - ay; float k = ((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy); k = k < 0 ? 0 : k > 1 ? 1 : k; m = fminf(m, hypotf(x - ax - vx * k, y - ay - vy * k)); }
		ax = bx; ay = by;
	}
	return m;
}
/* o texto no meio de (x, y, w, h), com altura alt no maximo */
static void letras(Tela *t, const char *s, float x, float y, float w, float h, float alt, uint32_t cor, float grosso) {
	const int n = (int)strlen(s); if (!n) return;
	float u = alt / 6; const float larg = n * 5.6f - 1.6f; if (larg * u > w) u = w / larg;
	const float ux = u, uy = fmaxf(u, alt / 6 * 0.8f), x0 = x + (w - larg * ux) / 2, y0 = y + (h - 6 * uy) / 2, k = t->s;
	for (int i = 0; i < n; i++) {
		const char *g = traco(s[i]); if (!g) continue;
		const float gx = x0 + i * 5.6f * ux;
		for (int b = (int)((y0 - uy) * k); b <= (int)((y0 + 7 * uy) * k); b++) for (int a = (int)((gx - ux) * k); a <= (int)((gx + 5 * ux) * k); a++)
			ponto(t, a, b, (grosso - perto(g, ((a + 0.5f) / k - gx) / ux, ((b + 0.5f) / k - y0) / uy)) * ux * k + 0.5f, cor);
	}
}
enum { TINTA = 0x181626, ALTO = 0x5C5C68, FUNDO = 0x2C2C36, CLARO = 0xF0EEF6 };
static void disco(Tela *t, float cx, float cy, const char *s, uint32_t cor) {
	caixa(t, cx - 12, cy - 11.5f, 24, 23, 11.4f, TINTA, TINTA); caixa(t, cx - 10.5f, cy - 10, 21, 20, 9.9f, cor, mistura(cor, 0, 0.25f)); caixa(t, cx - 9.3f, cy - 8.8f, 18.6f, 17.6f, 8.7f, ALTO, FUNDO);
	letras(t, s, cx - 6, cy - 6, 12, 12, 10.5f, cor, 0.62f);
}
static void ombro(Tela *t, float x, float y, float w, float h, const char *s) {
	caixa(t, x, y, w, h, 4, TINTA, TINTA); caixa(t, x + 1.5f, y + 1.5f, w - 3, h - 3, 3, ALTO, FUNDO); letras(t, s, x + 4, y, w - 8, h, 10, CLARO, 0.62f);
}
static void tecla(Tela *t, float x, float y, float w, float h, const char *s) {
	caixa(t, x, y, w, h, 4, TINTA, TINTA); caixa(t, x + 1.3f, y + 1.3f, w - 2.6f, h - 2.6f, 3, 0xB0ACC0, 0x807C92); caixa(t, x + 2.6f, y + 1.8f, w - 5.2f, h - 6.4f, 2.4f, 0xFCFBFF, 0xDEDBEA);
	letras(t, s, x + 4, y + 1.8f, w - 8, h - 6.4f, 11, 0x282242, 0.62f);
}

static pthread_mutex_t tranca = PTHREAD_MUTEX_INITIALIZER;
static int modo; static char nome[D3B_N][12]; static atomic_int rev;
void d3_botoes_poe(int m, const char *const *teclas) {      /* da janela: o aparelho em uso e o nome das teclas */
	static int conta; pthread_mutex_lock(&tranca);
	int mudou = m != modo; modo = m;
	for (int i = 0; i < D3B_N; i++) if (strcmp(nome[i], teclas[i])) { strncpy(nome[i], teclas[i], sizeof nome[i] - 1); if (m == D3B_TECLAS) mudou = 1; }
	if (mudou) atomic_store(&rev, m == D3B_PS ? 0 : 1 + conta++ % 62);
	pthread_mutex_unlock(&tranca);
}
int d3_botoes_rev(void) { return atomic_load(&rev); }        /* 0: a folha do jogo; muda a cada desenho diferente */
int d3_botoes_modo(void) { return __atomic_load_n(&modo, __ATOMIC_RELAXED); }
void d3_botoes_desenha(uint8_t *rgba, int lado) {
	Tela t = { rgba, lado, lado / 256.0f }; char k[D3B_N][12]; pthread_mutex_lock(&tranca); const int m = modo; memcpy(k, nome, sizeof k); pthread_mutex_unlock(&tranca);
	if (m == D3B_PS) return;
	apaga(&t, 3, 0, 124, 23.5f); apaga(&t, 0, 26, 127, 21); apaga(&t, 106, 104, 28, 15.5f);
	if (m == D3B_TECLAS) {
		static const float X[4] = { 112, 80, 16, 48 }; for (int i = 0; i < 4; i++) tecla(&t, X[i] - 13, 0.5f, 26, 22.5f, k[i]);
		tecla(&t, 2, 26.5f, 29, 20, k[D3B_R]); tecla(&t, 34, 26.5f, 29, 20, k[D3B_L]); tecla(&t, 70, 26.5f, 54, 20, k[D3B_SELECT]);
		tecla(&t, 107, 101, 26, 19, k[D3B_TRI]);
		return;
	}
	static const char *const L[2][4] = { { "A", "B", "X", "Y" }, { "B", "A", "Y", "X" } }; static const uint32_t C[2][4] = { { 0x7AD660, 0xF46258, 0x5CAAFA, 0xFACE48 }, { CLARO, CLARO, CLARO, CLARO } };
	const int f = m == D3B_SWITCH; static const float X[4] = { 112, 80, 16, 48 };
	for (int i = 0; i < 4; i++) disco(&t, X[i], 11.5f, L[f][i], C[f][i]);
	ombro(&t, 2, 27, 29, 19, f ? "R" : "RB"); ombro(&t, 34, 27, 29, 19, f ? "L" : "LB"); ombro(&t, 69, 27, 56, 18, f ? "-" : "VIEW");
	{ Tela u = t; disco(&u, 120, 113.5f, L[f][3], C[f][3]); }
}
