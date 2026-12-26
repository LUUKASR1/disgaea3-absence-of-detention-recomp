/* Mouse de verdade nos menus do Disgaea 3 (PCSB00098, EU 1.01).
 *
 * O jogo so entende o controle. As funcoes de janela, texto e maozinha dele (d3_ui.c) dizem onde cada coisa esta no quadro;
 * aqui o caminho da maozinha ate a linha sob o ponteiro vira toques do direcional, conferidos no quadro seguinte.
 *   esquerdo  confirma a linha apontada; numa dica de botao ("□ Padrao") aperta esse botao; no mapa (d3_mapa.c) leva o cursor ate a
 *             casa ou o personagem e, onde ele ja esta, confirma; na base anda ate la, e conversa; sem menu nem mapa, confirma
 *   direito   volta; arrastando, gira a camera      meio  triangulo; arrastando, tambem gira      laterais  quadrado e start
 *   roda      anda na lista; no mapa aproxima e afasta; sem um nem outro, L e R
 * Com o mouse em uso so o ponteiro aparece: a maozinha volta com o teclado, o controle ou a roda. */
#include "d3_ui.h"
#include "d3_mapa.h"
#include <stdatomic.h>

enum { NJ = 48, NT = 320 };
typedef struct { int x, y, w, h, ordem; } Jan;
typedef struct { int x, y, x1; struct { int x; uint32_t bt; } dica[4]; int nd; } Txt;
typedef struct { Jan j[NJ]; Txt t[NT]; int nj, nt, mao, mx, my, mordem, ordem, opcoes, alvo; } Cena;
static Cena montando, cena;
int d3_mouse_opcoes;

/* da janela do Nativ para a thread do jogo */
static pthread_mutex_t trava = PTHREAD_MUTEX_INITIALIZER;
static struct { int x, y, mexeu, clique, volta, meio, lado1, lado2, roda, dir, arrasto, dx, esq; } ev;
static atomic_int usando, dedo_solto;

static int opcao(int id) { return __atomic_load_n(&d3op_valor[id], __ATOMIC_RELAXED); }

extern int (*pack_mouse)(int tipo, int x, int y, int b);   /* ui/window.c: -1 quer o mouse? 0 move, 1 aperta, 2 solta, 3 roda */
static int evento(int tipo, int x, int y, int b) {
	static int ax, px, py;
	if (!opcao(OP_MOUSE)) return 0;
	if (tipo < 0) return 1;
	pthread_mutex_lock(&trava);
	if (tipo == 3) { ev.roda += b; atomic_store(&dedo_solto, 1); }
	else {
		static int ja; if (tipo == 0 && ja++ && (abs(x - ev.x) > 1 || abs(y - ev.y) > 1)) { ev.mexeu = 1; atomic_store(&dedo_solto, 0); atomic_store(&usando, 1); }
		if (tipo == 1) { atomic_store(&dedo_solto, 0); atomic_store(&usando, 1); }
		ev.x = x; ev.y = y;
		if (tipo == 1 && b == 1) { ev.clique++; ev.esq = 1; }
		if (tipo == 2 && b == 1) ev.esq = 0;
		if (tipo == 1 && (b == 3 || b == 2)) { ev.dir = b; ev.arrasto = 0; ax = px = x; py = y; }
		if (tipo == 0 && ev.dir) { if (abs(x - px) + abs(y - py) > 8) ev.arrasto = 1; if (ev.arrasto) ev.dx += x - ax; ax = x; }
		if (tipo == 2 && b == ev.dir) { if (!ev.arrasto) { if (b == 3) ev.volta++; else ev.meio++; } ev.dir = ev.arrasto = 0; }
		if (tipo == 1 && b == 4) ev.lado1++;
		if (tipo == 1 && b == 5) ev.lado2++;
	}
	pthread_mutex_unlock(&trava);
	return 1;
}
__attribute__((constructor)) static void liga(void) { pack_mouse = evento; }

float d3_mouse_giro(void) {
	pthread_mutex_lock(&trava); const int dx = ev.dx; ev.dx = 0; pthread_mutex_unlock(&trava);
	return opcao(OP_CAMERA) ? (float)dx * 0.0042f * (float)opcao(OP_SENS) / 10.0f : 0;
}

/* ---- o que o jogo desenha neste quadro */
void d3_mouse_janela(int x, int y, int w, int h) { Cena *s = &montando; if (s->nj < NJ && w > 0 && h > 0) s->j[s->nj++] = (Jan){ x, y, w, h, ++s->ordem }; }
void d3_mouse_texto(int x, int y, float escala, const char *s) {
	Cena *q = &montando; if (q->nt >= NT || x < -20 || x > 960 || y < -30 || y > 544) return;
	Txt t = { x, y, x, {{0, 0}}, 0 }; float px = (float)x; int vazio = 1;
	for (const uint8_t *p = (const uint8_t *)s; *p;) {
		uint32_t u = *p; int k = 1;
		if (*p >= 0xE0 && p[1] && p[2]) { u = (uint32_t)(p[0] & 15) << 12 | (uint32_t)(p[1] & 63) << 6 | (p[2] & 63); k = 3; }
		else if (*p >= 0xC0 && p[1]) { u = (uint32_t)(p[0] & 31) << 6 | (p[1] & 63); k = 2; }
		p += k;
		const uint32_t bt = u == 0x25B3 ? 0x1000u : u == 0x25CB || u == 0x25EF ? 1u : u == 0xD7 ? 2u : u == 0x25A1 ? 0x8000u : 0;
		if (bt && t.nd < 4) { t.dica[t.nd].x = (int)px; t.dica[t.nd++].bt = bt; }
		if (u != 0x3000 && u != ' ') vazio = 0;
		px += (bt ? 24.0f : 11.5f) * escala;
	}
	if (vazio) return;
	if (d3_mapa_alvos[0]) { const uint32_t h = d3_mapa_conta(s); for (int i = 0; i < 4; i++) if (h == d3_mapa_alvos[i]) q->alvo = 1; }
	t.x1 = (int)px; q->t[q->nt++] = t; q->ordem++;
}
int d3_mouse_mao(int x, int y, int ativa) {
	Cena *s = &montando;
	if (ativa || !s->mao) { s->mao = 1 + ativa; s->mx = x; s->my = y; s->mordem = ++s->ordem; }
	return opcao(OP_DEDO) && opcao(OP_MOUSE) && atomic_load(&usando) && !atomic_load(&dedo_solto);
}

/* ---- toques */
static struct { uint32_t bt; int n, fase; } toque;
static struct { int liga, clique, tentou, falta, lado, my, parada, cx, cy; } menu;
static struct { int x, y; } morta[32]; static int nmorta, espera;
static void aperta(uint32_t bt, int n) { toque.bt = bt; toque.n = n; toque.fase = 0; }
enum { CIMA = 0x10, DIR = 0x20, BAIXO = 0x40, ESQ = 0x80, L1 = 0x400, R1 = 0x800, TRI = 0x1000, CIRC = 0x2000, CRUZ = 0x4000, QUAD = 0x8000 };
static uint32_t confirma(void) { return ui_bt_confirma() == B_CIRC ? CIRC : CRUZ; }
static uint32_t volta(void) { return ui_bt_volta() == B_CRUZ ? CRUZ : CIRC; }

/* em tela larga os menus sao desenhados estreitos: x e o ponto no desenho do menu, tx na tela (so as janelas de fora a fora continuam esticadas) */
extern int gfx_hud_x(int x, int y);                         /* gfx_gpu.c */
static const Jan *janela_em(const Cena *s, int hx, int tx, int y) {
	const Jan *m = 0; for (int i = 0; i < s->nj; i++) { const Jan *j = &s->j[i]; const int x = hx < -900 && j->w > 860 ? tx : hx; if (x >= j->x && x < j->x + j->w && y >= j->y && y < j->y + j->h) m = j; }
	return m;
}
/* para o encaixe dos menus em tela larga (gfx_gpu.c, hud_janelas): as janelas do jogo no quadro, em NDC */
extern int (*pack_janelas)(float (*b)[4], int max);
static int janelas(float (*b)[4], int max) {
	const Cena *s = &cena; int n = 0;
	for (int i = 0; i < s->nj && n < max; i++, n++) { const Jan *j = &s->j[i]; b[n][0] = (float)j->x / 480 - 1; b[n][1] = (float)(j->x + j->w) / 480 - 1; b[n][2] = 1 - (float)(j->y + j->h) / 272; b[n][3] = 1 - (float)j->y / 272; }
	return n;
}
__attribute__((constructor)) static void liga_janelas(void) { pack_janelas = janelas; }
static uint32_t dica_em(const Cena *s, int x, int y) {
	for (int i = s->nt - 1; i >= 0; i--) {
		const Txt *t = &s->t[i]; if (!t->nd || y < t->y - 4 || y > t->y + 26 || x > t->x1 + 6) continue;
		for (int k = t->nd - 1; k >= 0; k--) if (x >= t->dica[k].x - 6) { const uint32_t b = t->dica[k].bt; return b == 1 ? confirma() : b == 2 ? volta() : b; }   /* nos textos, circulo confirma e x volta; a letra mostra o botao da regiao */
	}
	return 0;
}
static int na_linha(int y, int ly) { return y >= ly - 3 && y < ly + 26; }

static void passo_menu(const Cena *s, int x, int y) {
	const Jan *p = 0;                                     /* a janela da maozinha: a menor que a contem */
	for (int i = 0; i < s->nj; i++) { const Jan *j = &s->j[i]; if (s->mx + 8 >= j->x && s->mx + 8 < j->x + j->w && s->my + 12 >= j->y && s->my + 12 < j->y + j->h && (!p || j->w * j->h < p->w * p->h)) p = j; }
	const Jan tudo = { 0, 0, 960, 544, 0 }; if (!p) p = &tudo;
	if (x < p->x - 30 || x >= p->x + p->w || y < p->y || y >= p->y + p->h) {
		if (menu.clique) { const uint32_t b = dica_em(s, x, y); const Jan *q = janela_em(s, x, x, y); if (s->opcoes && y < 58 && x >= 505) aperta(x >= 716 ? R1 : L1, 1); else if (b) aperta(b, 1); else if (q && q->ordem > s->mordem) aperta(confirma(), 1); }
		menu.liga = menu.clique = 0; return;
	}
	int linha[64], n = 0;                                 /* as linhas de texto da janela, de cima para baixo */
	for (int i = 0; i < s->nt && n < 64; i++) {
		const Txt *t = &s->t[i]; if (t->x < p->x - 4 || t->x >= p->x + p->w || t->y < p->y - 2 || t->y >= p->y + p->h) continue;
		int k = 0; while (k < n && abs(linha[k] - t->y) > 8) k++;
		if (k == n) linha[n++] = t->y;
	}
	for (int i = 1; i < n; i++) for (int k = i; k > 0 && linha[k - 1] > linha[k]; k--) { const int v = linha[k]; linha[k] = linha[k - 1]; linha[k - 1] = v; }
	if (!n) {                                             /* so figuras (as formas do alcance de uma magia): o clique leva a maozinha ate a clicada e confirma */
		static int hx, hy; const int gx = x - (s->mx + 38), gy = y - (s->my + 17);
		if (!menu.clique) { menu.liga = 0; return; }
		if (abs(gx) < 38 && abs(gy) < 38) { aperta(confirma(), 1); menu.liga = menu.clique = 0; return; }
		if (menu.tentou && hx == s->mx && hy == s->my) { if (++menu.parada > 8) menu.liga = menu.clique = 0; return; }
		if (++menu.tentou > 12) { menu.liga = menu.clique = 0; return; }
		hx = s->mx; hy = s->my; menu.parada = 0; aperta(abs(gx) > abs(gy) ? (gx > 0 ? DIR : ESQ) : gy > 0 ? BAIXO : CIMA, 1); return;
	}
	int em = -1, para = -1;
	for (int i = 0; i < n; i++) { if (abs(linha[i] - s->my) < 14 && (em < 0 || abs(linha[i] - s->my) < abs(linha[em] - s->my))) em = i; if (na_linha(y, linha[i])) para = i; }
	if (em < 0 || para < 0) { if (menu.clique) { const uint32_t b = dica_em(s, x, y); if (b) aperta(b, 1); } menu.liga = menu.clique = 0; return; }
	const int d = para - em;
	static Jan antes; if (p->x != antes.x || p->y != antes.y || p->w != antes.w || p->h != antes.h) { antes = *p; nmorta = 0; }
	for (int i = 0; d && !menu.clique && i < nmorta; i++) if (abs(morta[i].x - p->x) < 5 && abs(morta[i].y - linha[para]) < 5) { menu.liga = menu.clique = 0; return; }
	if (!d) {
		if (menu.clique && s->opcoes == 1 && x > p->x + p->w / 2) {   /* o valor: a metade direita dele aumenta, a esquerda diminui */
			int v = p->x + p->w * 7 / 10;               /* as barras de volume, que nao sao texto */
			for (int i = 0; i < s->nt; i++) if (abs(s->t[i].y - linha[em]) <= 8 && s->t[i].x > p->x + p->w / 3 && s->t[i].x < p->x + p->w) v = s->t[i].x;
			aperta(x * 2 >= v + p->x + p->w - 10 ? DIR : ESQ, 1); menu.liga = menu.clique = 0; return;
		}
		if (menu.clique && !menu.lado) {                  /* "Sim   Nao" na mesma linha */
			int minha = 9999, quero = -1;
			for (int i = 0; i < s->nt; i++) { const Txt *t = &s->t[i]; if (abs(t->y - linha[em]) > 8 || t->x < p->x - 4 || t->x >= p->x + p->w) continue; if (t->x >= s->mx - 12 && t->x < minha) minha = t->x; if (t->x - 30 <= x && t->x > quero) quero = t->x; }
			if (n == 1 && minha < 9999 && quero >= 0 && abs(quero - minha) > 20) { menu.lado = 1; aperta(quero > minha ? DIR : ESQ, 1); return; }
		}
		if (menu.clique) aperta(confirma(), 1);
		menu.liga = menu.clique = 0; return;
	}
	if (menu.tentou && s->my == menu.my && menu.parada++ < 8) return;   /* o toque ainda nao apareceu na tela */
	if (menu.tentou && abs(d) < menu.falta) menu.tentou = 1;
	if (menu.tentou && (abs(d) > menu.falta || (abs(d) == menu.falta && ++menu.tentou > 3))) {   /* deu a volta: ali a maozinha nao para */
		if (nmorta == 32) nmorta = 0;
		morta[nmorta].x = p->x; morta[nmorta++].y = linha[para]; menu.liga = menu.clique = 0; return;
	}
	if (!menu.tentou) menu.tentou = 1;
	menu.falta = abs(d); menu.my = s->my; menu.parada = 0; aperta(d > 0 ? BAIXO : CIMA, 1);
}

/* uma vez por leitura do controle: o quadro anterior esta completo */
void d3_mouse_controle(uint32_t *botoes, uint8_t *an) {
	cena = montando; cena.opcoes = d3_mouse_opcoes; d3_mouse_opcoes = 0;
	montando.nj = montando.nt = montando.mao = montando.ordem = montando.alvo = 0;
	if (*botoes || abs(an[0] - 128) > 40 || abs(an[1] - 128) > 40 || abs(an[2] - 128) > 40 || abs(an[3] - 128) > 40) atomic_store(&usando, 0);
	if (!opcao(OP_MOUSE)) return;
	pthread_mutex_lock(&trava);
	const int tx = ev.x, y = ev.y, mexeu = ev.mexeu, clique = ev.clique, vol = ev.volta, meio = ev.meio, l1 = ev.lado1, l2 = ev.lado2, roda = ev.roda, esq = ev.esq;
	if (toque.n <= 0 && espera <= 0) { ev.mexeu = ev.clique = ev.volta = ev.meio = ev.lado1 = ev.lado2 = ev.roda = 0; } else ev.mexeu = 0;
	pthread_mutex_unlock(&trava);
	const Cena *s = &cena; const int x = gfx_hud_x(tx, y);
	if (mexeu && s->mao) { menu.liga = 1; menu.tentou = 0; }
	static int preso; preso = esq ? preso + 1 : 0;
	d3_mapa_quadro();
	const int mapa = !s->mao && d3_mapa_vivo();
	if ((s->mao && !s->alvo) || *botoes || vol || meio) d3_mapa_para();
	if (toque.n > 0) {                                    /* um quadro apertado, um solto */
		if (toque.fase == 0) { *botoes |= toque.bt; toque.fase = 1; }
		else { toque.fase = 0; toque.n--; espera = 1; }
		return;
	}
	if (espera > 0) { espera--; return; }
	if (vol) { menu.liga = 0; aperta(s->mao || s->nj ? volta() : TRI, 1); }
	else if (meio) aperta(TRI, 1);
	else if (l1) aperta(QUAD, 1);
	else if (l2) aperta(0x8, 1);
	else if (roda && mapa) d3_mapa_zoom(roda);
	else if (roda) aperta(s->mao ? (roda > 0 ? CIMA : BAIXO) : roda > 0 ? L1 : R1, abs(roda) > 4 ? 4 : abs(roda));
	else if (clique) {
		if (s->alvo && !janela_em(s, x, tx, y) && d3_mapa_alvo(tx, y)) menu.liga = 0;
		else if (s->mao) { menu.liga = menu.clique = 1; menu.tentou = menu.lado = 0; menu.cx = x; menu.cy = y; }
		else { const uint32_t b = dica_em(s, x, y); if (b || !mapa) aperta(b ? b : confirma(), 1); else if (!janela_em(s, x, tx, y)) d3_mapa_clique(tx, y); }
	}
	if (menu.liga && toque.n <= 0) { if (s->mao) passo_menu(s, menu.clique ? menu.cx : x, menu.clique ? menu.cy : y); else menu.liga = menu.clique = 0; }
	if ((!s->mao || s->alvo) && toque.n <= 0 && d3_mapa_passo(botoes, an, preso > 12, tx, y)) aperta(confirma(), 1);
	if (toque.n > 0) { *botoes |= toque.bt; toque.fase = 1; }
	if (getenv("D3_MOUSE_LOG")) { static int q; if (clique || (++q % 300) == 0) fprintf(stderr, "[mouse] %d,%d mao %d (%d,%d) janelas %d textos %d -> %x x%d\n", x, y, s->mao, s->mx, s->my, s->nj, s->nt, toque.bt, toque.n); }
}
