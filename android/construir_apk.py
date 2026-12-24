#!/usr/bin/env python3
"""Compila o Disgaea 3 para Android (ARM64) e monta o APK, a partir do que o Preparar Disgaea 3.bat ja gerou neste PC.

O codigo do jogo e o mesmo C que o port de Windows compila (biblioteca do Nativ, recomp/*.c), e o runtime e uma copia do Nativ
ja corrigido pelo preparar.py, com poucos ajustes de Android por cima (AJUSTES). O Nativ instalado e o port de Windows nao mudam.
O APK leva o codigo compilado do seu jogo: e para uso pessoal, como o game_host.exe. Os dados (app0/Data) entram pelo launcher do
app, a partir de uma ISO, um ZIP/VPK ou uma pasta (gerar_iso.py faz a ISO), ou por USB com o instalar_android.py.

uso: python android/construir_apk.py [--kit C:\\Android\\disgaea3-kit] [--so-nativo] [--so-apk]
kit: ndk/ (r28c), build-tools/ (35), platform/ (android-35), jdk/ (17) e sdl/aar (SDL3-devel-3.4.16-android, o .aar extraido)
"""
import argparse, concurrent.futures, glob, json, os, re, shutil, subprocess, sys, time, tomllib, zipfile, zlib

AQUI = os.path.dirname(os.path.abspath(__file__)); PORT = os.path.dirname(AQUI)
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
    # atomics em float: o clang do NDK nao os aceita; uma leitura/escrita volatile alinhada ja e indivisivel no ARM64
    ("runtime/ui/window.c", "return __atomic_load_n(&win_refresh_hz, __ATOMIC_RELAXED);", "return win_refresh_hz;"),
    ("runtime/ui/window.c", "\t\t\tif (dm && dm->refresh_rate > 1) __atomic_store_n(&win_refresh_hz, dm->refresh_rate, __ATOMIC_RELAXED);", "\t\t\tif (dm && dm->refresh_rate > 1) win_refresh_hz = dm->refresh_rate;"),
    ("runtime/ui/window.c", "refresh_ms = 1000.0f / dm->refresh_rate; __atomic_store_n(&win_refresh_hz, dm->refresh_rate, __ATOMIC_RELAXED);", "refresh_ms = 1000.0f / dm->refresh_rate; win_refresh_hz = dm->refresh_rate;"),
    # o menu no tamanho de uma tela de portatil (o do PC, de 15 pontos, some em 1080p de 7 polegadas), com as fontes do Android
    ("runtime/ui/overlay.cpp", "\tui::apply(15.0f, 1.0f);",
     "\tint pw = 0, ph = 0; SDL_GetWindowSizeInPixels(window, &pw, &ph); if (pw < ph) ph = pw;\n\tconst float ui_k = ph / 1080.0f * 1.6f;\n\tui::apply(15.0f * (ui_k < 1.0f ? 1.0f : ui_k > 3.2f ? 3.2f : ui_k), 1.0f);"),
    ("runtime/ui/overlay.cpp", "const float s = w >= 1400 ? 2.0f : 1.0f;   /* (the bitmap", "const float s = w >= 1400 ? 1.25f : 1.0f;   /* (the bitmap"),   # com o texto maior, a lista de saves passava da tela
    ("runtime/ui/overlay.cpp", "fminf(w - 32, 520 * s)", "fminf(w - 32, 880 * s)"),
    ("runtime/ui/overlay.cpp", "fminf(w - 32, 460 * s)", "fminf(w - 32, 640 * s)"),
    ("runtime/ui/ui_theme.h", '"/usr/share/fonts/noto/NotoSans-Regular.ttf", ', '"/system/fonts/Roboto-Regular.ttf", "/usr/share/fonts/noto/NotoSans-Regular.ttf", '),
    ("runtime/ui/ui_theme.h", '"/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", ', '"/system/fonts/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", '),
    # os botoes na tela (nativo/d3_toque.c): lidos a cada volta do laco; o controle virtual nunca ocupa o lugar do controle de verdade, e os menus leem os dois
    ("runtime/ui/window.c", "\t\tfinger_script();\n", "\t\tfinger_script();\n\t\t{ extern void d3_toque_laco(void); d3_toque_laco(); }\n"),
    ("runtime/ui/window.c", "if (e.type == SDL_EVENT_GAMEPAD_ADDED && !pad && (", "extern int d3_toque_virtual(SDL_JoystickID);\n\t\t\tif (e.type == SDL_EVENT_GAMEPAD_ADDED && !pad && !d3_toque_virtual(e.gdevice.which) && ("),
    ("runtime/ui/overlay.cpp", "\tImGui_ImplSDLGPU3_InitInfo info = {};\n", "\tif (g_has_window) ImGui_ImplSDL3_SetGamepadMode(ImGui_ImplSDL3_GamepadMode_AutoAll);\n\tImGui_ImplSDLGPU3_InitInfo info = {};\n"),
    # as texturas HD: no PC a pasta e lida num construtor, ja dentro de recomp/; aqui a biblioteca carrega antes disso, e d3_android.c chama
    ("packs/PCSB00098/texpack.c", "__attribute__((constructor)) static void texpack_start(void) {", "void texpack_start(void) {"),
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


def copia(nativ, dst):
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
            poe(rel, dados)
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


def nativo(kit, nativ, lib, work, cpu):
    recomp = os.path.join(lib, "recomp"); src = os.path.join(work, "src"); obj = os.path.join(work, "obj"); os.makedirs(obj, exist_ok=True)
    pack = tomllib.load(open(os.path.join(PORT, "packs", TITLE, "pack.toml"), "rb")); mods = pack["MODULES"].split()
    entry = "%x" % (json.load(open(os.path.join(lib, "analysis", "eboot.data.json")))["functions"]["module_start"] & ~1)
    copia(nativ, src)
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
        o = os.path.join(obj, (nome or os.path.relpath(s, src if s.startswith(src) else recomp)).replace(os.sep, "_").replace("/", "_") + ".o")
        cmd = [cxx if cpp else cc, "-c"] + base + (["-std=c++17", "-I", im, "-I", os.path.join(im, "backends"), "-I", obj] if cpp else []) + inc + list(extra) + [s, "-MMD", "-MF", o + ".d", "-o", o]
        trab.append((os.path.getsize(s), cmd, o, s))
    for b in ["game"] + ["mod_" + m for m in mods]:
        for s in [os.path.join(recomp, b + ".c")] + sorted(glob.glob(os.path.join(recomp, b + "_part*.c"))): add(s)
    def fonte(n):
        for d in ("core", "gfx", "audio", "media", "input", "net", "ui", "platform", "debug"):
            f = os.path.join(R, d, *n.split("/")) + ".c"
            if os.path.isfile(f): return f
        die(f"fonte {n}.c nao encontrada")
    run_env = '-DRECOMP_BUILTIN_ENV="' + pack["RUN_ENV"] + '"'
    for n in lista_host(os.path.join(nativ, "runtime", "build.py")) + ["platform_posix"]:
        add(fonte(n), {"main": ["-Dmain=nativ_main", run_env], "hooks": [run_env], "window": [run_env]}.get(n, []))
    for s in sorted(glob.glob(os.path.join(src, "packs", TITLE, "*.c"))) + sorted(glob.glob(os.path.join(src, "third_party", "libatrac9", "*.c"))) + [os.path.join(src, "nativo", f) for f in ("d3_mediacodec.c", "d3_toque.c")]:
        add(s, ["-include", "stdint.h"] if s.endswith("d3_fx.c") else [])
    add(os.path.join(src, "nativo", "d3_android.c"), [f'-DD3_MODULES="{" ".join(mods)}"', f'-DD3_ENTRY="{entry}"'])
    for s in ("imgui.cpp", "imgui_draw.cpp", "imgui_tables.cpp", "imgui_widgets.cpp", "backends/imgui_impl_sdl3.cpp", "backends/imgui_impl_sdlgpu3.cpp"): add(os.path.join(im, *s.split("/")), cpp=True)
    add(os.path.join(R, "ui", "overlay.cpp"), cpp=True)

    falta = sorted((t for t in trab if not atual(t[2], "\0".join(t[1]))), key=lambda t: -t[0])   # os maiores primeiro
    jobs = int(os.environ.get("JOBS") or 0) or max(1, min(memoria_gb() // 2, (os.cpu_count() or 2) - 1))
    say(f"{len(trab)} arquivos, {len(falta)} a compilar, {jobs} por vez (entrada {entry}, {len(mods)} modulos, {cpu})")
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
    out = os.path.join(work, "libmain.so"); rsp = os.path.join(work, "link.rsp")
    with open(rsp, "w", encoding="utf-8") as f: f.write("\n".join('"' + t[2].replace("\\", "/") + '"' for t in trab))
    roda([cxx, f"--target=aarch64-linux-android{API}", "-shared", "-Wl,-soname,libmain.so", "-Wl,--no-undefined", "-Wl,-z,max-page-size=16384", "-Wl,--gc-sections", "-static-libstdc++", "@" + rsp,
          "-L" + os.path.join(sdl, "SDL3-shared", "libs", "android.arm64-v8a"), "-lSDL3", "-landroid", "-llog", "-lmediandk", "-lz", "-lm", "-ldl", "-o", out])
    roda([os.path.join(bin_, "llvm-strip.exe"), "--strip-unneeded", "-o", os.path.join(work, "libmain.stripped.so"), out])
    say(f"libmain.so: {os.path.getsize(os.path.join(work, 'libmain.stripped.so')) / 1e6:.1f} MB em {time.time() - t0:.0f} s")


def crc(caminho):
    c = 0
    with open(caminho, "rb") as f:
        while b := f.read(1 << 22): c = zlib.crc32(b, c)
    return c


def partes(lib, work):
    """O que o launcher usa de assets/: dados.txt (tamanho e CRC de cada arquivo do jogo) e partes.zip (as imagens do programa e
    as entradas traduzidas do START.dat; Instalador.java monta o START_pt.dat com elas)."""
    out = os.path.join(work, "assets"); os.makedirs(out, exist_ok=True); app0 = os.path.join(lib, "app0")
    cache_p = os.path.join(work, "crc.json"); cache = json.load(open(cache_p)) if os.path.isfile(cache_p) else {}; linhas = []
    arqs = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(app0, "Data")) for f in fs]
    arqs += [os.path.join(app0, "sce_sys", f) for f in ("param.sfo", "icon0.png", "pic0.png")] + [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(app0, "sce_sys", "trophy")) for f in fs]
    for f in sorted(arqs):
        if not os.path.isfile(f): continue
        st = os.stat(f); k = f"{f}|{st.st_size}|{st.st_mtime_ns}"
        if k not in cache: cache[k] = crc(f)
        linhas.append(f"{st.st_size} {cache[k]:08x} {os.path.relpath(f, app0).replace(os.sep, '/')}")
    json.dump(cache, open(cache_p, "w"))
    sys.path.insert(0, PORT); import traduzir
    start = os.path.join(app0, "Data", "START.dat"); pt = os.path.join(work, "START_pt.dat"); deps = [start, traduzir.__file__] + [os.path.join(PORT, "traducao", *x) for x in (("mapas.json",), ("fontes", "font.lzs"), ("fontes", "font.ffm"))]
    if not os.path.isfile(pt) or any(os.path.getmtime(d) > os.path.getmtime(pt) for d in deps): traduzir.gerar(start, pt)
    a, b = open(start, "rb").read(), open(pt, "rb").read(); velho = {n: a[o:o + t] for n, o, t, _ in traduzir.nispack_read(a)[1]}
    zp = os.path.join(out, "partes.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        def poe(nome, dados): z.writestr(zipfile.ZipInfo(nome, (1980, 1, 1, 0, 0, 0)), dados, zipfile.ZIP_DEFLATED, 9)   # data fixa: a mesma versao gera o mesmo arquivo
        for f in sorted(os.listdir(os.path.join(lib, "recomp"))):
            if f.endswith(".img"): poe("recomp/" + f, open(os.path.join(lib, "recomp", f), "rb").read())
        for n, o, t, _ in traduzir.nispack_read(b)[1]:
            if b[o:o + t] != velho[n]: poe("pt/" + n, b[o:o + t])
        poe("pt/crc", f"{zlib.crc32(b):08x}")
    with open(os.path.join(out, "dados.txt"), "w", encoding="utf-8", newline="\n") as f: f.write(f"versao {crc(zp):08x}\n" + "\n".join(linhas) + "\n")
    say(f"Dentro do APK: programa e traducao, {os.path.getsize(zp) / 1e6:.1f} MB; lista de {len(linhas)} arquivos do jogo")
    return out


def apk(kit, work, lib):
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
    dados = partes(lib, work)
    with zipfile.ZipFile(os.path.join(a, "base.apk"), "a") as z:
        for f in ("dados.txt", "partes.zip"): z.write(os.path.join(dados, f), "assets/" + f, zipfile.ZIP_STORED)
        z.write(os.path.join(AQUI, "novidades.json"), "assets/novidades.json", zipfile.ZIP_DEFLATED)
        z.write(os.path.join(a, "classes.dex"), "classes.dex", zipfile.ZIP_DEFLATED)
        z.write(os.path.join(aar, "prefab", "modules", "SDL3-shared", "libs", "android.arm64-v8a", "libSDL3.so"), "lib/arm64-v8a/libSDL3.so", zipfile.ZIP_STORED)
        z.write(os.path.join(work, "libmain.stripped.so"), "lib/arm64-v8a/libmain.so", zipfile.ZIP_STORED)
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
    p.add_argument("--so-nativo", action="store_true"); p.add_argument("--so-apk", action="store_true"); x = p.parse_args()
    if not os.path.isfile(os.path.join(x.biblioteca, "recomp", "game.c")): die("o jogo ainda nao foi preparado neste PC: rode Preparar Disgaea 3.bat")
    work = os.path.join(x.kit, "work"); os.makedirs(work, exist_ok=True)   # (fora do port: o aapt2 e o NDK tropecam em pastas com acento)
    if not x.so_apk: nativo(x.kit, acha_nativ(), x.biblioteca, work, x.cpu)
    if not x.so_nativo: apk(x.kit, work, x.biblioteca)


if __name__ == "__main__": main()
