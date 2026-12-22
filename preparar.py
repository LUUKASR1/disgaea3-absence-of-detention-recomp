#!/usr/bin/env python3
"""Prepara o seu dump JA DESCRIPTOGRAFADO de Disgaea 3 (PCSB00098 + atualizacao 1.01) para o Project Nativ.

Nao usa chaves nem licencas e nunca altera o dump: le as pastas originais e monta uma copia na biblioteca do Nativ.
Usa o executavel original da atualizacao e deixa de fora o carregador do dumper (mai_moe).

uso: python preparar.py --nativ <pasta ProjectNativ> [--dump <pasta com PCSB00098 e PCSB00098_patch>] [--so-preparar]
"""
import argparse, hashlib, os, shutil, struct, subprocess, sys, traceback, zlib

TITLE = "PCSB00098"
AQUI = os.path.dirname(os.path.abspath(__file__))
HDR = struct.Struct("<IIHHIQQQQQQQQQQQQQQ")
MODULOS = ("libc.suprx", "libfios2.suprx", "libult.suprx")


LOG = os.path.join(AQUI, "preparar.log")


def diz(*partes):
    """mostra na janela e guarda em preparar.log"""
    t = " ".join(str(p) for p in partes); print(t, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f: f.write(t + "\n")
    except OSError: pass


# Correcoes no codigo do Nativ v0.1.6 (GPL-2.0+): (arquivo, texto original, texto corrigido)
CORRECOES = [
    # O video de abertura usa a faixa de video; sem isto o preto sai cinza (hooks.c liga RECOMP_YUV_VIDEO)
    ("runtime/gfx/gfx_soft.c",
     '\t\tfull = sw >= 2;\n',
     '\t\tstatic int video = -1; if (video < 0) { const char *e = getenv("RECOMP_YUV_VIDEO"); video = e && *e == \'1\'; }   /* o pack diz que o CSC1 deste jogo e faixa de video (Y 16-235) */\n\t\tfull = sw >= 2 && !video;\n'),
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
     '\tuint8_t sx, sy; uint8_t hd; uint64_t hdkey; int hdbytes; } TexEntry;'),
    ('runtime/gfx/gfx_gpu.c',
     'static void upload_texture(TexEntry *e, const GfxTexture *t) {\n',
     '/* ---- texturas HD (texpack.h): a API que o pack do jogo registra; hd: 0 nao ha, 1 pedida, 2 no lugar da original */\ntypedef struct { int (*enabled)(void); int (*want)(uint64_t); uint8_t *(*take)(uint64_t, int *, int *, int *, int *); int (*dumping)(uint64_t, uint32_t); void (*dump)(uint64_t, uint32_t, int, int, int, int, uint8_t *); } TexpackApi;\nconst TexpackApi *texpack_api;\nstatic void texpack_uploading(TexEntry *e, const GfxTexture *t) {   /* antes de cada envio: o conteudo mudou */\n\tif (e->hd == 2 && e->tex) { batch_retire(e->tex, "texture released"); SDL_ReleaseGPUTexture(gpu(), e->tex); e->tex = 0; e->bc = 0; tex_release_samplers(e); }\n\te->hd = 0; e->hdbytes = 0;\n\tconst uint32_t b = t->format >> 24;\n\tif (!texpack_api || ((t->u_mode >> 4) & 3) == 3 || tex_wide(t->format) || (b >= 0x90 && b <= 0x92) || t->width < 8 || t->height < 8) return;   /* (cubos, dados e video nao) */\n\te->hdkey = hash_bytes((uint64_t[4]){ hash_bytes(G(t->data), e->span), e->phash, t->format, (uint64_t)t->width << 32 | t->height }, 32);\n\tif (texpack_api->dumping(e->hdkey, t->data)) {\n\t\tuint8_t *px = malloc(4u * t->width * t->height);\n\t\tif (px) { GfxTexture l0; gfx_texture_level(t, 0, &l0); gfx_decode_texture_rgba8(&l0, px); texpack_api->dump(e->hdkey, t->format, t->width, t->height, t->u_mode, t->v_mode, px); }\n\t}\n\tif (texpack_api->enabled() && texpack_api->want(e->hdkey)) e->hd = 1;\n}\nstatic void upload_texture(TexEntry *e, const GfxTexture *t) {\n\ttexpack_uploading(e, t);\n'),
    ('runtime/gfx/gfx_gpu.c',
     '\tconst uint64_t b = e->tex ? (e->bc ? px : px * (tex_wide(e->format) ? 16 : 4)) * 4 / 3 : 0;\n',
     '\tconst uint64_t b = e->hd == 2 ? (uint64_t)(uint32_t)e->hdbytes : e->tex ? (e->bc ? px : px * (tex_wide(e->format) ? 16 : 4)) * 4 / 3 : 0;\n'),
    ('runtime/gfx/gfx_gpu.c',
     'static TexEntry *get_texture(const GfxTexture *t) {\n',
     'static TexEntry *get_texture_original(const GfxTexture *t) {\n'),
    ('runtime/gfx/gfx_gpu.c',
     '/* ---------------------------------------------------------------- render targets */\n',
     'static TexEntry *get_texture(const GfxTexture *t) {\n\tTexEntry *e = get_texture_original(t);\n\tif (!e || !texpack_api || !e->hdkey) return e;\n\tconst int on = texpack_api->enabled();\n\tif (e->hd == 2 && !on) { upload_texture(e, t); tex_account(e); return e; }   /* desligada no F10: volta a original */\n\tif (e->hd == 0 && on) {   /* ligada no F10 com a textura ja na placa */\n\t\tif (texpack_api->want(e->hdkey)) e->hd = 1; else e->hdkey = 0;\n\t}\n\tif (e->hd != 1 || !on) return e;\n\tint w, h, levels, gone; uint8_t *px = texpack_api->take(e->hdkey, &w, &h, &levels, &gone);\n\tif (!px) { if (gone) { e->hd = 0; e->hdkey = 0; } return e; }\n\tuint64_t total = 0; for (int l = 0, a = w, b = h; l < levels; l++, a = a > 1 ? a / 2 : 1, b = b > 1 ? b / 2 : 1) total += (uint64_t)a * b * 4;\n\tSDL_GPUTextureCreateInfo tci = { .type = SDL_GPU_TEXTURETYPE_2D, .format = SDL_GPU_TEXTUREFORMAT_R8G8B8A8_UNORM, .usage = SDL_GPU_TEXTUREUSAGE_SAMPLER, .width = (Uint32)w, .height = (Uint32)h, .layer_count_or_depth = 1, .num_levels = (Uint32)levels, .sample_count = SDL_GPU_SAMPLECOUNT_1 };\n\tSDL_GPUTexture *tex = SDL_CreateGPUTexture(gpu(), &tci);\n\tuint32_t base = 0; uint8_t *map = tex ? tring_begin((uint32_t)total, &base) : 0; SDL_GPUTransferBuffer *xb = 0;\n\tif (tex && !map) {\n\t\tSDL_GPUTransferBufferCreateInfo xci = { .usage = SDL_GPU_TRANSFERBUFFERUSAGE_UPLOAD, .size = (Uint32)total }; base = 0;\n\t\tif ((xb = SDL_CreateGPUTransferBuffer(gpu(), &xci)) && !(map = SDL_MapGPUTransferBuffer(gpu(), xb, false))) { SDL_ReleaseGPUTransferBuffer(gpu(), xb); xb = 0; }\n\t}\n\tif (!map) { if (tex) SDL_ReleaseGPUTexture(gpu(), tex); free(px); e->hd = 0; e->hdkey = 0; return e; }\n\tmemcpy(map + base, px, total); free(px);\n\tif (xb) SDL_UnmapGPUTransferBuffer(gpu(), xb);\n\tSDL_GPUCommandBuffer *cmd = SDL_AcquireGPUCommandBuffer(gpu()); SDL_GPUCopyPass *cp = SDL_BeginGPUCopyPass(cmd);\n\tuint64_t off = base;\n\tfor (int l = 0, a = w, b = h; l < levels; l++, a = a > 1 ? a / 2 : 1, b = b > 1 ? b / 2 : 1) {\n\t\tSDL_GPUTextureTransferInfo src = { .transfer_buffer = xb ? xb : tring, .offset = (Uint32)off, .pixels_per_row = (Uint32)a, .rows_per_layer = (Uint32)b };\n\t\tSDL_GPUTextureRegion dst = { .texture = tex, .mip_level = (Uint32)l, .w = (Uint32)a, .h = (Uint32)b, .d = 1 };\n\t\tSDL_UploadToGPUTexture(cp, &src, &dst, false); off += (uint64_t)a * b * 4;\n\t}\n\tSDL_EndGPUCopyPass(cp);\n\tif (xb) { SDL_SubmitGPUCommandBuffer(cmd); SDL_ReleaseGPUTransferBuffer(gpu(), xb); } else tring_end(cmd, base, base + (uint32_t)total);\n\tif (e->tex) { batch_retire(e->tex, "texture released"); SDL_ReleaseGPUTexture(gpu(), e->tex); }\n\ttex_release_samplers(e);\n\te->tex = tex; e->bc = 0; e->levels = levels; e->hd = 2; e->hdbytes = (int)total; tex_account(e);\n\treturn e;\n}\n\n/* ---------------------------------------------------------------- render targets */\n'),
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
    # opcoes proprias do jogo no arquivo dele (nao vazam para outros jogos do Nativ)
    ("runtime/core/settings.c",
     '"menu_hint_shown", "controller_layout", "game_language", "bindings_own", NULL};',
     '"menu_hint_shown", "controller_layout", "game_language", "skip_movies", "ui_lang", "bindings_own", NULL};'),
]


def fim(msg): diz("ERRO: " + msg); sys.exit(1)


def roda(cmd):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    for l in p.stdout: diz(l.rstrip())
    return p.wait()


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


def sha_do_pack():
    import tomllib
    with open(os.path.join(AQUI, "packs", TITLE, "pack.toml"), "rb") as f: p = tomllib.load(f)
    return p["versions"]["1.01"]["sha256"]


def corrige_overlay_d3(nativ):
    """F10 > Game: secao Disgaea 3 (PT-BR/EN/ES), so no build deste pack (RECOMP_D3_PAGE=1)"""
    p = os.path.join(nativ, "runtime", "ui", "overlay.cpp")
    with open(p, encoding="utf-8", newline="") as f: t = f.read()
    with open(os.path.join(AQUI, "packs", TITLE, "f10_d3.inc"), encoding="utf-8") as f: fn = f.read().rstrip("\r\n")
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
    if novo == t: return
    with open(p, "w", encoding="utf-8", newline="") as f: f.write(novo)
    diz("Correcao F10 Disgaea 3 aplicada")


def corrige(nativ):
    """aplica CORRECOES; rodar de novo nao muda nada"""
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


def grava(path, dados):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f: f.write(dados)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nativ", required=True); ap.add_argument("--dump", default=os.path.dirname(AQUI))
    ap.add_argument("--so-preparar", action="store_true", help="nao analisa nem compila")
    a = ap.parse_args()
    nativ = os.path.abspath(a.nativ); pipe = os.path.join(nativ, "pipeline")
    if not os.path.isfile(os.path.join(pipe, "vitarecomp.py")): fim(f"{nativ} nao e a pasta do Project Nativ")
    jogo, atual = os.path.join(a.dump, TITLE), os.path.join(a.dump, TITLE + "_patch")
    for p in (jogo, atual):
        if not os.path.isdir(p): fim(f"pasta nao encontrada: {p}")
    with open(os.path.join(jogo, "Data", "START.dat"), "rb") as f:
        if f.read(7) != b"NISPACK": fim("Data/START.dat ainda esta criptografado")

    # o executavel certo e escolhido pelo hash
    quer, elf, origem = sha_do_pack(), None, None
    for rel in ("eboot.bin", os.path.join("mai_moe", "eboot_origin.bin")):
        p = os.path.join(atual, rel)
        if os.path.isfile(p):
            e = self_para_elf(p)
            if hashlib.sha256(e).hexdigest() == quer: elf, origem = e, p; break
    if elf is None: fim("nenhum executavel da atualizacao 1.01 europeia original foi encontrado")
    diz("Executavel 1.01 conferido:", os.path.relpath(origem, a.dump))
    mods = {m: os.path.join(atual, "sce_module", m) for m in MODULOS}
    for m, p in mods.items():
        if not os.path.isfile(p): fim(f"falta {p}")
    elfs = {m: self_para_elf(p) for m, p in mods.items()}

    sys.path.insert(0, pipe)
    import datadir
    lib = datadir.library_dir(nativ); w = os.path.join(lib, "decrypted", TITLE); novo = w + ".novo"
    corrige(nativ)
    vr = [sys.executable, os.path.join(pipe, "vitarecomp.py")]
    if ja_importado(w, jogo, quer) and not a.so_preparar:
        diz("O jogo ja esta importado: so vou atualizar")
        shutil.copytree(os.path.join(AQUI, "packs", TITLE), os.path.join(nativ, "packs", TITLE), dirs_exist_ok=True)
        for etapa in ("ready", "build"):
            diz("==", etapa)
            if roda(vr + [etapa, TITLE]): fim(f"a etapa {etapa} falhou (veja acima)")
        diz("Pronto! Abra o jogo pelo Project Nativ"); return
    shutil.rmtree(novo, ignore_errors=True)
    diz("Copiando o jogo para", w)
    for sub in ("Data", "sce_sys"):
        for dp, _d, fs in os.walk(os.path.join(jogo, sub)):
            for f in fs:
                s = os.path.join(dp, f); copia(s, os.path.join(novo, "app0", os.path.relpath(s, jogo)))
    copia(os.path.join(atual, "sce_sys", "param.sfo"), os.path.join(novo, "app0", "sce_sys", "param.sfo"))
    copia(origem, os.path.join(novo, "app0", "eboot.bin")); grava(os.path.join(novo, "app0", "eboot.bin.elf"), elf)
    for m, p in mods.items():
        d = os.path.join(novo, "app0", "sce_module", m); copia(p, d); grava(d + ".elf", elfs[m])
    # so a copia do jogo e trocada; o resto da pasta (compilacao, saves) fica
    os.makedirs(w, exist_ok=True); alvo = os.path.join(w, "app0")
    shutil.rmtree(alvo, ignore_errors=True); os.rename(os.path.join(novo, "app0"), alvo); shutil.rmtree(novo, ignore_errors=True)
    shutil.copytree(os.path.join(AQUI, "packs", TITLE), os.path.join(nativ, "packs", TITLE), dirs_exist_ok=True)
    diz("Pack instalado em", os.path.join(nativ, "packs", TITLE))

    if roda(vr + ["import", TITLE]): fim("a importacao falhou (veja acima)")
    if a.so_preparar: diz("Pronto. Falta: analyze, recompile e build."); return
    fw = os.path.join(lib, "firmware")
    if not (os.path.isdir(fw) and any(os.path.isfile(os.path.join(fw, v, "os0", "us", "libgxm_es4.suprx.elf")) for v in os.listdir(fw))):
        fim("o firmware ainda nao foi instalado no Nativ. Abra o Project Nativ, adicione o PSVUPDAT.PUP e rode este script de novo")
    for etapa in ("analyze", "recompile", "build"):
        diz("==", etapa)
        if roda(vr + [etapa, TITLE]): fim(f"a etapa {etapa} falhou (veja acima)")
    diz("Pronto! Abra pelo Project Nativ ou rode: vitarecomp.py run", TITLE)


if __name__ == "__main__":
    open(LOG, "w").close()
    try: main()
    except Exception: diz(traceback.format_exc()); fim("falha inesperada (veja acima)")

