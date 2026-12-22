/*
 * Disgaea 3: Absence of Detention (PCSB00098, EU 1.01): its hooks, built into this game alone (every .c in the pack:
 * pipeline/vitarecomp.py RECOMP_PACK_SOURCES). pack.toml's IHOOKS place them; what every game's hooks share is
 * runtime/core/hooks.h.
 */
#include "hooks.h"
#include <stdatomic.h>
#include <time.h>

/*
 * Widescreen (Hor+). FUN_81022b4a builds the map camera's perspective projection: the vertical scale from tanf of the
 * zoom's field of view, and the horizontal scale as that times 544/960 (0x3f111111, a movw/movt into r0; the movt at
 * 0x81022bba). Dividing that ratio by the aspect ratio setting's widening (aspect_widen: 1 at native) shows k times more of
 * the map at the sides in the same 960x544 frame, which the window then shows k times wider. Off at native.
 */
void recomp_ihook_d3_aspect(Cpu *c, int reg) {
	if (reg < 0 || reg > 14 || c->r[reg] != 0x3f111111u) return;
	const double k = aspect_widen();
	if (k <= 1.0) return;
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
