#!/usr/bin/env python3
"""Amplia as texturas que o Disgaea 3 salvou (F10 > Display > Save original textures) e cria o pacote HD.

  texturas/originais/*.png  ->  texturas/hd/*.png   (o jogo usa na proxima vez que abrir)

Motores:
  realesrgan  IA (modelo realesrgan-x4plus-anime). Usa o realesrgan-ncnn-vulkan que ja estiver no PC: o do port do
              Disgaea D2, o de port/ferramentas/realesrgan, ou o de --realesrgan CAMINHO. Este script nao baixa nada.
              O alfa em gradiente suave (sombra, brilho, fumaca) fica em Lanczos: a IA endureceria a borda.
  lanczos     sem IA; serve para qualquer PC.

Baseado no d2_texture_upscale.py do Disgaea D2 Recomp (MIT). Precisa do Pillow.
"""
import argparse, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
NOME = re.compile(r"^([0-9a-f]{16})_(\d+)x(\d+)_f([0-9a-f]{2})_([rc])([rc])\.png$")
BORDA = 16      # contexto em volta da textura, para a emenda nao aparecer
LOTE = 24       # texturas por execucao da IA: o que ja terminou fica salvo se for interrompido


def fim(msg): print("ERRO:", msg); sys.exit(1)


def pasta_texturas(nativ):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(nativ) / "pipeline"))
    import datadir
    return Path(datadir.library_dir(str(Path(nativ).resolve()))) / "decrypted" / "PCSB00098" / "texturas"


def acha_realesrgan(dado):
    if dado: return dado if Path(dado).is_file() else fim(f"nao existe: {dado}")
    local = os.environ.get("LOCALAPPDATA", "")
    d2 = os.environ.get("D2_SETTINGS_DIR") or os.path.join(local, "DisgaeaD2Recomp")
    for d in (AQUI / "ferramentas" / "realesrgan", Path(d2) / "ferramentas" / "realesrgan"):
        for n in ("realesrgan-ncnn-vulkan.exe", "realesrgan-ncnn-vulkan"):
            if (d / n).is_file(): return str(d / n)
    return shutil.which("realesrgan-ncnn-vulkan")


def escala(w, h):
    """4x nas pequenas, 2x nas medias; as que ja sao grandes ficam como estao"""
    if w * h <= 512 * 512: return 4
    if w * h <= 1024 * 1800: return 2
    return 0


def alfa_suave(alfa):
    """alfa em gradiente (sombra, brilho, fumaca): a IA endurece a borda, entao o alfa fica em Lanczos"""
    from PIL import ImageFilter
    w, h = alfa.size
    px = alfa.tobytes(); semi = sum(1 for v in px if 0 < v < 255)
    if semi < 0.5 * w * h: return False
    e = sum(abs(x - y) for x, y in zip(px, alfa.filter(ImageFilter.GaussianBlur(1.0)).tobytes()))
    return e / float(w * h) <= 3.0


def preenche(img, Image):
    """da cor aos pixels transparentes (a dos vizinhos), para a ampliacao nao criar contorno escuro"""
    fundo, w, h = None, *img.size
    pre = img.convert("RGBa"); niveis = []
    while True:
        niveis.append(pre)
        if pre.width == 1 and pre.height == 1: break
        pre = pre.resize((max(1, pre.width // 2), max(1, pre.height // 2)), Image.BOX)
    for n in reversed(niveis):
        c = n.convert("RGBA"); a = c.getchannel("A").point(lambda v: 255 if v else 0); c.putalpha(a)
        if fundo is None: fundo = c.convert("RGB")
        else:
            fundo = fundo.resize(c.size, Image.BILINEAR); fundo.paste(c.convert("RGB"), (0, 0), a)
    return fundo


def com_borda(img, ru, rv, Image):
    """repete a textura (ou a ultima linha) em volta"""
    w, h = img.size; out = Image.new(img.mode, (w + 2 * BORDA, h + 2 * BORDA))
    if ru: larga = Image.new(img.mode, (w + 2 * BORDA, h)); [larga.paste(img, (BORDA + k * w, 0)) for k in range(-(BORDA // w + 1), BORDA // w + 2)]
    else:
        larga = Image.new(img.mode, (w + 2 * BORDA, h)); larga.paste(img.crop((0, 0, 1, h)).resize((BORDA, h)), (0, 0)); larga.paste(img, (BORDA, 0)); larga.paste(img.crop((w - 1, 0, w, h)).resize((BORDA, h)), (BORDA + w, 0))
    lw = larga.width
    if rv: [out.paste(larga, (0, BORDA + k * h)) for k in range(-(BORDA // h + 1), BORDA // h + 2)]
    else:
        out.paste(larga.crop((0, 0, lw, 1)).resize((lw, BORDA)), (0, 0)); out.paste(larga, (0, BORDA)); out.paste(larga.crop((0, h - 1, lw, h)).resize((lw, BORDA)), (0, BORDA + h))
    return out


def grava(rgb, alfa, w, h, s, destino, Image):
    """recorta a borda, junta cor e alfa e grava"""
    caixa = (BORDA * s, BORDA * s, (BORDA + w) * s, (BORDA + h) * s)
    img = rgb.convert("RGB").crop(caixa)
    if alfa is None: img.putalpha(255)
    else: img.putalpha(alfa.convert("L").crop(caixa))
    tmp = destino.with_suffix(".tmp"); img.save(tmp, "PNG", compress_level=4); os.replace(tmp, destino)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nativ", help="pasta ProjectNativ"); ap.add_argument("--pasta", type=Path, help="pasta texturas (em vez de --nativ)")
    ap.add_argument("--motor", choices=("auto", "realesrgan", "lanczos"), default="auto")
    ap.add_argument("--realesrgan"); ap.add_argument("--modelo", default="realesrgan-x4plus-anime")
    ap.add_argument("--refazer", action="store_true", help="refaz tambem as que ja existem"); ap.add_argument("--limite", type=int, default=0)
    a = ap.parse_args()
    try: from PIL import Image
    except ImportError: fim("falta o Pillow (o Ampliar Texturas HD.bat instala)")
    if not a.pasta and not a.nativ: fim("informe --nativ ou --pasta")
    raiz = a.pasta or pasta_texturas(a.nativ); src, dst = raiz / "originais", raiz / "hd"
    if not src.is_dir(): fim(f"nao ha texturas salvas em {src}\nNo jogo: F10 > Display > Save original textures, e jogue um pouco")
    exe = acha_realesrgan(a.realesrgan) if a.motor != "lanczos" else None
    if a.motor == "realesrgan" and not exe: fim("Real-ESRGAN nao encontrado")
    print("Motor:", f"Real-ESRGAN ({exe})" if exe else "Lanczos (Real-ESRGAN nao encontrado)" if a.motor == "auto" else "Lanczos")
    marca = "_ia" if exe else "_lz"
    dst.mkdir(parents=True, exist_ok=True)
    feitas = {}
    for p in dst.glob("*.png"): feitas.setdefault(p.name[:16], []).append(p)
    lista, grandes = [], 0
    for p in sorted(src.glob("*.png")):
        m = NOME.match(p.name)
        if not m: continue
        w, h = int(m[2]), int(m[3]); s = escala(w, h)
        if not s: grandes += 1; continue
        ja = feitas.get(m[1], [])
        # refaz com IA o que so tinha Lanczos; o que voce mesmo editou (outro nome) nunca e tocado
        if any(not q.stem.endswith(("_ia", "_lz")) for q in ja): continue
        if ja and not a.refazer and (not exe or any(q.stem.endswith("_ia") for q in ja)): continue
        lista.append((p, w, h, s, m[5] == "r", m[6] == "r", ja))
    if a.limite: lista = lista[:a.limite]
    print(f"{len(lista)} texturas para ampliar; {grandes} ja sao grandes e ficam como estao")
    n = 0
    for i in range(0, len(lista), LOTE):
        with tempfile.TemporaryDirectory() as t:
            ent, sai = Path(t, "e"), Path(t, "s"); ent.mkdir(); sai.mkdir(); prep = []
            for k, (p, w, h, s, ru, rv, ja) in enumerate(lista[i:i + LOTE]):
                img = Image.open(p).convert("RGBA")
                alfa = img.getchannel("A"); lo, hi = alfa.getextrema()
                if hi == 0 or all(x == y for x, y in img.getextrema()): continue   # vazia ou de uma cor so
                rgb = com_borda(preenche(img, Image) if lo < 255 else img.convert("RGB"), ru, rv, Image)
                al = com_borda(alfa, ru, rv, Image) if lo < 255 else None
                ia_alfa = bool(exe) and not alfa_suave(alfa)   # alfa em gradiente fica em Lanczos
                if exe:
                    rgb.save(ent / f"{k}c.png")
                    if al and ia_alfa: al.convert("RGB").save(ent / f"{k}a.png")
                prep.append((k, p, w, h, s, rgb, al, ja, ia_alfa))
            if exe and prep:
                r = subprocess.run([exe, "-i", str(ent), "-o", str(sai), "-n", a.modelo, "-s", "4", "-f", "png"], cwd=str(Path(exe).parent), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                if r.returncode: fim("o Real-ESRGAN falhou: " + r.stderr.decode("utf-8", "replace")[-400:])
            for k, p, w, h, s, rgb, al, ja, ia_alfa in prep:
                tam = ((w + 2 * BORDA) * s, (h + 2 * BORDA) * s)
                def pega(sufixo, img, ia):
                    if img is None: return None
                    if exe and ia:
                        f = sai / f"{k}{sufixo}.png"
                        if not f.is_file(): fim(f"o Real-ESRGAN nao gerou {p.name}")
                        img = Image.open(f)
                    return img if img.size == tam else img.resize(tam, Image.LANCZOS)
                grava(pega("c", rgb, True), pega("a", al, ia_alfa), w, h, s, dst / f"{p.stem}{marca}.png", Image)
                for q in ja:
                    if q.name != f"{p.stem}{marca}.png": q.unlink()
                n += 1
        print(f"  {min(i + LOTE, len(lista))}/{len(lista)}", flush=True)
    print(f"Pronto: {n} texturas novas em {dst}\nFeche e abra o jogo para usar.")


if __name__ == "__main__": main()
