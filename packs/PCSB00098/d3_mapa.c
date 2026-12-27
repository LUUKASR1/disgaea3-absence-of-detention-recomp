/* O mouse no mapa do Disgaea 3 (PCSB00098, EU 1.01): do pixel ate a casa ou o personagem, e de la ate o controle.
 *   0x84a60220 camera: vista (4x4), +0x40 projecao, +0xd0 alvo, +0xe0 giro, +0xe8 distancia, +0x158 distancia final, +0x15c por quadro, +0x160 quadros
 *   0x84a604b0 personagens, a cada 0x488: +0x10 vivo, +0x20 posicao      0x84cb6877 ha cursor, 0x84cb6878 a casa dele (x, z); 12 por casa
 *   0x810a4848(x, z) altura do chao (para cima e negativo)               0x810bacf6 so roda quando o mapa e do jogador
 * O caminho vira toques do direcional (batalha) ou o analogico (base), conferidos a cada quadro. */
#include "d3_mapa.h"
#include <math.h>

#define CAM 0x84a60220u
#define GENTE 0x84a604b0u
enum { PASSO = 0x488, NGENTE = 80 };
static float F(uint32_t a) { const uint32_t u = RD32(a); float f; memcpy(&f, &u, 4); return f; }
static void WF(uint32_t a, float f) { uint32_t u; memcpy(&u, &f, 4); WR32(a, u); }

static int vivo, giro = -1;                              /* quadros desde que o mapa foi do jogador; de que lado Cima anda */
static struct { int quer, x, y; } pede;
static struct { int fase, cx, cz, gente, falhou, espera, tecla, voltas, melhor, parado; float x, y, z, perto; } vai;   /* fase 1 cursor, 2 andando */
static float zoom;
int d3_mapa_vivo(void) { return vivo > 0; }
int d3_mapa_ocupado(void) { return vai.fase || pede.quer; }
void d3_mapa_para(void) { vai.fase = 0; pede.quer = 0; }
void d3_mapa_clique(int x, int y) { vai.fase = 0; pede.quer = 1; pede.x = x; pede.y = y; }
void d3_mapa_zoom(int n) { zoom += (float)n; }
static int cam_salva;                                    /* a camera escolhida ainda nao foi para o arquivo */
void settings_save(void);
void d3_mapa_quadro(void) { if (vivo > 0 && !--vivo && cam_salva) { cam_salva = 0; settings_save(); } }

static int batalha(void) { return RD8(0x84cb6877u) == 1; }
static float largo(void) { const double k = aspect_widen(); return k > 1 ? (float)k : 1; }
static int tela(float x, float y, float z, float *px, float *py, float *un) {
	float v[3]; for (uint32_t j = 0; j < 3; j++) v[j] = x * F(CAM + j * 4) + y * F(CAM + 16 + j * 4) + z * F(CAM + 32 + j * 4) + F(CAM + 48 + j * 4);
	if (v[2] < 1) return 0;
	*un = fabsf(F(CAM + 0x54)) / v[2] * 272; *px = 480 + F(CAM + 0x40) * v[0] / v[2] * 480; *py = 272 - F(CAM + 0x54) * v[1] / v[2] * 272; return 1;
}
/* segue o raio do pixel ate entrar no chao */
static int chao(Cpu *c, float px, float py, float *o) {
	const float a = (px - 480) / 480 / F(CAM + 0x40), b = (272 - py) / 272 / F(CAM + 0x54);
	float p[3], d[3];
	for (uint32_t i = 0; i < 3; i++) { const uint32_t l = CAM + i * 16; d[i] = F(l) * a + F(l + 4) * b + F(l + 8); p[i] = -(F(l) * F(CAM + 48) + F(l + 4) * F(CAM + 52) + F(l + 8) * F(CAM + 56)); }
	if (d[1] < 0.05f) return 0;
	const float alvo = F(CAM + 0xd4), n = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]);
	const float lx = (float)RD32(0x84aa2260u) * 12, lz = (float)RD32(0x84aa2264u) * 12;
	for (float t = (alvo - 150 - p[1]) / d[1], fim = (alvo + 150 - p[1]) / d[1]; t < fim; t += 2 / n) {
		const float x = p[0] + d[0] * t, y = p[1] + d[1] * t, z = p[2] + d[2] * t;
		if (x < 0 || z < 0 || x >= lx || z >= lz) continue;
		const float h = ui_altura(c, x, z); if (h == 0 || y < h) continue;
		o[0] = x; o[1] = h; o[2] = z; return 1;
	}
	return 0;
}
static int personagem(float px, float py) {
	int m = -1; float melhor = 1;
	for (int i = 0; i < NGENTE; i++) {
		const uint32_t g = GENTE + (uint32_t)i * PASSO; float x, y, u; if (!RD32(g + 0x10)) continue;
		if (!tela(F(g + 0x20), F(g + 0x24), F(g + 0x28), &x, &y, &u)) continue;
		const float dx = fabsf(px - x) * largo() / (6.5f * u), dy = (y - py) / u; if (dx >= 1 || dy < -2.5f || dy > 17) continue;
		if (dx < 0.7f && batalha() && (int)(F(g + 0x20) / 12) == (int)RD32(0x84cb6878u) && (int)(F(g + 0x28) / 12) == (int)RD32(0x84cb687cu)) return i;   /* quem ja esta sob o cursor */
		if (dx < melhor) { melhor = dx; m = i; }
	}
	return m;
}

uint32_t d3_mapa_alvos[4];
uint32_t d3_mapa_conta(const char *s) { uint32_t h = 2166136261u; for (; *s; s++) h = (h ^ (uint8_t)*s) * 16777619u; return h; }
static int no_alvo(int g) { const uint32_t e = GENTE + (uint32_t)g * PASSO; return fabsf(F(e + 0x20) - F(CAM + 0xd0)) < 3 && fabsf(F(e + 0x28) - F(CAM + 0xd8)) < 3; }
int d3_mapa_alvo(int x, int y) {
	const int g = personagem((float)x, (float)y); if (g < 0) return 0;
	memset(&vai, 0, sizeof vai); vai.gente = g; vai.fase = 4; return 1;
}

/* "Camera na batalha": o que o jogador escolheu numa batalha volta quando ele recebe o mapa de novo. O zoom sao tres coisas: a distancia
 * (+0xe8, e +0x158 no fim da animacao), a inclinacao (+0xdc, copias em +0x128 e +0x188) e o nivel de 0 a 2 que os botoes do jogo usam (a
 * distancia dele, em [0x83990770] + 0x143e72); o giro e +0xe0, com copias em +0x12c e +0x18c */
#include "settings.h"
enum { DIST, INCL, GIRO, NCAM };
static float cam_de[NCAM], cam_vi[NCAM], cam_fica[NCAM]; static int cam_nivel, cam_tem = -1, cam_mudou, cam_anda;   /* cam_anda: quadros que faltam */
static uint32_t nivel_em(void) { const uint32_t p = RD32(0x83990770u); return p ? p + 0x143e72u : 0; }
static void cam_le(float v[NCAM]) { v[DIST] = F(CAM + 0xe8); v[INCL] = F(CAM + 0xdc); v[GIRO] = F(CAM + 0xe0); }
static void camera_batalha(int voltou) {
	const int modo = __atomic_load_n(&d3op_valor[OP_FIXA], __ATOMIC_RELAXED); float v[NCAM]; cam_le(v);
	if (cam_tem < 0) {   /* a escolha da ultima vez que o jogo foi aberto */
		cam_fica[DIST] = (float)settings_int("d3_camera_dist", 0); cam_fica[INCL] = settings_int("d3_camera_incl", 0) / 1000.0f; cam_fica[GIRO] = settings_int("d3_camera_giro", 0) / 1000.0f;
		cam_nivel = settings_int("d3_camera_nivel", 0); cam_tem = cam_fica[DIST] >= 300 && cam_fica[DIST] <= 3000 && cam_fica[INCL] > 0.1f && cam_fica[INCL] < 1.5f;
	}
	const int parada = F(CAM + 0x160) <= 0 && F(CAM + 0x1a0) <= 0 && (int32_t)RD32(0x850ba33cu) <= 0;
	if (!batalha()) { cam_anda = 0; memcpy(cam_vi, v, sizeof v); return; }
	if (voltou) { memcpy(cam_vi, v, sizeof v); if (modo && cam_tem) cam_anda = 10; }
	if (cam_anda > 0) {
		if (!parada) return;
		if (cam_anda == 10) {
			memcpy(cam_de, v, sizeof v); const float g = cam_fica[GIRO] - v[GIRO];
			if (fabsf(cam_fica[DIST] - v[DIST]) < 1 && fabsf(cam_fica[INCL] - v[INCL]) < 0.002f && (modo < 2 || fabsf(remainderf(g, 6.2831853f)) < 0.002f)) { cam_anda = 0; return; }
		}
		const float k = 1 - (float)--cam_anda / 10, d = cam_de[DIST] + (cam_fica[DIST] - cam_de[DIST]) * k, i = cam_de[INCL] + (cam_fica[INCL] - cam_de[INCL]) * k;
		WF(CAM + 0xe8, d); WF(CAM + 0x158, d); WF(CAM + 0xdc, i); WF(CAM + 0x128, i); WF(CAM + 0x188, i);
		if (modo == 2) { const float g = remainderf(cam_de[GIRO] + remainderf(cam_fica[GIRO] - cam_de[GIRO], 6.2831853f) * k, 6.2831853f); WF(CAM + 0xe0, g); WF(CAM + 0x12c, g); WF(CAM + 0x18c, g); }
		if (!cam_anda && cam_nivel && nivel_em()) WR16(nivel_em(), (uint16_t)cam_nivel);
		cam_le(cam_vi); return;
	}
	if (!parada) { cam_mudou = 1; return; }                  /* o jogador girou ou mudou o zoom: guarda quando parar */
	if (cam_mudou || memcmp(v, cam_vi, sizeof v)) {
		cam_mudou = 0; memcpy(cam_vi, v, sizeof v); memcpy(cam_fica, v, sizeof v); cam_nivel = nivel_em() ? RD16(nivel_em()) : 0; cam_tem = 1;
		settings_set_int("d3_camera_dist", (int)lroundf(v[DIST])); settings_set_int("d3_camera_incl", (int)lroundf(v[INCL] * 1000)); settings_set_int("d3_camera_giro", (int)lroundf(v[GIRO] * 1000));
		settings_set_int("d3_camera_nivel", cam_nivel); cam_salva = 1;
	}
}

/* entrada de 0x810bacf6: o mapa e do jogador neste quadro */
void d3_mapa_camera(Cpu *c) {
	const int voltou = vivo <= 0; vivo = 6; camera_batalha(voltou);
	if (getenv("D3_CAM_LOG")) {
		static float a[NCAM]; static int an = -1; float v[NCAM]; cam_le(v); const int n = nivel_em() ? RD16(nivel_em()) : -1;
		if (voltou || an != n || memcmp(a, v, sizeof v)) { fprintf(stderr, "[camera] %s%s dist %.0f incl %.3f giro %.3f nivel %d (%.0f %.0f)\n", batalha() ? "batalha" : "base", voltou ? " voltou" : "", v[DIST], v[INCL], v[GIRO], n, F(CAM + 0x160), F(CAM + 0x1a0)); memcpy(a, v, sizeof v); an = n; }
	}
	if (!d3_mapa_alvos[0]) { static const uint32_t id[4] = { 0x309, 0x3fa, 0x402, 0x347 }; for (int i = 0; i < 4; i++) { const uint32_t s = ui_id(c, id[i]); d3_mapa_alvos[i] = s ? d3_mapa_conta((const char *)G(s)) : 1; } }
	if (zoom != 0 && F(CAM + 0x160) <= 0) {
		float de = F(CAM + 0xe8), para = de - zoom * 130; zoom = 0; if (para < 550) para = 550; if (para > 2000) para = 2000;
		WF(CAM + 0x1cc, 1); WR32(CAM + 0x1d0, 0); WR32(CAM + 0x1d4, 0); WF(CAM + 0x158, para); WF(CAM + 0x15c, (para - de) / 8); WF(CAM + 0x160, 8);
	}
	if (!pede.quer) return;
	pede.quer = 0; float o[3]; const int g = personagem((float)pede.x, (float)pede.y);
	if (g >= 0) { const uint32_t e = GENTE + (uint32_t)g * PASSO; o[0] = F(e + 0x20); o[1] = F(e + 0x24); o[2] = F(e + 0x28); }
	else if (!chao(c, (float)pede.x, (float)pede.y, o)) return;
	memset(&vai, 0, sizeof vai); vai.gente = g; vai.x = o[0]; vai.y = o[1]; vai.z = o[2]; vai.cx = (int)(o[0] / 12); vai.cz = (int)(o[2] / 12);
	vai.fase = batalha() ? 1 : 2; vai.melhor = vai.tecla = -1; vai.perto = 1e9f;
	if (vai.fase == 1 && vai.cx == (int)RD32(0x84cb6878u) && vai.cz == (int)RD32(0x84cb687cu)) vai.fase = 3;   /* ja esta la: confirma */
	if (getenv("D3_MOUSE_LOG")) fprintf(stderr, "[mapa] %d,%d -> personagem %d, casa %d,%d alt %.0f (fase %d)\n", pede.x, pede.y, g, vai.cx, vai.cz, o[1], vai.fase);
}

static const int LADO[4][2] = { { 0, 1 }, { 1, 0 }, { 0, -1 }, { -1, 0 } };
static const uint32_t TECLA[4] = { 0x10, 0x20, 0x40, 0x80 };       /* cima, direita, baixo, esquerda */

/* a cada leitura do controle; segura: o botao esquerdo esta apertado em (x, y). Devolve 1 quando e hora de confirmar */
int d3_mapa_passo(uint32_t *bt, uint8_t *an, int segura, int x, int y) {
	if (vai.fase == 4) {                                     /* escolhendo o alvo: a lista anda ate a camera parar no clicado */
		if (vai.espera > 0) { vai.espera--; return 0; }
		if (no_alvo(vai.gente)) { vai.fase = 0; return 1; }
		if (++vai.voltas > 24) { vai.fase = 0; return 0; }
		*bt |= TECLA[2]; vai.espera = 16; return 0;
	}
	static int pausa;                                         /* o painel de um personagem abrindo ou fechando segura o cursor */
	if (vivo <= 0) { if (++pausa > 45) vai.fase = 0; return 0; }
	pausa = 0;
	if (segura && !batalha()) {                              /* na base, segurar anda na direcao do ponteiro */
		float px, py, u; if (!tela(F(CAM + 0xd0), F(CAM + 0xd4), F(CAM + 0xd8), &px, &py, &u)) return 0;
		const float dx = ((float)x - px) * largo(), dy = (float)y - py, n = sqrtf(dx * dx + dy * dy); vai.fase = 0;
		if (n > 14) { an[0] = (uint8_t)(128 + 126 * dx / n); an[1] = (uint8_t)(128 + 126 * dy / n); }
		return 0;
	}
	if (vai.fase == 3) { vai.fase = 0; return 1; }
	if (vai.fase == 2) {
		const float ax = F(CAM + 0xd0), ay = F(CAM + 0xd4), az = F(CAM + 0xd8), wx = vai.x - ax, wz = vai.z - az, d = sqrtf(wx * wx + wz * wz);
		float px, py, qx, qy, u;
		if (d < (vai.gente >= 0 ? 13 : 3) && (vai.gente < 0 || ++vai.voltas > 6)) {   /* perto: alguns quadros para olhar para ele */ vai.fase = 0; return vai.gente >= 0; }
		if (d < vai.perto - 0.25f) { vai.perto = d; vai.parado = 0; } else if (++vai.parado > 24) { vai.fase = 0; return vai.gente >= 0 && d < 24; }
		if (!tela(ax, ay, az, &px, &py, &u) || !tela(vai.x, ay, vai.z, &qx, &qy, &u)) { vai.fase = 0; return 0; }
		const float dx = (qx - px) * largo(), dy = qy - py, n = sqrtf(dx * dx + dy * dy) + 0.01f; an[0] = (uint8_t)(128 + 126 * dx / n); an[1] = (uint8_t)(128 + 126 * dy / n);
		return 0;
	}
	if (vai.fase != 1) return 0;
	const int cx = (int)RD32(0x84cb6878u), cz = (int)RD32(0x84cb687cu), dx = vai.cx - cx, dz = vai.cz - cz, falta = abs(dx) + abs(dz);
	static int ax, az;
	if (vai.tecla >= 0) {                                    /* confere o ultimo toque */
		if (cx == ax && cz == az) { if (++vai.espera < 14) return 0; vai.falhou++; }
		else { for (int k = 0; k < 4; k++) if (cx - ax == LADO[k][0] && cz - az == LADO[k][1]) giro = (k - vai.tecla) & 3; vai.falhou = 0; }
		vai.tecla = -1; vai.espera = 0;
	}
	if (!falta) { vai.fase = 0; return 0; }
	if (vai.melhor < 0 || falta < vai.melhor) { vai.melhor = falta; vai.voltas = 0; } else if (++vai.voltas > 5) { vai.fase = 0; return 0; }
	if (giro < 0) giro = (int)lroundf((F(CAM + 0xe0) - 0.7854f) / 1.5708f) & 3;
	const int pelo_x = (abs(dx) >= abs(dz)) != (vai.falhou & 1), qx = pelo_x && dx ? (dx > 0) - (dx < 0) : dz ? 0 : (dx > 0) - (dx < 0), qz = qx ? 0 : (dz > 0) - (dz < 0);
	for (int k = 0; k < 4; k++) if (LADO[k][0] == qx && LADO[k][1] == qz) vai.tecla = (k - giro) & 3;
	ax = cx; az = cz; *bt |= TECLA[vai.tecla];
	return 0;
}
