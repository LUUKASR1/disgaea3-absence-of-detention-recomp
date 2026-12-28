/*
 * Disgaea 3: Absence of Detention (PCSB00098, EU 1.01): its hooks, built into this game alone (every .c in the pack:
 * pipeline/vitarecomp.py RECOMP_PACK_SOURCES). pack.toml's IHOOKS place them; what every game's hooks share is
 * runtime/core/hooks.h.
 */
#include "hooks.h"
#include "d3_ui.h"
#include "d3_personagens.h"
#include "d3_conquistas.h"
#include <stdatomic.h>
#include <time.h>

/*
 * Cheats (Disgaea 3, EU 1.01). Enderecos validados no jogo: HL em 0x83c97cd0 (uint32) e os 6 personagens do time atual
 * na tabela em 0x83c98898, um registro a cada 0x2c40 bytes. Cada atributo e um uint32 no comeco de um bloco de 8 bytes:
 *   +0x00 HP atual  +0x08 SP atual  +0x10 HP max  +0x18 SP max  +0x20 ATK  +0x28 DEF
 *   +0x30 INT       +0x38 SPD       +0x40 HIT     +0x48 RES
 * Validado na tela Status (valores 9991..9999 escritos e lidos) e no HUD (HL 9999999).
 * Tudo fica so na memoria: valem para a sessao, nada e gravado em disco, e "restaurar" volta ao estado de quando a
 * primeira cheat foi usada nesta sessao. O menu do F10 chama estas funcoes (overlay.cpp, f10_d3.inc).
 */
#define D3_HL_ADDR 0x83c97cd0u
#define D3_PARTY_ADDR 0x83c98898u
#define D3_CHAR_STRIDE 0x2c40u
#define D3_PARTY_SLOTS 6
#define D3_CHEAT_STAT_MAX 9999u
#define D3_CHEAT_HL_MAX 9999999u

enum { D3_F_HP, D3_F_SP, D3_F_HP_MAX, D3_F_SP_MAX, D3_F_ATK, D3_F_DEF, D3_F_INT, D3_F_SPD, D3_F_HIT, D3_F_RES, D3_F_N };
static const uint32_t d3_field_off[D3_F_N] = { 0x00, 0x08, 0x10, 0x18, 0x20, 0x28, 0x30, 0x38, 0x40, 0x48 };

static uint32_t d3_orig_hl, d3_orig_stats[D3_PARTY_SLOTS][D3_F_N];
static atomic_int d3_orig_ok, d3_lock_full;

static uint32_t d3_stat_addr(int slot, int field) {
	return D3_PARTY_ADDR + (uint32_t)slot * D3_CHAR_STRIDE + d3_field_off[field];
}

static int d3_slot_used(int slot) { return RD32(d3_stat_addr(slot, D3_F_HP_MAX)) > 1; }   /* slot vazio: todos os campos 1 */

static void d3_orig_capture(void) {
	if (atomic_load(&d3_orig_ok)) return;
	d3_orig_hl = RD32(D3_HL_ADDR);
	for (int s = 0; s < D3_PARTY_SLOTS; s++)
		for (int f = 0; f < D3_F_N; f++) d3_orig_stats[s][f] = RD32(d3_stat_addr(s, f));
	atomic_store(&d3_orig_ok, 1);
}

int d3_cheat_pode(void) { int v; return d3_p_lista(&v, 1) > 0; }   /* ha um save carregado? */
uint32_t d3_cheat_hl(void) { return RD32(D3_HL_ADDR); }
int d3_cheat_orig_ready(void) { return atomic_load(&d3_orig_ok); }

void d3_cheat_set_hl(uint32_t v) {
	d3_conq_cheat();
	d3_orig_capture();
	if (v > D3_CHEAT_HL_MAX) v = D3_CHEAT_HL_MAX;
	WR32(D3_HL_ADDR, v);
}

void d3_cheat_add_hl(uint32_t add) {
	d3_conq_cheat();
	d3_orig_capture();
	uint64_t sum = (uint64_t)RD32(D3_HL_ADDR) + add;
	WR32(D3_HL_ADDR, sum > D3_CHEAT_HL_MAX ? D3_CHEAT_HL_MAX : (uint32_t)sum);
}

void d3_cheat_max_party(void) {
	d3_conq_cheat();
	d3_orig_capture();
	for (int s = 0; s < D3_PARTY_SLOTS; s++) {
		if (!d3_slot_used(s)) continue;
		for (int f = D3_F_HP_MAX; f < D3_F_N; f++) WR32(d3_stat_addr(s, f), D3_CHEAT_STAT_MAX);
		WR32(d3_stat_addr(s, D3_F_HP), D3_CHEAT_STAT_MAX);
		WR32(d3_stat_addr(s, D3_F_SP), D3_CHEAT_STAT_MAX);
	}
}

void d3_cheat_heal_party(void) {
	d3_conq_cheat();
	d3_orig_capture();
	for (int s = 0; s < D3_PARTY_SLOTS; s++) {
		if (!d3_slot_used(s)) continue;
		WR32(d3_stat_addr(s, D3_F_HP), RD32(d3_stat_addr(s, D3_F_HP_MAX)));
		WR32(d3_stat_addr(s, D3_F_SP), RD32(d3_stat_addr(s, D3_F_SP_MAX)));
	}
}

int d3_cheat_lock_get(void) { return atomic_load(&d3_lock_full); }
void d3_cheat_lock_set(int on) {
	if (on) { d3_orig_capture(); d3_conq_cheat(); }
	atomic_store(&d3_lock_full, on != 0);
}

void d3_cheat_restore(void) {
	if (!atomic_load(&d3_orig_ok)) return;
	atomic_store(&d3_lock_full, 0);
	WR32(D3_HL_ADDR, d3_orig_hl);
	for (int s = 0; s < D3_PARTY_SLOTS; s++)
		for (int f = 0; f < D3_F_N; f++) WR32(d3_stat_addr(s, f), d3_orig_stats[s][f]);
	atomic_store(&d3_orig_ok, 0);
}

/* HP/SP sempre cheios: chamado a cada quadro pelo hook do callback de exibicao (0x8101fe3c). */
static void d3_cheat_tick(void) {
	if (!atomic_load(&d3_lock_full)) return;
	for (int s = 0; s < D3_PARTY_SLOTS; s++) {
		uint32_t hp_max = RD32(d3_stat_addr(s, D3_F_HP_MAX)), sp_max = RD32(d3_stat_addr(s, D3_F_SP_MAX));
		if (hp_max > 1 && RD32(d3_stat_addr(s, D3_F_HP)) != hp_max) WR32(d3_stat_addr(s, D3_F_HP), hp_max);
		if (sp_max > 1 && RD32(d3_stat_addr(s, D3_F_SP)) != sp_max) WR32(d3_stat_addr(s, D3_F_SP), sp_max);
	}
}
/*
 * Largura dos acentos do texto PT-BR. fn_810c59ec da a largura de cada letra por uma tabela de int8 (0x81260c18; a largura e o
 * valor + 2), que copia a cada chamada. Os acentos usam letras cirilicas (traduzir.py, CARRIERS), ali com 28 pontos: sobrava
 * um espaco depois de cada acento. Aqui entram as larguras dos glifos acentuados, uma vez, e so com o texto em portugues.
 */
#define D3_WIDTHS 0x81260c18u
static void d3_acentos(void) {
	static int done; if (done) return; done = 1;
	extern const char *settings_str(const char *, const char *, char *, int);
	const char *e = getenv("RECOMP_D3_START"); char t[16]; settings_str("game_text", "en", t, sizeof t);
	if (!(e && *e) && strncmp(t, "pt", 2)) return;
	static const struct { uint16_t code; uint8_t w; } a[] = {   /* na ordem de ACENTOS (traduzir.py) */
		{0x8440,12},{0x8441,12},{0x8442,12},{0x8443,12},{0x8445,11},{0x8453,12},{0x8455,12},{0x8456,9},{0x8457,12},{0x8458,12},{0x845a,12},
		{0x845b,13},{0x845c,13},{0x845d,12},{0x845f,13},{0x8460,13},{0x8470,13},{0x8472,13},{0x8473,12},{0x8474,13},{0x8475,13},{0x8478,8},
		{0x8479,12},{0x847b,12},{0x847c,12},{0x847d,12},{0x847e,12},{0x8480,12},{0x8481,8},{0x8482,11},{0x8483,15},{0x8485,15} };
	if (RD8(D3_WIDTHS + 0x140) != 26 || RD8(D3_WIDTHS + 0xd1) != 12) return;   /* outra versao do jogo: nao mexe */
	for (size_t i = 0; i < sizeof a / sizeof *a; i++) WR8(D3_WIDTHS + a[i].code - 0x8300u, (uint8_t)(a[i].w - 2));
}

void recomp_hook_d3_frame(Cpu *c) { (void)c; d3_cheat_tick(); d3_p_quadro(); d3_acentos(); d3_conq_quadro(); }

/*
 * Camera livre pelo stick direito (Disgaea 3, EU 1.01).
 * fn_810bacf6() le os botoes de camera sempre que o controle livre esta ativo (RD8(0x8371b728) != 1),
 * e fn_810bafa8(cam) aplica a rotacao quando fn_8103ecac() == 0 (RD8(0x83604244) == 0).
 * Armamos uma flag em fn_810bacf6 para so girar onde a camera pertence ao jogador, somando ao yaw
 * ([cam+0xe0/+0x12c/+0x18c]) enquanto nenhuma virada de 90 graus por L/R (0x850ba33c > 0) esta correndo.
 */
#define D3_CAM_LOCK_BYTE 0x83604244u
#define D3_CAM_IN_LOCK   0x8371b728u
#define D3_CAM_TURN_CNT  0x850ba33cu
#define D3_INPUT_BASE    0x8369f960u
#define D3_STICK_MAX     42.0f
#define D3_CAM_YAW_RATE  2.6f
#define D3_PI_F          3.1415927f

static atomic_int d3_cam_poll_ok;

#include "d3_mapa.h"
void recomp_hook_d3_cam_poll(Cpu *c) {
	if (RD8(D3_CAM_IN_LOCK) != 1) { atomic_store(&d3_cam_poll_ok, 1); d3_mapa_camera(c); }
}

void recomp_hook_d3_cam_rot(Cpu *c) {
	if (!atomic_exchange(&d3_cam_poll_ok, 0)) return;
	if (RD8(D3_CAM_LOCK_BYTE) != 0) return;
	if ((int32_t)RD32(D3_CAM_TURN_CNT) > 0) return;
	uint32_t cam = c->r[0];
	if (!cam) return;
	int32_t rx = (int32_t)RD32(D3_INPUT_BASE + 0x5cu);
	const float mouse = d3_mouse_giro();   /* arrastar com o botao direito (d3_mouse.c) */
	if (!rx && mouse == 0.0f) return;
	float norm = (float)rx / D3_STICK_MAX;
	if (norm > 1.0f) norm = 1.0f; else if (norm < -1.0f) norm = -1.0f;
	float yaw = 0.0f;
	uint32_t u_yaw = RD32(cam + 0xe0u);
	memcpy(&yaw, &u_yaw, 4);
	yaw += norm * D3_CAM_YAW_RATE * display_frame_dt() + mouse;
	while (yaw > D3_PI_F) yaw -= 2.0f * D3_PI_F;
	while (yaw < -D3_PI_F) yaw += 2.0f * D3_PI_F;
	memcpy(&u_yaw, &yaw, 4);
	WR32(cam + 0xe0u, u_yaw);
	WR32(cam + 0x18cu, u_yaw);
	WR32(cam + 0x12cu, u_yaw);
}

/*
 * Widescreen (Hor+). FUN_81022b4a builds the map camera's perspective projection: the vertical scale from tanf of the
 * zoom's field of view, and the horizontal scale as that times 544/960 (0x3f111111, a movw/movt into r0; the movt at
 * 0x81022bba). Dividing that ratio by the aspect ratio setting's widening (aspect_widen: 1 at native) shows k times more of
 * the map at the sides in the same 960x544 frame, which the window then shows k times wider. Off at native.
 */
void recomp_ihook_d3_aspect(Cpu *c, int reg) {
	if (reg < 0 || reg > 14 || c->r[reg] != 0x3f111111u) return;
	const double k = aspect_widen();
#ifdef __ANDROID__
	if (k > 0.98 && k < 1.02) return;   /* Android: tambem aceita 4:3 (k ~ 0.755) */
#else
	if (k <= 1.0) return;
#endif
	const float a = (float)(544.0 / 960.0 / k);
	memcpy(&c->r[reg], &a, 4);
	if (getenv("RECOMP_D3_ASPECT_TRACE")) { static unsigned n; if (n++ % 300 == 0) fprintf(stderr, "d3 camera: x scale ratio 544/960 -> %g (widened %g, lr %#x)\n", a, k, c->r[14]); }
}

/*
 * Fim do video de abertura. fn_810009ac para e fecha o SceAvPlayer e so entao espera a thread de audio (fn_81000b16), que
 * pergunta sceAvPlayerIsActive a um player ja liberado: se a memoria foi reusada, ela nunca sai e o jogo trava. Aqui a
 * thread sai antes de o player ser fechado.
 */
static atomic_int movie_closing, movie_audio_done;
void recomp_hook_d3_movie_open(Cpu *c) { (void)c; atomic_store(&movie_closing, 0); atomic_store(&movie_audio_done, 0); }
void recomp_hook_d3_movie_close(Cpu *c) {
	(void)c;
	atomic_store(&movie_closing, 1);
	for (int i = 0; i < 500 && !atomic_load(&movie_audio_done); i++) {   /* um bloco de audio dura 23 ms; no maximo 0,5 s */
		struct timespec ts = { 0, 1000000 }; nanosleep(&ts, 0);
	}
}
void recomp_ihook_d3_movie_active(Cpu *c, int reg) { (void)reg; if (atomic_load(&movie_closing)) c->r[0] = 0; }   /* r0: a resposta de IsActive */
void recomp_ihook_d3_movie_audio_end(Cpu *c, int reg) { (void)c; (void)reg; atomic_store(&movie_audio_done, 1); }

/* O video de abertura usa a faixa de video (Y 16-235); lido como faixa completa, o preto saia cinza (gfx_soft.c, yuv_texel). */
__attribute__((constructor)) static void d3_video_range(void) {
	if (getenv("RECOMP_YUV_VIDEO")) return;
#ifdef _WIN32
	_putenv("RECOMP_YUV_VIDEO=1");
#else
	setenv("RECOMP_YUV_VIDEO", "1", 0);
#endif
}
