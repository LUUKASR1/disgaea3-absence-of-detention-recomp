#!/usr/bin/env python3
"""Monta o APK do port de Android do Disgaea 3 (ARM64). O APK nao leva nada do jogo: so o runtime e as ferramentas com que o proprio
aparelho converte e compila a copia de cada pessoa, na primeira vez (aparelho/montar.py; na tela, Montagem.java).

O runtime e uma copia do Nativ ja corrigido pelo preparar.py, com poucos ajustes de Android por cima (AJUSTES). O Nativ instalado e o
port de Windows nao mudam. O codigo do jogo vira a libjogo.so, no aparelho, com o mesmo conversor do PC.

Vao dois runtimes: libmain.so, da versao europeia, e libmain_us.so, da americana. O pack chama e le o jogo por endereco, e os da
americana sao outros (regioes.py); o resto do codigo e o mesmo.

uso: python android/construir_apk.py [--kit C:\\Android\\disgaea3-kit] [--so-nativo] [--so-apk]
kit: ndk/ (r28c), build-tools/ (35), platform/ (android-35), jdk/ (17), sdl/aar (SDL3-devel-3.4.16-android, o .aar extraido) e
     aparelho/ (as ferramentas que rodam no Android: python android/baixar_ferramentas.py)
"""
import argparse, concurrent.futures, glob, hashlib, json, os, re, shutil, subprocess, sys, time, tomllib, zipfile, zlib

AQUI = os.path.dirname(os.path.abspath(__file__)); PORT = os.path.dirname(AQUI); sys.path.insert(0, PORT)
import regioes
TITLE, PACOTE, API = "PCSB00098", "br.disgaea3.port", 29
_NOVA = json.load(open(os.path.join(AQUI, "novidades.json"), encoding="utf-8"))["versoes"][0]   # a versao do app e a primeira de novidades.json
VERSAO, VERSAO_COD = _NOVA["versao"], _NOVA["codigo"]

# Ajustes no runtime copiado: (arquivo, texto original, texto novo). O original precisa aparecer uma vez.
AJUSTES = [
    # o MediaCodec precisa do tamanho do video antes de abrir
    ("runtime/media/video.c",
     "\t\tif (avcodec_open2(d->ctx, codec, NULL) < 0) avcodec_free_context(&d->ctx);",
     "\t\td->ctx->width = (int)RD32(A2); d->ctx->height = (int)RD32(A2 + 4);\n\t\tif (avcodec_open2(d->ctx, codec, NULL) < 0) avcodec_free_context(&d->ctx);"),
    # ... e da taxa, dos canais e do tipo de quadro do audio
    ("runtime/audio/audiodec.c",
     "\treturn avcodec_open2(d->av, codec, 0) < 0 ? -1 : 0;",
     "\td->av->sample_rate = (int)rate; d->av->channels = (int)ch; d->av->is_adts = (int)adts;\n\treturn avcodec_open2(d->av, codec, 0) < 0 ? -1 : 0;"),
    # a janela de salvar/carregar e o controle ligado ou religado com o jogo aberto (o equivalente do preparar.py, 1.2.0). Aqui o ImGui le
    # todos os controles, mas so refaz a lista quando ve a ligacao, e ela chegava a ele apenas com a janela aberta; e, com ela aberta, nao
    # chegava ao jogo. Agora os dois sempre a recebem
    ("runtime/ui/window.c", "\t\t\tconst int d3_liga = 0;\n",
     "\t\t\tconst int d3_liga = e.type == SDL_EVENT_GAMEPAD_ADDED || e.type == SDL_EVENT_GAMEPAD_REMOVED;\n"
     "\t\t\tif ((d3_liga || e.type == SDL_EVENT_KEY_UP) && !overlay_is_open() && !overlay_dialog_active()) overlay_process_event(&e);\n"),
    # GPUs Mali: a SDL exige shaderClipDistance por padrao e recusa o Vulkan sem ele ("No supported SDL_GPU backend found!": tela preta com
    # o jogo rodando). O port nao usa ClipDistance em nenhum shader
    ("runtime/gfx/gfx_gpu.c", "\t\td = SDL_CreateGPUDeviceWithProperties(p);\n",
     "\t\tSDL_SetBooleanProperty(p, SDL_PROP_GPU_DEVICE_CREATE_FEATURE_CLIP_DISTANCE_BOOLEAN, false);\n\t\td = SDL_CreateGPUDeviceWithProperties(p);\n"),
    # som sem chiado. O Android puxa o som em rajadas de uns 20 ms; com os blocos de 256 amostras do PC a SDL so guarda 16 ms, e o que
    # faltava em cada rajada saia como silencio (12% do tempo, medido no Odin 2 Portal). 960 = 20 ms, o padrao da SDL no Android
    ("runtime/ui/window.c", 'getenv("RECOMP_AUDIO_FRAMES") : "256");', 'getenv("RECOMP_AUDIO_FRAMES") : "960");'),
    ("runtime/ui/window.c", 'atoi(getenv("RECOMP_AUDIO_FRAMES")) : 256;', 'atoi(getenv("RECOMP_AUDIO_FRAMES")) : 960;'),
    # ... a fila nunca menor que um bloco do aparelho, e silencio so quando ela seca: um bloco do jogo um pouco atrasado punha silencio
    # no meio da musica com 40 ms ainda por tocar. Fora disso a espera la embaixo deixa o jogo repor a fila com som
    ("runtime/ui/window.c", "\t\tint dms = av_auto_delay(dev - 1);\n", "\t\tint dms = av_auto_delay(dev - 1); if (dms < 20) dms = 20;\n"),
    ("runtime/ui/window.c", "\t\tif (extra && q < extra) {", "\t\tif (extra && q < frame) {"),
    # atomics em float: o clang do NDK nao os aceita; uma leitura/escrita volatile alinhada ja e indivisivel no ARM64
    ("runtime/ui/window.c", "return __atomic_load_n(&win_refresh_hz, __ATOMIC_RELAXED);", "return win_refresh_hz;"),
    # suporte a 4:3 (e "window" em telas 4:3, ex.: RG477M) somente no Android: permite k < 1.0 (ate 0.6)
    ("runtime/ui/window.c",
     '\tfloat a = !strcmp(b, "21:9") ? 21.0f / 9.0f : !strcmp(b, "32:9") ? 32.0f / 9.0f : 0;\n\tif (!strcmp(b, "window") && win_pw && win_ph) a = (float)win_pw / (float)win_ph;\n\tfloat k = a > 0 ? a / native : 1.0f;\n\treturn k < 1.02f ? 1.0f : k > 2.5f ? 2.5f : k;   /* narrower than native: native (letterboxed as before) */',
     '\tfloat a = !strcmp(b, "4:3") ? 4.0f / 3.0f : !strcmp(b, "21:9") ? 21.0f / 9.0f : !strcmp(b, "32:9") ? 32.0f / 9.0f : 0;\n\tif (!strcmp(b, "window") && win_pw && win_ph) a = (float)win_pw / (float)win_ph;\n\tfloat k = a > 0 ? a / native : 1.0f;\n\treturn k >= 0.98f && k <= 1.02f ? 1.0f : k < 0.6f ? 0.6f : k > 2.5f ? 2.5f : k;'),
    ("runtime/ui/overlay.cpp",
     '\t{\tstatic const char *const ids[4] = {"native", "21:9", "32:9", "window"}, *const names[4] = {"Off##ar", "21:9##ar", "32:9##ar", "Window##ar"};\n\t\tchar cur[16]; settings_str("aspect_ratio", "native", cur, sizeof cur);\n\t\tint v = 0; for (int i = 0; i < 4; i++) if (!strcmp(cur, ids[i])) v = i;\n\t\tImGui::BeginDisabled(!window_aspect_supported());\n\t\tif (ui::segmented(names, 4, &v)) { settings_set_str("aspect_ratio", ids[v]); settings_save(); }',
     '\t{\tstatic const char *const ids[5] = {"native", "21:9", "32:9", "window", "4:3"}, *const names[5] = {"16:9##ar", "21:9##ar", "32:9##ar", "Screen##ar", "4:3##ar"};\n\t\tchar cur[16]; settings_str("aspect_ratio", "native", cur, sizeof cur);\n\t\tint v = 0; for (int i = 0; i < 5; i++) if (!strcmp(cur, ids[i])) v = i;\n\t\tImGui::BeginDisabled(!window_aspect_supported());\n\t\tif (ui::segmented(names, 5, &v)) { settings_set_str("aspect_ratio", ids[v]); settings_save(); }'),
    ("runtime/ui/window.c", "\t\t\tif (dm && dm->refresh_rate > 1) __atomic_store_n(&win_refresh_hz, dm->refresh_rate, __ATOMIC_RELAXED);", "\t\t\tif (dm && dm->refresh_rate > 1) win_refresh_hz = dm->refresh_rate;"),
    ("runtime/ui/window.c", "refresh_ms = 1000.0f / dm->refresh_rate; __atomic_store_n(&win_refresh_hz, dm->refresh_rate, __ATOMIC_RELAXED);", "refresh_ms = 1000.0f / dm->refresh_rate; win_refresh_hz = dm->refresh_rate;"),
    # o menu no tamanho de uma tela de portatil (o do PC, de 15 pontos, some em 1080p de 7 polegadas), com as fontes do Android
    ("runtime/ui/overlay.cpp", "\tui::apply(15.0f, 1.0f);",
     "\tint pw = 0, ph = 0; SDL_GetWindowSizeInPixels(window, &pw, &ph); if (pw < ph) ph = pw;\n\tconst float ui_k = ph / 1080.0f * 1.6f;\n\tui::apply(15.0f * (ui_k < 1.0f ? 1.0f : ui_k > 3.2f ? 3.2f : ui_k), 1.0f);"),
    ("runtime/ui/overlay.cpp", "const float s = w >= 1400 ? 2.0f : 1.0f;   /* (the bitmap", "const float s = w >= 1400 ? 1.25f : 1.0f;   /* (the bitmap"),   # com o texto maior, a lista de saves passava da tela
    ("runtime/ui/overlay.cpp", "fminf(w - 32, 520 * s)", "fminf(w - 32, 880 * s)"),
    ("runtime/ui/overlay.cpp", "fminf(w - 32, 460 * s)", "fminf(w - 32, 640 * s)"),
    # fontes do Android: valida o arquivo (rejeita CFF2, truncadas ou sem Unicode sem nem carregar) e respeita NoLoadError no stbtt;
    # em alguns aparelhos (Android 14+/15+, ROMs com NotoSansCJK CFF2 ou Roboto incompativel), o assert do ImGui fechava o jogo ao abrir
    ("third_party/imgui/imgui_draw.cpp",
     '    if (font_offset < 0)\n    {\n        IM_DELETE(bd_font_data);\n        IM_ASSERT_USER_ERROR(0, "stbtt_GetFontOffsetForIndex(): FontData is incorrect, or FontNo cannot be found.");\n        return false;\n    }\n    if (!stbtt_InitFont(&bd_font_data->FontInfo, (const unsigned char*)src->FontData, font_offset))\n    {\n        IM_DELETE(bd_font_data);\n        IM_ASSERT_USER_ERROR(0, "stbtt_InitFont(): failed to parse FontData. It is correct and complete? Check FontDataSize.");\n        return false;\n    }',
     '    if (font_offset < 0)\n    {\n        IM_DELETE(bd_font_data);\n        if ((src->Flags & ImFontFlags_NoLoadError) == 0)\n            IM_ASSERT_USER_ERROR(0, "stbtt_GetFontOffsetForIndex(): FontData is incorrect, or FontNo cannot be found.");\n        return false;\n    }\n    if (!stbtt_InitFont(&bd_font_data->FontInfo, (const unsigned char*)src->FontData, font_offset))\n    {\n        IM_DELETE(bd_font_data);\n        if ((src->Flags & ImFontFlags_NoLoadError) == 0)\n            IM_ASSERT_USER_ERROR(0, "stbtt_InitFont(): failed to parse FontData. It is correct and complete? Check FontDataSize.");\n        return false;\n    }'),
    ("runtime/ui/ui_theme.h",
     'inline ImFont *load_system_font(ImGuiIO &io) {\n'
     '\tstatic const char *const faces[] = {"/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/Helvetica.ttc", "C:\\\\Windows\\\\Fonts\\\\segoeui.ttf",\n'
     '\t\t"/usr/share/fonts/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",\n'
     '\t\t"/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/cantarell/Cantarell-VF.otf", 0};\n'
     '\tImFont *f = nullptr;\n'
     '\tfor (int i = 0; faces[i]; i++) { struct stat st; if (stat(faces[i], &st) == 0 && (f = io.Fonts->AddFontFromFileTTF(faces[i]))) break; }\n'
     '\tif (!f) f = io.Fonts->AddFontDefaultVector();\n'
     '\t/* Disgaea 3 port menu in four languages: merge Japanese glyphs into the UI face (system font, not shipped). */\n'
     '\tstatic const char *const jp[] = {"C:\\\\Windows\\\\Fonts\\\\YuGothM.ttc", "C:\\\\Windows\\\\Fonts\\\\msgothic.ttc",\n'
     '\t\t"/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", 0};\n'
     '\tfor (int i = 0; jp[i]; i++) {\n'
     '\t\tstruct stat st; if (stat(jp[i], &st) != 0) continue;\n'
     '\t\tImFontConfig cfg; cfg.MergeMode = true;\n'
     '\t\tif (io.Fonts->AddFontFromFileTTF(jp[i], 0.0f, &cfg, io.Fonts->GetGlyphRangesJapanese())) break;\n'
     '\t}\n'
     '\treturn f;\n'
     '}',
     'inline const char *d3_valida_fonte(const char *path) {\n'
     '\tstruct stat st;\n'
     '\tif (stat(path, &st) != 0) return nullptr;\n'
     '\tif (!S_ISREG(st.st_mode)) return "nao e arquivo";\n'
     '\tconst unsigned long long fsz = (unsigned long long)st.st_size;\n'
     '\tif (fsz < 12 || fsz > 128ull * 1024ull * 1024ull) return "tamanho invalido";\n'
     '\tFILE *fp = fopen(path, "rb");\n'
     '\tif (!fp) return "sem permissao";\n'
     '\tauto u16 = [](const unsigned char *p) { return (unsigned)((p[0] << 8) | p[1]); };\n'
     '\tauto u32 = [](const unsigned char *p) { return ((unsigned)p[0] << 24) | ((unsigned)p[1] << 16) | ((unsigned)p[2] << 8) | p[3]; };\n'
     '\tauto eq4 = [](const unsigned char *p, const char *s) { return p[0] == s[0] && p[1] == s[1] && p[2] == s[2] && p[3] == s[3]; };\n'
     '\tauto is_sfnt = [&](const unsigned char *p) { return eq4(p, "OTTO") || eq4(p, "true") || (p[0] == 0 && p[1] == 1 && p[2] == 0 && p[3] == 0) || (p[0] == \'1\' && p[1] == 0 && p[2] == 0 && p[3] == 0); };\n'
     '\tunsigned char h[16];\n'
     '\tconst char *err = nullptr;\n'
     '\tunsigned long long start = 0;\n'
     '\tif (fread(h, 1, 12, fp) != 12) err = "cabecalho curto";\n'
     '\telse if (eq4(h, "ttcf")) {\n'
     '\t\tconst unsigned ver = u32(h + 4), n = u32(h + 8);\n'
     '\t\tif ((ver != 0x00010000u && ver != 0x00020000u) || n == 0 || fsz < 16) err = "TTC invalido";\n'
     '\t\telse if (fread(h, 1, 4, fp) != 4) err = "TTC truncado";\n'
     '\t\telse start = u32(h);\n'
     '\t} else if (!is_sfnt(h)) err = "formato desconhecido";\n'
     '\tif (!err && (start > fsz || fsz - start < 12)) err = "offset invalido";\n'
     '\tunsigned nt = 0;\n'
     '\tif (!err && (fseek(fp, (long)start, SEEK_SET) != 0 || fread(h, 1, 12, fp) != 12)) err = "tabela inacessivel";\n'
     '\tif (!err) {\n'
     '\t\tif (!is_sfnt(h)) err = "assinatura invalida";\n'
     '\t\telse { nt = u16(h + 4); if (nt == 0 || nt > 256 || fsz - start - 12 < (unsigned long long)nt * 16ull) err = "diretorio invalido"; }\n'
     '\t}\n'
     '\tbool has_cmap = false, has_head = false, has_hhea = false, has_hmtx = false, has_glyf = false, has_loca = false, has_cff = false, has_cff2 = false;\n'
     '\tunsigned long long cmap_off = 0, cmap_len = 0, head_len = 0;\n'
     '\tfor (unsigned i = 0; !err && i < nt; i++) {\n'
     '\t\tif (fread(h, 1, 16, fp) != 16) { err = "diretorio truncado"; break; }\n'
     '\t\tconst unsigned long long toff = u32(h + 8), tlen = u32(h + 12);\n'
     '\t\tif (toff > fsz || tlen > fsz - toff) { err = "tabela truncada"; break; }\n'
     '\t\tif (eq4(h, "cmap")) { has_cmap = true; cmap_off = toff; cmap_len = tlen; }\n'
     '\t\telse if (eq4(h, "head")) { has_head = true; head_len = tlen; }\n'
     '\t\telse if (eq4(h, "hhea")) has_hhea = true;\n'
     '\t\telse if (eq4(h, "hmtx")) has_hmtx = true;\n'
     '\t\telse if (eq4(h, "glyf")) has_glyf = true;\n'
     '\t\telse if (eq4(h, "loca")) has_loca = true;\n'
     '\t\telse if (eq4(h, "CFF ")) has_cff = true;\n'
     '\t\telse if (eq4(h, "CFF2")) has_cff2 = true;\n'
     '\t}\n'
     '\tif (!err && (!has_cmap || !has_head || !has_hhea || !has_hmtx)) err = "faltam tabelas";\n'
     '\tif (!err && head_len < 52) err = "head curta";\n'
     '\tif (!err && !has_glyf && !has_cff) err = has_cff2 ? "CFF2 nao suportada" : "sem glyf/CFF";\n'
     '\tif (!err && has_glyf && !has_loca) err = "sem loca";\n'
     '\tif (!err && cmap_len < 4) err = "cmap curta";\n'
     '\tif (!err) {\n'
     '\t\tif (fseek(fp, (long)cmap_off, SEEK_SET) != 0 || fread(h, 1, 4, fp) != 4) err = "cmap inacessivel";\n'
     '\t\telse {\n'
     '\t\t\tconst unsigned nc = u16(h + 2);\n'
     '\t\t\tif (nc > 256 || cmap_len - 4 < (unsigned long long)nc * 8ull) err = "cmap invalida";\n'
     '\t\t\tbool ok_cmap = false;\n'
     '\t\t\tfor (unsigned i = 0; !err && i < nc; i++) {\n'
     '\t\t\t\tif (fread(h, 1, 8, fp) != 8) { err = "cmap truncada"; break; }\n'
     '\t\t\t\tconst unsigned pid = u16(h), eid = u16(h + 2), sub = u32(h + 4);\n'
     '\t\t\t\tif ((pid == 0 || (pid == 3 && (eid == 1 || eid == 10))) && sub < cmap_len) ok_cmap = true;\n'
     '\t\t\t}\n'
     '\t\t\tif (!err && !ok_cmap) err = "cmap sem Unicode";\n'
     '\t\t}\n'
     '\t}\n'
     '\tfclose(fp);\n'
     '\treturn err ? err : "";\n'
     '}\n'
     'inline ImFont *load_system_font(ImGuiIO &io) {\n'
     '\tstatic const char *const faces[] = {"/system/fonts/Roboto-Regular.ttf", "/system/fonts/RobotoStatic-Regular.ttf", "/system/fonts/DroidSans.ttf",\n'
     '\t\t"/usr/share/fonts/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",\n'
     '\t\t"/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/cantarell/Cantarell-VF.otf", 0};\n'
     '\tImFont *f = nullptr;\n'
     '\tfor (int i = 0; faces[i]; i++) {\n'
     '\t\tconst char *why = d3_valida_fonte(faces[i]);\n'
     '\t\tif (!why) continue;\n'
     '\t\tif (*why) { fprintf(stderr, "    ui: fonte %s ignorada (%s)\\n", faces[i], why); continue; }\n'
     '\t\tImFontConfig cfg; cfg.Flags = ImFontFlags_NoLoadError;\n'
     '\t\tf = io.Fonts->AddFontFromFileTTF(faces[i], 0.0f, &cfg);\n'
     '\t\tif (f) { fprintf(stderr, "    ui: fonte %s\\n", faces[i]); break; }\n'
     '\t\tfprintf(stderr, "    ui: fonte %s ignorada (stbtt)\\n", faces[i]);\n'
     '\t}\n'
     '\tif (!f) { fprintf(stderr, "    ui: fonte padrao embutida\\n"); f = io.Fonts->AddFontDefaultVector(); }\n'
     '\t/* Disgaea 3 port menu in four languages: merge Japanese glyphs into the UI face (system font, not shipped). */\n'
     '\tstatic const char *const jp[] = {"/system/fonts/NotoSansCJK-Regular.ttc", "/system/fonts/DroidSansFallback.ttf",\n'
     '\t\t"/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", 0};\n'
     '\tfor (int i = 0; jp[i]; i++) {\n'
     '\t\tconst char *why = d3_valida_fonte(jp[i]);\n'
     '\t\tif (!why) continue;\n'
     '\t\tif (*why) { fprintf(stderr, "    ui: fonte CJK %s ignorada (%s)\\n", jp[i], why); continue; }\n'
     '\t\tImFontConfig cfg; cfg.MergeMode = true; cfg.Flags = ImFontFlags_NoLoadError;\n'
     '\t\tif (io.Fonts->AddFontFromFileTTF(jp[i], 0.0f, &cfg, io.Fonts->GetGlyphRangesJapanese())) { fprintf(stderr, "    ui: fonte CJK %s\\n", jp[i]); break; }\n'
     '\t\tfprintf(stderr, "    ui: fonte CJK %s ignorada (stbtt)\\n", jp[i]);\n'
     '\t}\n'
     '\treturn f;\n'
     '}'),
    # os botoes na tela (nativo/d3_toque.c): lidos a cada volta do laco; o controle virtual nunca ocupa o lugar do controle de verdade, e os menus leem os dois
    ("runtime/ui/window.c", "\t\tfinger_script();\n", "\t\tfinger_script();\n\t\t{ extern void d3_toque_laco(void); d3_toque_laco(); }\n"),
    ("runtime/ui/window.c", "if (e.type == SDL_EVENT_GAMEPAD_ADDED && !pad && (", "extern int d3_toque_virtual(SDL_JoystickID);\n\t\t\tif (e.type == SDL_EVENT_GAMEPAD_ADDED && !pad && !d3_toque_virtual(e.gdevice.which) && ("),
    ("runtime/ui/overlay.cpp", "\tImGui_ImplSDLGPU3_InitInfo info = {};\n", "\tif (g_has_window) ImGui_ImplSDL3_SetGamepadMode(ImGui_ImplSDL3_GamepadMode_AutoAll);\n\tImGui_ImplSDLGPU3_InitInfo info = {};\n"),
    # sem menu overlay ImGui duplicado no Android (igual ao D2): F10, Guia (botao ≡), Select+Start e Voltar abrem o launcher com "Voltar ao jogo",
    # e todas as opcoes ficam unificadas no menu nativo Opcoes do proprio jogo
    ("runtime/ui/overlay.cpp",
     "int overlay_game_paused(void) { return g_ctx && (g_open || g_paused); }\n",
     "extern \"C\" int d3_android_pausado(void);\nint overlay_game_paused(void) { return d3_android_pausado() || (g_ctx && (g_open || g_paused)); }\n"),
    ("runtime/ui/window.c",
     "static SDL_GPUDevice *gpu;\n",
     "static SDL_GPUDevice *gpu;\n"
     "static int d3_win_claimed = 1; static void *d3_last_anwin = 0;\n"
     "extern int d3_android_pausado(void); extern void d3_android_gpu_iniciada(int); extern void d3_android_gpu_estado(int);\n"
     "void d3_window_solta_gpu(void) {\n"
     "\tif (!gpu || !win || !d3_win_claimed) { d3_android_gpu_estado(1); return; }\n"
     "\textern void gfx_lock_enter(void), gfx_lock_leave(void);\n"
     "\tgfx_lock_enter();\n"
     "\tSDL_GPUCommandBuffer *dc = SDL_AcquireGPUCommandBuffer(gpu);\n"
     "\tif (dc) { SDL_GPUFence *df = SDL_SubmitGPUCommandBufferAndAcquireFence(dc); if (df) { SDL_WaitForGPUFences(gpu, true, &df, 1); SDL_ReleaseGPUFence(gpu, df); } }\n"
     "\tSDL_ReleaseWindowFromGPUDevice(gpu, win);\n"
     "\td3_win_claimed = 0;\n"
     "\tgfx_lock_leave();\n"
     "\td3_android_gpu_estado(1);\n"
     "\tfprintf(stderr, \"    android: gpu liberada para pausa\\n\");\n"
     "}\n"),
    ("runtime/ui/window.c",
     "\tif (gpu) SDL_ClaimWindowForGPUDevice(gpu, win);\n",
     "\tif (gpu) { SDL_ClaimWindowForGPUDevice(gpu, win); d3_android_gpu_iniciada(1); d3_last_anwin = SDL_GetPointerProperty(SDL_GetWindowProperties(win), SDL_PROP_WINDOW_ANDROID_WINDOW_POINTER, NULL); }\n"),
    ("runtime/ui/window.c",
     "\t\tif (!gpu) { SDL_Delay(1); continue; }\n",
     "\t\tif (!gpu) { SDL_Delay(1); continue; }\n"
     "\t\tif (d3_android_pausado()) { d3_window_solta_gpu(); SDL_Delay(16); continue; }\n"
     "\t\t{\n"
     "\t\t\tvoid *cur_anwin = SDL_GetPointerProperty(SDL_GetWindowProperties(win), SDL_PROP_WINDOW_ANDROID_WINDOW_POINTER, NULL);\n"
     "\t\t\tif (!cur_anwin) { if (d3_win_claimed) d3_window_solta_gpu(); SDL_Delay(16); continue; }\n"
     "\t\t\tif (!d3_win_claimed || (d3_last_anwin && d3_last_anwin != cur_anwin)) {\n"
     "\t\t\t\textern void gfx_lock_enter(void), gfx_lock_leave(void);\n"
     "\t\t\t\tgfx_lock_enter();\n"
     "\t\t\t\tif (d3_win_claimed) { SDL_GPUCommandBuffer *dc = SDL_AcquireGPUCommandBuffer(gpu); if (dc) { SDL_GPUFence *df = SDL_SubmitGPUCommandBufferAndAcquireFence(dc); if (df) { SDL_WaitForGPUFences(gpu, true, &df, 1); SDL_ReleaseGPUFence(gpu, df); } } SDL_ReleaseWindowFromGPUDevice(gpu, win); d3_win_claimed = 0; }\n"
     "\t\t\t\tif (SDL_ClaimWindowForGPUDevice(gpu, win)) {\n"
     "\t\t\t\t\td3_win_claimed = 1; d3_last_anwin = cur_anwin;\n"
     "\t\t\t\t\tif (base_pm != SDL_GPU_PRESENTMODE_VSYNC && SDL_WindowSupportsGPUPresentMode(gpu, win, base_pm)) SDL_SetGPUSwapchainParameters(gpu, win, SDL_GPU_SWAPCHAINCOMPOSITION_SDR, base_pm);\n"
     "\t\t\t\t\td3_android_gpu_estado(0);\n"
     "\t\t\t\t\tbuttons = 0; touch_down = 0; gamepad_touch_release();\n"
     "\t\t\t\t\tfprintf(stderr, \"    android: gpu retomada (anwin=%p)\\n\", cur_anwin);\n"
     "\t\t\t\t} else { fprintf(stderr, \"    android: falha ao retomar gpu: %s\\n\", SDL_GetError()); }\n"
     "\t\t\t\tgfx_lock_leave();\n"
     "\t\t\t\tif (!d3_win_claimed) { SDL_Delay(16); continue; }\n"
     "\t\t\t} else { d3_last_anwin = cur_anwin; d3_android_gpu_estado(0); }\n"
     "\t\t}\n"),
    ("runtime/ui/window.c",
     "\t\t\tif (e.type == SDL_EVENT_KEY_DOWN && !e.key.repeat && e.key.key == SDLK_F10) { overlay_toggle(); if (overlay_is_open()) { buttons = 0; touch_down = 0; gamepad_touch_release(); } }\n",
     "\t\t\tif (e.type == SDL_EVENT_KEY_DOWN && !e.key.repeat && (e.key.key == SDLK_F10 || e.key.key == SDLK_AC_BACK)) { extern void d3_abre_launcher(void); buttons = 0; touch_down = 0; gamepad_touch_release(); d3_abre_launcher(); continue; }\n"),
    ("runtime/ui/window.c",
     "\t\t\tif (e.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN && e.gbutton.button == SDL_GAMEPAD_BUTTON_GUIDE) { overlay_toggle(); if (overlay_is_open()) { buttons = 0; touch_down = 0; gamepad_touch_release(); } }\n",
     "\t\t\tif (e.type == SDL_EVENT_GAMEPAD_BUTTON_DOWN && e.gbutton.button == SDL_GAMEPAD_BUTTON_GUIDE) { extern void d3_abre_launcher(void); buttons = 0; touch_down = 0; gamepad_touch_release(); d3_abre_launcher(); continue; }\n"),
    ("runtime/ui/window.c",
     "\t\t\tif (pad_back && pad_start && !pad_combo_latch) { pad_combo_latch = 1; overlay_toggle(); if (overlay_is_open()) { buttons = 0; touch_down = 0; gamepad_touch_release(); } }\n",
     "\t\t\tif (pad_back && pad_start && !pad_combo_latch) { pad_combo_latch = 1; extern void d3_abre_launcher(void); buttons = 0; touch_down = 0; gamepad_touch_release(); d3_abre_launcher(); continue; }\n"),
    # tela acima de 60 Hz: sem quadro novo a janela redesenhava o mesmo a cada atualizacao (120 por segundo para 60 do jogo), com a trava do
    # renderizador na mao e a GPU ocupada, e repetia ainda mais com o jogo atrasado. O quadro novo sai na hora; o repetido, a cada 50 ms (a
    # tela guarda o ultimo). Com menu, janela de save ou pausa segue como era; a entrada continua lida a cada atualizacao. D3_REPETE=1 desliga,
    # 2 alterna os dois a cada 10 s, para medir na mesma cena (com RECOMP_METRICS=1: o "window" da linha diz qual e)
    ("runtime/ui/window.c", "\t\t\tlast_paced_us = now_us();\n",
     "\t\t\tlast_paced_us = now_us();\n"
     "\t\t\tstatic uint64_t d3_desenhou; static int d3_repete = -1; if (d3_repete < 0) { const char *e = getenv(\"D3_REPETE\"); d3_repete = e && *e ? atoi(e) : 0; }\n"
     "\t\t\tif (!(d3_repete == 2 ? last_paced_us / 10000000 % 2 : d3_repete) && !__atomic_load_n(&gnew, __ATOMIC_ACQUIRE) && !__atomic_load_n(&new_frame, __ATOMIC_ACQUIRE) && last_paced_us - d3_desenhou < 50000\n"
     "\t\t\t    && !overlay_is_open() && !overlay_dialog_active() && !overlay_game_paused()) continue;\n"
     "\t\t\td3_desenhou = last_paced_us;\n"),
    # as texturas HD: no PC a pasta e lida num construtor, ja dentro de recomp/; aqui a biblioteca carrega antes disso, e d3_android.c chama
    ("packs/PCSB00098/texpack.c", "__attribute__((constructor)) static void texpack_start(void) {", "void texpack_start(void) {"),
    # velocidade do processador (nativo/d3_desempenho.c): as threads da cadeia do quadro e quanto cada quadro levou
    ("runtime/core/kernel.c", "\trecomp_runfast();   /* FPCR is per host thread */\n\tcur_tid = t->uid; cur_thread = t;\n",
     "\t{ extern void d3_desempenho_entra(const char *); d3_desempenho_entra(t->name); }\n\trecomp_runfast();   /* FPCR is per host thread */\n\tcur_tid = t->uid; cur_thread = t;\n"),
    ("runtime/core/kernel.c", "\tsched_thread_exit(t);\n\tpthread_mutex_lock(&klock);\n\tt->status = status;",
     "\t{ extern void d3_desempenho_sai(void); d3_desempenho_sai(); }\n\tsched_thread_exit(t);\n\tpthread_mutex_lock(&klock);\n\tt->status = status;"),
    ("runtime/ui/window.c", "\tGame g = {fn, arg};\n", "\tGame g = {fn, arg};\n\t{ extern void d3_desempenho_entra(const char *); d3_desempenho_entra(0); }\n"),
    ("runtime/ui/window.c", "Game *g = p; g->fn(g->arg); return 0;", "Game *g = p; extern void d3_desempenho_entra(const char *); d3_desempenho_entra(0); g->fn(g->arg); return 0;"),
    ("runtime/gfx/display.c", "\tmetrics_game_frame();   /* once per", "\textern void d3_desempenho_quadro(int); d3_desempenho_quadro(0);\n\tmetrics_game_frame();   /* once per"),
    ("runtime/gfx/display.c", "\tint b = sched_block_begin();   /* presenting is", "\td3_desempenho_quadro(1);\n\tint b = sched_block_begin();   /* presenting is"),
    # a pilha nativa num travamento, com o nome da funcao (o Nativ nao a mostra no Android)
    ("runtime/platform/platform_posix.c",
     "#if !defined(__ANDROID__)\n#include <execinfo.h>\n#endif",
     "#include <execinfo.h>\n#include <dlfcn.h>"),
    ("runtime/platform/platform_posix.c",
     "\t(void)f;\n",
     "\tvoid *bt[48]; int n = backtrace(bt, 48); Dl_info d;\n"
     "\tfor (int i = 0; i < n; i++) {\n"
     "\t\tif (!dladdr(bt[i], &d)) d = (Dl_info){0};\n"
     "\t\tfprintf(f, \"  #%02d %s+%#lx %s\\n\", i, d.dli_fname ? strrchr(d.dli_fname, '/') ? strrchr(d.dli_fname, '/') + 1 : d.dli_fname : \"?\", (unsigned long)((char *)bt[i] - (char *)d.dli_fbase), d.dli_sname ? d.dli_sname : \"\");\n"
     "\t}\n\tfflush(f);\n"),
]


NATIV_ORIGINAL = {}   # o que se le direto do Nativ do PC, sem copia (main)


def die(s): print("ERRO: " + s, flush=True); sys.exit(1)
def say(s): print(s, flush=True)


def um(padrao, nome):
    r = sorted(glob.glob(padrao))
    if not r: die(f"{nome} nao encontrado ({padrao})")
    return r[-1]


def roda(argv, **kw):
    r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode: die(f"{os.path.basename(argv[0])} falhou\n{r.stdout[-6000:]}")
    return r.stdout


def acha_nativ():
    c = [os.environ.get("DISGAEA3_NATIV") or ""] + sorted(glob.glob(os.path.join(glob.escape(os.path.dirname(PORT)), "ProjectNativ*", "ProjectNativ")), reverse=True)
    for d in c:
        if d and os.path.isfile(os.path.join(d, "runtime", "build.py")): return d
    die("Project Nativ nao encontrado ao lado do port (ou defina DISGAEA3_NATIV)")


def nativ_corrigido(nativ, work):
    """uma copia das partes do Nativ que entram no APK, com as correcoes do preparar.py desta versao: o Nativ do PC pode ter so as antigas"""
    import preparar
    d = os.path.join(work, "nativ"); shutil.rmtree(d, ignore_errors=True); preparar.LOG = os.path.join(work, "correcoes.log")
    for r in ("runtime", "third_party", "recompiler", "decrypt"): shutil.copytree(os.path.join(nativ, r), os.path.join(d, r), ignore=shutil.ignore_patterns("__pycache__"))
    preparar.corrige(d); return d


def texto_do_titulo(rel, dados, titulo):
    """um fonte do pack (ou a lista de funcoes) com os enderecos da versao americana, como o regioes.instala_pack no PC"""
    if titulo == regioes.EU: return dados
    if rel == "nativo/d3_funcoes.c":
        return re.sub(r"\bF\((8[0-9a-f]{7})\)", lambda m: f"F({regioes.endereco_us(int(m[1], 16)):08x})", dados.decode("utf-8")).encode("utf-8")
    if rel.startswith("packs/") and rel.endswith((".c", ".h", ".inc")) and os.path.basename(rel) not in regioes._SEM_ENDERECO: return regioes.texto_us(dados.decode("utf-8")).encode("utf-8")
    return dados


def copia(nativ, dst, titulo):
    """o runtime para a pasta de trabalho, com os ajustes; um arquivo igual nao e regravado (mantem o objeto compilado)"""
    querem = set()
    def poe(rel, dados):
        p = os.path.join(dst, rel); querem.add(os.path.normcase(os.path.normpath(p)))
        try:
            if open(p, "rb").read() == dados: return
        except OSError: pass
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f: f.write(dados)
    ajustes = {}
    for arq, a, b in AJUSTES: ajustes.setdefault(arq, []).append((a, b))
    fontes = [(nativ, r) for r in ("runtime", "third_party", "recompiler/rt.h")] + [(PORT, "packs/" + TITLE), (AQUI, "nativo")]
    for base, r in fontes:
        top = os.path.join(base, r)
        arqs = [top] if os.path.isfile(top) else [os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs]
        for f in arqs:
            rel = os.path.relpath(f, base).replace(os.sep, "/")
            if not rel.endswith((".c", ".h", ".cpp", ".inc", ".frag", ".vert", ".png")): continue
            dados = open(f, "rb").read()
            for a, b in ajustes.pop(rel, []):
                t = dados.decode("utf-8").replace("\r\n", "\n")
                if t.count(a) != 1: die(f"ajuste de Android nao se aplica em {rel}: {a.strip()[:70]!r}. O Nativ mudou de versao?")
                dados = t.replace(a, b).encode("utf-8")
            poe(rel, texto_do_titulo(rel, dados, titulo))
    if ajustes: die("arquivos dos ajustes nao encontrados: " + ", ".join(ajustes))
    for d, _, fs in os.walk(dst):   # o que saiu do original sai da copia (so dentro da pasta de trabalho)
        for f in fs:
            p = os.path.join(d, f)
            if os.path.normcase(os.path.normpath(p)) not in querem: os.remove(p)


def lista_host(build_py):   # os arquivos do runtime, da propria lista do Nativ
    m = re.search(r"host = \[part\(f\) for f in \((.*?)\)\.split\(\)\]", open(build_py, encoding="utf-8").read(), re.S)
    if not m: die("nao achei a lista de fontes no runtime/build.py")
    return " ".join(re.findall(r'"([^"]*)"', m[1])).split()


def atual(o, cmd):
    try:
        t = os.stat(o).st_mtime_ns
        if open(o + ".cmd", encoding="utf-8").read() != cmd: return False
        deps = open(o + ".d", encoding="utf-8").read().replace("\\\n", " ").split(": ", 1)[1]
        return all(os.stat(x.replace("\\ ", " ")).st_mtime_ns < t for x in re.split(r"(?<!\\)\s+", deps.strip()) if x)
    except (OSError, IndexError): return False


def memoria_gb():
    import ctypes
    class MS(ctypes.Structure): _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
    m = MS(); m.len = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.b >> 30


SO = {regioes.EU: "libmain", regioes.US: "libmain_us"}


def nativo(kit, nativ, work, cpu, titulo):
    us = titulo == regioes.US; pasta = "-us" if us else ""; src = os.path.join(work, "src" + pasta); obj = os.path.join(work, "obj" + pasta); os.makedirs(obj, exist_ok=True)
    with open(os.path.join(PORT, "packs", TITLE, "pack.toml"), encoding="utf-8") as f: pack = f.read()
    pack = tomllib.loads(regioes.texto_us(pack) if us else pack); mods = pack["MODULES"].split()
    copia(nativ, src, titulo)
    bin_ = os.path.join(um(os.path.join(kit, "ndk", "*", "toolchains", "llvm", "prebuilt", "windows-x86_64"), "NDK"), "bin")
    cc, cxx = os.path.join(bin_, "clang.exe"), os.path.join(bin_, "clang++.exe")
    sdl = os.path.join(kit, "sdl", "aar", "prefab", "modules")
    sdlinc = [i for h in sorted(glob.glob(os.path.join(sdl, "SDL3-*", "include")) + glob.glob(os.path.join(sdl, "Headers", "include"))) for i in ("-I", h)]
    R = os.path.join(src, "runtime")
    inc = ["-I", os.path.join(src, "nativo", "compat")] + [i for d in ("core", "gfx", "audio", "media", "input", "net", "ui", "platform", "debug") for i in ("-I", os.path.join(R, d))]
    inc += ["-I", os.path.join(src, "recompiler"), "-I", src] + sdlinc
    # -fsigned-char: no ARM64 do Android char nao tem sinal; no Windows e no Mac, onde o jogo e o runtime foram validados, tem.
    # Ponto flutuante exato, como no PC (sem fundir multiplicacao e soma).
    base = [f"--target=aarch64-linux-android{API}", "-O2", "-ffp-contract=off", "-fsigned-char", "-fvisibility=hidden", "-fno-math-errno", f"-march={cpu}", "-w", "-D_GNU_SOURCE", "-DRECOMP_AVCODEC", "-fPIC"]
    prompts = os.path.join(obj, "prompts_png.h")
    if not os.path.isfile(prompts):
        b = open(os.path.join(src, "third_party", "kenney-prompts", "prompts.png"), "rb").read()
        with open(prompts, "w") as f: f.write("static const unsigned char prompts_png[] = {" + ",".join(map(str, b)) + "};\n")
    im = os.path.join(src, "third_party", "imgui")
    trab = []
    def add(s, extra=(), cpp=False, nome=None):
        o = os.path.join(obj, (nome or os.path.relpath(s, src)).replace(os.sep, "_").replace("/", "_") + ".o")
        cmd = [cxx if cpp else cc, "-c"] + base + (["-std=c++17", "-I", im, "-I", os.path.join(im, "backends"), "-I", obj] if cpp else ["-include", os.path.join(src, "nativo", "d3_exporta.h")]) + inc + list(extra) + [s, "-MMD", "-MF", o + ".d", "-o", o]
        trab.append((os.path.getsize(s), cmd, o, s))
    def fonte(n):
        for d in ("core", "gfx", "audio", "media", "input", "net", "ui", "platform", "debug"):
            f = os.path.join(R, d, *n.split("/")) + ".c"
            if os.path.isfile(f): return f
        die(f"fonte {n}.c nao encontrada")
    run_env = '-DRECOMP_BUILTIN_ENV="' + pack["RUN_ENV"] + '"'
    for n in lista_host(os.path.join(nativ, "runtime", "build.py")) + ["platform_posix"]:
        add(fonte(n), {"main": ["-Dmain=nativ_main", run_env], "hooks": [run_env], "window": [run_env]}.get(n, []))
    for s in sorted(glob.glob(os.path.join(src, "packs", TITLE, "*.c"))) + sorted(glob.glob(os.path.join(src, "third_party", "libatrac9", "*.c"))) + [os.path.join(src, "nativo", f) for f in ("d3_mediacodec.c", "d3_toque.c", "d3_jogo.c", "d3_funcoes.c", "d3_desempenho.c")]:
        add(s, ["-include", "stdint.h"] if s.endswith("d3_fx.c") else [])
    add(os.path.join(src, "nativo", "d3_android.c"), [f'-DD3_MODULES="{" ".join(mods)}"', f'-DD3_VERSAO="{VERSAO}"', f'-DD3_TITULO="{titulo}"'] + (["-DD3_US"] if us else []))
    for s in ("imgui.cpp", "imgui_draw.cpp", "imgui_tables.cpp", "imgui_widgets.cpp", "backends/imgui_impl_sdl3.cpp", "backends/imgui_impl_sdlgpu3.cpp"): add(os.path.join(im, *s.split("/")), cpp=True)
    add(os.path.join(R, "ui", "overlay.cpp"), cpp=True)

    falta = sorted((t for t in trab if not atual(t[2], "\0".join(t[1]))), key=lambda t: -t[0])   # os maiores primeiro
    jobs = int(os.environ.get("JOBS") or 0) or max(1, min(memoria_gb() // 2, (os.cpu_count() or 2) - 1))
    say(f"{titulo}: {len(trab)} arquivos, {len(falta)} a compilar, {jobs} por vez ({len(mods)} modulos, {cpu})")
    def um_arquivo(t):
        _, cmd, o, s = t
        t0 = time.time(); r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode: return s, r.stderr
        with open(o + ".cmd", "w", encoding="utf-8", newline="\n") as f: f.write("\0".join(cmd))
        if time.time() - t0 > 20: say(f"  {os.path.basename(s)} ({time.time() - t0:.0f} s)")
        return None
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(jobs) as ex: erros = [e for e in ex.map(um_arquivo, falta) if e]
    if erros:
        for s, e in erros: say(f"---- {os.path.basename(s)}\n" + "\n".join(l for l in e.splitlines() if "error" in l or "note:" in l)[:2500])
        die(f"{len(erros)} arquivos nao compilaram")
    so = SO[titulo]; out = os.path.join(work, so + ".so"); rsp = os.path.join(work, f"link{pasta}.rsp")
    with open(rsp, "w", encoding="utf-8") as f: f.write("\n".join('"' + t[2].replace("\\", "/") + '"' for t in trab))
    roda([cxx, f"--target=aarch64-linux-android{API}", "-shared", f"-Wl,-soname,{so}.so", "-Wl,--no-undefined", "-Wl,-z,max-page-size=16384", "-Wl,--gc-sections", "-static-libstdc++", "@" + rsp,
          "-L" + os.path.join(sdl, "SDL3-shared", "libs", "android.arm64-v8a"), "-lSDL3", "-landroid", "-llog", "-lmediandk", "-lz", "-lm", "-ldl", "-o", out])
    roda([os.path.join(bin_, "llvm-strip.exe"), "--strip-unneeded", "-o", os.path.join(work, so + ".stripped.so"), out])
    say(f"{so}.so: {os.path.getsize(os.path.join(work, so + '.stripped.so')) / 1e6:.1f} MB em {time.time() - t0:.0f} s")


def crc(caminho):
    c = 0
    with open(caminho, "rb") as f:
        while b := f.read(1 << 22): c = zlib.crc32(b, c)
    return c


def lista_de_dados(lib):
    """aparelho/dados.txt: tamanho e CRC de cada arquivo do jogo, para o launcher conferir a copia do usuario. So muda se o jogo mudar."""
    app0 = os.path.join(lib, "app0"); linhas = []
    arqs = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(app0, "Data")) for f in fs]
    arqs += [os.path.join(app0, "sce_sys", f) for f in ("param.sfo", "icon0.png", "pic0.png")] + [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(app0, "sce_sys", "trophy")) for f in fs]
    for f in sorted(arqs):
        if os.path.isfile(f): linhas.append(f"{os.path.getsize(f)} {crc(f):08x} {os.path.relpath(f, app0).replace(os.sep, '/')}")
    with open(os.path.join(AQUI, "aparelho", "dados.txt"), "w", encoding="utf-8", newline="\n") as f: f.write("\n".join(linhas) + "\n")
    say(f"dados.txt: {len(linhas)} arquivos")


def traducao_limpa(lib):
    """aparelho/traducao.json: a traducao sem o texto original (guardado so como resumo) e a fonte PT-BR so com o que ela tem de novo."""
    sys.path[:0] = [PORT, os.path.join(AQUI, "aparelho")]; import montar, remendo, traduzir
    with open(traduzir.MAPAS, encoding="utf-8") as f: M = json.load(f)
    r = lambda d: {montar.resumo(k): 0 if v == k else [0] + [len(x) for x in v] if isinstance(v, list) and " ".join(v) == k else v for k, v in d.items()}
    d = open(os.path.join(lib, "app0", "Data", "START.dat"), "rb").read(); velho = {n: d[o:o + s] for n, o, s, _ in traduzir.nispack_read(d)[1]}
    lzs, ffm = ((traduzir.FONTES / n).read_bytes() for n in ("font.lzs", "font.ffm"))
    M = {"talk": r(M["talk"]), "tables": {k: r(v) for k, v in M["tables"].items()}, "ge_rows": M["ge_rows"], "program": r(M["program"]),
         "fonte": {"cab": lzs[:4].hex(), "esc": lzs[12], "lzs": remendo.faz(traduzir.lzs_read(velho["font.lzs"]), traduzir.lzs_read(lzs)).hex(), "ffm": remendo.faz(velho["font.ffm"], ffm).hex()}}
    with open(os.path.join(AQUI, "aparelho", "traducao.json"), "w", encoding="utf-8", newline="\n") as f: json.dump(M, f, ensure_ascii=False, separators=(",", ":"))
    say("traducao.json refeita")


def formatos(nativ):
    """assets/formatos.txt: as constantes dos formatos do Vita que o Cofre.java usa, lidas do vitadecrypt do Nativ (nao ficam neste repositorio)."""
    r = []; d = os.path.join(nativ, "decrypt", "vitadecrypt")
    for arq, nomes in (("pfs.py", {"hmac0": "HMAC_KEY0", "hmac1": "HMAC_KEY1", "iv0": "IV0", "contrato": "CONTRACT_KEY0"}), ("keys.py", {f"pkg{i}": f"PKG_VITA_KEY_{i}" for i in (2, 3, 4)})):
        with open(os.path.join(d, arq), encoding="utf-8") as f: t = f.read()
        for k, n in nomes.items():
            m = re.search(rf'^{n} = bytes\.fromhex\("([0-9A-Fa-f ]+)"', t, re.M)
            if not m: die(f"{arq}: nao achei {n}")
            r.append(f"{k} {bytes.fromhex(m[1]).hex()}")
    return "\n".join(r) + "\n"


def ferramentas(kit, nativ, work):
    """assets/ferramentas.zip: conversor/ (montar.py, o conversor do Nativ, cabecalhos) e as bibliotecas do clang, do lld e do Python."""
    A = os.path.join(kit, "aparelho"); P = os.path.join(A, "pacotes"); f = os.path.join(work, "ferramentas"); c = os.path.join(f, "conversor")
    if not os.path.isdir(P): die("faltam as ferramentas do Android: rode python android/baixar_ferramentas.py")
    if os.path.isdir(f): shutil.rmtree(f)
    def poe(de, para):
        d = os.path.join(f, para); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(de, d)
    def arvore(de, para, serve=lambda r: True):
        for d, ds, fs in os.walk(de):
            ds[:] = sorted(x for x in ds if x != "__pycache__")
            for n in sorted(fs):
                r = os.path.relpath(os.path.join(d, n), de).replace(os.sep, "/")
                if serve(r): poe(os.path.join(d, n), para + "/" + r)
    for n in ("montar.py", "enxuga.py", "remendo.py", "traducao.json"): poe(os.path.join(AQUI, "aparelho", n), "conversor/" + n)
    poe(os.path.join(PORT, "traduzir.py"), "conversor/traduzir.py"); poe(os.path.join(PORT, "packs", TITLE, "pack.toml"), "conversor/pack.toml")
    us = os.path.join(c, regioes.US); os.makedirs(us)   # a americana: os mesmos ganchos, nos enderecos dela
    with open(os.path.join(PORT, "packs", TITLE, "pack.toml"), encoding="utf-8") as i, open(os.path.join(us, "pack.toml"), "w", encoding="utf-8", newline="\n") as o: o.write(regioes.texto_us(i.read()))
    arvore(os.path.join(nativ, "recompiler"), "conversor/recompiler", lambda r: r.endswith((".py", ".txt", "rt.h"))); arvore(os.path.join(nativ, "decrypt", "vitadecrypt"), "conversor/vitadecrypt"); poe(os.path.join(nativ, "decrypt", "nidmap.tsv"), "conversor/decrypt/nidmap.tsv")
    # os cabecalhos e as pecas de ligacao que o C gerado usa: os do NDK, e os do proprio clang do aparelho
    ndk = os.path.realpath(um(os.path.join(kit, "ndk", "*", "toolchains", "llvm", "prebuilt", "windows-x86_64"), "NDK")); inc = os.path.join(ndk, "sysroot", "usr", "include"); prova = os.path.join(work, "prova.c")
    with open(prova, "w") as o: o.write('#include "rt.h"\n')
    usados = roda([os.path.join(ndk, "bin", "clang.exe"), f"--target=aarch64-linux-android{API}", "-w", "-D_GNU_SOURCE", "-DRECOMP_GENERATED=1", "-I", os.path.join(nativ, "recompiler"), "-M", prova]).replace("\\\n", " ").replace("\\ ", "\0").split()
    for h in {os.path.normpath(x.replace("\0", " ")) for x in usados}:
        if h.startswith(os.path.normpath(inc)): r = os.path.relpath(h, inc).replace(os.sep, "/"); poe(h, "conversor/sysroot/usr/" + r.replace("aarch64-linux-android/", "", 1))
    if not os.path.isfile(os.path.join(c, "sysroot", "usr", "stdlib.h")): die("os cabecalhos do NDK nao foram copiados: o aparelho nao conseguiria montar o jogo")
    clinc = um(os.path.join(P, "clang", "lib", "clang", "[0-9]*", "include"), "cabecalhos do clang")
    for h in glob.glob(os.path.join(clinc, "*.h")):
        if re.match(r"(__std|std|float|limits|__float)", os.path.basename(h)): poe(h, "conversor/sysroot/clang/" + os.path.basename(h))
    for n in ("crtbegin_so.o", "crtend_so.o", "libc.so", "libm.so", "libdl.so"): poe(os.path.join(ndk, "sysroot", "usr", "lib", "aarch64-linux-android", str(API), n), "conversor/sysroot/lib/" + n)
    poe(um(os.path.join(ndk, "lib", "clang", "*", "lib", "linux", "libclang_rt.builtins-aarch64-android.a"), "builtins"), "conversor/sysroot/lib/libclang_rt.builtins.a")
    # a chave diz se a libjogo.so de um aparelho ainda serve: so muda quando muda algo que entra nela. Uma por versao do jogo
    h = {t: hashlib.sha256() for t in regioes.TITULOS}
    for d, ds, fs in os.walk(c):
        ds.sort()
        for n in sorted(fs):
            p = os.path.join(d, n); r = os.path.relpath(p, c).replace(os.sep, "/"); b = r.encode() + b"\0" + hashlib.sha256(open(p, "rb").read().replace(b"\r\n", b"\n")).digest()
            if not r.startswith(regioes.US + "/"): h[regioes.EU].update(b)
            if r != "pack.toml": h[regioes.US].update(b)
    chave = {t: x.hexdigest()[:16] for t, x in h.items()}
    for t, d in ((regioes.EU, c), (regioes.US, us)):
        with open(os.path.join(d, "chave.txt"), "w") as o: o.write(chave[t])
    # Python: a biblioteca padrao sem testes, telas e o que depende da OpenSSL; capstone (a parte em Python e a do Nativ, mesma versao) e pycryptodome
    py = os.path.join(A, "python", "prefix", "lib"); fora = re.compile(r"(test|idlelib|tkinter|turtledemo|ensurepip|pydoc_data|lib2to3|config-|site-packages|sqlite3|lib-dynload/(_test|_xx|xx|_sqlite3|_ssl|_hashlib|_ctypes_test|_codecs_(cn|hk|jp|kr|tw|iso2022)))")
    arvore(os.path.join(py, "python3.14"), "python/lib/python3.14", lambda r: not fora.match(r) and "/test" not in r); sp = "python/lib/python3.14/site-packages/"
    arvore(os.path.join(NATIV_ORIGINAL["python"], "Lib", "site-packages", "capstone"), sp + "capstone", lambda r: r.endswith(".py"))
    arvore(um(os.path.join(P, "python-pycryptodomex", "lib", "python3.*", "site-packages", "Cryptodome"), "pycryptodomex"), sp + "Cryptodome", lambda r: r.endswith((".py", ".so")) and not r.startswith("SelfTest"))
    for de, para in {"clang/lib/libclang-cpp.so": "", "libllvm/lib/libLLVM.so": "", "libc++/lib/libc++_shared.so": "", "libffi/lib/libffi.so": "", "libiconv/lib/libiconv.so": "", "capstone/lib/libcapstone.so": "",
                     "zlib/lib/libz.so.1.*": "libz.so.1", "zstd/lib/libzstd.so.1.*": "libzstd.so.1", "libxml2/lib/libxml2.so.16.*": "libxml2.so.16"}.items():
        a = um(os.path.join(P, *de.split("/")), de); poe(a, "lib/" + (para or os.path.basename(a)))
    poe(os.path.join(py, "libpython3.14.so"), "lib/libpython3.14.so")
    # os pacotes do Termux pedem a libandroid-support.so, mas o pycryptodome nao usa nada dela (so libc): uma vazia basta
    with open(prova, "w") as o: o.write("int d3_vazia;\n")
    roda([os.path.join(ndk, "bin", "clang.exe"), f"--target=aarch64-linux-android{API}", "-shared", "-nostdlib", "-s", "-Wl,-soname,libandroid-support.so", "-Wl,-z,max-page-size=16384", prova, "-o", os.path.join(f, "lib", "libandroid-support.so")])
    out = os.path.join(work, "assets"); os.makedirs(out, exist_ok=True); zp = os.path.join(out, "ferramentas.zip"); n = 0
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for d, ds, fs in os.walk(f):
            ds.sort()
            for a in sorted(fs): p = os.path.join(d, a); z.writestr(zipfile.ZipInfo(os.path.relpath(p, f).replace(os.sep, "/"), (1980, 1, 1, 0, 0, 0)), open(p, "rb").read(), zipfile.ZIP_DEFLATED, 6); n += os.path.getsize(p)
    # os tres programas: o Android so deixa executar o que vem na pasta de bibliotecas do APK
    exe = os.path.join(work, "exe"); os.makedirs(exe, exist_ok=True); shutil.copyfile(um(os.path.join(P, "clang", "bin", "clang-[0-9]*"), "clang"), os.path.join(exe, "libd3clang.so")); shutil.copyfile(os.path.join(P, "lld", "bin", "lld"), os.path.join(exe, "libd3lld.so"))
    with open(prova, "w") as o: o.write("#include <Python.h>\nint main(int c, char **v) { return Py_BytesMain(c, v); }\n")
    roda([os.path.join(ndk, "bin", "clang.exe"), f"--target=aarch64-linux-android{API}", "-O2", "-I", os.path.join(A, "python", "prefix", "include", "python3.14"), prova, "-L" + py, "-lpython3.14", "-Wl,-z,max-page-size=16384", "-s", "-o", os.path.join(exe, "libd3python.so")])
    with open(os.path.join(out, "dados.txt"), "w", encoding="utf-8", newline="\n") as o: o.write(f"versao {chave[regioes.EU]}\nversao_us {chave[regioes.US]}\nferramentas {crc(zp):08x} {n}\n" + open(os.path.join(AQUI, "aparelho", "dados.txt"), encoding="utf-8").read())
    say(f"ferramentas.zip: {os.path.getsize(zp) / 1e6:.1f} MB ({n / 1e6:.0f} MB abertas), chaves {chave}"); return out, exe


ZSTD = """BSD License. For Zstandard software. Copyright (c) Meta Platforms, Inc. and affiliates. All rights reserved.
Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:
 * Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
 * Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.
 * Neither the name Facebook, nor Meta, nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.
THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE."""


def licencas(kit, nativ):
    """assets/licencas.txt: a licenca de cada programa livre que vai no APK, e onde esta o fonte."""
    P = os.path.join(kit, "aparelho", "pacotes"); T = "fonte e receita: https://github.com/termux/termux-packages (packages/{0}), versao {1}"; r = []
    def poe(nome, arq=None, texto=None, pacote=None):
        v = os.path.join(P, pacote or "-", "versao.txt"); v = open(v).read().strip() if os.path.isfile(v) else "a do kit"
        r.append("=" * 100 + f"\n{nome}\n" + (T.format(pacote, v) + "\n" if pacote else "") + "=" * 100 + "\n" + (texto or open(um(arq, nome), encoding="utf-8", errors="replace").read()).strip() + "\n")
    d = lambda *a: os.path.join(P, *a)
    poe("Disgaea 3 Port e Project Nativ (runtime e conversor) - fonte: o repositorio deste projeto", NATIV_ORIGINAL["LICENSE"])
    poe("Programas incluidos no Project Nativ", NATIV_ORIGINAL["THIRD_PARTY.md"])
    for lib, arq in (("Dear ImGui", "imgui/LICENSE.txt"), ("LibAtrac9", "libatrac9/LICENSE"), ("Monocypher", "monocypher/LICENCE.md"), ("AMD FidelityFX SDK", "fidelityfx/LICENSE.txt")): poe(lib, os.path.join(nativ, "third_party", *arq.split("/")))
    poe("SDL 3", os.path.join(kit, "sdl", "LICENSE.txt")); poe("Python", os.path.join(kit, "aparelho", "python", "prefix", "lib", "python3.14", "LICENSE.txt"))
    poe("LLVM, clang, lld, libc++ e compiler-rt", d("libllvm", "share", "doc", "libllvm", "LICENSE.TXT"), pacote="libllvm")
    poe("capstone", d("capstone", "share", "doc", "capstone", "copyright"), pacote="capstone"); poe("pycryptodomex", d("python-pycryptodomex", "share", "doc", "python-pycryptodomex", "LICENSE.rst"), pacote="python-pycryptodomex")
    poe("libffi", d("libffi", "share", "doc", "libffi", "copyright"), pacote="libffi"); poe("libxml2", d("libxml2", "share", "doc", "libxml2", "copyright"), pacote="libxml2"); poe("zlib", d("zlib", "share", "doc", "zlib", "copyright"), pacote="zlib")
    poe("zstd", texto=ZSTD, pacote="zstd"); poe("libiconv (LGPL 2.1 ou posterior)", d("liblzma", "share", "doc", "liblzma", "COPYING.LGPLv2.1"), pacote="libiconv")
    poe("Cabecalhos e pecas de ligacao do Android (bionic)", os.path.join(kit, "ndk", "*", "NOTICE"))
    return "\n".join(r)


def apk(kit, nativ, work):
    bt = um(os.path.join(kit, "build-tools", "*"), "build-tools"); jar = um(os.path.join(kit, "platform", "*", "android.jar"), "android.jar")
    jdk = os.path.join(um(os.path.join(kit, "jdk", "*"), "JDK 17"), "bin"); aar = os.path.join(kit, "sdl", "aar"); a = os.path.join(work, "apk")
    if os.path.isdir(a): shutil.rmtree(a)
    shutil.copytree(os.path.join(AQUI, "app"), os.path.join(a, "app"))
    mip = os.path.join(a, "app", "res", "mipmap-xxxhdpi"); os.makedirs(mip); shutil.copyfile(os.path.join(PORT, "assets", "launcher_icon.png"), os.path.join(mip, "icone.png"))
    java = lambda c, *x: [os.path.join(jdk, "java.exe"), "-cp", os.path.join(bt, "lib", c)] + list(x)
    aapt = os.path.join(bt, "aapt2.exe")
    roda([aapt, "compile", "--dir", os.path.join(a, "app", "res"), "-o", os.path.join(a, "res.zip")])
    roda([aapt, "link", "-o", os.path.join(a, "base.apk"), "-I", jar, "--manifest", os.path.join(a, "app", "AndroidManifest.xml"), "--min-sdk-version", str(API), "--target-sdk-version", "35",
          "--version-name", VERSAO, "--version-code", str(VERSAO_COD), "--java", os.path.join(a, "app", "java"), os.path.join(a, "res.zip")])
    cls = os.path.join(a, "cls"); os.makedirs(cls)
    fontes = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(a, "app", "java")) for f in fs]
    roda([os.path.join(jdk, "javac.exe"), "-encoding", "UTF-8", "-source", "8", "-target", "8", "-nowarn", "-cp", jar + ";" + os.path.join(aar, "classes.jar"), "-d", cls] + fontes)
    roda(java("d8.jar", "com.android.tools.r8.D8", "--release", "--min-api", str(API), "--lib", jar, "--output", a, os.path.join(aar, "classes.jar"), *[os.path.join(d, f) for d, _, fs in os.walk(cls) for f in fs]))
    dados, exe = ferramentas(kit, nativ, work)
    with zipfile.ZipFile(os.path.join(a, "base.apk"), "a") as z:
        for f in ("dados.txt", "ferramentas.zip"): z.write(os.path.join(dados, f), "assets/" + f, zipfile.ZIP_STORED)
        z.write(os.path.join(AQUI, "novidades.json"), "assets/novidades.json", zipfile.ZIP_DEFLATED)
        z.writestr("assets/formatos.txt", formatos(nativ), zipfile.ZIP_DEFLATED)
        z.writestr("assets/licencas.txt", licencas(kit, nativ), zipfile.ZIP_DEFLATED)
        z.write(os.path.join(a, "classes.dex"), "classes.dex", zipfile.ZIP_DEFLATED)
        z.write(os.path.join(aar, "prefab", "modules", "SDL3-shared", "libs", "android.arm64-v8a", "libSDL3.so"), "lib/arm64-v8a/libSDL3.so", zipfile.ZIP_DEFLATED)
        for so in SO.values(): z.write(os.path.join(work, so + ".stripped.so"), f"lib/arm64-v8a/{so}.so", zipfile.ZIP_DEFLATED)
        for f in sorted(os.listdir(exe)): z.write(os.path.join(exe, f), "lib/arm64-v8a/" + f, zipfile.ZIP_DEFLATED)
    roda([os.path.join(bt, "zipalign.exe"), "-f", "-P", "16", "4", os.path.join(a, "base.apk"), os.path.join(a, "alinhado.apk")])
    # a chave deste PC: a mesma sempre, senao o Android recusa atualizar o app por cima (fica fora do git)
    ks = os.path.join(AQUI, "disgaea3.keystore"); ks_tmp = os.path.join(a, "k.keystore")
    if not os.path.isfile(ks):
        roda([os.path.join(jdk, "keytool.exe"), "-genkeypair", "-keystore", ks_tmp, "-storepass", "android", "-keypass", "android", "-alias", "disgaea3", "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000", "-dname", "CN=Disgaea 3 Port"])
        shutil.copyfile(ks_tmp, ks)
    else: shutil.copyfile(ks, ks_tmp)
    final = os.path.join(a, "Disgaea3-Android-arm64.apk")
    roda(java("apksigner.jar", "com.android.apksigner.ApkSignerTool", "sign", "--ks", ks_tmp, "--ks-pass", "pass:android", "--out", final, os.path.join(a, "alinhado.apk")))
    os.makedirs(os.path.join(PORT, "dist"), exist_ok=True); destino = os.path.join(PORT, "dist", os.path.basename(final)); shutil.copyfile(final, destino)
    say(f"APK: {destino} ({os.path.getsize(destino) / 1e6:.1f} MB)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kit", default=os.environ.get("DISGAEA3_ANDROID_KIT") or r"C:\Android\disgaea3-kit"); p.add_argument("--cpu", default="armv8.2-a")
    p.add_argument("--biblioteca", default=os.path.join(os.environ.get("ATIV_DUMP") or os.path.join(os.environ["LOCALAPPDATA"], "ProjectNativ", "Nativ", "library"), "decrypted", TITLE))
    p.add_argument("--so-nativo", action="store_true"); p.add_argument("--so-apk", action="store_true"); p.add_argument("--so-ferramentas", action="store_true")
    p.add_argument("--refaz-listas", action="store_true", help="refaz aparelho/dados.txt e aparelho/traducao.json a partir do jogo preparado neste PC"); x = p.parse_args()
    work = os.path.join(x.kit, "work"); os.makedirs(work, exist_ok=True); nativ = acha_nativ()   # (fora do port: o aapt2 e o NDK tropecam em pastas com acento)
    if x.refaz_listas: lista_de_dados(x.biblioteca); traducao_limpa(x.biblioteca); return
    limpo, nativ = nativ, nativ_corrigido(nativ, work)
    for r in ("python", "LICENSE", "THIRD_PARTY.md"): NATIV_ORIGINAL[r] = os.path.join(limpo, r)
    if x.so_ferramentas: ferramentas(x.kit, nativ, work); return
    if not x.so_apk:
        for t in regioes.TITULOS: nativo(x.kit, nativ, work, x.cpu, t)
    if not x.so_nativo: apk(x.kit, nativ, work)


if __name__ == "__main__": main()
