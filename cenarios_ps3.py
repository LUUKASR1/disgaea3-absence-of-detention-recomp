#!/usr/bin/env python3
"""Cenarios, objetos 3D, ilustracoes e fundos de UI em HD com as texturas RGBA 32 bits do PS3.

Enquanto o Vita comprimiu essas texturas para 8 bits (P8, 256 cores) e reduziu os
fundos wbg01..06 para 480x272, o dump do PS3 guarda as mesmas artes em RGBA 32 bits
sem perda de paleta (e wbg01..06 em 640x360).  O script casa cada textura do Vita
(MAP.dat, BG.dat/illustbg, START.dat > texture.lzs / obj3d.lzs / shipobj.lzs) com a
equivalente no PS3 pela comparacao de miniaturas (espelhando na vertical no caso dos
modelos 3D/mapas), calcula a chave do Nativ (gfx_gpu.c) e amplia com o mesmo pipeline
do ampliar_texturas.py, gravando <chave>_<L>x<A>_f95_<rr|cc>_ps3.png em texturas/hd/.

uso: python cenarios_ps3.py --nativ <pasta ProjectNativ> --ps3 <pasta Data do PS3, pasta do jogo ou ISO do disco>
     [--motor auto|realesrgan|lanczos] [--modelo auto] [--realesrgan EXE] [--limite N] [--refazer] [--dry-run]
"""
import argparse, os, shutil, struct, sys, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import ampliar_texturas as at
import retratos_ps3 as rp
import ps3dump

LIMITE_DIFF = 4.0       # diferenca media maxima por canal (0..255) na miniatura 24x24
LADOS_VALIDOS = {16, 32, 64, 128, 256, 512, 1024}

UI_PARES = [
    ("titlebg0.txp", "titlebg0.txf"),
    ("dimension00.txp", "dimension00.txf"),
    ("dimension01.txp", "dimension01.txf"),
    ("skill.txp", "skill.txf"),
    ("sys_battle.txp", "sys_battle.txf"),
    ("weatherpic.txp", "weatherpic.txf"),
    ("wbg01.txp", "wbg01.lzs"),
    ("wbg02.txp", "wbg02.lzs"),
    ("wbg03.txp", "wbg03.lzs"),
    ("wbg04.txp", "wbg04.lzs"),
    ("wbg05.txp", "wbg05.lzs"),
    ("wbg06.txp", "wbg06.lzs"),
]


def _unswizzle_16x8(data, w, h):
    out = bytearray(w * h)
    tx = w // 16
    for y in range(h):
        ty, ry = y // 8, y % 8
        row = y * w
        base = ty * tx
        for x in range(w):
            out[row + x] = data[(base + x // 16) * 128 + ry * 16 + (x & 15)]
    return bytes(out)


def _chave_p8(pal, lin, w, h):
    k = rp.hash_bytes(struct.pack("<4Q", rp.hash_bytes(lin), rp.hash_bytes(pal) | 1, rp.FMT, (w << 32) | h))
    return "%016x" % k


def _nis_bytes(b, be=False):
    end = ">" if be else "<"
    n = struct.unpack(end + "I", b[12:16])[0]
    out = {}
    for i in range(n):
        e = b[16 + i * 44 : 60 + i * 44]
        nm = e[:32].split(b"\0", 1)[0].decode("ascii", "replace")
        off, tam = struct.unpack(end + "2I", e[32:40])
        out[nm.lower()] = b[off : off + tam]
    return out


def _nis_index(path, be=False):
    end = ">" if be else "<"
    with open(path, "rb") as f:
        n = struct.unpack(end + "I", f.read(16)[12:16])[0]
        tab = f.read(n * 44)
    out = {}
    for i in range(n):
        e = tab[i * 44 : (i + 1) * 44]
        nm = e[:32].split(b"\0", 1)[0].decode("ascii", "replace").lower()
        out[nm] = struct.unpack(end + "2I", e[32:40])
    return out


def _le_fatia(path, off, tam):
    with open(path, "rb") as f:
        f.seek(off)
        return f.read(tam)


def _decodifica_vita_txp(buf, off, Image):
    w, h = struct.unpack("<HH", buf[off : off + 4])
    npal = struct.unpack("<H", buf[off + 10 : off + 12])[0]
    sw = struct.unpack("<H", buf[off + 12 : off + 14])[0]
    pix = w * h
    if npal < 1 or npal > 16 or off + 16 + npal * 1024 + pix > len(buf):
        return None
    idx = buf[off + 16 + npal * 1024 : off + 16 + npal * 1024 + pix]
    lin = _unswizzle_16x8(idx, w, h) if (sw == 1 and w % 16 == 0 and h % 8 == 0) else idx
    pals = [buf[off + 16 + p * 1024 : off + 16 + (p + 1) * 1024] for p in range(npal)]
    return w, h, lin, pals


def _decodifica_ps3_txf(buf, off, Image, flip=False):
    if off + 16 > len(buf) or buf[off + 1 : off + 4] != b"\x01\x01\x01" or buf[off] != 0:
        return None
    w, h = struct.unpack(">HH", buf[off + 4 : off + 8])
    if off + 16 + w * h * 4 > len(buf):
        return None
    im = Image.frombytes("RGBA", (w, h), buf[off + 16 : off + 16 + w * h * 4])
    r, g, b, a = im.split()
    out = Image.merge("RGBA", (g, b, a, r))
    if flip:
        out = out.transpose(Image.FLIP_TOP_BOTTOM)
    return w, h, out


def _mini(im, Image):
    return im.convert("RGBA").resize((24, 24), Image.BOX).tobytes()


def _diff(t1, t2):
    return sum(abs(a - b) for a, b in zip(t1, t2)) / (24 * 24 * 4)


def _solido(im, Image):
    f = Image.new("RGBA", im.size, (128, 128, 128, 255))
    f.alpha_composite(im)
    return f.convert("RGB")


def remenda(vim, pim, Image):
    """Devolve pim com a arte do Vita nos pedacos em que os dois jogos diferem (None se nao diferem).

    O Vita mudou alguns pedacos de folhas que no resto sao iguais (o pedestal da base, que no PS3 e so um
    quadriculado de teste, a cortina do mapa 517 e as lousas): a miniatura inteira casa, mas ali a arte e outra."""
    from PIL import ImageChops, ImageFilter
    vim, pim = vim.convert("RGBA"), pim.convert("RGBA")
    w, h = vim.size
    if w < 64 or h < 64 or pim.width * h != pim.height * w:
        return None
    menor = pim if pim.size == vim.size else pim.resize(vim.size, Image.BOX)
    r, g, b = ImageChops.difference(_solido(vim, Image), _solido(menor, Image)).split()
    dif = ImageChops.lighter(ImageChops.lighter(r, g), b)
    if dif.resize((w // 16, h // 16), Image.BOX).getextrema()[1] <= 20:   # o ruido da paleta do Vita chega a 12
        return None
    masc = dif.resize((w // 8, h // 8), Image.BOX).point(lambda v: 255 if v > 14 else 0)
    masc = masc.filter(ImageFilter.MaxFilter(3)).resize(pim.size, Image.NEAREST)
    return Image.composite(vim if vim.size == pim.size else vim.resize(pim.size, Image.LANCZOS), pim, masc)


# folhas com pedacos trocados pelo Vita, para consertar as imagens ja geradas sem precisar do dump do PS3
REMENDOS = {"6e6bcb0f9f73ad60": "map01225.lzs", "547eb31e5b4c70ff": "map00517.lzs",
            "4bb1090a9b08cce2": "map01203.lzs", "c84d880cf13e8143": "map20002.lzs"}


def conserta(texturas, vita_data):
    """Conserta as imagens *_ps3.png ja geradas das folhas de REMENDOS; repetir nao muda nada."""
    from PIL import Image
    texturas, n, mve = Path(texturas), 0, None
    for k, mapa in REMENDOS.items():
        arqs = [p for d in ("pixel_perfeito", "hd") for p in (texturas / d).glob(k + "_*_ps3.png")]
        if not arqs:
            continue
        mve = mve or _nis_index(Path(vita_data) / "MAP.dat")
        if mapa not in mve:
            continue
        for w, h, lin, pals in _varre_vita_txps(rp.lzs(_le_fatia(Path(vita_data) / "MAP.dat", *mve[mapa])), Image):
            pal = next((p for p in pals if _chave_p8(p, lin, w, h) == k), None)
            if pal is None:
                continue
            vim = Image.frombytes("P", (w, h), lin)
            vim.putpalette(pal, "RGBA")
            for p in arqs:
                with Image.open(p) as im:
                    novo = remenda(vim, im, Image)
                if novo is not None:
                    tmp = p.with_suffix(".tmp")
                    novo.save(tmp, "PNG", compress_level=4)
                    os.replace(tmp, p)
                    n += 1
            break
    return n


def _varre_vita_txps(buf, Image):
    out = []
    for off in range(0, len(buf) - 16, 4):
        if buf[off + 4 : off + 8] == b"\x00\x01\x00\x00":
            w, h = struct.unpack("<HH", buf[off : off + 4])
            if w in LADOS_VALIDOS and h in LADOS_VALIDOS:
                res = _decodifica_vita_txp(buf, off, Image)
                if res:
                    out.append(res)
    return out


def _varre_ps3_txfs(buf, Image, flip=True):
    out = []
    for off in range(0, len(buf) - 16, 4):
        if buf[off + 1 : off + 4] == b"\x01\x01\x01" and buf[off] == 0:
            w, h = struct.unpack(">HH", buf[off + 4 : off + 8])
            if w in LADOS_VALIDOS and h in LADOS_VALIDOS:
                res = _decodifica_ps3_txf(buf, off, Image, flip=flip)
                if res:
                    out.append((res[0], res[1], res[2], _mini(res[2], Image)))
    return out


def _casa_pacote(v_txps, p_txfs, Image, repeat, itens, seen, fonte_tag):
    novos = 0
    for vw, vh, lin, pals in v_txps:
        cands = [p for p in p_txfs if p[0] == vw and p[1] == vh]
        if not cands:
            continue
        base_im = Image.frombytes("P", (vw, vh), lin)
        for pal in pals:
            k = _chave_p8(pal, lin, vw, vh)
            if k in seen or k in at.MANUAIS or k in at.FONTES:
                continue
            base_im.putpalette(pal, "RGBA")
            vt = _mini(base_im, Image)
            best_d, best_im = min(((_diff(vt, pt), pim) for _, _, pim, pt in cands), key=lambda x: x[0])
            if best_d <= LIMITE_DIFF:
                seen.add(k)
                itens.append((k, vw, vh, remenda(base_im, best_im, Image) or best_im, repeat, fonte_tag))
                novos += 1
    return novos


def coleta_itens(vita_data, ps3_data, Image):
    itens, seen = [], set()

    # 1. START.dat: UI + fundos wbg01..06 (sem inversao)
    vs = _nis_bytes((vita_data / "START.dat").read_bytes(), be=False)
    ps = _nis_bytes(ps3_data.arquivo("START.dat").read_bytes(), be=True)
    v_tex = _nis_bytes(rp.lzs(vs["texture.lzs"]), be=False)
    n_ui = 0
    for vk, pk in UI_PARES:
        if vk not in v_tex or pk not in ps:
            continue
        vd = _decodifica_vita_txp(v_tex[vk], 0, Image)
        pb = rp.lzs(ps[pk]) if pk.endswith(".lzs") else ps[pk]
        pd = _decodifica_ps3_txf(pb, 0, Image, flip=False)
        if not vd or not pd:
            continue
        vw, vh, lin, pals = vd
        pw, ph, pim = pd
        k = _chave_p8(pals[0], lin, vw, vh)
        if k in seen or k in at.MANUAIS or k in at.FONTES:
            continue
        vim = Image.frombytes("P", (vw, vh), lin)
        vim.putpalette(pals[0], "RGBA")
        if _diff(_mini(vim, Image), _mini(pim, Image)) <= LIMITE_DIFF:
            seen.add(k)
            itens.append((k, vw, vh, pim, False, vk))
            n_ui += 1

    # 2. BG.dat: illustbg00..07 (sem inversao)
    bve = _nis_index(vita_data / "BG.dat", be=False)
    bpe = _nis_index(ps3_data.arquivo("BG.dat"), be=True)
    n_bg = 0
    for i in range(8):
        vk, pk = f"illustbg0{i}.txp", f"illustbg0{i}.txf"
        if vk not in bve or pk not in bpe:
            continue
        vd = _decodifica_vita_txp(_le_fatia(vita_data / "BG.dat", *bve[vk]), 0, Image)
        pd = _decodifica_ps3_txf(_le_fatia(ps3_data.arquivo("BG.dat"), *bpe[pk]), 0, Image, flip=False)
        if not vd or not pd:
            continue
        vw, vh, lin, pals = vd
        pw, ph, pim = pd
        k = _chave_p8(pals[0], lin, vw, vh)
        if k in seen:
            continue
        vim = Image.frombytes("P", (vw, vh), lin)
        vim.putpalette(pals[0], "RGBA")
        if _diff(_mini(vim, Image), _mini(pim, Image)) <= LIMITE_DIFF:
            seen.add(k)
            itens.append((k, vw, vh, pim, False, vk))
            n_bg += 1

    # 3. START.dat: obj3d.lzs e shipobj.lzs (invertidos na vertical)
    n_obj = 0
    for arch in ("obj3d.lzs", "shipobj.lzs"):
        if arch not in vs or arch not in ps:
            continue
        v_txps = _varre_vita_txps(rp.lzs(vs[arch]), Image)
        p_txfs = _varre_ps3_txfs(rp.lzs(ps[arch]), Image, flip=True)
        n_obj += _casa_pacote(v_txps, p_txfs, Image, True, itens, seen, arch)

    # 4. MAP.dat <-> PS3 MAP/mpXXX (invertidos na vertical)
    mve = _nis_index(vita_data / "MAP.dat", be=False)
    ps3_maps = {p.name.lower(): p for p in ps3_data.mapas(set(mve))}
    n_map = 0
    for mk in sorted(set(mve) & set(ps3_maps)):
        vraw = rp.lzs(_le_fatia(vita_data / "MAP.dat", *mve[mk]))
        praw = rp.lzs(ps3_maps[mk].read_bytes())
        v_txps = _varre_vita_txps(vraw, Image)
        if not v_txps:
            continue
        p_txfs = _varre_ps3_txfs(praw, Image, flip=True)
        if not p_txfs:
            continue
        n_map += _casa_pacote(v_txps, p_txfs, Image, True, itens, seen, mk)

    print(f"Casadas com PS3: UI/wbg={n_ui} | illustbg={n_bg} | obj3d/ship={n_obj} | mapas={n_map} | total={len(itens)}")
    return itens


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nativ", help="pasta ProjectNativ")
    ap.add_argument("--pasta", type=Path, help="pasta texturas (em vez de --nativ)")
    ap.add_argument("--ps3", required=True, help="pasta Data do PS3, pasta do jogo ou ISO do disco")
    ap.add_argument("--motor", choices=("auto", "realesrgan", "lanczos"), default="auto")
    ap.add_argument("--modelo", default="auto", help="auto, realesrgan-x4plus-anime ou realesrgan-x4plus")
    ap.add_argument("--realesrgan")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--refazer", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pixel-perfeito", action="store_true", help="grava as texturas 1:1 do PS3 sem ampliacao em pixel_perfeito/")
    a = ap.parse_args()

    try:
        from PIL import Image, ImageFilter
    except ImportError:
        rp.fim("falta o Pillow (o Ampliar Texturas HD.bat instala)")
    if not a.pasta and not a.nativ:
        rp.fim("informe --nativ ou --pasta")
    raiz = a.pasta or at.pasta_texturas(a.nativ)
    vita_data = raiz.parent / "app0" / "Data"
    if not (vita_data / "START.dat").is_file():
        rp.fim(f"nao achei START.dat do Vita em {vita_data}")
    try:
        ps3_data = ps3dump.abrir(a.ps3)
        ps3_data.arquivo("START.dat")
    except Exception as erro:
        rp.fim(str(erro))

    itens = coleta_itens(vita_data, ps3_data, Image)
    if a.limite:
        itens = itens[: a.limite]

    if a.pixel_perfeito:
        dst = raiz / "pixel_perfeito"
        dst.mkdir(parents=True, exist_ok=True)
        n = 0
        for k, vw, vh, img, repeat, tag in itens:
            wrap = "rr" if repeat else "cc"
            destino = dst / f"{k}_{vw}x{vh}_f95_{wrap}_ps3.png"
            if not a.refazer and destino.is_file():
                continue
            if not a.dry_run:
                tmp = destino.with_suffix(".tmp")
                img.convert("RGBA").save(tmp, "PNG", compress_level=4)
                os.replace(tmp, destino)
            n += 1
        print(f"Pronto (Pixel perfeito 1:1): {n} texturas do PS3 {'pendentes para' if a.dry_run else 'gravadas em'} {dst}")
        return

    exe = at.acha_realesrgan(a.realesrgan) if a.motor != "lanczos" else None
    if a.motor == "realesrgan" and not exe:
        rp.fim("Real-ESRGAN nao encontrado (veja --realesrgan)")

    dst = raiz / "hd"
    dst.mkdir(parents=True, exist_ok=True)
    feitas = {}
    for p in dst.glob("*.png"):
        feitas.setdefault(p.name[:16], []).append(p)

    pendentes = []
    for k, vw, vh, img, repeat, tag in itens:
        pw, ph = img.size
        s = at.escala(pw, ph)
        if not s:
            continue
        ja = feitas.get(k, [])
        if ja and not a.refazer:
            if any(not q.stem.endswith(("_ia", "_lz", "_ps3")) for q in ja):
                continue
            if any(q.stem.endswith("_ps3") and at.tamanho_png(q) == (pw * s, ph * s) for q in ja):
                continue
            if not exe and any(q.stem.endswith("_lz") for q in ja):
                continue
        pendentes.append((k, vw, vh, pw, ph, s, img, repeat, ja, tag))

    print(f"Motor: {'Real-ESRGAN (' + exe + ')' if exe else 'Lanczos'} | Pendentes: {len(pendentes)}/{len(itens)}")
    if a.dry_run or not pendentes:
        return

    B = at.BORDA
    n = 0
    for i in range(0, len(pendentes), at.LOTE):
        lote = pendentes[i : i + at.LOTE]
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "src").mkdir()
            jobs = []
            for k, vw, vh, pw, ph, s, img, repeat, ja, tag in lote:
                alfa = img.getchannel("A")
                lo, hi = alfa.getextrema()
                if hi == 0:
                    continue
                if exe and a.modelo == "auto":
                    modelo, _ = at.modelo_auto(img)
                else:
                    modelo = a.modelo if a.modelo != "auto" else "realesrgan-x4plus-anime"
                rgb = at.com_borda(at.preenche(img, Image) if lo < 255 else img.convert("RGB"), repeat, repeat, Image)
                al = at.com_borda(alfa, repeat, repeat, Image) if lo < 255 else None
                ia_alfa = bool(exe) and al is not None and not at.alfa_suave(alfa)
                jk = str(len(jobs))
                if exe:
                    rgb.save(t / "src" / (jk + "c.png"))
                    if ia_alfa:
                        al.convert("RGB").save(t / "src" / (jk + "a.png"))
                jobs.append(dict(
                    jk=jk, k=k, vw=vw, vh=vh, pw=pw, ph=ph, s=s, modelo=modelo,
                    passes=at.passadas(pw, ph) if exe else 0,
                    rgb=rgb, al=al, ia_alfa=ia_alfa, repeat=repeat, ja=ja, arq={}
                ))
            if exe and jobs:
                streams = []
                for j in jobs:
                    streams.append((j["jk"] + "c", j))
                    j["arq"]["c"] = t / "src" / (j["jk"] + "c.png")
                    if j["ia_alfa"]:
                        streams.append((j["jk"] + "a", j))
                        j["arq"]["a"] = t / "src" / (j["jk"] + "a.png")
                maxp = max(j["passes"] for j in jobs)
                for ps in range(1, maxp + 1):
                    for modelo in sorted({j["modelo"] for _, j in streams if j["passes"] >= ps}):
                        sel = [(nome, j) for nome, j in streams if j["modelo"] == modelo and j["passes"] >= ps]
                        din = t / f"in{ps}_{modelo}"
                        dout = t / f"out{ps}_{modelo}"
                        din.mkdir()
                        dout.mkdir()
                        for nome, j in sel:
                            shutil.copyfile(j["arq"]["c" if nome.endswith("c") else "a"], din / (nome + ".png"))
                        at.roda_esr(exe, din, dout, modelo)
                        for nome, j in sel:
                            f = dout / (nome + ".png")
                            if not f.is_file():
                                rp.fim(f"o Real-ESRGAN nao gerou {j['k']}")
                            j["arq"]["c" if nome.endswith("c") else "a"] = f
            for j in jobs:
                pw, ph, s = j["pw"], j["ph"], j["s"]
                tam = ((pw + 2 * B) * s, (ph + 2 * B) * s)
                def pega(suf, img_orig, ia):
                    if img_orig is None:
                        return None
                    if exe and ia:
                        with Image.open(j["arq"][suf]) as im:
                            img_orig = im.convert("RGB")
                    return img_orig if img_orig.size == tam else img_orig.resize(tam, Image.LANCZOS)
                rgb = pega("c", j["rgb"], True)
                al = pega("a", j["al"], j["ia_alfa"])
                caixa = (B * s, B * s, (B + pw) * s, (B + ph) * s)
                out = rgb.convert("RGB").crop(caixa)
                if exe:
                    raio, pct, lim = at.nitidez(s, j["modelo"])
                    out = out.filter(ImageFilter.UnsharpMask(radius=raio, percent=pct, threshold=lim))
                out.putalpha(al.convert("L").crop(caixa) if al is not None else 255)
                wrap = "rr" if j["repeat"] else "cc"
                destino = dst / f"{j['k']}_{j['vw']}x{j['vh']}_f95_{wrap}_ps3.png"
                tmp = destino.with_suffix(".tmp")
                out.save(tmp, "PNG", compress_level=4)
                os.replace(tmp, destino)
                for q in j["ja"]:
                    if q.name != destino.name and q.exists():
                        q.unlink()
                n += 1
        print(f"  {min(i + at.LOTE, len(pendentes))}/{len(pendentes)}", flush=True)
    print(f"Pronto: {n} texturas do PS3 gravadas em {dst}\nFeche e abra o jogo para usar.")


if __name__ == "__main__":
    main()
