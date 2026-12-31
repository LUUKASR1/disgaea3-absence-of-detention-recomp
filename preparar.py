#!/usr/bin/env python3
"""Prepara o seu dump JA DESCRIPTOGRAFADO de Disgaea 3 (PCSB00098 + atualizacao 1.01) para o Project Nativ.

Nao usa chaves nem licencas e nunca altera o dump: le as pastas originais ou um arquivo ISO, ZIP ou VPK do dump
do PS Vita (PCSB00098 1.01) e monta uma copia na biblioteca do Nativ. Com ISO/ZIP/VPK, so o necessario e extraido
na primeira vez para %LOCALAPPDATA%\\ProjectNativ\\vita_iso_cache (o arquivo original nao e alterado).
Usa o executavel original da atualizacao e deixa de fora o carregador do dumper (mai_moe).
A ISO do PS3 nao instala no port do Windows: ela so serve aos extras opcionais retratos_ps3.py/cenarios_ps3.py.

uso: python preparar.py --nativ <pasta ProjectNativ> [--dump <pasta do dump | pasta PCSB00098 | arquivo .iso/.zip/.vpk/.pkg>]
                        [--atualizacao <pasta ou arquivo .zip/.vpk/.pkg da atualizacao 1.01>] [--licenca <work.bin|.rif>] [--so-preparar]

Sem --dump, procura PCSB00098/PCSB00098_patch ao lado da pasta port (ou dentro dela) e arquivos ISO/ZIP/VPK/PKG.
"""
import argparse, glob, hashlib, os, re, shutil, struct, subprocess, sys, traceback, zlib

TITLE = "PCSB00098"   # a versao do dump: main() troca para PCSE00022 quando ele e o americano (regioes.py)
AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path: sys.path.insert(0, AQUI)
import regioes, vita_fonte
HDR = struct.Struct("<IIHHIQQQQQQQQQQQQQQ")
MODULOS = ("libc.suprx", "libfios2.suprx", "libult.suprx")


LOG = os.path.join(os.environ.get("RECOMPLAUNCHER_DATA") or AQUI, "preparar.log")


def diz(*partes):
    """mostra na janela e guarda em preparar.log"""
    t = " ".join(str(p) for p in partes); print(t, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f: f.write(t + "\n")
    except OSError: pass


# Correcoes no codigo do Nativ v0.1.6 (GPL-2.0+): (arquivo, texto original, texto corrigido)
CORRECOES = [
    # um gancho "sai_x" (packs/PCSB00098/pack.toml HOOKS) devolve 1 quando fez o trabalho da funcao: ela nao roda
    ("recompiler/recomp.py",
     """            lines.append(f"\\trecomp_hook_{hook}(c);   /* --hooks: before the body, can change c->r / c->vfp */")\n""",
     """            lines.append(f"\\tif (recomp_hook_{hook}(c)) return;   /* --hooks: did the function's work */" if hook.startswith("sai_") else f"\\trecomp_hook_{hook}(c);   /* --hooks: before the body, can change c->r / c->vfp */")\n"""),
    ("recompiler/recomp.py",
     """    decls = [f"extern void recomp_hook_{n}(Cpu *c);" for n in sorted(set(HOOKS.values()))]\n""",
     """    decls = [f"extern {'int' if n.startswith('sai_') else 'void'} recomp_hook_{n}(Cpu *c);" for n in sorted(set(HOOKS.values()))]\n"""),
    # mouse nos menus (packs/PCSB00098/d3_mouse.c): o ponteiro fica solto e vai para o pack; WASD anda em qualquer esquema
    ("runtime/ui/window.c",
     """static int kbm_auto;                       /* auto mode's current choice: 1 keyboard+mouse, 0 pad */\n""",
     """int (*pack_mouse)(int tipo, int x, int y, int b);   /* (D3) um pack que cuida do mouse: -1 quer? 0 move, 1 aperta, 2 solta, 3 roda; x, y em 960x544 */
static int pack_mouse_on(void) { return pack_mouse && pack_mouse(-1, 0, 0, 0); }
static int kbm_auto;                       /* auto mode's current choice: 1 keyboard+mouse, 0 pad */\n"""),
    ("runtime/ui/window.c",
     """			/* the mouse moved for real over the picture while the pad had the input (auto mode): back to keyboard +\n""",
     """			if ((e.type == SDL_EVENT_MOUSE_MOTION || e.type == SDL_EVENT_MOUSE_BUTTON_DOWN || e.type == SDL_EVENT_MOUSE_BUTTON_UP || e.type == SDL_EVENT_MOUSE_WHEEL) && pack_mouse_on() &&
			    (e.type == SDL_EVENT_MOUSE_MOTION ? e.motion.which : e.type == SDL_EVENT_MOUSE_WHEEL ? e.wheel.which : e.button.which) != SDL_TOUCH_MOUSEID) {   /* um toque na tela nao e o mouse */
				static int ux, uy; const int bt = e.type == SDL_EVENT_MOUSE_BUTTON_DOWN || e.type == SDL_EVENT_MOUSE_BUTTON_UP;
				int px, py;
				if (e.type == SDL_EVENT_MOUSE_WHEEL) { if (e.wheel.integer_y) pack_mouse(3, ux, uy, e.wheel.integer_y); continue; }
				if (e.type == SDL_EVENT_MOUSE_BUTTON_DOWN && !mouse_to_touch(e.button.x, e.button.y, 0, &px, &py)) continue;
				if (mouse_to_touch(bt ? e.button.x : e.motion.x, bt ? e.button.y : e.motion.y, 1, &px, &py)) { ux = px / 2; uy = py / 2; }
				pack_mouse(!bt ? 0 : e.type == SDL_EVENT_MOUSE_BUTTON_DOWN ? 1 : 2, ux, uy, bt ? e.button.button : 0);
				continue;
			}
			/* the mouse moved for real over the picture while the pad had the input (auto mode): back to keyboard +\n"""),
    ("runtime/ui/window.c",
     """			if (on && !kbm_on && !said) {""",
     """			if (on && !kbm_on && !said && !pack_mouse_on()) {"""),
    ("runtime/ui/window.c",
     """			int want = (on || (window_raw_look() && !pstv)) && settings_int("mouse_look", 1) &&""",
     """			int want = (on || (window_raw_look() && !pstv)) && !pack_mouse_on() && settings_int("mouse_look", 1) &&"""),
    ("runtime/ui/window.c",
     """			if (on && !overlay_is_open()) {
				int x = kb_binds[KB_MOVE_RIGHT].held""",
     """			if (pack_mouse_on() && !overlay_is_open()) {   /* so as teclas: o analogico do controle continua valendo */
				static int antes; const int x = kb_binds[KB_MOVE_RIGHT].held - kb_binds[KB_MOVE_LEFT].held, y = kb_binds[KB_MOVE_DOWN].held - kb_binds[KB_MOVE_UP].held;
				if (x || y || antes) { const float k = x && y ? 0.7071f : 1.0f; sticks[0] = (uint8_t)lroundf(127.5f + x * k * 127.5f); sticks[1] = (uint8_t)lroundf(127.5f + y * k * 127.5f); }
				antes = x || y;
			} else if (on && !overlay_is_open()) {
				int x = kb_binds[KB_MOVE_RIGHT].held"""),
    ("runtime/ui/window.c",
     """	*tx = (int)(px * 2.f); *ty = (int)(py * 2.f);
	return 1;
}
""",
     """	*tx = (int)(px * 2.f); *ty = (int)(py * 2.f);
	return 1;
}
static void touch_to_point(int tx, int ty, float *x, float *y);
void window_painel_ponto(int tx, int ty, float *x, float *y) { touch_to_point(tx, ty, x, y); }   /* (D3) um ponto do painel na janela */
"""),
    ("runtime/ui/overlay.cpp",
     """	if (g_rear[2] > 0) dl->AddRect(ImVec2(g_rear[0], g_rear[1]),""",
     """	d3op_quadro(); d3_icones_desenha(dl);
	if (g_rear[2] > 0) dl->AddRect(ImVec2(g_rear[0], g_rear[1]),"""),
    ("runtime/gfx/gfx_gpu.c", 'static uint32_t n_hud_draws; static uint64_t t_hud;\n', 'static uint32_t n_hud_draws; static uint64_t t_hud;\n/* (D3) um pack que conhece as janelas do jogo: 1, a tela de agora vai inteira no centro; e as caixas delas (NDC) no quadro */\nint (*pack_hud)(void), (*pack_janelas)(float (*b)[4], int max);\nextern float gfx_bounds_z;   /* gfx_soft.c */\n/* onde cada grupo ficou no quadro, para o mouse: ele e estreitado k vezes em volta de a (NDC) */\nstatic struct { float a, b[4]; } hud_cx[2][256]; static int hud_cxn[2], hud_cxq, hud_cxv, hud_cena;\n'),
    ("runtime/gfx/gfx_gpu.c", '\thud_mode_cur = !strcmp(b, "stretch") ? 0 : !strcmp(b, "16:9") ? 1 : 2;\n}\n', '\thud_mode_cur = !strcmp(b, "stretch") ? 0 : !strcmp(b, "16:9") || (pack_hud && pack_hud()) ? 1 : 2;\n\tif (hud_cena) hud_cena--;\n\tif (hud_cxn[hud_cxq] || ++hud_cxv > 3) { hud_cxv = 0; hud_cxq ^= 1; hud_cxn[hud_cxq] = 0; }\n}\n'),
    ("runtime/gfx/gfx_gpu.c", 'int gfx_gpu_hud_supported(void) { return hud_draws() != 0; }\n', 'int gfx_gpu_hud_supported(void) { return hud_draws() != 0; }\nint gfx_hud_x(int x, int y) {   /* (D3) um ponto da tela (960x544) no desenho 2D do jogo, antes de estreitar; -999: ali nao ha painel */\n\tconst float k = window_aspect_widen(); if (k < 1.01f || !hud_mode_cur || !hud_draws()) return x;\n\tconst float u = (float)x / 480 - 1, v = 1 - (float)y / 272; const int q = hud_cxq ^ 1;\n\tfor (int i = hud_cxn[q] - 1; i >= 0; i--) {\n\t\tconst float a = hud_cx[q][i].a, *b = hud_cx[q][i].b, o = a + (u - a) * k;\n\t\tif (o >= b[0] && o <= b[1] && v >= b[2] && v <= b[3]) return (int)((o + 1) * 480);\n\t}\n\treturn -999;\n}\n'),
    ("runtime/gfx/gfx_gpu.c", 'b[1] - b[0] < 1.8f && b[3] - b[2] < 1.8f;', 'b[1] - b[0] < (pack_janelas ? 1.97f : 1.8f) && b[3] - b[2] < 1.8f;'),
    ("runtime/gfx/gfx_gpu.c", '\tif (hud) memcpy(out, b, 4 * sizeof(float));\n\treturn hud;\n', '\tif (hud) { memcpy(out, b, 4 * sizeof(float)); out[4] = gfx_bounds_z; }\n\treturn hud && pack_janelas && gfx_bounds_z > 0.979f ? 4 : hud;   /* (D3) 4: um desenho do mapa (gente, barra de HP, placa), nao um painel */\n'),
    ("runtime/gfx/gfx_gpu.c", 'static int hud_classify(const GfxDraw *d, float out[4])', 'static int hud_classify(const GfxDraw *d, float out[5])'),
    ("runtime/gfx/gfx_gpu.c", '\tint hud; float hud_b[4];', '\tint hud; float hud_b[5];'),
    ("runtime/gfx/gfx_gpu.c", '\tb->hud = scene_hud && d->viewport_set && !d->viewport_disabled && vp2.w > 0 && hud_classify(d, b->hud_b);', '\tb->hud = scene_hud && d->viewport_set && !d->viewport_disabled && vp2.w > 0 ? hud_classify(d, b->hud_b) : 0;'),
    ("runtime/gfx/gfx_gpu.c", 'static void hud_layout(void) {\n\tconst float k = window_aspect_widen();\n\tint idx[256], n = 0;\n\tfor (int i = 0; i < batch.n && n < 256; i++) if (batch.d[i].hud) idx[n++] = i;\n', 'static void hud_poe(int i, float an, float k) { SDL_GPUViewport *vp = &batch.d[i].vp; vp->x += 0.5f * (an + 1.0f) * vp->w * (1.0f - 1.0f / k); vp->w /= k; n_hud_draws++; }\n/* (D3) os paineis: os desenhos que se tocam, ou seguem na mesma linha (moldura, miolo, letras, maozinha), formam um grupo so, preso\n * a borda em que encosta ou, se passa do meio, ao centro. As janelas do pack entram para o grupo ser o mesmo em todos os lotes */\nstatic void hud_janelas(float k) {\n\tenum { MAX = 1536, JAN = 64 }; static int id[MAX], pai[MAX]; static float cx[MAX][4]; static const float *bx[MAX]; float jan[JAN][4];\n\tconst int nj = pack_janelas(jan, JAN); int n = 0;\n\t/* cena de conversa: os personagens sao bonecos de muitas partes. Com a caixa de fala na tela, tudo vai junto, no centro */\n\tfor (int i = 0; i < batch.n; i++) { const float *b = batch.d[i].hud_b, w = b[1] - b[0]; if (batch.d[i].hud == 1 && w > 1.5f && w < 1.85f && fabsf(b[0] + b[1]) < 0.12f && b[2] < -0.9f && b[3] > -0.65f && b[3] < -0.3f) hud_cena = 4; }\n\tif (hud_cena) {\n\t\tfor (int i = 0; i < batch.n; i++) if (batch.d[i].hud == 1) hud_poe(i, 0, k);\n\t\thud_cxn[hud_cxq] = 1; hud_cx[hud_cxq][0].a = 0; memcpy(hud_cx[hud_cxq][0].b, (float[4]){ -1, 1, -1, 1 }, sizeof hud_cx[0][0].b); return;\n\t}\n\tfor (int j = 0; j < nj; j++) { bx[n] = jan[j]; id[n] = -1; pai[n] = n; n++; }\n\tfor (int i = 0; i < batch.n && n < MAX; i++) if (batch.d[i].hud == 1) { bx[n] = batch.d[i].hud_b; id[n] = i; pai[n] = n; n++; }\n\tfor (int a = 0; a < n; a++) for (int c = 0; c < a; c++) {\n\t\tconst float *A = bx[a], *C = bx[c]; const int linha = fabsf(A[2] - C[2]) < 0.03f && fabsf(A[3] - C[3]) < 0.03f; const float dx = linha ? 0.12f : 0.04f;\n\t\tif (A[0] > C[1] + dx || C[0] > A[1] + dx || A[2] > C[3] + 0.022f || C[2] > A[3] + 0.022f) continue;\n\t\tif (id[a] >= 0 && (fabsf(A[4] - 0.9375f) < 1e-3f) != (id[c] >= 0 && fabsf(C[4] - 0.9375f) < 1e-3f)) continue;   /* o contador de dm tem camada propria: fica no canto dele */\n\t\tint r = a, s = c; while (pai[r] != r) r = pai[r] = pai[pai[r]]; while (pai[s] != s) s = pai[s] = pai[pai[s]];\n\t\tif (r < s) pai[s] = r; else pai[r] = s;\n\t}\n\tfor (int a = 0; a < n; a++) {\n\t\tint r = a; while (pai[r] != r) r = pai[r];\n\t\tconst float *A = bx[a]; float *q = cx[r]; pai[a] = r;   /* (a raiz e sempre a menor: ja passou) */\n\t\tif (r == a) memcpy(q, A, sizeof cx[r]); else { q[0] = fminf(q[0], A[0]); q[1] = fmaxf(q[1], A[1]); q[2] = fminf(q[2], A[2]); q[3] = fmaxf(q[3], A[3]); }\n\t}\n\tfor (int a = 0; a < n; a++) {\n\t\tconst float *q = cx[pai[a]], an = hud_mode_cur == 1 ? 0.0f : q[0] < -0.88f && q[1] < 0 ? -1.0f : q[1] > 0.88f && q[0] > 0 ? 1.0f : 0.0f;\n\t\tif (id[a] >= 0) hud_poe(id[a], an, k);\n\t\tint *m = &hud_cxn[hud_cxq]; if (pai[a] == a && *m < 256) { hud_cx[hud_cxq][*m].a = an; memcpy(hud_cx[hud_cxq][(*m)++].b, q, sizeof cx[0]); }\n\t}\n}\n/* e os desenhos do mapa: cada um no seu lugar, as partes do mesmo personagem (a mesma profundidade, uma sobre a outra) juntas */\nstatic void hud_mapa(float k) {\n\tenum { MAX = 1024 }; static int id[MAX], pai[MAX]; int n = 0;\n\tfor (int i = 0; i < batch.n && n < MAX; i++) if (batch.d[i].hud == 4) {\n\t\tconst float *A = batch.d[i].hud_b; id[n] = i; pai[n] = i;\n\t\tfor (int c = n - 1; c >= 0; c--) {\n\t\t\tconst float *C = batch.d[id[c]].hud_b, ix = fminf(A[1], C[1]) - fmaxf(A[0], C[0]), iy = fminf(A[3], C[3]) - fmaxf(A[2], C[2]);\n\t\t\tif (fabsf(A[4] - C[4]) < 2e-5f && ix > 0.6f * fminf(A[1] - A[0], C[1] - C[0]) && iy > -0.01f) { pai[n] = pai[c]; break; }\n\t\t}\n\t\tn++;\n\t}\n\tfor (int a = 0; a < n; a++) { const float *b = batch.d[pai[a]].hud_b; hud_poe(id[a], 0.5f * (b[0] + b[1]), k); }\n}\nstatic void hud_layout(void) {\n\tconst float k = window_aspect_widen();\n\tif (pack_janelas) { if (k >= 1.01f) { hud_janelas(k); hud_mapa(k); } return; }\n\tint idx[256], n = 0;\n\tfor (int i = 0; i < batch.n && n < 256; i++) if (batch.d[i].hud) idx[n++] = i;\n'),
    ("runtime/gfx/gfx_soft.c", 'static struct { uint64_t key; float b[6]; int ok; } bounds_cache[BOUNDS_CACHE];', 'float gfx_bounds_z;   /* (D3) o z do primeiro vertice do ultimo gfx_draw_clip_bounds */\nstatic struct { uint64_t key; float b[6]; int ok; float z; } bounds_cache[BOUNDS_CACHE];'),
    ("runtime/gfx/gfx_soft.c", 'if (bounds_cache[slot].key == key) { memcpy(out, bounds_cache[slot].b, sizeof bounds_cache[slot].b); return', 'if (bounds_cache[slot].key == key) { gfx_bounds_z = bounds_cache[slot].z; memcpy(out, bounds_cache[slot].b, sizeof bounds_cache[slot].b); return'),
    ("runtime/gfx/gfx_soft.c", '\t\tusse_run_primary(vp, &pa[k], &vd, (void *)d->vtex, usse_texfn);\n\t\tfloat x = pa[k].o[0].f, y = pa[k].o[1].f, w = pa[k].o[3].f;\n', '\t\tusse_run_primary(vp, &pa[k], &vd, (void *)d->vtex, usse_texfn);\n\t\tfloat x = pa[k].o[0].f, y = pa[k].o[1].f, w = pa[k].o[3].f; if (!k) gfx_bounds_z = pa[k].o[2].f / w;\n'),
    ("runtime/gfx/gfx_soft.c", '\tbounds_cache[slot].key = key; bounds_cache[slot].ok = ok; memcpy(bounds_cache[slot].b, b, sizeof b);\n\tmemcpy(out, b, sizeof b);\n', '\tbounds_cache[slot].key = key; bounds_cache[slot].ok = ok; bounds_cache[slot].z = gfx_bounds_z; memcpy(bounds_cache[slot].b, b, sizeof b);\n\tmemcpy(out, b, sizeof b);\n'),
    # os trofeus do jogo aberto, para a pagina de trofeus (packs/PCSB00098/trophy_api.h)
    ("runtime/core/trophy.c",
     """const HleEntry hle_trophy[] = {\n""",
     """typedef struct { int id, grau, tem; uint64_t quando; char nome[128], texto[256]; } TrofeuInfo;
int trophy_lista(TrofeuInfo *v, int max) {
	int n = 0; pthread_mutex_lock(&lock);
	const Ctx *x = 0; for (int i = 0; i < MAXCTX && !x; i++) if (ctxs[i].used) x = &ctxs[i];
	for (int k = 0; x && k < MAXTROPHY && n < max; k++) {
		const Trophy *t = &x->t[k]; if (!t->used) continue;
		TrofeuInfo *o = &v[n++]; o->id = k; o->grau = t->grade; o->tem = unlocked(x, k); o->quando = o->tem ? x->when[k] : 0;
		snprintf(o->nome, sizeof o->nome, "%s", t->name); snprintf(o->texto, sizeof o->texto, "%.255s", t->detail);
		for (char *e; (e = strstr(o->texto, "&#x0a;")); ) { *e = ' '; memmove(e + 1, e + 6, strlen(e + 6) + 1); }
	}
	pthread_mutex_unlock(&lock); return n;
}
uint8_t *trophy_icone_png(int id, uint32_t *n) {
	char trp[1024] = "", nome[16]; snprintf(nome, sizeof nome, "TROP%03d.PNG", id);
	pthread_mutex_lock(&lock); for (int i = 0; i < MAXCTX; i++) if (ctxs[i].used) { snprintf(trp, sizeof trp, "%s", ctxs[i].trp); break; } pthread_mutex_unlock(&lock);
	return *trp ? trp_entry(trp, nome, n) : 0;
}
const HleEntry hle_trophy[] = {\n"""),
    # O video de abertura usa a faixa de video; sem isto o preto sai cinza (hooks.c liga RECOMP_YUV_VIDEO)
    ("runtime/gfx/gfx_soft.c",
     '\t\tfull = sw >= 2;\n',
     '\t\tstatic int video = -1; if (video < 0) { const char *e = getenv("RECOMP_YUV_VIDEO"); video = e && *e == \'1\'; }   /* o pack diz que o CSC1 deste jogo e faixa de video (Y 16-235) */\n\t\tfull = sw >= 2 && !video;\n'),
    # Seeds de funcoes observadas em execucao (--seeds / FUNCTION_SEEDS) nao podem ser descartadas como ponteiros fracos
    ("recompiler/analyze.py",
     "    todo = list(dict.fromkeys(list(seeds) + run_seeds))\n    strong |= {a for a, _ in run_seeds}   # observed being called: real entries, never dropped as weak\n",
     "    todo = list(dict.fromkeys(list(seeds) + run_seeds))\n    strong |= {a for a, _ in run_seeds}   # observed being called: real entries, never dropped as weak\n    pointer_seeds -= set(run_seeds)\n"),
    # WaitThreadEnd numa thread criada mas nunca iniciada volta na hora no Vita; o Nativ esperava para sempre.
    # O jogo faz isso ao parar a musica antes de ela ter tocado.
    ("runtime/core/kernel.c",
     "while (!t->done && t->ends == gen && !(me && cb_pending(me))) {",
     "while (t->started && !t->done && t->ends == gen && !(me && cb_pending(me))) {"),
    ("runtime/core/kernel.c",
     "int done = t->done || t->ends != gen; uint32_t status = t->status;",
     "int done = !t->started || t->done || t->ends != gen; uint32_t status = t->status;"),
    # FSR 3.1 num jogo que desenha a cena direto no alvo que apresenta (sem passe que releia o alvo): aplica o FSR
    # no fim do quadro, quando o jogo o entrega para exibicao, antes de a janela receber a imagem.
    ("runtime/gfx/gfx_gpu.c",
     "\tmv_capture(e, mv_qframe);\n\tif (mv_qframe % 300 == 0) {",
     "\tmv_capture(e, mv_qframe);\n\t/* FSR 3.1 for a frame drawn straight into the target it presents (no later draw samples it): the anti-aliased\n"
     "\t * image replaces the target here, before the display thread presents it. */\n"
     "\tif (fsr_on() && mv_best && !(mv_lit_cur && mv_lit_cur != mv_best) && fsr_frame != mv_qframe) {\n"
     "\t\tmv_main_entry = mv_best; mv_main_depth = mv_best_depth; mv_lit = mv_best; fsr_forward = 1;\n"
     "\t\tmv_rot_note(mv_best);\n"
     "\t\tfsr_run(mv_best);\n"
     "\t}\n"
     "\tif (mv_qframe % 300 == 0) {"),
    # Texturas HD (texpack.c/.h no pack), dois botoes em F10 > Display e 60 fps (espera dupla de vblank em display.c)
    ('runtime/gfx/gfx_gpu.c',
     '\tuint8_t sx, sy; } TexEntry;',
     '\tuint8_t sx, sy; uint8_t hd, hdmode; uint64_t hdkey; int hdbytes; } TexEntry;'),
    ('runtime/gfx/gfx_gpu.c',
     'static void upload_texture(TexEntry *e, const GfxTexture *t) {\n',
     '/* ---- texturas HD / Pixel Perfeito (texpack.h): a API que o pack do jogo registra; hd: 0 nao ha, 1 pedida, 2 no lugar da original */\ntypedef struct { int (*enabled)(void); int (*want)(uint64_t); uint8_t *(*take)(uint64_t, int *, int *, int *, int *); int (*dumping)(uint64_t, uint32_t); void (*dump)(uint64_t, uint32_t, int, int, int, int, uint8_t *); void (*ident)(uint64_t, const void *); } TexpackApi;\nconst TexpackApi *texpack_api;\nstatic void texpack_uploading(TexEntry *e, const GfxTexture *t) {   /* antes de cada envio: o conteudo mudou */\n\tif (e->hd == 2 && e->tex) { batch_retire(e->tex, "texture released"); SDL_ReleaseGPUTexture(gpu(), e->tex); e->tex = 0; e->bc = 0; tex_release_samplers(e); }\n\te->hd = 0; e->hdmode = 0; e->hdkey = 0; e->hdbytes = 0;\n\tconst uint32_t b = t->format >> 24;\n\tif (!texpack_api || ((t->u_mode >> 4) & 3) == 3 || tex_wide(t->format) || (b >= 0x90 && b <= 0x92) || t->width < 8 || t->height < 8) return;   /* (cubos, dados e video nao) */\n\te->hdkey = hash_bytes((uint64_t[4]){ hash_bytes(G(t->data), e->span), e->phash, t->format, (uint64_t)t->width << 32 | t->height }, 32);\n\tif (texpack_api->dumping(e->hdkey, t->data)) {\n\t\tuint8_t *px = malloc(4u * t->width * t->height);\n\t\tif (px) { GfxTexture l0; gfx_texture_level(t, 0, &l0); gfx_decode_texture_rgba8(&l0, px); texpack_api->dump(e->hdkey, t->format, t->width, t->height, t->u_mode, t->v_mode, px); }\n\t}\n\tconst int mode = texpack_api->enabled();\n\te->hdmode = (uint8_t)mode;\n\tif (mode == 1) texpack_api->ident(e->hdkey, t);\n\tif (mode && texpack_api->want(e->hdkey)) e->hd = 1;\n}\nstatic void upload_texture(TexEntry *e, const GfxTexture *t) {\n\ttexpack_uploading(e, t);\n'),
    ('runtime/gfx/gfx_gpu.c',
     '\tconst uint64_t b = e->tex ? (e->bc ? px : px * (tex_wide(e->format) ? 16 : 4)) * 4 / 3 : 0;\n',
     '\tconst uint64_t b = e->hd == 2 ? (uint64_t)(uint32_t)e->hdbytes : e->tex ? (e->bc ? px : px * (tex_wide(e->format) ? 16 : 4)) * 4 / 3 : 0;\n'),
    ('runtime/gfx/gfx_gpu.c',
     'static TexEntry *get_texture(const GfxTexture *t) {\n',
     'static TexEntry *get_texture_original(const GfxTexture *t) {\n'),
    ('runtime/gfx/gfx_gpu.c',
     '/* ---------------------------------------------------------------- render targets */\n',
     'static TexEntry *get_texture(const GfxTexture *t) {\n\tTexEntry *e = get_texture_original(t);\n\tif (!e || !texpack_api || !e->hdkey) return e;\n\tconst int mode = texpack_api->enabled();\n\tif (e->hd == 2 && e->hdmode != mode) { upload_texture(e, t); tex_account(e); return e; }   /* mudou modo no F10: volta a original ou recarrega */\n\tif (e->hd == 1 && e->hdmode != mode) e->hd = 0;\n\tif (e->hd == 0 && mode && e->hdmode != mode) {   /* ligado ou trocado no F10 com a textura ja na placa */\n\t\te->hdmode = (uint8_t)mode;\n\t\tif (mode == 1) texpack_api->ident(e->hdkey, t);\n\t\tif (texpack_api->want(e->hdkey)) e->hd = 1;\n\t}\n\tif (e->hd != 1 || !mode) return e;\n\tint w, h, levels, gone; uint8_t *px = texpack_api->take(e->hdkey, &w, &h, &levels, &gone);\n\tif (!px) { if (gone) e->hd = 0; return e; }\n\tuint64_t total = 0; for (int l = 0, a = w, b = h; l < levels; l++, a = a > 1 ? a / 2 : 1, b = b > 1 ? b / 2 : 1) total += (uint64_t)a * b * 4;\n\tSDL_GPUTextureCreateInfo tci = { .type = SDL_GPU_TEXTURETYPE_2D, .format = SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM, .usage = SDL_GPU_TEXTUREUSAGE_SAMPLER, .width = (Uint32)w, .height = (Uint32)h, .layer_count_or_depth = 1, .num_levels = (Uint32)levels, .sample_count = SDL_GPU_SAMPLECOUNT_1 };\n\tSDL_GPUTexture *tex = SDL_CreateGPUTexture(gpu(), &tci);\n\tuint32_t base = 0; uint8_t *map = tex ? tring_begin((uint32_t)total, &base) : 0; SDL_GPUTransferBuffer *xb = 0;\n\tif (tex && !map) {\n\t\tSDL_GPUTransferBufferCreateInfo xci = { .usage = SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD, .size = (Uint32)total }; base = 0;\n\t\tif ((xb = SDL_CreateGPUTransferBuffer(gpu(), &xci)) && !(map = SDL_MapGPUTransferBuffer(gpu(), xb, false))) { SDL_ReleaseGPUTransferBuffer(gpu(), xb); xb = 0; }\n\t}\n\tif (!map) { if (tex) SDL_ReleaseGPUTexture(gpu(), tex); free(px); e->hd = 0; return e; }\n\tmemcpy(map + base, px, total); free(px);\n\tif (xb) SDL_UnmapGPUTransferBuffer(gpu(), xb);\n\tSDL_GPUCommandBuffer *cmd = SDL_AcquireGPUCommandBuffer(gpu()); SDL_GPUCopyPass *cp = SDL_BeginGPUCopyPass(cmd);\n\tuint64_t off = base;\n\tfor (int l = 0, a = w, b = h; l < levels; l++, a = a > 1 ? a / 2 : 1, b = b > 1 ? b / 2 : 1) {\n\t\tSDL_GPUTextureTransferInfo src = { .transfer_buffer = xb ? xb : tring, .offset = (Uint32)off, .pixels_per_row = (Uint32)a, .rows_per_layer = (Uint32)b };\n\t\tSDL_GPUTextureRegion dst = { .texture = tex, .mip_level = (Uint32)l, .w = (Uint32)a, .h = (Uint32)b, .d = 1 };\n\t\tSDL_UploadToGPUTexture(cp, &src, &dst, false); off += (uint64_t)a * b * 4;\n\t}\n\tSDL_EndGPUCopyPass(cp);\n\tif (xb) { SDL_SubmitGPUCommandBuffer(cmd); SDL_ReleaseGPUTransferBuffer(gpu(), xb); } else tring_end(cmd, base, base + (uint32_t)total);\n\tif (e->tex) { batch_retire(e->tex, "texture released"); SDL_ReleaseGPUTexture(gpu(), e->tex); }\n\ttex_release_samplers(e);\n\te->tex = tex; e->bc = 0; e->levels = levels; e->hd = 2; e->hdmode = (uint8_t)mode; e->hdbytes = (int)total; tex_account(e);\n\treturn e;\n}\n\n/* ---------------------------------------------------------------- render targets */\n'),
    ('runtime/ui/overlay.cpp',
     '\tui::row("Texture filtering", "Keeps textures crisp when seen at an angle.");\n',
     '\tif (texpack_api) {\n\t\tui::row("HD textures", "Uses the upscaled textures in the game\'s texturas/hd folder.");\n\t\t{ bool on = settings_int("hd_textures", 1) != 0; if (ui::toggle("hdtex", &on)) { settings_set_int("hd_textures", on ? 1 : 0); settings_save(); } }\n\t\tui::row("Save original textures", "Writes each texture the game shows as a PNG, to be upscaled. Turn it off once you are done.");\n\t\t{ bool on = settings_int("texture_dump", 0) != 0; if (ui::toggle("texdump", &on)) { settings_set_int("texture_dump", on ? 1 : 0); settings_save(); } }\n\t}\n\tui::row("Texture filtering", "Keeps textures crisp when seen at an angle.");\n'),
    ('runtime/ui/overlay.cpp',
     'static void page_display(void) {\n',
     'extern "C" { extern const void *texpack_api; }   /* gfx_gpu.c: this game\'s pack has HD textures */\nstatic void page_display(void) {\n'),
    ('runtime/gfx/display.c',
     '\t  if (at_vb) { uint64_t edge = vb_setbuf + 1; if (present_edge && present_edge + hold > edge) edge = present_edge + hold; vb_sleep_to_edge(edge); present_edge = edge; }\n',
     '\t  if (at_vb) { uint64_t edge = vb_setbuf + 1; if (present_edge && present_edge + hold > edge) edge = present_edge + hold; vb_sleep_to_edge(edge); present_edge = edge; flip_slept = 1; }\n'),
    ('runtime/gfx/display.c',
     'static void h_wait_vblank(Cpu *c) { vb_wait_until(vb_now() + 1, 1); RET(0); }\n',
     '/* sceDisplaySetFrameBuf volta na hora no Vita; aqui ele ja dormiu ate o vblank em que o quadro aparece. O WaitVblankStart\n * que o jogo chama em seguida, na mesma thread, espera por esse mesmo vblank: esperar outro cortava 60 fps para 30. */\nstatic void h_wait_vblank(Cpu *c) {\n\tif (flip_slept) {\n\t\tflip_slept = 0; reads_in_row = 0;\n\t\tif (overlay_paused()) { int b = sched_block_begin(); while (overlay_paused()) usleep(2000); if (b) sched_block_end(); }\n\t\tvb_last_target = vb_now(); vblanks_add(1);\n\t} else vb_wait_until(vb_now() + 1, 1);\n\tRET(0);\n}\n'),
    ('runtime/gfx/display.c',
     'static void h_set_frame_buf(Cpu *c) {\n',
     'static __thread int flip_slept;   /* esta thread acabou de dormir ate o vblank em SetFrameBuf (h_wait_vblank) */\nstatic void h_set_frame_buf(Cpu *c) {\n'),
    # FSR: os tres alvos de exibicao (triple buffering) sao um so alvo principal; historico, jitter e corte
    # passam de um para o outro (antes cada quadro trocava de alvo e o FSR reiniciava sempre).
    ('runtime/gfx/gfx_gpu.c',
     'static const void *mv_best_depth;',
     "static const void *mv_best_depth;   /* mv_best's depth buffer (its DepthEntry) */\n/* Rotating presentation buffers (triple buffering: Disgaea 3 draws each frame straight into the next of three display\n * targets of the same shape and presents it): one logical main target. They are registered by gfx_gpu_frame_queued's\n * FSR path; the jitter, the cut test, the reactive mask and FSR's history then carry across them. Empty for the games\n * that draw into the same target every frame. */\nstatic const void *mv_rot[8]; static int mv_nrot;\nstatic int mv_rot_shape(const void *te) {\n\tconst TargetEntry *a = (const TargetEntry *)te, *b = (const TargetEntry *)mv_rot[0];\n\treturn a->kind == b->kind && TSX(a, a->width) == TSX(b, b->width) && TSY(a, a->height) == TSY(b, b->height);\n}\nstatic int mv_main_or_rot(const void *te) {\n\tif (!te) return 0;\n\tif (te == mv_main_entry) return 1;\n\tif (!mv_nrot) return 0;\n\tfor (int i = 0; i < mv_nrot; i++) if (mv_rot[i] == te) return 1;\n\tif (!mv_rot_shape(te) || mv_nrot >= 8) return 0;\n\tmv_rot[mv_nrot++] = te;\n\treturn 1;\n}\nstatic void mv_rot_note(const void *te) {\n\tif (!te) return;\n\tif (mv_nrot && (!mv_rot_shape(te) || mv_nrot >= 8)) mv_nrot = 0;\n\tfor (int i = 0; i < mv_nrot; i++) if (mv_rot[i] == te) return;\n\tmv_rot[mv_nrot++] = te;\n}"),
    ('runtime/gfx/gfx_gpu.c',
     'static const TargetEntry *fsr_last_color; const int recolor = fsr_last_color && fsr_last_color != e; fsr_last_color = e;',
     'static const TargetEntry *fsr_last_color; const int recolor = fsr_last_color && fsr_last_color != e && !(mv_main_or_rot(fsr_last_color) && mv_main_or_rot(e)); fsr_last_color = e;'),
    ('runtime/gfx/gfx_gpu.c',
     '(const void *)scene_entry != mv_main_entry && scene_entry && scene_entry->color) mv_lit_cur = scene_entry;',
     '!mv_main_or_rot(scene_entry) && scene_entry && scene_entry->color) mv_lit_cur = scene_entry;'),
    ('runtime/gfx/gfx_gpu.c',
     '((const void *)scene_entry == mv_main_entry || ((const void *)scene_depth_entry == mv_main_depth',
     '(mv_main_or_rot(scene_entry) || ((const void *)scene_depth_entry == mv_main_depth'),
    ('runtime/gfx/gfx_gpu.c',
     'if ((const void *)scene_entry == mv_main_entry) { if (mv_psa) fsr_matched++; else fsr_unmatched++; }',
     'if (mv_main_or_rot(scene_entry)) { if (mv_psa) fsr_matched++; else fsr_unmatched++; }'),
    ('runtime/gfx/gfx_gpu.c',
     '(((const void *)scene_entry == mv_main_entry && mv_lit == mv_main_entry && !mv_want',
     '((mv_main_or_rot(scene_entry) && mv_lit == mv_main_entry && !mv_want'),
    ('runtime/gfx/gfx_gpu.c',
     'if (fsr_on() && tex && mv_main_entry && mv_lit && (const void *)scene_entry != mv_lit && (const void *)scene_entry != mv_main_entry && mv_ord > mv_lit_last_ord && tex->data == ((const TargetEntry *)mv_lit)->addr) fsr_run((TargetEntry *)mv_lit);',
     'if (fsr_on() && tex && mv_main_entry && mv_lit && !mv_nrot && (const void *)scene_entry != mv_lit && (const void *)scene_entry != mv_main_entry && mv_ord > mv_lit_last_ord && tex->data == ((const TargetEntry *)mv_lit)->addr) fsr_run((TargetEntry *)mv_lit);'),
    # Escolha persistente "pular abertura/videos" (settings skip_movies; override: RECOMP_SKIP_MOVIES)
    ("runtime/core/main.c",
     'const char *e = getenv("RECOMP_SKIP_MOVIES"); skip = e && *e == \'1\';',
     'const char *e = getenv("RECOMP_SKIP_MOVIES"); if (e) skip = *e == \'1\'; else { char b[8]; settings_str("skip_movies", "0", b, sizeof b); skip = *b == \'1\'; }'),
    # A americana pede a localizacao do Vita a cada 3 minutos, numa thread propria: sceLocationConfirm "dava certo" sem nada por tras, e a thread
    # esperava para sempre o fim da confirmacao. Os pedidos seguintes enchiam a fila (16), e o 18o parava o jogo com uns 54 minutos de sessao.
    # Com o erro, o jogo segue sem a localizacao, como depois de uma confirmacao negada. A europeia nao confirma
    ("runtime/core/main.c",
     "\t\t{0, 0} };\n\tuint32_t stub_ret = 0;\n",
     "\t\t{\"sceLocationConfirm\", 0x80101200u},   /* (D3) sem servico de localizacao: o jogo esperava para sempre a resposta */\n\t\t{0, 0} };\n\tuint32_t stub_ret = 0;\n"),
    # ---- Disgaea 3 PT-BR: START_pt.dat fora do app0 substitui Data/START.dat quando RECOMP_D3_START esta definido
    ('runtime/core/io.c',
     'const char *host_path_str(const char *p, char *buf, size_t n) {\n',
     r"""/* Disgaea 3 PT-BR: when game_text is pt-BR, START_pt.dat (<library>/traducao) stands in for app0:/Data/START.dat. */
extern const char *settings_str(const char *, const char *, char *, int);
static int d3_start_override_path(const char *p) {
	while (*p == '/' || *p == '\\') p++;
	if (!strncasecmp(p, "app0:", 5) || !strncasecmp(p, "app0/", 5)) p += 5;
	while (*p == '/' || *p == '\\') p++;
	char b[64]; size_t i = 0;
	for (; *p && i + 1 < sizeof b; p++) b[i++] = *p == '\\' ? '/' : *p;
	b[i] = 0;
	return !strcasecmp(b, "Data/START.dat");
}
static const char *d3_start_override(void) {
	const char *ov = getenv("RECOMP_D3_START");
	return ov && *ov ? ov : 0;
}
static int d3_start_default(char *out, size_t n) {
	char gtxt[16]; settings_str("game_text", "en", gtxt, sizeof gtxt);
	if (strncasecmp(gtxt, "pt", 2)) return 0;
	char base[PATH_MAX]; const char *app0 = host_app0();
	if (!realpath(app0, base)) snprintf(base, sizeof base, "%s", app0);
	for (char *q = base; *q; q++) if (*q == '\\') *q = '/';
	char *sl = strrchr(base, '/'); if (!sl) return 0;
	*sl = 0;
	snprintf(out, n, "%s/traducao/START_pt.dat", base);
	struct stat st;
	return stat(out, &st) == 0 && (st.st_mode & S_IFMT) == S_IFREG;
}
const char *host_path_str(const char *p, char *buf, size_t n) {
	if (d3_start_override_path(p)) {
		const char *ov = d3_start_override();
		if (ov) { snprintf(buf, n, "%s", ov); return buf; }
		if (d3_start_default(buf, n)) return buf;
	}
"""),
    ('runtime/core/io.c',
     'int guest_path_readonly(const char *hp) {\n\tstatic char app0[PATH_MAX]; static int have = -1;\n\tif (have < 0) have = realpath(host_app0(), app0) != 0;\n\tif (!have) return 0;\n\tchar rp[PATH_MAX];\n\tif (!realpath(hp, rp)) {\n\t\tchar dir[1024]; snprintf(dir, sizeof dir, "%s", hp);\n\t\tchar *sl = strrchr(dir, \'/\'); if (!sl) return 0;\n\t\t*sl = 0; if (!realpath(dir, rp)) return 0;\n\t}\n\tsize_t n = strlen(app0);\n\treturn !strncmp(rp, app0, n) && (rp[n] == 0 || rp[n] == \'/\');\n}\n',
     r"""static int d3_start_same(const char *rp) {
	const char *ov = d3_start_override();
	char def[PATH_MAX];
	if (!ov) { if (!d3_start_default(def, sizeof def)) return 0; ov = def; }
	char a[PATH_MAX], b[PATH_MAX];
	snprintf(a, sizeof a, "%s", rp); for (char *q = a; *q; q++) if (*q == '\\') *q = '/';
	if (!realpath(ov, b)) snprintf(b, sizeof b, "%s", ov);
	for (char *q = b; *q; q++) if (*q == '\\') *q = '/';
	return !strcasecmp(a, b);
}
int guest_path_readonly(const char *hp) {
	char rp[PATH_MAX];
	if (!realpath(hp, rp)) {
		char dir[1024]; snprintf(dir, sizeof dir, "%s", hp);
		char *sl = strrchr(dir, '/'); if (!sl) return 0;
		*sl = 0; if (!realpath(dir, rp)) return 0;
	}
	if (d3_start_same(rp)) return 1;
	static char app0[PATH_MAX]; static int have = -1;
	if (have < 0) have = realpath(host_app0(), app0) != 0;
	if (!have) return 0;
	size_t n = strlen(app0);
	return !strncmp(rp, app0, n) && (rp[n] == 0 || rp[n] == '/');
}
"""),
    # opcoes proprias do jogo no arquivo dele (nao vazam para outros jogos do Nativ)
    ("runtime/core/settings.c",
     '"menu_hint_shown", "controller_layout", "game_language", "bindings_own", NULL};',
     '"menu_hint_shown", "controller_layout", "game_language", "skip_movies", "ui_lang", "bindings_own", NULL};'),
    # ---- Disgaea 3: modo pixel-perfect das texturas originais, filtros de imagem (post.c + d3_fx.c no pack) e chaves
    ('runtime/core/settings.c',
     '"menu_hint_shown", "controller_layout", "game_language", "skip_movies", "ui_lang", "bindings_own", NULL};',
     '"tex_nearest", "d3_filter", "filter_strength", "game_text", "menu_hint_shown", "controller_layout", "game_language", "skip_movies", "ui_lang", "bindings_own", NULL};'),
    ('runtime/gfx/gfx_gpu.c',
     "static SDL_GPUSampler *tex_sampler(TexEntry *e, int minf, int magf, int addru, int addrv, int miplin) {\n\tint trilinear = (minf & 3) == 2 || miplin;   /* SCE_GXM_TEXTURE_FILTER_MIPMAP_LINEAR or the mip filter (gfx.h GFX_TEX_MIP_LINEAR): blend the two nearest levels */\n\tint mi = minf ? (trilinear ? 2 : 1) : trilinear ? 3 : 0;   /* the cache key keeps the mip mode too (it didn't: a texture sampled first with nearest mips kept that sampler for its trilinear draws) */\n\tminf = minf ? 1 : 0; magf = magf ? 1 : 0;\n",
     '/* Disgaea 3, "pixels perfeitos": as texturas originais sem bilinear, sem mip suave e sem anisotropico (setting tex_nearest,\n * ou RECOMP_TEX_NEAREST=1). O modo e lido a cada cena (gfx_gpu_begin_scene abaixo) e troca os samplers na hora. */\nstatic int d3_tex_nearest_cur = -1;\nstatic int d3_tex_nearest_want(void) {\n\textern int settings_int(const char *, int);\n\tconst char *e = getenv("RECOMP_TEX_NEAREST"); return e && *e ? atoi(e) != 0 : settings_int("tex_nearest", 0) != 0;\n}\nstatic SDL_GPUSampler *tex_sampler(TexEntry *e, int minf, int magf, int addru, int addrv, int miplin) {\n\tif (d3_tex_nearest_cur > 0) { minf = 0; magf = 0; miplin = 0; }\n\tint trilinear = (minf & 3) == 2 || miplin;   /* SCE_GXM_TEXTURE_FILTER_MIPMAP_LINEAR or the mip filter (gfx.h GFX_TEX_MIP_LINEAR): blend the two nearest levels */\n\tint mi = minf ? (trilinear ? 2 : 1) : trilinear ? 3 : 0;   /* the cache key keeps the mip mode too (it didn\'t: a texture sampled first with nearest mips kept that sampler for its trilinear draws) */\n\tminf = minf ? 1 : 0; magf = magf ? 1 : 0;\n'),
    ('runtime/gfx/gfx_gpu.c',
     '\t{ int a = aniso_want(); if (a != aniso_cur && gpu()) {   /* the anisotropy setting (first scene, or changed): samplers rebuilt */\n\t\tif (aniso_cur >= 0) { batch_flush("anisotropy change"); for (int i = 0; i < ntextures; i++) tex_release_samplers(&textures[i]); views_release_samplers(); }\n\t\taniso_cur = a; } }\n',
     '\t{ int a = aniso_want(); int nn = d3_tex_nearest_want(); if ((a != aniso_cur || nn != d3_tex_nearest_cur) && gpu()) {   /* the anisotropy / pixel-perfect setting (first scene, or changed): samplers rebuilt */\n\t\tif (aniso_cur >= 0) { batch_flush("anisotropy/pixel-perfect change"); for (int i = 0; i < ntextures; i++) tex_release_samplers(&textures[i]); views_release_samplers(); }\n\t\taniso_cur = a; d3_tex_nearest_cur = nn; } }\n'),
    ('runtime/gfx/post.c',
     'static SDL_GPUShader *shader(SDL_GPUDevice *gpu, const char *entry, SDL_GPUShaderStage stage) {\n\tSDL_GPUShaderCreateInfo ci = {0};\n\tif (SDL_GetGPUShaderFormats(gpu) & SDL_GPU_SHADERFORMAT_MSL) { ci.code = (const Uint8 *)post_msl; ci.code_size = sizeof post_msl; ci.entrypoint = entry; ci.format = SDL_GPU_SHADERFORMAT_MSL; }\n\telse {   /* Vulkan: the SPIR-V twins (runtime/gfx/shaders/post.vert, fxaa.frag, cas.frag; vk_shaders.h) */\n\t\tint v = !strcmp(entry, "post_vs"), f = !strcmp(entry, "fxaa_fs");\n\t\tci.code = (const Uint8 *)(v ? vk_post_vert : f ? vk_fxaa_frag : vk_cas_frag); ci.code_size = v ? sizeof vk_post_vert : f ? sizeof vk_fxaa_frag : sizeof vk_cas_frag;\n\t\tci.entrypoint = "main"; ci.format = SDL_GPU_SHADERFORMAT_SPIRV;\n\t}\n\tci.stage = stage;\n\tif (stage == SDL_GPU_SHADERSTAGE_FRAGMENT) { ci.num_samplers = 1; ci.num_uniform_buffers = 1; }\n\treturn SDL_CreateGPUShader(gpu, &ci);\n}\n',
     '/* ---- shaders do pack do jogo (packs/PCSB00098/d3_fx.c, registrado pelo construtor de d3_fx.c): filtros de imagem.\n * Sem pack, ficam os shaders e o comportamento de sempre. */\ntypedef struct { const char *msl; const uint32_t *post_vert; int post_vert_n; const uint32_t *fxaa_frag; int fxaa_frag_n; const uint32_t *cas_frag; int cas_frag_n; } D3PostPack;\nconst D3PostPack *d3_post_pack;\nstatic SDL_GPUShader *shader(SDL_GPUDevice *gpu, const char *entry, SDL_GPUShaderStage stage) {\n\tSDL_GPUShaderCreateInfo ci = {0};\n\tif (SDL_GetGPUShaderFormats(gpu) & SDL_GPU_SHADERFORMAT_MSL) {\n\t\tci.code = (const Uint8 *)(d3_post_pack ? d3_post_pack->msl : post_msl); ci.code_size = d3_post_pack ? (Uint32)strlen(d3_post_pack->msl) + 1 : sizeof post_msl;\n\t\tci.entrypoint = entry; ci.format = SDL_GPU_SHADERFORMAT_MSL;\n\t} else {   /* Vulkan: SPIR-V (vk_shaders.h, ou os do pack com os filtros) */\n\t\tint v = !strcmp(entry, "post_vs"), f = !strcmp(entry, "fxaa_fs");\n\t\tif (d3_post_pack) {\n\t\t\tci.code = (const Uint8 *)(v ? d3_post_pack->post_vert : f ? d3_post_pack->fxaa_frag : d3_post_pack->cas_frag);\n\t\t\tci.code_size = (Uint32)(4 * (v ? d3_post_pack->post_vert_n : f ? d3_post_pack->fxaa_frag_n : d3_post_pack->cas_frag_n));\n\t\t} else {\n\t\t\tci.code = (const Uint8 *)(v ? vk_post_vert : f ? vk_fxaa_frag : vk_cas_frag); ci.code_size = v ? sizeof vk_post_vert : f ? sizeof vk_fxaa_frag : sizeof vk_cas_frag;\n\t\t}\n\t\tci.entrypoint = "main"; ci.format = SDL_GPU_SHADERFORMAT_SPIRV;\n\t}\n\tci.stage = stage;\n\tif (stage == SDL_GPU_SHADERSTAGE_FRAGMENT) { ci.num_samplers = 1; ci.num_uniform_buffers = 1; }\n\treturn SDL_CreateGPUShader(gpu, &ci);\n}\n'),
    ('runtime/gfx/post.c',
     'static void pass(SDL_GPUCommandBuffer *cmd, SDL_GPUTexture *dst, SDL_GPULoadOp load, SDL_GPUGraphicsPipeline *p, SDL_GPUTexture *src,\n                 float vx, float vy, float vw, float vh, float sharp) {\n\tSDL_GPUColorTargetInfo ct = { .texture = dst, .load_op = load, .store_op = SDL_GPU_STOREOP_STORE, .clear_color = { 0, 0, 0, 1 } };\n\tSDL_GPURenderPass *rp = SDL_BeginGPURenderPass(cmd, &ct, 1, NULL);\n\tSDL_GPUViewport v = { vx, vy, vw, vh, 0.0f, 1.0f }; SDL_SetGPUViewport(rp, &v);\n\tSDL_BindGPUGraphicsPipeline(rp, p);\n\tSDL_GPUTextureSamplerBinding b = { .texture = src, .sampler = smp }; SDL_BindGPUFragmentSamplers(rp, 0, &b, 1);\n\tPostU u = { { 1.0f / vw, 1.0f / vh }, { vx, vy }, { sharp, 0, 0, 0 } };\n\tSDL_PushGPUFragmentUniformData(cmd, 0, &u, sizeof u);\n\tSDL_DrawGPUPrimitives(rp, 3, 1, 0, 0);\n\tSDL_EndGPURenderPass(rp);\n}\n',
     'static void pass(SDL_GPUCommandBuffer *cmd, SDL_GPUTexture *dst, SDL_GPULoadOp load, SDL_GPUGraphicsPipeline *p, SDL_GPUTexture *src,\n                 float vx, float vy, float vw, float vh, float sharp, float filter, float strength) {\n\tSDL_GPUColorTargetInfo ct = { .texture = dst, .load_op = load, .store_op = SDL_GPU_STOREOP_STORE, .clear_color = { 0, 0, 0, 1 } };\n\tSDL_GPURenderPass *rp = SDL_BeginGPURenderPass(cmd, &ct, 1, NULL);\n\tSDL_GPUViewport v = { vx, vy, vw, vh, 0.0f, 1.0f }; SDL_SetGPUViewport(rp, &v);\n\tSDL_BindGPUGraphicsPipeline(rp, p);\n\tSDL_GPUTextureSamplerBinding b = { .texture = src, .sampler = smp }; SDL_BindGPUFragmentSamplers(rp, 0, &b, 1);\n\tPostU u = { { 1.0f / vw, 1.0f / vh }, { vx, vy }, { sharp, filter, strength, 0 } };\n\tSDL_PushGPUFragmentUniformData(cmd, 0, &u, sizeof u);\n\tSDL_DrawGPUPrimitives(rp, 3, 1, 0, 0);\n\tSDL_EndGPURenderPass(rp);\n}\n'),
    ('runtime/gfx/post.c',
     'int post_present(SDL_GPUDevice *gpu, SDL_GPUCommandBuffer *cmd, SDL_GPUTexture *src, uint32_t sw, uint32_t sh, uint32_t levels,\n                 float px, float py, float pw, float ph, SDL_GPUTexture *swap, SDL_GPUTextureFormat swap_fmt, float dx, float dy, float dw, float dh) {\n\tconst char *e = getenv("RECOMP_POST_AA"), *k = getenv("RECOMP_SHARPEN");\n\textern int gfx_gpu_fsr_active(void);\n\tint aa = e ? atoi(e) != 0 : settings_int("post_aa", 1) != 0 && !gfx_gpu_fsr_active();   /* (FSR anti-aliases the 3D frame itself: FXAA over it would only blur) */\n\tfloat sharp = k ? (float)atof(k) : (float)settings_float("sharpen", 0.35);\n\tif (sharp < 0) sharp = 0; if (sharp > 1) sharp = 1;\n\tif ((!aa && sharp <= 0) || !src || dw < 1 || dh < 1 || !setup(gpu, swap_fmt)) return 0;\n\tSDL_GPUTexture *cur = src;\n\tif (aa) {   /* FXAA at the frame\'s own resolution, into a copy with the same mip levels (rebuilt from it) */\n\t\tif (!ensure(gpu, &aa_tex, &aa_w, &aa_h, &aa_l, sw, sh, levels)) return 0;\n\t\tpass(cmd, aa_tex, SDL_GPU_LOADOP_DONT_CARE, p_fxaa, src, 0, 0, (float)sw, (float)sh, 0);\n\t\tif (levels > 1) SDL_GenerateMipmapsForGPUTexture(cmd, aa_tex);\n\t\tcur = aa_tex;\n\t}\n\tuint32_t lv = 0;   /* the smallest level still at least the size it is drawn at (as window.c\'s own blit) */\n\twhile (lv + 1 < levels && ph / (float)(2u << lv) >= dh && pw / (float)(2u << lv) >= dw) lv++;\n\tif (sharp <= 0) {   /* AA only: the scaled blit straight into the swapchain */\n\t\tSDL_GPUBlitInfo bl = { .source = { .texture = cur, .mip_level = lv, .x = (Uint32)px >> lv, .y = (Uint32)py >> lv, .w = (Uint32)pw >> lv, .h = (Uint32)ph >> lv },\n\t\t\t.destination = { .texture = swap, .x = (Uint32)dx, .y = (Uint32)dy, .w = (Uint32)dw, .h = (Uint32)dh },\n\t\t\t.load_op = SDL_GPU_LOADOP_CLEAR, .clear_color = { 0, 0, 0, 1 }, .filter = SDL_GPU_FILTER_LINEAR };\n\t\tSDL_BlitGPUTexture(cmd, &bl);\n\t\treturn 1;\n\t}\n\t/* sharpening at output resolution: scale into a window-sized copy, then CAS into the swapchain\'s rect */\n\tuint32_t ow = (uint32_t)(dw + 0.5f), oh = (uint32_t)(dh + 0.5f);\n\tif (!ensure(gpu, &out_tex, &out_w, &out_h, NULL, ow, oh, 1)) return 0;\n\tSDL_GPUBlitInfo bl = { .source = { .texture = cur, .mip_level = lv, .x = (Uint32)px >> lv, .y = (Uint32)py >> lv, .w = (Uint32)pw >> lv, .h = (Uint32)ph >> lv },\n\t\t.destination = { .texture = out_tex, .w = ow, .h = oh }, .load_op = SDL_GPU_LOADOP_DONT_CARE, .filter = SDL_GPU_FILTER_LINEAR };\n\tSDL_BlitGPUTexture(cmd, &bl);\n\tpass(cmd, swap, SDL_GPU_LOADOP_CLEAR, p_cas, out_tex, dx, dy, (float)ow, (float)oh, sharp);\n\treturn 1;\n}\n',
     'int post_present(SDL_GPUDevice *gpu, SDL_GPUCommandBuffer *cmd, SDL_GPUTexture *src, uint32_t sw, uint32_t sh, uint32_t levels,\n                 float px, float py, float pw, float ph, SDL_GPUTexture *swap, SDL_GPUTextureFormat swap_fmt, float dx, float dy, float dw, float dh) {\n\tconst char *e = getenv("RECOMP_POST_AA"), *k = getenv("RECOMP_SHARPEN"), *fe = getenv("RECOMP_D3_FILTER"), *fs = getenv("RECOMP_FILTER_STRENGTH"), *nt = getenv("RECOMP_TEX_NEAREST");\n\textern int gfx_gpu_fsr_active(void);\n\tint nn = nt && *nt ? atoi(nt) != 0 : settings_int("tex_nearest", 0) != 0;   /* pixel-perfect mode: skip FXAA/CAS blur and use nearest scaling */\n\tint aa = e ? atoi(e) != 0 : settings_int("post_aa", 1) != 0 && !gfx_gpu_fsr_active() && !nn;   /* (FSR anti-aliases the 3D frame itself: FXAA over it would only blur) */\n\tfloat sharp = nn ? 0.0f : (k ? (float)atof(k) : (float)settings_float("sharpen", 0.35));\n\tif (sharp < 0) sharp = 0; if (sharp > 1) sharp = 1;\n\tint filter = fe && *fe ? atoi(fe) : settings_int("d3_filter", 0);\n\tfloat strength = fs && *fs ? (float)atof(fs) : (float)settings_float("filter_strength", 0.6);\n\tif (filter < 0) filter = 0; if (filter > 9) filter = 9;\n\tif (strength < 0) strength = 0; if (strength > 1) strength = 1;\n\tif (filter && strength <= 0) filter = 0;\n\tif ((!aa && sharp <= 0 && !filter) || !src || dw < 1 || dh < 1 || !setup(gpu, swap_fmt)) return 0;\n\tSDL_GPUTexture *cur = src;\n\tif (aa) {   /* FXAA at the frame\'s own resolution, into a copy with the same mip levels (rebuilt from it) */\n\t\tif (!ensure(gpu, &aa_tex, &aa_w, &aa_h, &aa_l, sw, sh, levels)) return 0;\n\t\tpass(cmd, aa_tex, SDL_GPU_LOADOP_DONT_CARE, p_fxaa, src, 0, 0, (float)sw, (float)sh, 0, 0, 0);\n\t\tif (levels > 1) SDL_GenerateMipmapsForGPUTexture(cmd, aa_tex);\n\t\tcur = aa_tex;\n\t}\n\tuint32_t lv = 0;   /* the smallest level still at least the size it is drawn at (as window.c\'s own blit) */\n\tif (!nn) while (lv + 1 < levels && ph / (float)(2u << lv) >= dh && pw / (float)(2u << lv) >= dw) lv++;\n\tSDL_GPUFilter blit_flt = nn ? SDL_GPU_FILTER_NEAREST : SDL_GPU_FILTER_LINEAR;\n\tif (sharp <= 0 && !filter) {   /* AA only: the scaled blit straight into the swapchain */\n\t\tSDL_GPUBlitInfo bl = { .source = { .texture = cur, .mip_level = lv, .x = (Uint32)px >> lv, .y = (Uint32)py >> lv, .w = (Uint32)pw >> lv, .h = (Uint32)ph >> lv },\n\t\t\t.destination = { .texture = swap, .x = (Uint32)dx, .y = (Uint32)dy, .w = (Uint32)dw, .h = (Uint32)dh },\n\t\t\t.load_op = SDL_GPU_LOADOP_CLEAR, .clear_color = { 0, 0, 0, 1 }, .filter = blit_flt };\n\t\tSDL_BlitGPUTexture(cmd, &bl);\n\t\treturn 1;\n\t}\n\t/* sharpening and picture filter at output resolution: scale into a window-sized copy, then CAS (+ filter) into the swapchain\'s rect */\n\tuint32_t ow = (uint32_t)(dw + 0.5f), oh = (uint32_t)(dh + 0.5f);\n\tif (!ensure(gpu, &out_tex, &out_w, &out_h, NULL, ow, oh, 1)) return 0;\n\tSDL_GPUBlitInfo bl = { .source = { .texture = cur, .mip_level = lv, .x = (Uint32)px >> lv, .y = (Uint32)py >> lv, .w = (Uint32)pw >> lv, .h = (Uint32)ph >> lv },\n\t\t.destination = { .texture = out_tex, .w = ow, .h = oh }, .load_op = SDL_GPU_LOADOP_DONT_CARE, .filter = blit_flt };\n\tSDL_BlitGPUTexture(cmd, &bl);\n\tpass(cmd, swap, SDL_GPU_LOADOP_CLEAR, p_cas, out_tex, dx, dy, (float)ow, (float)oh, sharp, (float)filter, strength);\n\treturn 1;\n}\n'),
    ('runtime/ui/window.c',
     '\t\t\t/* a frame with mip levels (window_present_gpu): the smallest level still at least the size it is\n\t\t\t * drawn at, so the last linear step shrinks by under 2x */\n\t\t\tuint32_t lv = 0;\n\t\t\tif (gsrc) while (lv + 1 < gl && ph2 / (float)(2u << lv) >= dh && pw2 / (float)(2u << lv) >= dw) lv++;\n\t\t\t/* FXAA and sharpening (post.c), or else the plain scaled blit */\n\t\t\textern int post_present(SDL_GPUDevice *, SDL_GPUCommandBuffer *, SDL_GPUTexture *, uint32_t, uint32_t, uint32_t, float, float, float, float, SDL_GPUTexture *, SDL_GPUTextureFormat, float, float, float, float);\n\t\t\tif (!post_present(gpu, cmd, gsrc ? gsrc : src_tex, sw, sh, gsrc ? gl : 1, px, py, pw2, ph2, swap, SDL_GetGPUSwapchainTextureFormat(gpu, win), dx, dy, dw, dh)) {\n\t\t\t\tSDL_GPUBlitInfo blit = {\n\t\t\t\t\t.source = { .texture = gsrc ? gsrc : src_tex, .mip_level = lv, .x = (Uint32)px >> lv, .y = (Uint32)py >> lv, .w = (Uint32)pw2 >> lv, .h = (Uint32)ph2 >> lv },\n\t\t\t\t\t.destination = { .texture = swap, .x = (Uint32)dx, .y = (Uint32)dy, .w = (Uint32)dw, .h = (Uint32)dh },\n\t\t\t\t\t.load_op = SDL_GPU_LOADOP_CLEAR, .clear_color = { 0, 0, 0, 1 }, .filter = SDL_GPU_FILTER_LINEAR,\n\t\t\t\t};\n\t\t\t\tSDL_BlitGPUTexture(cmd, &blit);\n\t\t\t}',
     '\t\t\t/* a frame with mip levels (window_present_gpu): the smallest level still at least the size it is\n\t\t\t * drawn at, so the last linear step shrinks by under 2x (skipped in pixel-perfect nearest mode) */\n\t\t\tconst char *nt = getenv("RECOMP_TEX_NEAREST");\n\t\t\tint nn = nt && *nt ? atoi(nt) != 0 : settings_int("tex_nearest", 0) != 0;\n\t\t\tuint32_t lv = 0;\n\t\t\tif (gsrc && !nn) while (lv + 1 < gl && ph2 / (float)(2u << lv) >= dh && pw2 / (float)(2u << lv) >= dw) lv++;\n\t\t\t/* FXAA and sharpening (post.c), or else the plain scaled blit */\n\t\t\textern int post_present(SDL_GPUDevice *, SDL_GPUCommandBuffer *, SDL_GPUTexture *, uint32_t, uint32_t, uint32_t, float, float, float, float, SDL_GPUTexture *, SDL_GPUTextureFormat, float, float, float, float);\n\t\t\tif (!post_present(gpu, cmd, gsrc ? gsrc : src_tex, sw, sh, gsrc ? gl : 1, px, py, pw2, ph2, swap, SDL_GetGPUSwapchainTextureFormat(gpu, win), dx, dy, dw, dh)) {\n\t\t\t\tSDL_GPUBlitInfo blit = {\n\t\t\t\t\t.source = { .texture = gsrc ? gsrc : src_tex, .mip_level = lv, .x = (Uint32)px >> lv, .y = (Uint32)py >> lv, .w = (Uint32)pw2 >> lv, .h = (Uint32)ph2 >> lv },\n\t\t\t\t\t.destination = { .texture = swap, .x = (Uint32)dx, .y = (Uint32)dy, .w = (Uint32)dw, .h = (Uint32)dh },\n\t\t\t\t\t.load_op = SDL_GPU_LOADOP_CLEAR, .clear_color = { 0, 0, 0, 1 }, .filter = nn ? SDL_GPU_FILTER_NEAREST : SDL_GPU_FILTER_LINEAR,\n\t\t\t\t};\n\t\t\t\tSDL_BlitGPUTexture(cmd, &blit);\n\t\t\t}'),
    # ---- Fonte com glifos japoneses no F10 (quatro idiomas: PT-BR/EN/ES/JA)
    ('runtime/ui/ui_theme.h',
     r'''inline ImFont *load_system_font(ImGuiIO &io) {
	static const char *const faces[] = {"/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc", "C:\\Windows\\Fonts\\segoeui.ttf",
		"/usr/share/fonts/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
		"/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/cantarell/Cantarell-VF.otf", 0};
	for (int i = 0; faces[i]; i++) { struct stat st; if (stat(faces[i], &st) == 0) if (ImFont *f = io.Fonts->AddFontFromFileTTF(faces[i])) return f; }
	return io.Fonts->AddFontDefaultVector();
}''',
     r'''inline ImFont *load_system_font(ImGuiIO &io) {
	static const char *const faces[] = {"/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc", "C:\\Windows\\Fonts\\segoeui.ttf",
		"/usr/share/fonts/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
		"/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/cantarell/Cantarell-VF.otf", 0};
	ImFont *f = nullptr;
	for (int i = 0; faces[i]; i++) { struct stat st; if (stat(faces[i], &st) == 0 && (f = io.Fonts->AddFontFromFileTTF(faces[i]))) break; }
	if (!f) f = io.Fonts->AddFontDefaultVector();
	/* Disgaea 3 port menu in four languages: merge Japanese glyphs into the UI face (system font, not shipped). */
	static const char *const jp[] = {"C:\\Windows\\Fonts\\YuGothM.ttc", "C:\\Windows\\Fonts\\msgothic.ttc",
		"/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", 0};
	for (int i = 0; jp[i]; i++) {
		struct stat st; if (stat(jp[i], &st) != 0) continue;
		ImFontConfig cfg; cfg.MergeMode = true;
		if (io.Fonts->AddFontFromFileTTF(jp[i], 0.0f, &cfg, io.Fonts->GetGlyphRangesJapanese())) break;
	}
	return f;
}'''),
    # ---- Taxa de atualizacao do monitor exposta ao menu F10 (re-lida quando a janela muda de tela)
    ('runtime/ui/window.c',
     r'''static volatile uint32_t win_pw, win_ph;   /* the swapchain's size in pixels, as the present loop last saw it */''',
     r'''static volatile uint32_t win_pw, win_ph;   /* the swapchain's size in pixels, as the present loop last saw it */
static volatile float win_refresh_hz = 60.0f;   /* the current display's refresh rate, for the port's F10 info */'''),
    ('runtime/ui/window.c',
     r'''void window_pixel_size(uint32_t *w, uint32_t *h) { *w = win_pw; *h = win_ph; }''',
     r'''void window_pixel_size(uint32_t *w, uint32_t *h) { *w = win_pw; *h = win_ph; }
float window_refresh_hz(void) { return __atomic_load_n(&win_refresh_hz, __ATOMIC_RELAXED); }'''),
    ('runtime/ui/window.c',
     r'''			const SDL_DisplayMode *dm = SDL_GetCurrentDisplayMode(SDL_GetDisplayForWindow(win));
			const uint64_t period = (uint64_t)(1e6 / (dm && dm->refresh_rate > 1 ? dm->refresh_rate : 60.0f));''',
     r'''			const SDL_DisplayMode *dm = SDL_GetCurrentDisplayMode(SDL_GetDisplayForWindow(win));
			if (dm && dm->refresh_rate > 1) __atomic_store_n(&win_refresh_hz, dm->refresh_rate, __ATOMIC_RELAXED);
			const uint64_t period = (uint64_t)(1e6 / (dm && dm->refresh_rate > 1 ? dm->refresh_rate : 60.0f));'''),
    ('runtime/ui/window.c',
     r'''				const SDL_DisplayMode *dm = SDL_GetCurrentDisplayMode(SDL_GetDisplayForWindow(win));
				if (dm && dm->refresh_rate > 1) refresh_ms = 1000.0f / dm->refresh_rate;''',
     r'''				const SDL_DisplayMode *dm = SDL_GetCurrentDisplayMode(SDL_GetDisplayForWindow(win));
				if (dm && dm->refresh_rate > 1) { refresh_ms = 1000.0f / dm->refresh_rate; __atomic_store_n(&win_refresh_hz, dm->refresh_rate, __ATOMIC_RELAXED); }'''),

    # a folha de botoes do jogo (packs/PCSB00098/d3_botoes.c): redesenhada quando muda o aparelho em uso
    ("runtime/gfx/gfx_gpu.c",
     "render targets */\ntypedef struct {\n\tuint32_t addr, width, height, stride, format;\n",
     """render targets */
/* a folha de botoes (texpack.c folha): por cima da original ou da HD entra a do aparelho em uso */
int (*texpack_folha)(int op, uint64_t key, const void *t);   /* 0: o numero do desenho atual (0: a do jogo), se key for a folha, ou -1; 1: prepara; 2: terminou */
static TexEntry *get_texture_folha(const GfxTexture *t) {
	TexEntry *e = get_texture(t); int rev;
	if (!e || !texpack_folha || !e->hdkey || (rev = texpack_folha(0, e->hdkey, 0)) < 0) return e;
	static SDL_GPUTexture *feita; static int feita_rev;
	const int mode = texpack_api->enabled();
	if (!rev) { if (feita && e->tex == feita) { feita = 0; upload_texture(e, t); tex_account(e); } return e; }
	if ((feita && e->tex == feita && feita_rev == rev) || !texpack_folha(1, e->hdkey, t)) return e;
	e->hd = 1; e->hdmode = 1; e = get_texture(t); texpack_folha(2, 0, 0);
	if (e->hd == 2) { feita = e->tex; feita_rev = rev; }
	e->hdmode = (uint8_t)mode; return e;
}
#define get_texture get_texture_folha
typedef struct {
	uint32_t addr, width, height, stride, format;
"""),
    # tela cheia nas placas AMD: a SDL pede ao swapchain tantas imagens quantos os quadros em voo, e a AMD aceita 1 so em tela cheia; com vsync
    # o jogo travava esperando a proxima imagem (issue 1, Radeon do Ryzen 5 5600GT). Com mailbox a SDL ja pede 3
    ("runtime/ui/window.c",
     '\t\tif (frames_in_flight < 1) frames_in_flight = 1; if (frames_in_flight > 3) frames_in_flight = 3;\n',
     '\t\tif (frames_in_flight < 1) frames_in_flight = 1; if (frames_in_flight > 3) frames_in_flight = 3;\n#ifdef _WIN32\n\t\tif (frames_in_flight < 2 && !self_paced && !strcmp(SDL_GetGPUDeviceDriver(gpu), "vulkan")) frames_in_flight = 2;   /* (D3) nunca uma imagem so */\n#endif\n'),
    # as teclas escolhidas dentro do jogo (packs/PCSB00098/d3_opcoes.c)
    ("runtime/ui/window.c",
     "\t\t\tif (e.type == SDL_EVENT_KEY_DOWN && !e.key.repeat && e.key.key == SDLK_F10) { overlay_toggle();",
     "\t\t\tif (pack_tecla && (e.type == SDL_EVENT_KEY_DOWN || e.type == SDL_EVENT_KEY_UP) && pack_tecla(e.type == SDL_EVENT_KEY_DOWN && !e.key.repeat, (int)e.key.key)) continue;\n"
     "\t\t\tif (e.type == SDL_EVENT_KEY_DOWN && !e.key.repeat && e.key.key == SDLK_F10) { overlay_toggle();"),
    ("runtime/ui/window.c",
     "typedef struct { const char *key, *label, *def; uint32_t bit; SDL_Keycode kc; int held; } KbBind;\n",
     "typedef struct { const char *key, *label, *def; uint32_t bit; SDL_Keycode kc; int held; } KbBind;\nint (*pack_tecla)(int aperta, int tecla);   /* (D3) as opcoes do pack esperam uma tecla: 1 = ficou com ela */\n"),
    # o contador de FPS do pack (f10_d3.inc)
    ("runtime/core/metrics.c",
     "static double window_fps_stats(uint64_t now) {\n",
     """/* (D3) os ultimos quadros do jogo, do mais novo para o mais antigo, e as medias, para o contador desenhado pelo pack */
int metrics_quadros(float *ms, int max, double *fps, double *media, double *pior1) {
	double mais; int n = 0; pthread_mutex_lock(&mx); const uint64_t agora = now_us(); game_frame_stats(agora, fps, media, &mais, pior1);
	for (; n < gring_n && n < max; n++) ms[n] = (float)(gring[(gring_head - 1 - n + RING_CAP) % RING_CAP].dur_us / 1000.0);
	pthread_mutex_unlock(&mx); return n;
}
static double window_fps_stats(uint64_t now) {
"""),
    ("runtime/ui/overlay.cpp",
     "\tif (g_nosd) {   /* the overlay: a translucent dark panel",
     "\tif (g_nosd && !d3_fps_desenha(dl, g_bar_h * g_bar_vis)) {   /* the overlay: a translucent dark panel"),
    # a platina de quem ja tinha todos os outros trofeus
    ("runtime/core/trophy.c",
     "static void h_create_context(Cpu *c) {   /* (SceNpTrophyContext *,",
     """static void platina_atrasada(Ctx *x) {
	for (int p = 0; p < MAXTROPHY; p++) {
		if (!x->t[p].used || x->t[p].grade != GRADE_PLATINUM || unlocked(x, p)) continue;
		int conta = 0, todos = 1; for (int k = 0; k < MAXTROPHY; k++) if (k != p && x->t[k].used && x->t[k].pid == p) { conta++; todos &= unlocked(x, k) != 0; }
		if (conta && todos) { unlock(x, p); save_unlocks(x); overlay_toast_titled("Platinum trophy", x->t[p].name, 30.0); }   /* (o jogo ainda esta abrindo) */
	}
}
static void h_create_context(Cpu *c) {   /* (SceNpTrophyContext *,"""),
    ("runtime/core/trophy.c", "\tload_unlocks(x);\n\tx->used = 1;\n", "\tload_unlocks(x);\n\tplatina_atrasada(x);\n\tx->used = 1;\n"),
    # os trofeus no RecompLauncher (packs/PCSB00098/d3_conquistas.c). A platina fica de fora: completar a lista de la ja vale por ela
    ("runtime/core/trophy.c",
     "static void unlock(Ctx *x, int id) {\n",
     "void (*pack_trofeu)(int id, int antigo); int (*pack_sem_aviso)(void);   /* (D3) o pack ve cada trofeu; e o aviso, se outro programa ja o mostra */\n"
     "static void unlock(Ctx *x, int id) {\n\tif (pack_trofeu && x->t[id].grade != GRADE_PLATINUM) pack_trofeu(id, 0);\n"),
    ("runtime/core/trophy.c",
     "\toverlay_toast_titled(title, x->t[id].name, 4.0);\n",
     "\tif (x->t[id].grade != GRADE_PLATINUM && pack_sem_aviso && pack_sem_aviso()) return;\n\toverlay_toast_titled(title, x->t[id].name, 4.0);\n"),
    ("runtime/core/trophy.c",
     "\tfprintf(stderr, \"    trophy: %s \\\"%s\\\": %d trophies\\n\", comm, x->title, x->count);\n",
     "\tfor (int id = 0; pack_trofeu && id < MAXTROPHY; id++) if (unlocked(x, id) && x->t[id].grade != GRADE_PLATINUM) pack_trofeu(id, 1);   /* (D3) os que a pessoa ja tinha */\n"
     "\tfprintf(stderr, \"    trophy: %s \\\"%s\\\": %d trophies\\n\", comm, x->title, x->count);\n"),
    ("runtime/core/io.c",
     "static void h_io_open(Cpu *c) {   /* (path, SCE_O_* flags, mode) -> fd */\n",
     "void (*pack_save_lido)(void);   /* (D3) o jogo abriu um save para ler */\nstatic void h_io_open(Cpu *c) {   /* (path, SCE_O_* flags, mode) -> fd */\n"),
    ("runtime/core/io.c",
     "\tint fd = open(hp, mode, 0644), e = errno;\n",
     "\tint fd = open(hp, mode, 0644), e = errno;\n\tif (pack_save_lido && fd >= 0 && mode == O_RDONLY && !strncmp(gp, \"savedata0:\", 10)) pack_save_lido();\n"),
    # o pulo de quadro do jogo nos golpes (packs/PCSB00098/d3_ritmo.c)
    ("runtime/core/sysmem.c",
     "static void h_time(Cpu *c) { uint64_t t = guest_time_us(); if (A0) WR64(A0, t); RET(0); }\n",
     "void (*pack_hora)(Cpu *c, uint32_t saida);   /* (D3) o pack ve a hora que o jogo acabou de ler */\n"
     "static void h_time(Cpu *c) { const uint32_t saida = A0; uint64_t t = guest_time_us(); if (saida) WR64(saida, t); RET(0); if (pack_hora) pack_hora(c, saida); }\n"),
    # a janela de salvar/carregar com o controle: o ImGui so olhava o primeiro controle da lista de quando o jogo abriu, e a janela ignorava um
    # controle ligado ou religado depois. Agora ela (e o F10) usa sempre o controle do jogo. No Android o modo e outro (construir_apk.py)
    ("runtime/ui/overlay.cpp",
     "static void render_frame(SDL_GPUCommandBuffer *cmd, SDL_GPUTexture *target, uint32_t w, uint32_t h, double dt_s, bool have_window, void (*build)(void) = build_ui) {\n",
     """static SDL_Gamepad *g_d3_pad;   /* (D3) o controle que o jogo usa agora (window.c), ou nulo */
extern "C" void overlay_controle(SDL_Gamepad *p) {
	static bool pronto;
	if (!g_ctx || !g_has_window || (pronto && p == g_d3_pad)) return;
	ImGui::SetCurrentContext(g_ctx); g_d3_pad = p; pronto = true;
	ImGui_ImplSDL3_SetGamepadMode(ImGui_ImplSDL3_GamepadMode_Manual, p ? &g_d3_pad : nullptr, p ? 1 : 0);
}
static void render_frame(SDL_GPUCommandBuffer *cmd, SDL_GPUTexture *target, uint32_t w, uint32_t h, double dt_s, bool have_window, void (*build)(void) = build_ui) {
"""),
    ("runtime/ui/window.c",
     "\t\t\tif (overlay_is_open()) { overlay_process_event(&e); continue; }\n",
     """#ifndef __ANDROID__
			/* (D3) ligar e desligar o controle vale tambem com o menu ou a janela de saves aberta; e a tecla solta sempre chega a eles:
			 * o Enter que fechou a janela ficava preso, e a proxima ignorava todos os botoes */
			const int d3_liga = e.type == SDL_EVENT_GAMEPAD_ADDED || e.type == SDL_EVENT_GAMEPAD_REMOVED;
			if (e.type == SDL_EVENT_KEY_UP && !overlay_is_open() && !overlay_dialog_active()) overlay_process_event(&e);
#else
			const int d3_liga = 0;
#endif
			if (overlay_is_open()) { overlay_process_event(&e); if (!d3_liga) continue; }
"""),
    ("runtime/ui/window.c",
     "\t\t\tif (overlay_dialog_active()) { overlay_process_event(&e); continue; }\n",
     "\t\t\tif (!d3_liga && overlay_dialog_active()) { overlay_process_event(&e); continue; }\n"),
    ("runtime/ui/window.c",
     "\t\t\tif (e.type == SDL_EVENT_GAMEPAD_REMOVED && pad && SDL_GetGamepadID(pad) == e.gdevice.which) { SDL_CloseGamepad(pad); pad = 0;",
     """#ifndef __ANDROID__
			{ extern void overlay_controle(SDL_Gamepad *); overlay_controle(e.type == SDL_EVENT_GAMEPAD_REMOVED && pad && SDL_GetGamepadID(pad) == e.gdevice.which ? 0 : pad); }   /* (D3) antes de fechar */
#endif
			if (e.type == SDL_EVENT_GAMEPAD_REMOVED && pad && SDL_GetGamepadID(pad) == e.gdevice.which) { SDL_CloseGamepad(pad); pad = 0;"""),
    # visual gotico Disgaea D2 (obsidiana / prata / ouro / carmesim) no overlay F10 e toasts de trofeu
    ("runtime/ui/ui_theme.h",
     "inline const ImVec4 bg(0.071f, 0.078f, 0.098f, 1), surface(0.102f, 0.114f, 0.141f, 1), card(0.125f, 0.141f, 0.173f, 1),\n"
     "\tcard_hi(0.149f, 0.168f, 0.204f, 1), border(0.173f, 0.192f, 0.231f, 1), text(0.914f, 0.902f, 0.875f, 1), muted(0.565f, 0.592f, 0.639f, 1),\n"
     "\taccent(0.941f, 0.706f, 0.298f, 1), accent_hi(0.961f, 0.773f, 0.424f, 1), accent_ink(0.10f, 0.08f, 0.04f, 1),\n"
     "\tready(0.345f, 0.761f, 0.545f, 1), warn(0.910f, 0.639f, 0.239f, 1), error(0.898f, 0.376f, 0.353f, 1),\n",
     "inline const ImVec4 bg(0.039f, 0.047f, 0.071f, 1), surface(0.067f, 0.078f, 0.118f, 1), card(0.086f, 0.102f, 0.149f, 1),\n"
     "\tcard_hi(0.133f, 0.149f, 0.192f, 1), border(0.243f, 0.271f, 0.329f, 1), text(0.949f, 0.933f, 0.894f, 1), muted(0.710f, 0.741f, 0.796f, 1),\n"
     "\taccent(0.851f, 0.651f, 0.282f, 1), accent_hi(0.941f, 0.765f, 0.369f, 1), accent_ink(0.08f, 0.05f, 0.02f, 1),\n"
     "\tready(0.290f, 0.871f, 0.502f, 1), warn(0.941f, 0.765f, 0.369f, 1), error(0.784f, 0.196f, 0.275f, 1),\n"),
    ("runtime/ui/ui_theme.h",
     "c[ImGuiCol_Button] = card_hi; c[ImGuiCol_ButtonHovered] = ImVec4(0.20f, 0.22f, 0.27f, 1);\n"
     "\tc[ImGuiCol_ButtonActive] = ImVec4(0.24f, 0.26f, 0.32f, 1);",
     "c[ImGuiCol_Button] = card_hi; c[ImGuiCol_ButtonHovered] = ImVec4(0.639f, 0.149f, 0.220f, 1);\n"
     "\tc[ImGuiCol_ButtonActive] = ImVec4(0.784f, 0.196f, 0.275f, 1);"),
]


def fim(msg): diz("ERRO: " + msg); sys.exit(1)


def roda(cmd, passo=None):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    for l in p.stdout:
        diz(l.rstrip())
        if passo: passo(l.rstrip())
    return p.wait()


def andamento():
    """fn(feito, total): escreve "  andamento: N%" quando N muda (recomplauncher.Andamento le, para a barra do launcher)"""
    ult = [-1]
    def passo(feito, total):
        n = min(100, feito * 100 // max(1, total))
        if n > ult[0]: ult[0] = n; diz(f"  andamento: {n}%")
    return passo


def compilando(recomp):
    """fn(linha) para o roda() da compilacao: quanto do C gerado ja foi compilado, em bytes (os arquivos vao de poucos KB a 20 MB)"""
    faltam, feito, passo = {}, [0], andamento()
    def atual(p):   # o Nativ grava ao lado do objeto (.from) a data e o tamanho do .c de que ele saiu, e pula os iguais
        st = os.stat(p)
        for o in glob.glob(os.path.join(glob.escape(recomp), "obj_win*", glob.escape(os.path.basename(p)[:-2]) + ".o.from")):
            with open(o, encoding="utf-8", errors="replace") as f:
                if f"\t{st.st_mtime_ns}\t{st.st_size}" in f.read(): return True
        return False
    def linha(l):
        m = re.match(r"  \S.* (\S+\.c)( \(|$)", l)
        if not m: return
        try:
            if not faltam:
                faltam.update({os.path.basename(p): os.path.getsize(p) for p in glob.glob(os.path.join(glob.escape(recomp), "*.c"))
                               if os.path.basename(p) == m[1] or not atual(p)})
                faltam["total"] = sum(faltam.values())
        except OSError: return   # so a barra depende disto
        feito[0] += faltam.pop(m[1], 0)
        passo(feito[0], faltam["total"])
    return linha


def self_para_elf(path):
    """SELF com segmentos em claro (talvez comprimidos) -> ELF. Recusa o que ainda estiver criptografado."""
    b = open(path, "rb").read()
    if b[:4] == b"\x7fELF": return b
    if b[:4] != b"SCE\0": fim(f"{path} ainda esta criptografado ou nao e um executavel do Vita")
    h = HDR.unpack_from(b, 0)
    tam, elf_off, ph_off, seg_off = h[6], h[11], h[12], h[14]
    eh = b[elf_off:elf_off + 52]
    if eh[:4] != b"\x7fELF": fim(f"{path}: cabecalho ELF ausente")
    e_phoff, = struct.unpack_from("<I", eh, 0x1c)
    esz, n = struct.unpack_from("<HH", eh, 0x2a)
    out = bytearray(tam); out[:52] = eh
    ph = b[ph_off:ph_off + esz * n]; out[e_phoff:e_phoff + len(ph)] = ph
    for i in range(n):
        off, = struct.unpack_from("<I", ph, i * esz + 4); fsz, = struct.unpack_from("<I", ph, i * esz + 16)
        s, ln, comp, _ = struct.unpack_from("<QQQQ", b, seg_off + i * 32)
        if not fsz: continue
        d = b[s:s + ln]
        if comp == 2:
            try: d = zlib.decompress(d)
            except zlib.error: fim(f"{path}: segmento {i} ilegivel (executavel ainda criptografado)")
        if len(d) != fsz: fim(f"{path}: segmento {i} com tamanho inesperado (executavel ainda criptografado?)")
        out[off:off + fsz] = d
    return bytes(out)


def ler_elf(path):
    """Usa <path>.elf se ja estiver descriptografado (ex.: de .pkg via vitadecrypt); senao converte o SELF."""
    elf_path = path + ".elf"
    if os.path.isfile(elf_path):
        with open(elf_path, "rb") as f:
            b = f.read()
        if b[:4] == b"\x7fELF":
            return b
    return self_para_elf(path)


def sha_do_pack():
    return regioes.SHA[TITLE]


def corrige_overlay_d3(nativ):
    """F10 > Game: secao Disgaea 3 (PT-BR/EN/ES/JA), so no build deste pack (RECOMP_D3_PAGE=1)"""
    p = os.path.join(nativ, "runtime", "ui", "overlay.cpp")
    with open(p, encoding="utf-8", newline="") as f: t = f.read()
    with open(os.path.join(AQUI, "packs", regioes.EU, "f10_d3.inc"), encoding="utf-8") as f: fn = f.read().rstrip("\r\n")
    mark = "static void page_game(void) {\n\tprefs_load();\n\tif (!ui::rows_begin(\"game\")) return;\n"
    call = mark + "\td3_game_rows();\n"
    inicio = t.find("/* Disgaea 3 port options:")
    if inicio >= 0:
        fim_bloco = t.find("static void page_game(void) {", inicio)
        if fim_bloco < 0: fim("runtime/ui/overlay.cpp: bloco do F10 Disgaea 3 sem page_game")
        cauda = t[fim_bloco:]
        if mark not in cauda: fim("runtime/ui/overlay.cpp nao e o do Nativ v0.1.6: use essa versao")
        if call not in cauda: cauda = cauda.replace(mark, call, 1)
        novo = t[:inicio] + fn + "\n" + cauda
    else:
        if t.count(mark) != 1: fim("runtime/ui/overlay.cpp nao e o do Nativ v0.1.6: use essa versao")
        novo = t.replace(mark, fn + "\n" + call)
    blk = '\tif (game_option("frame_rate")) {'
    blk2 = '\tif (game_option("frame_rate") && !(std::getenv("RECOMP_D3_PAGE") && !std::strcmp(std::getenv("RECOMP_D3_PAGE"), "1"))) {'
    if novo.count(blk) == 1 and blk2 not in novo: novo = novo.replace(blk, blk2, 1)
    if novo == t: return
    with open(p, "w", encoding="utf-8", newline="") as f: f.write(novo)
    diz("Correcao F10 Disgaea 3 aplicada")


def atualiza_texpack_gpu_texto(t):
    """Troca o bloco TexpackApi das versoes anteriores em runtime/gfx/gfx_gpu.c pelo atual (pack do Vita3K por assinatura exata)."""
    api = 'typedef struct { int (*enabled)(void); int (*want)(uint64_t); uint8_t *(*take)(uint64_t, int *, int *, int *, int *); int (*dumping)(uint64_t, uint32_t); void (*dump)(uint64_t, uint32_t, int, int, int, int, uint8_t *); void (*ident)(uint64_t, const void *); } TexpackApi;'
    up = '\tif (texpack_api->dumping(e->hdkey, t->data)) {\n\t\tuint8_t *px = malloc(4u * t->width * t->height);\n\t\tif (px) { GfxTexture l0; gfx_texture_level(t, 0, &l0); gfx_decode_texture_rgba8(&l0, px); texpack_api->dump(e->hdkey, t->format, t->width, t->height, t->u_mode, t->v_mode, px); }\n\t}\n\tconst int mode = texpack_api->enabled();\n\te->hdmode = (uint8_t)mode;\n\tif (mode == 1) texpack_api->ident(e->hdkey, t);\n\tif (mode && texpack_api->want(e->hdkey)) e->hd = 1;'
    get = '\t\te->hdmode = (uint8_t)mode;\n\t\tif (mode == 1) texpack_api->ident(e->hdkey, t);\n\t\tif (texpack_api->want(e->hdkey)) e->hd = 1;\n\t}'
    antigos = (
        ('typedef struct { int (*enabled)(void); int (*want)(uint64_t); uint8_t *(*take)(uint64_t, int *, int *, int *, int *); int (*dumping)(uint64_t, uint32_t); void (*dump)(uint64_t, uint32_t, int, int, int, int, uint8_t *); int (*want_match)(uint64_t, uint32_t, int, int); void (*match)(uint64_t, int, int, uint8_t *); } TexpackApi;', api),
        ('\tconst int want_dump = texpack_api->dumping(e->hdkey, t->data);\n\tconst int mode = texpack_api->enabled();\n\te->hdmode = (uint8_t)mode;\n\tif (mode && texpack_api->want(e->hdkey)) e->hd = 1;\n\tconst int want_v3k = mode == 1 && !e->hd && texpack_api->want_match && texpack_api->want_match(e->hdkey, t->data, t->width, t->height);\n\tif (want_dump || want_v3k) {\n\t\tuint8_t *px = malloc(4u * t->width * t->height);\n\t\tif (px) {\n\t\t\tGfxTexture l0; gfx_texture_level(t, 0, &l0); gfx_decode_texture_rgba8(&l0, px);\n\t\t\tif (want_dump && want_v3k) {\n\t\t\t\tuint8_t *px2 = malloc(4u * t->width * t->height);\n\t\t\t\tif (px2) { memcpy(px2, px, 4u * t->width * t->height); texpack_api->match(e->hdkey, t->width, t->height, px2); e->hd = 1; }\n\t\t\t\ttexpack_api->dump(e->hdkey, t->format, t->width, t->height, t->u_mode, t->v_mode, px);\n\t\t\t} else if (want_dump) {\n\t\t\t\ttexpack_api->dump(e->hdkey, t->format, t->width, t->height, t->u_mode, t->v_mode, px);\n\t\t\t} else {\n\t\t\t\ttexpack_api->match(e->hdkey, t->width, t->height, px);\n\t\t\t\te->hd = 1;\n\t\t\t}\n\t\t}\n\t}', up),
        ('\t\te->hdmode = (uint8_t)mode;\n\t\tif (texpack_api->want(e->hdkey)) e->hd = 1;\n\t\telse if (mode == 1 && texpack_api->want_match && texpack_api->want_match(e->hdkey, t->data, t->width, t->height)) {\n\t\t\tuint8_t *px = malloc(4u * t->width * t->height);\n\t\t\tif (px) { GfxTexture l0; gfx_texture_level(t, 0, &l0); gfx_decode_texture_rgba8(&l0, px); texpack_api->match(e->hdkey, t->width, t->height, px); e->hd = 1; }\n\t\t}\n\t}', get),
        ('typedef struct { int (*enabled)(void); int (*want)(uint64_t); uint8_t *(*take)(uint64_t, int *, int *, int *, int *); int (*dumping)(uint64_t, uint32_t); void (*dump)(uint64_t, uint32_t, int, int, int, int, uint8_t *); } TexpackApi;', api),
        ('\tif (texpack_api->dumping(e->hdkey, t->data)) {\n\t\tuint8_t *px = malloc(4u * t->width * t->height);\n\t\tif (px) { GfxTexture l0; gfx_texture_level(t, 0, &l0); gfx_decode_texture_rgba8(&l0, px); texpack_api->dump(e->hdkey, t->format, t->width, t->height, t->u_mode, t->v_mode, px); }\n\t}\n\tconst int mode = texpack_api->enabled();\n\te->hdmode = (uint8_t)mode;\n\tif (mode && texpack_api->want(e->hdkey)) e->hd = 1;', up),
        ('\t\te->hdmode = (uint8_t)mode;\n\t\tif (texpack_api->want(e->hdkey)) e->hd = 1;\n\t}', get),
    )
    for velho, novo in antigos:
        if novo not in t: t = t.replace(velho, novo, 1)
    return t


def _atualiza_texpack_gpu(nativ):
    p = os.path.join(nativ, "runtime", "gfx", "gfx_gpu.c")
    with open(p, encoding="utf-8", newline="") as f: t = f.read()
    nt = atualiza_texpack_gpu_texto(t)
    if nt != t:
        with open(p, "w", encoding="utf-8", newline="") as f: f.write(nt)


def corrige(nativ):
    """aplica CORRECOES; rodar de novo nao muda nada"""
    _atualiza_texpack_gpu(nativ)
    novas = 0
    for rel, velho, novo in CORRECOES:
        p = os.path.join(nativ, *rel.split("/"))
        with open(p, encoding="utf-8", newline="") as f: t = f.read()
        if novo in t: continue
        if t.count(velho) != 1: fim(f"{rel} nao e o do Nativ v0.1.6: use essa versao")
        with open(p, "w", encoding="utf-8", newline="") as f: f.write(t.replace(velho, novo))
        novas += 1
    corrige_overlay_d3(nativ)
    diz(f"Correcoes do Nativ: {novas} aplicadas agora, {len(CORRECOES)} no total")


def ja_importado(w, jogo, quer):
    """a copia da biblioteca esta completa e e desta versao?"""
    e = os.path.join(w, "app0", "eboot.bin.elf")
    if not (os.path.isfile(e) and os.path.isfile(os.path.join(w, "recomp", "game.c")) and os.path.isfile(os.path.join(w, "elf", "eboot.bin.elf"))): return False
    with open(e, "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != quer: return False
    for sub in ("Data", "sce_sys"):
        for dp, _d, fs in os.walk(os.path.join(jogo, sub)):
            for f in fs:
                s = os.path.join(dp, f); rel = os.path.relpath(s, jogo); d = os.path.join(w, "app0", rel)
                if rel != os.path.join("sce_sys", "param.sfo") and not (os.path.isfile(d) and os.path.getsize(d) == os.path.getsize(s)): return False
    return True


def copia(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(src, dst)


def prepara_traducao(jogo, w):
    """Gera START_pt.dat (PT-BR) e instala a fonte PT/HD e as texturas da fonte na biblioteca."""
    fontes = os.path.join(AQUI, "traducao", "fontes")
    for pasta, nome in ((os.path.join(w, "texturas", "originais"), "043449e106e8a4aa_1024x1720_f95_cc.png"),
                        (os.path.join(w, "texturas", "hd"), "043449e106e8a4aa_1024x1720_f95_cc_lz.png")):
        origem = os.path.join(fontes, nome)
        if not os.path.isfile(origem): fim("falta a textura da fonte: " + origem)
        copia(origem, os.path.join(pasta, nome))
    start = os.path.join(jogo, "Data", "START.dat")
    saida = os.path.join(w, "traducao", "START_pt.dat")
    lzs = os.path.join(fontes, "font.lzs"); ffm = os.path.join(fontes, "font.ffm")
    deps = [start, os.path.join(AQUI, "traduzir.py"), os.path.join(AQUI, "traducao", "mapas.json"), lzs, ffm]
    if os.path.isfile(saida) and all(os.path.getmtime(d) <= os.path.getmtime(saida) for d in deps):
        diz("Traducao PT-BR: START_pt.dat ja esta atualizado")
        return
    sys.path.insert(0, AQUI)
    import traduzir
    diz("Gerando traducao PT-BR (START_pt.dat)...")
    for linha in traduzir.gerar(start, saida, os.path.join(AQUI, "traducao", "mapas.json"), lzs, ffm):
        diz("  " + linha)


def _acha_pup(dump_arg):
    cands = [AQUI, os.path.dirname(AQUI)]
    if dump_arg:
        da = os.path.abspath(dump_arg)
        cands.extend([da if os.path.isdir(da) else os.path.dirname(da), os.path.dirname(os.path.dirname(da))])
    for d in cands:
        if not d or not os.path.isdir(d):
            continue
        try:
            for nome in sorted(os.listdir(d)):
                if nome.lower() in ("psvupdat.pup", "psp2updat.pup"):
                    p = os.path.join(d, nome)
                    if os.path.isfile(p):
                        return p
        except OSError:
            pass
    return None


def prepara_texturas_vita3k(jogo, w):
    """Instala automaticamente o pack de texturas do Vita3K quando presente (substituindo hd/, preservando a fonte PT-BR)."""
    idx = os.path.join(w, "texturas", "vita3k", "index.bin")
    try:
        import vita3k_pack
    except Exception as e:
        diz("Aviso Vita3K:", e)
        return
    if os.path.isfile(idx):
        bruto = vita3k_pack.acha_pack_bruto()   # instalado por uma versao que descartava as imagens repetidas
        if bruto: vita3k_pack.completar(bruto, os.path.dirname(idx), log=diz)
        return
    origem = vita3k_pack.acha_pack_padrao()
    if not origem:
        return
    diz("Instalando pack de texturas Vita3K de", origem)
    try:
        vita3k_pack.instalar(origem, os.path.join(w, "texturas"), substituir=True, log=diz)
    except Exception as e:
        diz("Aviso: falha ao instalar pack Vita3K:", e)


def prepara_texturas_pixel_perfeito(w):
    """Instala automaticamente o pack Pixel perfeito quando pixel_perfeito_pack.zip esta presente."""
    pp_dir = os.path.join(w, "texturas", "pixel_perfeito")
    if os.path.isdir(pp_dir) and any(f.lower().endswith(".png") for f in os.listdir(pp_dir)):
        return
    try:
        import vita3k_pack
    except Exception:
        return
    origem = vita3k_pack.acha_pack_pixel_perfeito()
    if not origem:
        return
    diz("Instalando pack Pixel perfeito de", origem)
    try:
        vita3k_pack.instalar(origem, os.path.join(w, "texturas"), log=diz)
    except Exception as e:
        diz("Aviso: falha ao instalar pack Pixel perfeito:", e)


def conserta_texturas_ps3(jogo, w):
    """Pedacos que o Vita trocou em folhas geradas do PS3 (o pedestal da base, por exemplo): sem isto o modo Pixel os mostra errados."""
    if not os.path.isdir(os.path.join(w, "texturas", "pixel_perfeito")): return
    # o Python do Nativ vem sem o Pillow: ele esta em port/ferramentas/python (Ampliar Texturas HD.bat) ou no Python do sistema
    pasta = os.path.join(AQUI, "ferramentas", "python")
    prog = ("import sys; sys.path.insert(0, sys.argv[1]); import cenarios_ps3 as c; print('CONSERTADAS', c.conserta(sys.argv[2], sys.argv[3]))")
    erro = "Pillow nao encontrado"
    for py in dict.fromkeys(filter(None, (sys.executable, shutil.which("py"), shutil.which("python")))):
        amb = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        if py == sys.executable: amb["PYTHONPATH"] = pasta
        try:
            if subprocess.run([py, "-c", "import PIL.Image"], env=amb, capture_output=True, timeout=60).returncode: continue
            r = subprocess.run([py, "-c", prog, AQUI, os.path.join(w, "texturas"), os.path.join(jogo, "Data")], env=amb, capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired) as e:
            erro = str(e); continue
        m = re.search(r"^CONSERTADAS (\d+)", r.stdout, re.M)
        if m:
            if int(m.group(1)): diz(f"Texturas do PS3: {m.group(1)} consertada(s)")
            return
        erro = (r.stderr.strip().splitlines() or ["sem resposta"])[-1]
    diz(f"Aviso: 4 texturas do modo Pixel perfeito ficaram sem conserto ({erro}). Rode Ampliar Texturas HD.bat uma vez e prepare de novo.")


def grava(path, dados):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f: f.write(dados)


def vr_de(pipe):
    return [sys.executable, os.path.join(pipe, "vitarecomp.py")]


def atualiza(vr, jogo, w, nativ):
    """o jogo ja esta na biblioteca: troca o pack, a traducao e as texturas, e compila o que mudou"""
    diz("O jogo ja esta importado: so vou atualizar")
    regioes.instala_pack(TITLE, AQUI, nativ)
    prepara_traducao(jogo, w)
    prepara_texturas_vita3k(jogo, w)
    prepara_texturas_pixel_perfeito(w)
    conserta_texturas_ps3(jogo, w)
    for etapa in ("ready", "build"):
        diz("==", etapa)
        if roda(vr + [etapa, TITLE], compilando(os.path.join(w, "recomp"))): fim(f"a etapa {etapa} falhou (veja acima)")
    diz("Pronto! Abra o jogo pelo Project Nativ")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nativ", required=True)
    ap.add_argument("--dump", default=None,
                    help="pasta do dump (com PCSB00098 e PCSB00098_patch), pasta PCSB00098 ou arquivo ISO/ZIP/VPK/PKG")
    ap.add_argument("--atualizacao", default=None,
                    help="pasta ou arquivo (ZIP/VPK/PKG) com a atualizacao 1.01, se nao estiver junto do dump")
    ap.add_argument("--licenca", default=None,
                    help="arquivo ou pasta com work.bin/.rif para atualizacao .pkg protegida por PFS")
    ap.add_argument("--firmware", default=None, help="PSVUPDAT.PUP, se nao estiver ao lado do dump ou do port")
    ap.add_argument("--da-biblioteca", metavar="TITULO", choices=regioes.TITULOS, help="monta de novo a partir da copia que ja esta na biblioteca do Nativ, sem o dump")
    ap.add_argument("--so-preparar", action="store_true", help="nao analisa nem compila")
    a = ap.parse_args()
    nativ = os.path.abspath(a.nativ); pipe = os.path.join(nativ, "pipeline")
    if not os.path.isfile(os.path.join(pipe, "vitarecomp.py")): fim(f"{nativ} nao e a pasta do Project Nativ")
    global TITLE
    if a.da_biblioteca:
        TITLE = a.da_biblioteca
        diz(f"Versao do jogo: {TITLE} ({regioes.NOME[TITLE]})")
        sys.path.insert(0, pipe)
        import datadir
        w = os.path.join(datadir.library_dir(nativ), "decrypted", TITLE); jogo = os.path.join(w, "app0")
        if not ja_importado(w, jogo, sha_do_pack()): fim("a copia do jogo na biblioteca esta incompleta: escolha o dump de novo")
        corrige(nativ)
        atualiza(vr_de(pipe), jogo, w, nativ); return
    dump_arg = a.dump if a.dump is not None else os.path.dirname(AQUI)
    TITLE = vita_fonte.titulo_de(dump_arg) or (vita_fonte.titulo_de(AQUI) if a.dump is None else None) or (a.atualizacao and vita_fonte.titulo_de(a.atualizacao)) or regioes.EU
    vita_fonte.usa_titulo(TITLE)
    diz(f"Versao do jogo: {TITLE} ({regioes.NOME[TITLE]})")
    pastas_patch = [os.path.join(os.path.dirname(AQUI), TITLE + "_patch"), os.path.join(AQUI, TITLE + "_patch")]
    try:
        try:
            jogo, atual = vita_fonte.abrir(
                dump_arg, atualizacao=a.atualizacao, pastas_patch=pastas_patch,
                log=diz, nativ=nativ, licenca=a.licenca,
            )
        except vita_fonte.ErroFonte as e:
            if a.dump is None and "nao achei o dump" in str(e) and (os.path.isdir(os.path.join(AQUI, TITLE)) or any(os.path.isfile(os.path.join(AQUI, f)) for f in os.listdir(AQUI) if f.lower().endswith((".iso", ".zip", ".vpk")))):
                jogo, atual = vita_fonte.abrir(
                    AQUI, atualizacao=a.atualizacao, pastas_patch=pastas_patch,
                    log=diz, nativ=nativ, licenca=a.licenca,
                )
            else:
                raise
    except vita_fonte.ErroFonte as e:
        fim(str(e))
    with open(os.path.join(jogo, "Data", "START.dat"), "rb") as f:
        if f.read(7) != b"NISPACK": fim("Data/START.dat ainda esta criptografado")

    # o executavel certo e escolhido pelo hash
    quer, elf, origem = sha_do_pack(), None, None
    for rel in ("eboot.bin", os.path.join("mai_moe", "eboot_origin.bin")):
        p = os.path.join(atual, rel)
        if os.path.isfile(p):
            e = ler_elf(p)
            if hashlib.sha256(e).hexdigest() == quer: elf, origem = e, p; break
    if elf is None:
        fim("nenhum executavel da atualizacao 1.01 original foi encontrado "
            "(se o dump for 1.00, falta a atualizacao 1.01 na pasta _patch ou em arquivo .pkg/.zip/.vpk)")
    diz("Executavel 1.01 conferido:", os.path.relpath(origem, atual))
    mods = {m: os.path.join(atual, "sce_module", m) for m in MODULOS}
    for m, p in mods.items():
        if not os.path.isfile(p): fim(f"falta {p}")
    elfs = {m: ler_elf(p) for m, p in mods.items()}

    sys.path.insert(0, pipe)
    import datadir
    lib = datadir.library_dir(nativ); w = os.path.join(lib, "decrypted", TITLE); novo = w + ".novo"
    corrige(nativ)
    vr = vr_de(pipe)
    if ja_importado(w, jogo, quer) and not a.so_preparar:
        atualiza(vr, jogo, w, nativ); return
    shutil.rmtree(novo, ignore_errors=True)
    diz("Copiando o jogo para", w)
    arqs = [os.path.join(dp, f) for sub in ("Data", "sce_sys") for dp, _d, fs in os.walk(os.path.join(jogo, sub)) for f in fs]
    total, feito, passo = sum(map(os.path.getsize, arqs)), 0, andamento()
    for s in arqs:
        copia(s, os.path.join(novo, "app0", os.path.relpath(s, jogo)))
        feito += os.path.getsize(s); passo(feito, total)
    copia(os.path.join(atual, "sce_sys", "param.sfo"), os.path.join(novo, "app0", "sce_sys", "param.sfo"))
    copia(origem, os.path.join(novo, "app0", "eboot.bin")); grava(os.path.join(novo, "app0", "eboot.bin.elf"), elf)
    for m, p in mods.items():
        d = os.path.join(novo, "app0", "sce_module", m); copia(p, d); grava(d + ".elf", elfs[m])
    # so a copia do jogo e trocada; o resto da pasta (compilacao, saves) fica
    os.makedirs(w, exist_ok=True); alvo = os.path.join(w, "app0")
    shutil.rmtree(alvo, ignore_errors=True); os.rename(os.path.join(novo, "app0"), alvo); shutil.rmtree(novo, ignore_errors=True)
    regioes.instala_pack(TITLE, AQUI, nativ)
    diz("Pack instalado em", os.path.join(nativ, "packs", TITLE))

    if roda(vr + ["import", TITLE]): fim("a importacao falhou (veja acima)")
    prepara_traducao(jogo, w)
    prepara_texturas_vita3k(jogo, w)
    prepara_texturas_pixel_perfeito(w)
    conserta_texturas_ps3(jogo, w)
    if a.so_preparar: diz("Pronto. Falta: analyze, recompile e build."); return
    fw = os.path.join(lib, "firmware")
    tem_fw = os.path.isdir(fw) and any(os.path.isfile(os.path.join(fw, v, "os0", "us", "libgxm_es4.suprx.elf")) for v in os.listdir(fw))
    if not tem_fw:
        pup = a.firmware or _acha_pup(dump_arg)
        if pup:
            diz("Instalando firmware do PS Vita automaticamente:", pup)
            if roda(vr + ["firmware", pup]):
                fim("falha ao instalar o firmware a partir de " + pup)
            tem_fw = os.path.isdir(fw) and any(os.path.isfile(os.path.join(fw, v, "os0", "us", "libgxm_es4.suprx.elf")) for v in os.listdir(fw))
    if not tem_fw:
        fim("o firmware ainda nao foi instalado no Nativ. Coloque o PSVUPDAT.PUP ao lado da pasta port (ou abra o Project Nativ, adicione o PSVUPDAT.PUP) e rode este script de novo")
    for etapa in ("analyze", "recompile", "build"):
        diz("==", etapa)
        if roda(vr + [etapa, TITLE], compilando(os.path.join(w, "recomp"))): fim(f"a etapa {etapa} falhou (veja acima)")
    diz("Pronto! Abra pelo Project Nativ ou rode: vitarecomp.py run", TITLE)


if __name__ == "__main__":
    open(LOG, "w").close()
    try: main()
    except Exception: diz(traceback.format_exc()); fim("falha inesperada (veja acima)")

