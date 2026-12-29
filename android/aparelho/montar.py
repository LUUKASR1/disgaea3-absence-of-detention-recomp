#!/usr/bin/env python3
"""Monta o jogo no proprio aparelho, a partir da copia do usuario: o APK nao leva nada do Disgaea 3.

O launcher (Montagem.java) deixa em <obra>/entrada/ os executaveis que achou na ISO, ZIP, VPK ou pasta, e o PSVUPDAT.PUP; este
programa os confere e faz o que o Preparar Disgaea 3.bat faz no PC, com o mesmo conversor (Project Nativ, recompiler/): analisa,
gera o C, compila com o clang e liga a libjogo.so, que o app carrega. Tambem grava recomp/*.img e traducao/START_pt.dat.
Interrompido, continua de onde parou: cada pedaco compilado fica guardado ate o fim.

Saida, uma linha por aviso: "P <por mil> <fase>" (andamento), "E <chave> <detalhe>" (erro que o launcher explica), o resto e registro.

A versao americana (--titulo PCSE00022) usa o pack de conversor/PCSE00022, com os enderecos dela (regioes.py, no PC).

uso: python montar.py --obra <pasta> --raiz <dados do app> --destino <pasta da libjogo.so> --clang <..> --lld <..> --libmain <libmain.so> [--titulo PCSE00022] [--jobs n]
"""
import argparse, concurrent.futures as cf, glob, hashlib, json, os, shutil, signal, struct, subprocess, sys, threading, time, tomllib, zlib

AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import enxuga, remendo
EU, US = "PCSB00098", "PCSE00022"
CONV = os.path.join(AQUI, "recompiler"); INC = os.path.join(AQUI, "sysroot")
# a atualizacao 1.01 europeia, a unica com que o port foi feito (o executavel e conferido pelo pack.toml)
DO_JOGO = {"libc": "dced8cf645bc88af57a83300476542d092218bffaf7d6cfedc290f60c23fec55", "libfios2": "b29363cc17c145f4696965479bd0240e81983e1e7006972996992f1b182204ed"}
DO_FIRMWARE = {"libgxm_es4": ("os0", "us"), "libgpu_es4": ("os0", "us"), "libscemp4": ("vs0", "sys/external"), "libsceavplayer": ("vs0", "sys/external")}
# -large-interval-*: limites do proprio LLVM para funcoes gigantes (sem eles, um arquivo levava minutos). Vetorizar e desenrolar
# lacos nao ajuda este codigo, e custa tempo. O resto e igual ao do runtime (construir_apk.py).
FLAGS = ("--target=aarch64-linux-android29 -march=armv8.2-a -O2 -ffp-contract=off -fsigned-char -fvisibility=hidden -fno-math-errno -fPIC -w -D_GNU_SOURCE "
         "-fno-slp-vectorize -fno-vectorize -fno-unroll-loops -mllvm -large-interval-freq-threshold=8 -mllvm -large-interval-size-threshold=50").split()
PEDACO = 1300000   # bytes de C por arquivo compilado: memoria e tempo de cada um ficam pequenos, e da para compilar varios juntos
filhos, trava = set(), threading.Lock()


class Erro(Exception):
    def __init__(self, chave, detalhe=""): super().__init__(chave + " " + detalhe); self.chave, self.detalhe = chave, detalhe


def diz(*a): print(*a, flush=True)


class Andamento:
    """fases com peso proporcional ao tempo de cada uma; nunca anda para tras"""
    def __init__(self, total): self.total, self.feito, self.trava = total, 0.0, threading.Lock()
    def soma(self, peso, fase):
        with self.trava: self.feito += peso; diz("P", min(999, int(1000 * self.feito / self.total)), fase)


def roda(argv, env=None):
    with trava:
        if trava_fim: raise Erro("e_cancelado")
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); filhos.add(p)
    try: s = p.communicate()[0].decode("utf-8", "replace")
    finally:
        with trava: filhos.discard(p)
    if p.returncode:
        if trava_fim: raise Erro("e_cancelado")
        # morto por sinal: quase sempre o Android, sem memoria
        raise Erro("e_memoria" if p.returncode < 0 else "e_montagem", f"{os.path.basename(argv[-1])}: codigo {p.returncode}\n{s[-1500:]}")
    return s


trava_fim = []
def para(*_):
    trava_fim.append(1)
    for p in list(filhos):
        try: p.kill()
        except OSError: pass


def grava(p, b):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".parte", "wb") as f: f.write(b)
    os.replace(p + ".parte", p)


def le(p):
    with open(p, "rb") as f: return f.read()


def para_elf(b):
    """Um executavel do Vita com os segmentos em claro (talvez comprimidos) -> ELF; None se ainda estiver criptografado (preparar.py)."""
    if b[:4] == b"\x7fELF": return b
    if b[:4] != b"SCE\0": return None
    try:
        h = struct.unpack_from("<IIHHIQQQQQQQQQQQQQQ", b, 0); tam, elf_off, ph_off, seg_off = h[6], h[11], h[12], h[14]; eh = b[elf_off:elf_off + 52]
        if eh[:4] != b"\x7fELF" or tam > 1 << 28: return None
        e_phoff, = struct.unpack_from("<I", eh, 0x1c); esz, n = struct.unpack_from("<HH", eh, 0x2a)
        out = bytearray(tam); out[:52] = eh; ph = b[ph_off:ph_off + esz * n]; out[e_phoff:e_phoff + len(ph)] = ph
        for i in range(n):
            off, = struct.unpack_from("<I", ph, i * esz + 4); fsz, = struct.unpack_from("<I", ph, i * esz + 16); s, ln, comp, _ = struct.unpack_from("<QQQQ", b, seg_off + i * 32)
            if _ & 0xffffffff == 1: return None   # este segmento ainda esta cifrado
            if not fsz: continue
            d = b[s:s + ln]
            if comp == 2: d = zlib.decompress(d)
            if len(d) != fsz: return None
            out[off:off + fsz] = d
        return bytes(out)
    except (struct.error, zlib.error): return None


# o dumper mai_moe acrescenta ao codigo da 1.01 um trecho que carrega o mai.suprx, e troca duas palavras para passar por ele: o
# tamanho original do codigo, onde os dados comecam no arquivo e as duas palavras originais (endereco no codigo, valor)
CODIGO, DADOS, PALAVRAS = 0x27d094, 0x27d180, ((0x24c8a0, 0x812321bd), (0x24d070, 0xfb235848))


def sem_dumper(e):
    """O eboot.bin da 1.01 sem o trecho do dumper; None quando nao e esse caso. Quem diz se ficou igual ao original e o SHA-256."""
    try:
        ph, = struct.unpack_from("<I", e, 28); (_, o0, _, _, t0, _, _, _), (_, o1, _, _, t1, _, _, _) = struct.iter_unpack("<8I", e[ph:ph + 64])
        if struct.unpack_from("<H", e, 44)[0] != 2 or t0 <= CODIGO or t0 > CODIGO + 0x1000 or o0 + CODIGO > DADOS or o1 + t1 > len(e): return None
        cab = bytearray(e[:o0]); struct.pack_into("<II", cab, ph + 16, CODIGO, CODIGO); struct.pack_into("<I", cab, ph + 32 + 4, DADOS)
        cod = bytearray(e[o0:o0 + CODIGO])
        for a, v in PALAVRAS: struct.pack_into("<I", cod, a, v)
        return bytes(cab + cod).ljust(DADOS, b"\0") + e[o1:]
    except (struct.error, ValueError): return None


def cripto():
    try: import Crypto   # noqa: F401
    except ImportError:
        import Cryptodome, Cryptodome.Cipher.AES, Cryptodome.Util.Counter   # o mesmo pycryptodome, com o outro nome
        sys.modules.update({k.replace("Cryptodome", "Crypto", 1): v for k, v in list(sys.modules.items()) if k.split(".")[0] == "Cryptodome"})


def com_licenca(b, obra):
    """Um executavel com a protecao original, aberto com a licenca que veio na copia (<obra>/licenca.bin, Montagem.java); None sem ela."""
    p = os.path.join(obra, "licenca.bin")
    if b[:4] != b"SCE\0" or not os.path.isfile(p): return None
    cripto(); from vitadecrypt import rif, sce_self
    try: return sce_self.decrypt_self(b, rif.parse_rif(le(p)[:512]).klicensee)
    except (ValueError, KeyError, IndexError, struct.error, zlib.error) as e: diz(f"  nao abriu com a licenca: {e}"); return None


def do_firmware(pup, elf):
    """Os quatro modulos do firmware que o jogo usa, tirados do PSVUPDAT.PUP do usuario (vitadecrypt, do Nativ)."""
    cripto()
    from vitadecrypt import fat16, pup as PUP, sce_self
    d = le(pup)
    try: _, regs = PUP.parse_pup(d)
    except Exception: raise Erro("e_pup")
    faltam = dict(DO_FIRMWARE)
    for particao in ("os0", "vs0"):
        imgs = PUP.assemble_partition_images(d, [r for r in regs if r.name.startswith(particao + "-")])
        if particao not in imgs: raise Erro("e_pup", particao)
        fs = fat16.FAT16Image(imgs[particao])
        for caminho, ent in fs.walk():
            for m, (part, pasta) in list(faltam.items()):
                if part == particao and caminho.replace("\\", "/").lower().strip("/") == f"{pasta}/{m}.suprx":
                    b = fs.read_file(ent); e = para_elf(b) if b[:4] == b"\x7fELF" else sce_self.decrypt_self(b)
                    grava(os.path.join(elf, m + ".suprx.elf"), e); del faltam[m]
        del imgs, fs
    if faltam: raise Erro("e_pup", " ".join(faltam))


def origens(ent):
    """de onde veio cada arquivo de entrada/ na copia do usuario: {"0/eboot.bin": "patch/PCSE00022/eboot.bin"} (Montagem.java)"""
    try: return dict(l.split("\t", 1) for l in le(os.path.join(ent, "origem.txt")).decode("utf-8").splitlines() if "\t" in l)
    except OSError: return {}


def modulos_us(obra, falta, cand, pasta):
    """Os modulos da americana, sem SHA-256 conhecido: valem os que estao junto do eboot.bin conferido (a copia pode ter a 1.00 e a 1.01)."""
    for n in [n for n, s in falta.items() if s is None]:
        c = [(o, e) for m, o, e in cand if m == n]; perto = [x for x in c if pasta is not None and os.path.dirname(x[0]) in (pasta, (pasta + "/sce_module").lstrip("/"))]
        c = perto or c
        if len({hashlib.sha256(e).digest() for _, e in c}) != 1: continue
        grava(os.path.join(obra, "elf", n + ".elf"), c[0][1]); del falta[n]; diz(f"{n}: usado o de {c[0][0]}")


def entrada(obra, sha_jogo, and_, titulo=EU):
    """<obra>/elf com o executavel e os seis modulos conferidos. Ficam guardados (5 MB): uma versao nova do app nao pede a ISO de novo."""
    elf = os.path.join(obra, "elf"); ent = os.path.join(obra, "entrada"); os.makedirs(elf, exist_ok=True)
    quer = {"eboot.bin": sha_jogo, **{m + ".suprx": s if titulo == EU else None for m, s in DO_JOGO.items()}}; cifrado, claro = [], []; ori = origens(ent); cand, pasta = [], None
    def ok(n, s): p = os.path.join(elf, n + ".elf"); return os.path.isfile(p) and (s is None or hashlib.sha256(le(p)).hexdigest() == s)
    falta = {n: s for n, s in quer.items() if not ok(n, s)}
    for p in sorted(glob.glob(os.path.join(ent, "*", "*"))):   # o Montagem.java numera as pastas de origem
        if not falta: break
        b = le(p); e = para_elf(b); com = e is None
        if com: e = com_licenca(b, obra)
        if e is None: cifrado.append(os.path.basename(p)); continue
        h = hashlib.sha256(e).hexdigest(); claro.append(os.path.basename(p)); diz(f"{claro[-1]}: {'aberto com a licenca' if com else 'em claro'}, sha256 {h}")
        if "eboot.bin" in falta and h != sha_jogo:
            o = sem_dumper(e)
            if o and hashlib.sha256(o).hexdigest() == sha_jogo: e, h = o, sha_jogo; diz(f"{claro[-1]}: alterado pelo dumper; voltou ao original da 1.01")
        rel = os.path.relpath(p, ent).replace(os.sep, "/"); o = ori.get(rel, rel); cand.append((os.path.basename(p).removesuffix(".elf"), o, e))
        if h == sha_jogo: pasta = os.path.dirname(o)
        for n, s in list(falta.items()):
            if h == s: grava(os.path.join(elf, n + ".elf"), e); del falta[n]
    if titulo != EU and "eboot.bin" not in falta: modulos_us(obra, falta, cand, pasta)
    eboot = lambda l: any(n.startswith("eboot") for n in l)
    if falta: raise Erro("e_exe_cripto" if "eboot.bin" in falta and eboot(cifrado) and not eboot(claro) else "e_exe", ", ".join(sorted(falta)))
    and_.soma(5, "firmware")
    if not all(os.path.isfile(os.path.join(elf, m + ".suprx.elf")) for m in DO_FIRMWARE):
        pup = os.path.join(ent, "PSVUPDAT.PUP")
        if not os.path.isfile(pup): raise Erro("e_sem_pup")
        do_firmware(pup, elf)
    and_.soma(25, "conversao"); return elf


def gera(obra, elf, pack, and_, pronto):
    """O que o vitarecomp.py faz em analyze e recompile, com os mesmos argumentos. pronto(base): o C de um modulo ficou pronto."""
    mods = pack["MODULES"].split(); an = os.path.join(obra, "analise"); rec = os.path.join(obra, "recomp"); os.makedirs(an, exist_ok=True); os.makedirs(rec, exist_ok=True)
    base = {m: 0x88000000 + 0x1000000 * i for i, m in enumerate(mods)}; arq = {m: os.path.join(elf, m + ".suprx.elf") for m in mods}; eboot = os.path.join(elf, "eboot.bin.elf")
    py = lambda s, *a: roda([sys.executable, "-B", os.path.join(CONV, s)] + [str(x) for x in a])
    liga = lambda fora: (["--link", f"{eboot}@0x81000000"] if fora else []) + [x for m in mods if m != fora for x in ("--link", f"{arq[m]}@{base[m]:#x}")]
    def modulo(i, m):
        d = os.path.join(an, m + ".data.json"); sem = os.path.join(CONV, "seeds", m + ".txt"); c = os.path.join(rec, f"mod_{m}.c")
        py("analyze.py", arq[m], d, "--base", f"{base[m]:#x}", *liga(m), "--var-base", f"{0xfff80000 + 0x8000 * i:#x}", *(["--seeds", f"{sem}@{base[m]:#x}"] if os.path.isfile(sem) else [])); and_.soma(6, "conversao")
        py("recomp.py", d, c, "--split", "2", "--module", m, *(["--hooks", f"{base[m] + 0x15c38:#x}:gxm_register"] if m == "libgxm_es4" else []))
        py("mkimage.py", d, os.path.join(rec, m + ".img"), arq[m], "--module"); os.remove(d); and_.soma(9, "conversao"); pronto(f"mod_{m}", m)
    def jogo():
        d = os.path.join(an, "eboot.data.json")
        seeds_eboot = []
        if pack.get("FUNCTION_SEEDS"):
            ps = os.path.join(an, "pack_seeds.txt")
            with open(ps, "w", encoding="utf-8") as sf:
                for s in pack["FUNCTION_SEEDS"].split():
                    a, _, kind = s.partition(":")
                    sf.write(f"{a} {kind}\n")
            seeds_eboot = ["--seeds", ps]
        py("analyze.py", eboot, d, *liga(""), *seeds_eboot); and_.soma(75, "conversao")
        py("recomp.py", d, os.path.join(rec, "game.c"), "--split", pack["SPLIT"], "--hooks", pack["HOOKS"], "--insn-hooks", pack["IHOOKS"]); and_.soma(170, "conversao")
        py("mkimage.py", d, os.path.join(rec, "game.img"), eboot)
        with open(d) as f: ent = "%x" % (json.load(f)["functions"]["module_start"] & ~1)
        grava(os.path.join(rec, "entrada.txt"), ent.encode()); os.remove(d); pronto("game", "game")
    with cf.ThreadPoolExecutor(2) as ex:   # o jogo de um lado, os modulos do outro
        a = ex.submit(jogo); b = ex.submit(lambda: [modulo(i, m) for i, m in enumerate(mods)])
        for f in cf.as_completed((a, b)):
            if f.exception(): para_erro(f.exception())
        a.result(); b.result()


def para_erro(e):   # um erro derruba o resto na hora, e e ele que o launcher mostra
    if not trava_fim: para(); raise e


def memoria_livre():
    try:
        with open("/proc/meminfo") as f: return next(int(l.split()[1]) >> 10 for l in f if l.startswith("MemAvailable"))
    except OSError: return 8192


class Compila:
    """Compila os pedacos conforme aparecem, tantos quantos a memoria e os nucleos deixarem."""
    def __init__(self, x, and_):
        self.x, self.and_ = x, and_; self.rec = os.path.join(x.obra, "recomp"); self.obj = os.path.join(x.obra, "obj"); os.makedirs(self.obj, exist_ok=True)
        livre = memoria_livre(); n = x.jobs or max(1, min((os.cpu_count() or 2) - 1, (livre - 900) // 420)); self.vagas = self.max = n; self.cv = threading.Condition()
        diz(f"compilacao: {n} por vez ({livre} MB livres, {os.cpu_count()} nucleos)"); self.ex = cf.ThreadPoolExecutor(n); self.fs, self.objs, self.conta, self.trava = [], [], enxuga.nova_conta(), threading.Lock()

    def base(self, base, img):
        mem = enxuga.Memoria(os.path.join(self.rec, img + ".img")); arqs = [os.path.join(self.rec, base + ".c")] + sorted(glob.glob(os.path.join(self.rec, base + "_part*.c")))
        cab = hashlib.sha256(le(os.path.join(self.rec, base + ".h")) + le(os.path.join(CONV, "rt.h")) + " ".join(FLAGS).encode()).digest(); ps = []
        for f in arqs:
            t = le(f).decode("utf-8")
            if "_part" in f: ps += enxuga.pedacos(enxuga.texto(t, mem, self.conta), PEDACO)
            else: ps.append(t)
            os.remove(f)   # (dezenas de MB por arquivo: so os pedacos ficam)
        peso = (430 if base == "game" else 170 / 6) / len(ps)
        for p in sorted(ps, key=len, reverse=True):
            b = p.encode("utf-8"); n = os.path.join(self.obj, base + "_" + hashlib.sha256(cab + b).hexdigest()[:20])
            with open(n + ".c", "wb") as o: o.write(b)
            gigante = max(map(len, p.split("\nvoid fn_"))) > 1800000   # uma funcao enorme sozinha pede mais de 1 GB
            with self.trava: self.objs.append(n + ".o"); self.fs.append(self.ex.submit(self.um, n, min(self.max, 3) if gigante else 1, peso))

    def um(self, n, vagas, peso):
        if not os.path.isfile(n + ".o"):
            with self.cv: self.cv.wait_for(lambda: self.vagas >= vagas or trava_fim); self.vagas -= vagas
            try:
                roda([self.x.clang, *FLAGS, "-nostdinc", "-isystem", os.path.join(INC, "clang"), "-isystem", os.path.join(INC, "usr"), "-I", CONV, "-I", self.rec, "-c", "-o", n + ".parte", n + ".c"]); os.replace(n + ".parte", n + ".o")
            finally:
                with self.cv: self.vagas += vagas; self.cv.notify_all()
        os.remove(n + ".c"); self.and_.soma(peso, "compilacao")

    def espera(self):
        for f in cf.as_completed(self.fs):
            if f.exception(): para_erro(f.exception())

    def liga(self, destino):
        ent = le(os.path.join(self.rec, "entrada.txt")).decode(); c = os.path.join(self.obj, "ligacao")
        with open(c + ".c", "w") as f:
            f.write('#include "game.h"\n#define FORA __attribute__((visibility("default")))\nGuestFn recomp_lookup(uint32_t a); const char *recomp_import_name(uint32_t a);\n'
                    'FORA GuestFn d3_jogo_lookup(uint32_t a) { return recomp_lookup(a); }\nFORA const char *d3_jogo_import_name(uint32_t a) { return recomp_import_name(a); }\n'
                    f'FORA extern const char d3_jogo_entrada[]; const char d3_jogo_entrada[] = "{ent}";\n')
        roda([self.x.clang, *FLAGS, "-nostdinc", "-isystem", os.path.join(INC, "clang"), "-isystem", os.path.join(INC, "usr"), "-I", CONV, "-I", self.rec, "-c", "-o", c + ".o", c + ".c"])
        lib = os.path.join(INC, "lib"); so = os.path.join(destino, "libjogo.so"); os.makedirs(destino, exist_ok=True); rsp = os.path.join(self.obj, "ligar.rsp")
        with open(rsp, "w") as f: f.write("\n".join('"' + o.replace("\\", "/") + '"' for o in sorted(self.objs) + [c + ".o"]))
        roda([self.x.lld, "-flavor", "gnu", "-shared", "-m", "aarch64linux", "-soname", "libjogo.so", "--no-undefined", "-z", "max-page-size=16384", "-z", "noexecstack", "-z", "relro", "--gc-sections", "--strip-all", "--hash-style=gnu", "--eh-frame-hdr",
              "-o", so + ".parte", os.path.join(lib, "crtbegin_so.o"), "@" + rsp, self.x.libmain, os.path.join(lib, "libclang_rt.builtins.a"), os.path.join(lib, "libc.so"), os.path.join(lib, "libm.so"), os.path.join(lib, "libdl.so"), os.path.join(lib, "crtend_so.o")])
        return so


class Resumido(dict):
    """Traducoes guardadas pelo resumo do texto original: o app nao leva o texto do jogo (construir_apk.py, traducao_limpa)."""
    def get(self, k, d=None):
        v = super().get(resumo(k), d)
        if v == 0: return k   # a traducao e o proprio original (risadas, nomes)
        if not isinstance(v, list) or not v or v[0] != 0: return v
        r, p = [], 0   # o mesmo, em varias linhas: [0, tamanho de cada uma]
        for n in v[1:]: r.append(k[p:p + n]); p += n + 1
        return r


def resumo(s): return hashlib.sha256(s.encode("utf-8")).hexdigest()[:20]


def traduz(raiz, obra, titulo=EU):
    """traducao/START_pt.dat. Na americana, se a fonte ou os textos nao forem os mesmos, o jogo fica em ingles em vez de parar aqui."""
    pt = os.path.join(raiz, "traducao", "START_pt.dat"); sem = os.path.join(raiz, "traducao", "sem_ptbr.txt")
    try: return traduz_pt(raiz, obra)
    except (ValueError, KeyError, IndexError, struct.error) as e:
        if titulo == EU: raise
        diz(f"traducao: nao serve neste START.dat ({e!r}); o jogo fica em ingles"); grava(pt, le(os.path.join(raiz, "app0", "Data", "START.dat"))); grava(sem, b"")


def traduz_pt(raiz, obra):
    import traduzir
    from pathlib import Path
    try: os.remove(os.path.join(raiz, "traducao", "sem_ptbr.txt"))
    except OSError: pass
    start = os.path.join(raiz, "app0", "Data", "START.dat"); d = le(start); h, e = traduzir.nispack_read(d); velho = {n: d[o:o + t] for n, o, t, _ in e}
    with open(os.path.join(AQUI, "traducao.json"), encoding="utf-8") as f: M = json.load(f)
    M["talk"] = Resumido(M["talk"]); M["program"] = Resumido(M["program"]); M["tables"] = {k: Resumido(v) for k, v in M["tables"].items()}
    f1 = velho["font.lzs"]; cab = bytes.fromhex(M["fonte"]["cab"]); novo = traduzir.lzs_write(remendo.aplica(traduzir.lzs_read(f1), bytes.fromhex(M["fonte"]["lzs"])), cab, M["fonte"]["esc"])
    tmp = os.path.join(obra, "fonte"); grava(os.path.join(tmp, "font.lzs"), novo); grava(os.path.join(tmp, "font.ffm"), remendo.aplica(velho["font.ffm"], bytes.fromhex(M["fonte"]["ffm"])))
    class Json:   # traduzir.gerar le os mapas de um arquivo; aqui eles ja estao prontos
        loads = staticmethod(lambda _: M)
    traduzir.json = Json
    for l in traduzir.gerar(start, Path(raiz) / "traducao" / "START_pt.dat", os.path.join(AQUI, "traducao.json"), Path(tmp) / "font.lzs", Path(tmp) / "font.ffm"): diz(l)


def main():
    p = argparse.ArgumentParser()
    for a in ("obra", "raiz", "destino", "clang", "lld", "libmain"): p.add_argument("--" + a, required=True)
    p.add_argument("--titulo", choices=(EU, US), default=EU); p.add_argument("--jobs", type=int, default=0); p.add_argument("--guarda", action="store_true", help="nao apaga os arquivos do meio do caminho"); x = p.parse_args(); t0 = time.time()
    base = AQUI if x.titulo == EU else os.path.join(AQUI, x.titulo)
    signal.signal(signal.SIGTERM, para); pack = tomllib.loads(le(os.path.join(base, "pack.toml")).decode("utf-8")); sha = pack["versions"]["1.01"]; pack.update({k: v for k, v in sha.items() if k.isupper()})
    chave = le(os.path.join(base, "chave.txt")).decode().strip(); and_ = Andamento(1000); diz("P 0 firmware"); diz(f"versao do jogo: {x.titulo}")
    elf = entrada(x.obra, sha["sha256"], and_, x.titulo); diz(f"[{time.time() - t0:.0f} s] executaveis conferidos")
    # a traducao vem antes: e rapida, e um START.dat ruim aparece logo
    traduz(x.raiz, x.obra, x.titulo); and_.soma(10, "conversao"); diz(f"[{time.time() - t0:.0f} s] traducao")
    c = Compila(x, and_); gera(x.obra, elf, pack, and_, c.base); diz(f"[{time.time() - t0:.0f} s] C gerado; {c.conta}")
    c.espera(); diz(f"[{time.time() - t0:.0f} s] compilado, {len(c.objs)} arquivos")
    so = c.liga(x.destino); diz("P 995 ligacao")
    for f in glob.glob(os.path.join(c.rec, "*.img")): grava(os.path.join(x.raiz, "recomp", os.path.basename(f)), le(f))
    os.replace(so + ".parte", so); grava(os.path.join(x.destino, "chave.txt"), chave.encode())   # so vale com a chave, gravada por ultimo
    if not x.guarda:
        for d in ("analise", "recomp", "obj", "entrada", "fonte"): shutil.rmtree(os.path.join(x.obra, d), ignore_errors=True)
    diz(f"libjogo.so: {os.path.getsize(so) / 1e6:.1f} MB em {time.time() - t0:.0f} s"); diz("P 1000 pronto")


if __name__ == "__main__":
    try: main()
    except Erro as e: diz("E", e.chave, e.detalhe.split("\n")[0]); diz(e.detalhe); sys.exit(3)
    except OSError as e:
        import errno
        diz("E", "e_cheio" if e.errno == errno.ENOSPC else "e_montagem", repr(e)); sys.exit(3)
