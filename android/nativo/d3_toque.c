/*
 * Botoes na tela do Android: o Toque.java diz o que esta apertado, e aqui isso vira um controle virtual da SDL, que o runtime e os
 * menus leem como qualquer outro. Ele so existe depois que o Toque.java mostra os botoes. GPL-2.0 ou posterior.
 */
#include <SDL3/SDL.h>
#include <jni.h>
#include <stdatomic.h>
#include <stdio.h>
#include "padbind.h"

int window_pad_input(int a); int overlay_is_open(void); int overlay_dialog_active(void);   /* runtime/ui */

enum { MENU = PBA_N, N = PBA_N + 1, MIN_MS = 60 };   /* MIN_MS: um toque rapido ainda dura o bastante para o jogo ler */
static atomic_uint querem, novos; static atomic_int eixos, ligado;
static _Atomic(jclass) classe;
static SDL_JoystickID id; static SDL_Joystick *joy;

/* da thread da interface: os botoes (bits na ordem PBA_*, e o MENU) e os dois analogicos (-127..127 em 4 bytes: ex, ey, dx, dy) */
JNIEXPORT void JNICALL Java_br_disgaea3_port_Toque_estado(JNIEnv *e, jclass c, jint botoes, jint ax) {
	if (!atomic_load(&classe)) atomic_store(&classe, (jclass)(*e)->NewGlobalRef(e, c));
	const unsigned antes = atomic_exchange(&querem, (unsigned)botoes);
	atomic_fetch_or(&novos, (unsigned)botoes & ~antes);
	atomic_store(&eixos, ax); atomic_store(&ligado, 1);
}

int d3_toque_virtual(SDL_JoystickID which) { return id && which == id; }

static void entrada(int in, bool dn) {
	if (in == PBI_LTRIG || in == PBI_RTRIG) SDL_SetJoystickVirtualAxis(joy, in == PBI_RTRIG ? SDL_GAMEPAD_AXIS_RIGHT_TRIGGER : SDL_GAMEPAD_AXIS_LEFT_TRIGGER, dn ? SDL_JOYSTICK_AXIS_MAX : SDL_JOYSTICK_AXIS_MIN);
	else if (in >= 0) SDL_SetJoystickVirtualButton(joy, in, dn);
}

/* uma vez por volta do laco da janela, antes dos eventos (window.c, ver AJUSTES) */
void d3_toque_laco(void) {
	static int falhou, aberto = -1; static int atual[N]; static bool on[N]; static Uint64 t0[N]; static int ax_ant;
	if (!atomic_load(&ligado) || falhou) return;
	if (!joy) {
		SDL_VirtualJoystickDesc d; SDL_INIT_INTERFACE(&d);
		d.type = SDL_JOYSTICK_TYPE_GAMEPAD; d.name = "Botoes na tela";
		d.nbuttons = SDL_GAMEPAD_BUTTON_DPAD_RIGHT + 1; d.button_mask = (1u << d.nbuttons) - 1;   /* o indice de cada botao e o da SDL */
		d.naxes = SDL_GAMEPAD_AXIS_COUNT; d.axis_mask = (1u << d.naxes) - 1;
		id = SDL_AttachVirtualJoystick(&d); SDL_Gamepad *g = id ? SDL_OpenGamepad(id) : 0; joy = g ? SDL_GetGamepadJoystick(g) : 0;
		if (!joy) { falhou = 1; fprintf(stderr, "botoes na tela: %s\n", SDL_GetError()); return; }
		entrada(PBI_LTRIG, false); entrada(PBI_RTRIG, false);
		fprintf(stderr, "botoes na tela: ligados\n");
	}
	const int menu = overlay_is_open();
	if (menu != aberto) {   /* o Toque.java esconde os botoes com o menu aberto: ele e usado por toque */
		aberto = menu; JNIEnv *e = (JNIEnv *)SDL_GetAndroidJNIEnv(); jclass c = atomic_load(&classe);
		jmethodID m = e && c ? (*e)->GetStaticMethodID(e, c, "menu", "(Z)V") : 0;
		if (m) (*e)->CallStaticVoidMethod(e, c, m, (jboolean)(menu != 0));
		if (e && (*e)->ExceptionCheck(e)) { (*e)->ExceptionDescribe(e); (*e)->ExceptionClear(e); }
	}
	const unsigned q = atomic_load(&querem), nv = atomic_exchange(&novos, 0); const Uint64 t = SDL_GetTicks();
	for (int i = 0; i < N; i++) {
		if (!on[i] && ((q | nv) >> i & 1)) {
			/* o botao do controle ligado a esta acao agora (o X da tela e sempre o X do jogo, mesmo com os botoes trocados); nos menus, o padrao */
			atual[i] = i == MENU ? SDL_GAMEPAD_BUTTON_GUIDE : menu || overlay_dialog_active() ? pb_default(i, 0) : window_pad_input(i);
			on[i] = true; t0[i] = t; entrada(atual[i], true);
		} else if (on[i] && !(q >> i & 1) && t - t0[i] >= MIN_MS) { on[i] = false; entrada(atual[i], false); }
	}
	const int ax = atomic_load(&eixos);
	if (ax != ax_ant) { ax_ant = ax; for (int i = 0; i < 4; i++) SDL_SetJoystickVirtualAxis(joy, i, (Sint16)((signed char)(ax >> (8 * i)) * 258)); }   /* 127 * 258 = 32766 */
}
