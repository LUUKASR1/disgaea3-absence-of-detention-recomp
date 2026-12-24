#!/usr/bin/env python3
"""Retratos (WF.lzs) em HD com as artes 96x96 do dump do PS3.

O Vita guarda 145 retratos 80x80 em Data/START.dat > WF.lzs; cada entrada tem de
1 a 9 paletas de 256 cores (a contagem fica no offset +10) e os indices 80x80.
O PS3 guarda os mesmos retratos em 96x96 RGBA em Data/START.dat > WF.LZS (430
imagens, com repeticoes).  O mapa MAPA diz, para cada entrada do Vita, quais
imagens do PS3 correspondem a cada paleta (conferido visualmente).

A chave da textura do Nativ e calculada (o mesmo hash de gfx_gpu.c) e a arte
96x96 do PS3 e ampliada 8x para texturas/hd/<chave>_80x80_f95_cc_ps3.png.  O
sufixo _ps3 protege o arquivo: o ampliar_texturas.py nunca sobrescreve um HD que
nao termine em _ia/_lz.  Os retratos do Vita que nao existem no PS3 ficam como
estao (saem do Ampliar Texturas HD, 80x80 -> 640x640).

uso: python retratos_ps3.py --nativ <pasta ProjectNativ> --ps3 <pasta Data do PS3, pasta do jogo ou ISO do disco>
     [--motor auto|realesrgan|lanczos] [--modelo auto] [--realesrgan EXE] [--limite N] [--refazer]
"""
import argparse, os, struct, sys, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import ps3dump

M64 = (1 << 64) - 1
FMT = 0x95008000          # P8 80x80, filtro linear: o formato que o jogo usa nos retratos
LADO = 80
LADO_PS3 = 96
ESCALA = 8                # 96x96 do PS3 -> 768x768

# entrada do WF.lzs do Vita -> indice no WF.LZS do PS3 para cada paleta da entrada
MAPA = {
    0: [0, 1, 2, 3, 4, 5], 1: [6], 2: [7], 3: [8], 4: [9], 5: [10], 6: [11], 7: [12], 8: [13],
    9: [14], 10: [15], 11: [21], 12: [22], 13: [23], 14: [24], 15: [25], 16: [26], 17: [27],
    18: [28], 19: [29], 20: [30], 21: [31], 22: [32], 23: [33], 24: [34], 25: [35], 26: [36],
    27: [37], 28: [38], 29: [39], 30: [40, 41, 42, 43, 44, 45, 46], 31: [47, 48, 49, 50, 51, 52],
    32: [54, 55, 56, 57, 58, 59], 33: [60, 61, 62, 63, 64, 65], 34: [66, 67, 68, 69, 70, 71],
    35: [73, 74, 75, 76, 77, 78], 36: [79, 80, 81, 82, 83, 84], 37: [85, 86, 87, 88, 89, 90],
    38: [91, 92, 93, 94, 95, 96], 39: [97, 98, 99, 100, 101, 102],
    40: [104, 105, 106, 107, 108, 109, 110], 41: [111, 112, 113, 114, 115, 116],
    42: [118, 119, 120, 121, 122, 123], 43: [124, 125, 126, 127, 128, 129, 130],
    44: [131, 132, 133, 134, 135, 136], 45: [137, 138, 139, 140, 141, 142],
    46: [143, 144, 145, 146, 147, 148], 47: [149, 150, 151, 152, 153, 154, 155],
    48: [156, 157, 158, 159, 160, 161], 49: [163, 164, 165, 166, 167, 168],
    50: [169, 170, 171, 172, 173, 174], 51: [175, 176, 177, 178, 179, 180],
    52: [181, 182, 183, 184, 185, 186], 53: [188, 189, 190, 191, 192, 193, 194],
    54: [195, 196, 197, 198, 199, 200], 55: [201, 202, 203, 204, 205, 206],
    56: [207, 208, 209, 210, 211, 212], 57: [213, 214, 215, 216, 217, 218],
    58: [219, 220, 221, 222, 223, 224, 225], 59: [226, 227, 228, 229, 230, 231],
    60: [232, 233, 234, 235, 236, 237, 238], 61: [239, 240, 241, 242, 243, 244],
    62: [245, 246, 247, 248, 249, 250], 63: [251, 252, 253, 254, 255, 256],
    64: [257, 258, 259, 260, 261, 262], 65: [263, 264, 265, 266, 267, 268],
    66: [269, 270, 271, 272, 273, 274], 67: [275, 276, 277, 278, 279, 280],
    68: [281, 282, 283, 284, 285, 286], 69: [287, 288, 289, 290, 291, 292],
    70: [293, 294, 295, 296, 297, 298], 71: [299, 300, 301, 302, 303, 304],
    72: [305, 306, 307, 308, 309, 310], 73: [311, 312, 313, 314, 315, 316],
    74: [317, 318, 319, 320, 321, 322], 75: [323, 324, 325, 326, 327, 328],
    76: [329, 330, 331, 332, 333, 334], 77: [335], 78: [336], 79: [337], 80: [338], 81: [339],
    82: [340], 83: [341], 84: [342], 85: [343], 86: [344], 87: [346], 88: [346], 89: [346], 92: [351], 93: [352],
    94: [353], 96: [355], 97: [356], 98: [357], 100: [359], 105: [364], 106: [365], 108: [32], 110: [369],
    111: [370], 115: [343], 116: [343], 120: [343], 121: [343], 127: [399, 400, 401, 402, 403, 404],
    134: [7], 143: [19], 144: [343],
}


def fim(msg): print("ERRO:", msg); sys.exit(1)


def _passo(h, w):
    h = ((h ^ w) * 0x9E3779B97F4A7C15) & M64
    return (h ^ (h >> 29)) & M64


def hash_bytes(b):
    """o hash de gfx_gpu.c (HASH_STEP, oito pistas de 64 bits)"""
    n = len(b); i = 0
    h = [0x243F6A8885A308D3 ^ n, 0x13198A2E03707344, 0xA4093822299F31D0, 0x082EFA98EC4E6C89,
         0x452821E638D01377, 0xBE5466CF34E90C6C, 0xC0AC29B7C97C50DD, 0x3F84D5B5B5470917]
    while i + 64 <= n:
        for k in range(8): h[k] = _passo(h[k], struct.unpack_from("<Q", b, i + 8 * k)[0])
        i += 64
    while i + 8 <= n:
        h[0] = _passo(h[0], struct.unpack_from("<Q", b, i)[0]); i += 8
    while i < n:
        h[1] = _passo(h[1], b[i]); i += 1
    x = h[0]
    for k in range(1, 8): x = _passo(x, h[k])
    return x


def chave(pal, idx):
    """a chave de texpack_uploading (gfx_gpu.c): hash dos indices + hash da paleta | 1 + formato + tamanho"""
    k = hash_bytes(struct.pack("<4Q", hash_bytes(idx), hash_bytes(pal) | 1, FMT, (LADO << 32) | LADO))
    return "%016x" % k


def lzs(b):
    """LZS do Disgaea (ext[4], tamanho aberto, tamanho comprimido, byte de escape)"""
    usize, csize, esc = struct.unpack("<III", b[4:16])
    out = bytearray(); p = 16; esc &= 0xFF
    while len(out) < usize and p < len(b):
        c = b[p]; p += 1
        if c != esc: out.append(c); continue
        d = b[p]; p += 1
        if d == esc: out.append(esc); continue
        if d > esc: d -= 1
        n = b[p]; p += 1
        s = len(out) - d
        for k in range(n): out.append(out[s + k])
    return bytes(out)


def _indice(b):
    n = struct.unpack("<I", b[:4])[0]
    return [struct.unpack("<I", b[4 + 8 * i:8 + 8 * i])[0] for i in range(n)], n


def le_vita(start):
    """WF.lzs do Vita -> {entrada: {npal, pals, idx, chaves}}"""
    d = start.read_bytes()
    if d[:7] != b"NISPACK": fim(f"{start} nao e um START.dat aberto (NISPACK)")
    raw = None
    for i in range(struct.unpack("<I", d[12:16])[0]):
        e = d[16 + i * 44:60 + i * 44]
        if e[:32].split(b"\0")[0].lower() == b"wf.lzs":
            off, tam = struct.unpack("<II", e[32:40]); raw = lzs(d[off:off + tam])
    if not raw: fim("WF.lzs nao esta neste START.dat do Vita")
    offs, n = _indice(raw)
    saida = {}
    for i in range(n):
        s = raw[offs[i]: offs[i + 1] if i + 1 < n else len(raw)]
        if len(s) < 16: continue
        npal = struct.unpack("<H", s[10:12])[0]
        if npal < 1 or 16 + npal * 1024 + LADO * LADO > len(s): continue
        pals = [s[16 + p * 1024:16 + (p + 1) * 1024] for p in range(npal)]
        idx = s[16 + npal * 1024:16 + npal * 1024 + LADO * LADO]
        saida[i] = dict(npal=npal, pals=pals, idx=idx, flag=struct.unpack("<H", s[12:14])[0], chaves=[chave(p, idx) for p in pals])
    return saida


def le_ps3(start, Image):
    """retratos do PS3: WF.LZS do START.dat (NISPACK big-endian) -> [RGBA 96x96]"""
    d = start.read_bytes(); raw = None
    for i in range(struct.unpack(">I", d[12:16])[0]):
        e = d[16 + i * 44:60 + i * 44]
        if e[:32].split(b"\0")[0].lower() == b"wf.lzs":
            off, tam = struct.unpack(">II", e[32:40]); raw = lzs(d[off:off + tam])
    if not raw: fim("WF.LZS nao esta neste START.dat do PS3")
    offs, n = _indice(raw)
    saida = []
    for i in range(n):
        o = offs[i]; w, h = struct.unpack(">HH", raw[o + 4:o + 8])
        im = Image.frombytes("RGBA", (w, h), raw[o + 16:o + 16 + w * h * 4]); r, g, b, a = im.split()
        saida.append(Image.merge("RGBA", (g, b, a, r)))   # o PS3 guarda A,R,G,B
    return saida


def render(pal, idx, Image, lado=LADO):
    """retrato 80x80 do Vita (paleta RGBA + indices)"""
    im = Image.new("RGBA", (lado, lado)); px = im.load()
    for y in range(lado):
        for x in range(lado):
            c = idx[y * lado + x]; px[x, y] = tuple(pal[4 * c:4 * c + 4])
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nativ", help="pasta ProjectNativ"); ap.add_argument("--pasta", type=Path, help="pasta texturas (em vez de --nativ)")
    ap.add_argument("--ps3", required=True, help="pasta Data do PS3, pasta do jogo, ISO do disco ou o START.dat")
    ap.add_argument("--motor", choices=("auto", "realesrgan", "lanczos"), default="auto")
    ap.add_argument("--modelo", default="auto", help="auto, realesrgan-x4plus-anime ou realesrgan-x4plus")
    ap.add_argument("--realesrgan"); ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--refazer", action="store_true")
    ap.add_argument("--pixel-perfeito", action="store_true", help="grava os retratos 96x96 do PS3 em 1:1 sem IA em texturas/pixel_perfeito")
    a = ap.parse_args()
    try: from PIL import Image, ImageFilter
    except ImportError: fim("falta o Pillow (o Ampliar Texturas HD.bat instala)")
    import ampliar_texturas as at
    if not a.pasta and not a.nativ: fim("informe --nativ ou --pasta")
    raiz = a.pasta or at.pasta_texturas(a.nativ)
    vita_start = raiz.parent / "app0" / "Data" / "START.dat"
    if not vita_start.is_file(): fim(f"nao achei o START.dat do Vita em {vita_start}")
    try:
        ps3_start = ps3dump.abrir(a.ps3).arquivo("START.dat")
    except Exception as erro:
        fim(str(erro))
    vita = le_vita(vita_start); ps3f = le_ps3(ps3_start, Image)
    pares, vistas = [], set()
    for e in sorted(MAPA):
        ent = vita.get(e)
        if not ent: continue
        for pn, pj in enumerate(MAPA[e]):
            if pn >= ent["npal"] or not (0 <= pj < len(ps3f)): continue
            k = ent["chaves"][pn]
            if k in vistas: continue
            vistas.add(k); pares.append((k, pj))
    if a.pixel_perfeito:
        if a.limite: pares = pares[:a.limite]
        dst = raiz / "pixel_perfeito"; dst.mkdir(parents=True, exist_ok=True)
        n = 0
        for k, pj in pares:
            destino = dst / f"{k}_80x80_f95_cc_ps3.png"
            if not a.refazer and destino.is_file(): continue
            tmp = destino.with_suffix(".tmp")
            ps3f[pj].convert("RGBA").save(tmp, "PNG", compress_level=4)
            os.replace(tmp, destino)
            n += 1
        print(f"Pronto (Pixel perfeito 1:1): {n} retratos 96x96 do PS3 gravados em {dst}")
        return
    restantes, vistos = [], set(vistas)
    for e in sorted(vita):
        ent = vita[e]
        if ent["flag"]: continue   # 6 entradas do WF.lzs com layout desconhecido (135-137, 140-142)
        for pn in range(ent["npal"]):
            k = ent["chaves"][pn]
            if k in vistos: continue
            vistos.add(k); restantes.append((k, e, pn))
    print(f"Vita: {len(vita)} entradas ({sum(v['npal'] for v in vita.values())} paletas, {len(vistos)} chaves) | PS3: {len(ps3f)} retratos")
    print(f"{len(pares)} retratos com a arte 96x96 do PS3 | {len(restantes)} so no Vita (80x80)")
    itens = [(k, LADO_PS3, ps3f[pj]) for k, pj in pares]
    for k, e, pn in restantes:
        ent = vita[e]; itens.append((k, LADO, render(ent["pals"][pn], ent["idx"], Image)))
    if a.limite: itens = itens[:a.limite]
    exe = at.acha_realesrgan(a.realesrgan) if a.motor != "lanczos" else None
    if a.motor == "realesrgan" and not exe: fim("Real-ESRGAN nao encontrado (veja --realesrgan)")
    print("Motor:", f"Real-ESRGAN ({exe})" if exe else "Lanczos", f"| {ESCALA}x (PS3 96x96 -> {LADO_PS3 * ESCALA}x{LADO_PS3 * ESCALA}; Vita 80x80 -> {LADO * ESCALA}x{LADO * ESCALA})")
    dst = raiz / "hd"; dst.mkdir(parents=True, exist_ok=True)
    jobs = []
    for k, lado, img in itens:
        ja = list(dst.glob(k + "_*.png"))
        if not a.refazer and ja:
            if any(q.stem.endswith("_ps3") or not q.stem.endswith(("_ia", "_lz")) for q in ja): continue
            if any(q.stem.endswith("_ia") and at.tamanho_png(q) == (lado * ESCALA, lado * ESCALA) for q in ja): continue
            if not exe and any(q.stem.endswith("_lz") for q in ja): continue
        if exe:
            modelo = at.modelo_auto(img)[0] if a.modelo == "auto" else a.modelo
            jobs.append(dict(k=k, lado=lado, rgb=at.com_borda(img.convert("RGB"), False, False, Image), modelo=modelo, ps3=(lado == LADO_PS3)))
        else:
            jobs.append(dict(k=k, lado=lado, rgb=img.convert("RGB"), modelo=None, ps3=(lado == LADO_PS3)))
    if not jobs: print("Nada a fazer (os retratos ja estao em HD)."); return
    cur = [j["rgb"] for j in jobs]
    if exe:
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for ps in (1, 2):
                for modelo in sorted({j["modelo"] for j in jobs}):
                    sel = [i for i, j in enumerate(jobs) if j["modelo"] == modelo]
                    din = t / f"in{ps}_{modelo}"; dout = t / f"out{ps}_{modelo}"; din.mkdir(); dout.mkdir()
                    for i in sel: cur[i].save(din / f"{i}.png")
                    at.roda_esr(exe, din, dout, modelo)
                    for i in sel:
                        f = dout / f"{i}.png"
                        if not f.is_file(): fim(f"o Real-ESRGAN nao gerou {jobs[i]['k']}")
                        with Image.open(f) as im: cur[i] = im.convert("RGB").copy()
    marca = "_ia" if exe else "_lz"
    B = at.BORDA; s = ESCALA
    n = 0
    for i, j in enumerate(jobs):
        lado = j["lado"]
        if exe:
            tam = ((lado + 2 * B) * s, (lado + 2 * B) * s)
            caixa = (B * s, B * s, (B + lado) * s, (B + lado) * s)
            rgb = cur[i]
            if rgb.size != tam: rgb = rgb.resize(tam, Image.LANCZOS)
            out = rgb.convert("RGB").crop(caixa)
            raio, pct, lim = at.nitidez(s, j["modelo"])
            out = out.filter(ImageFilter.UnsharpMask(radius=raio, percent=pct, threshold=lim))
        else:
            out = j["rgb"].resize((lado * s, lado * s), Image.LANCZOS)
        destino = dst / (f"{j['k']}_80x80_f95_cc_ps3.png" if j["ps3"] else f"{j['k']}_80x80_f95_cc{marca}.png")
        tmp = destino.with_suffix(".tmp"); out.save(tmp, "PNG", compress_level=4); os.replace(tmp, destino)
        for q in dst.glob(j["k"] + "_*.png"):
            if q.name != destino.name: q.unlink()
        n += 1
    print(f"Pronto: {n} retratos em HD gravados em {dst}")
    print("Feche e abra o jogo para usar.")


if __name__ == "__main__": main()
