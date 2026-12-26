/* Disgaea 3 (PCSB00098, EU 1.01): chama as funcoes de menu do proprio jogo. Cada chamada guarda e devolve os registradores
 * do jogo, e usa a pilha dele abaixo do que esta em uso (os ganchos rodam na entrada das funcoes).
 *   0x8103f882 janela(x, y, z, w, h, camada)            0x81036fae texto(x, y, z, cor, s, camada, 0, 0, 1; escala x, y)
 *   0x810cf7c4 barra de ajuda(s, cor)
 *   0x81041092 maozinha(x, y, z, anima)                 0x810c5fc0 largura(s)
 *   0x810c2c26 botao(b, porta): 2 agora, 1 repetindo    0x810c2266 toque usado      0x810c329a som(id) */
#include "d3_ui.h"
#include "d3_mapa.h"

extern void fn_8103f882(Cpu *), fn_81036fae(Cpu *), fn_81231f1c(Cpu *), fn_810cf7c4(Cpu *), fn_81041092(Cpu *), fn_810c5fc0(Cpu *),
	fn_810c2c26(Cpu *), fn_810c2266(Cpu *), fn_810c329a(Cpu *);

static uint32_t alto;                                       /* o r1 da ultima chamada */
static uint32_t chama(Cpu *c, GuestFn f, const uint32_t *r, int nr, const uint32_t *p, int np, float s0, const char *const *txt, int nt, const int *onde) {
	const Cpu antes = *c;
	uint32_t sp = (c->r[13] - 64) & ~7u, a[8], q[8];
	for (int i = 0; i < nr; i++) a[i] = r[i];
	for (int i = 0; i < np; i++) q[i] = p[i];
	for (int i = 0; i < nt; i++) {                        /* onde: 0-3 um registrador, 4+ a pilha */
		const size_t n = strlen(txt[i]) + 1; sp -= (uint32_t)(n + 7) & ~7u; memcpy(G(sp), txt[i], n);
		if (onde[i] < 4) a[onde[i]] = sp; else q[onde[i] - 4] = sp;
	}
	sp -= (uint32_t)(np * 4 + 7) & ~7u;
	for (int i = 0; i < np; i++) WR32(sp + 4u * (uint32_t)i, q[i]);
	for (int i = 0; i < nr; i++) c->r[i] = a[i];
	c->r[13] = sp;
	uint32_t e; memcpy(&e, &s0, 4); memcpy(&c->vfp, &e, 4); memcpy((char *)&c->vfp + 4, &e, 4);
	f(c);
	const uint32_t ret = c->r[0], stop = c->stop; alto = c->r[1];
	*c = antes; c->stop = stop;
	return ret;
}

uint64_t ui_chama(Cpu *c, GuestFn f, const uint32_t r[4]) { const uint32_t b = chama(c, f, r, 4, 0, 0, 1, 0, 0, 0); return b | (uint64_t)alto << 32; }

/* a altura do chao em (x, z) do mapa: o resultado vem em s0 */
extern void fn_810a4848(Cpu *);
float ui_altura(Cpu *c, float x, float z) {
	const Cpu antes = *c; float h;
	c->r[13] = (c->r[13] - 64) & ~7u; memcpy(&c->vfp, &x, 4); memcpy((char *)&c->vfp + 4, &z, 4);
	fn_810a4848(c); memcpy(&h, &c->vfp, 4);
	const uint32_t stop = c->stop; *c = antes; c->stop = stop; return h;
}

static int ingles = 1;
int d3_ingles(void) { return ingles; }

/* UTF-8 comum -> as letras do jogo: largas, e os acentos nas letras cirilicas da fonte PT-BR (traduzir.py, CARRIERS). */
static const char *letras(const char *s, char *d, size_t cabe) {
	static const uint16_t ac[][2] = { {0xC0,0x410},{0xC1,0x411},{0xC2,0x412},{0xC3,0x413},{0xC7,0x415},{0xC9,0x422},{0xCA,0x424},{0xCD,0x425},{0xD3,0x426},{0xD4,0x427},{0xD5,0x429},
		{0xDA,0x42A},{0xDC,0x42B},{0xD1,0x42C},{0xE0,0x42E},{0xE1,0x42F},{0xE2,0x430},{0xE3,0x432},{0xE7,0x433},{0xE9,0x434},{0xEA,0x435},{0xED,0x437},{0xF3,0x438},{0xF4,0x43A},
		{0xF5,0x43B},{0xFA,0x43C},{0xFC,0x43D},{0xF1,0x43E},{0xA1,0x43F},{0xBF,0x440},{0xAA,0x441},{0xBA,0x443} };
	static const char simples[] = "AAAAAAACEEEEIIIIDNOOOOOxOUUUUYTsaaaaaaaceeeeiiiidnooooo/ouuuuyty";
	size_t n = 0;
	while (*s && n + 4 < cabe) {
		const uint8_t b = (uint8_t)*s; uint32_t u = b; int k = 1;
		if (b >= 0xF0) { u = b & 7; k = 4; } else if (b >= 0xE0) { u = b & 15; k = 3; } else if (b >= 0xC0) { u = b & 31; k = 2; }
		for (int i = 1; i < k; i++) { if ((s[i] & 0xC0) != 0x80) { k = i; break; } u = u << 6 | (uint32_t)(s[i] & 63); }
		s += k;
		if (u >= 0xA1 && u <= 0xFF && u != 0xD7) {
			uint32_t t = u >= 0xC0 ? (uint32_t)simples[u - 0xC0] : '?';
			if (!d3_ingles()) for (size_t i = 0; i < sizeof ac / sizeof *ac; i++) if (ac[i][0] == u) t = ac[i][1];
			u = t;
		}
		if (u == '\'') u = 0x2019;                         /* o apostrofo que a letra do jogo tem */
		if (u == '\n' || u == ' ') u = 0x3000; else if (u > ' ' && u < 0x7f) u += 0xFEE0;
		if (u < 0x80) d[n++] = (char)u;
		else if (u < 0x800) { d[n++] = (char)(0xC0 | u >> 6); d[n++] = (char)(0x80 | (u & 63)); }
		else { d[n++] = (char)(0xE0 | u >> 12); d[n++] = (char)(0x80 | (u >> 6 & 63)); d[n++] = (char)(0x80 | (u & 63)); }
	}
	d[n] = 0; return d;
}

void ui_janela(Cpu *c, int x, int y, int z, int w, int h) {
	const uint32_t r[4] = { (uint32_t)x, (uint32_t)y, (uint32_t)z, (uint32_t)w }, p[2] = { (uint32_t)h, 10 };
	chama(c, fn_8103f882, r, 4, p, 2, 1, 0, 0, 0);
}
void ui_texto(Cpu *c, int x, int y, int z, uint32_t cor, float escala, const char *s) {
	char t[512]; const char *v = letras(s, t, sizeof t); const int em = 4;
	const uint32_t r[4] = { (uint32_t)x, (uint32_t)y, (uint32_t)z, cor }, p[5] = { 0, 11, 0, 0, 1 };
	chama(c, fn_81036fae, r, 4, p, 5, escala, &v, 1, &em);
}
void ui_linha(Cpu *c, int x, int y, int z, int w, uint32_t cor, const char *nome, const char *valor) {
	ui_texto(c, x, y, z, cor, 1, nome); ui_texto(c, x + w - ui_largura(c, valor), y, z, cor, 1, valor);
}
void ui_ajuda(Cpu *c, const char *s) {
	char t[512]; const char *v = letras(s, t, sizeof t); const int em = 0; const uint32_t r[2] = { 0, COR_NORMAL };
	chama(c, fn_810cf7c4, r, 2, 0, 0, 1, &v, 1, &em);
}
void ui_idioma(Cpu *c) {                                   /* pelo texto carregado: a configuracao pode ter mudado depois de abrir */
	static int visto; if (visto) return;
	const uint32_t r[1] = { 0x6a }, s = chama(c, fn_81231f1c, r, 1, 0, 0, 1, 0, 0, 0); if (!s) return;   /* em portugues tem "animacoes": acentos em cirilico */
	visto = 1; ingles = 1; for (int i = 0; i < 400 && RD8(s + i); i++) if (RD8(s + i) == 0xD0 || RD8(s + i) == 0xD1) { ingles = 0; break; }
}
uint32_t ui_id(Cpu *c, uint32_t id) { return chama(c, fn_81231f1c, &id, 1, 0, 0, 1, 0, 0, 0); }
int ui_largura(Cpu *c, const char *s) {
	char t[512]; const char *v = letras(s, t, sizeof t); const int em = 0; const uint32_t r[1] = { 0 };
	return (int)chama(c, fn_810c5fc0, r, 1, 0, 0, 1, &v, 1, &em);
}
void ui_mao(Cpu *c, int x, int y, int z) {
	const uint32_t r[4] = { (uint32_t)x, (uint32_t)y, (uint32_t)z, 1 }; chama(c, fn_81041092, r, 4, 0, 0, 1, 0, 0, 0);
}
int ui_botao(Cpu *c, int b) { const uint32_t r[2] = { (uint32_t)b, RD32(0x850dea34u) }; return (int)chama(c, fn_810c2c26, r, 2, 0, 0, 1, 0, 0, 0); }
void ui_usado(Cpu *c) { chama(c, fn_810c2266, 0, 0, 0, 0, 1, 0, 0, 0); }
void ui_som(Cpu *c, int id) { const uint32_t r[1] = { (uint32_t)id }; chama(c, fn_810c329a, r, 1, 0, 0, 1, 0, 0, 0); }
uint32_t ui_bt_confirma(void) { return RD32(0x83608c2cu); }
uint32_t ui_bt_volta(void) { return RD32(0x83608c30u); }

/* o que o jogo desenha, para o mouse saber onde esta cada coisa */
void recomp_hook_d3_janela(Cpu *c) { d3_mouse_janela((int32_t)c->r[0], (int32_t)c->r[1], (int32_t)c->r[3], (int32_t)RD32(c->r[13])); }
void recomp_hook_d3_texto(Cpu *c) {
	float e; memcpy(&e, &c->vfp, 4);
	const uint32_t s = RD32(c->r[13]); if (s) d3_mouse_texto((int32_t)c->r[0], (int32_t)c->r[1], e, (const char *)G(s));
}
void recomp_hook_d3_mao(Cpu *c) { if (d3_mouse_mao((int32_t)c->r[0], (int32_t)c->r[1], (c->r[3] & 255) != 0)) c->r[0] = (uint32_t)-4000; }
void recomp_hook_d3_mao2(Cpu *c) { if (d3_mouse_mao((int32_t)c->r[0], (int32_t)c->r[1], (RD32(c->r[13]) & 255) != 0)) c->r[0] = (uint32_t)-4000; }
/* logo depois de sceCtrlReadBufferPositive2: os dados do controle em sp+0x48 */
void recomp_ihook_d3_controle(Cpu *c, int reg) {
	(void)reg; const uint32_t d = c->r[13] + 0x48; uint32_t b = RD32(d + 8);
	d3_mouse_controle(&b, (uint8_t *)G(d + 12)); WR32(d + 8, b);
}
