#!/usr/bin/env python3
"""Amplia as texturas que o Disgaea 3 salvou (F10 > Game > Salvar texturas originais) e cria o pacote HD.

  texturas/originais/*.png  ->  texturas/hd/*.png   (o jogo usa na proxima vez que abrir)

Motores:
  realesrgan  IA (Real-ESRGAN ncnn vulkan). Usa o executavel que ja estiver no PC: o de
              port/ferramentas/realesrgan, o de --realesrgan CAMINHO, ou o do port do Disgaea D2.
              Este script nao baixa nada.
              Duas passadas da IA (4x + 4x, reduzida em Lanczos para a escala final) refinam o traco; um
              unsharp leve devolve a nitidez que a IA suaviza. O modelo sai do tipo de textura: arte 2D
              (personagens, icones, logo, fontes) usa o realesrgan-x4plus-anime; fundos e superficies com
              ruido/foto usam o realesrgan-x4plus, que preserva a textura em vez de alisar. O alfa em
              gradiente suave (sombra, brilho, fumaca) fica em Lanczos: a IA endureceria a borda.
              Escala: 8x nas pequenas (ate 128x128, inclusive os retratos 80x80 do menu), 4x nas medias
              (ate 512x512) e 2x nas grandes (ate 1024x1800); as maiores ficam como estao.
              Fontes: os atlas de glifos nao passam pela IA (ela deforma as letras); ficam em
              Lanczos (8x no atlas pequeno, 2x no atlas 1024x1720) com contraste suave no alfa,
              fieis e legiveis.
  lanczos     sem IA; serve para qualquer PC.

Baseado no d2_texture_upscale.py do Disgaea D2 Recomp (MIT). Precisa do Pillow.
"""
import argparse, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
NOME = re.compile(r"^([0-9a-f]{16})_(\d+)x(\d+)_f([0-9a-f]{2})_([rc])([rc])\.png$")
BORDA = 16      # contexto em volta da textura, para a emenda nao aparecer
LOTE = 8        # texturas por lote: o que ja terminou fica salvo se for interrompido
RUIDO = 0.30    # fracao de gradientes pequenos (1..12) a partir da qual a textura e tratada como foto/fundo
P2_MAX = 90_000_000   # pixels de saida da 2a passada (16x): acima disso a textura fica com uma passada so
ESCALA_FONTE = {"84a15e50ea76d480": 8, "2d570d91152bd89d": 2, "043449e106e8a4aa": 2}   # atlas de fonte: a IA deforma os glifos; usa Lanczos + contraste no alfa
FONTES = set(ESCALA_FONTE)
MANUAIS = {"6f86b5f374c25e38"}   # logo HD remasterizado a partir da arte oficial (copyright refeito): preservado, nao passa pela IA


def fim(msg): print("ERRO:", msg); sys.exit(1)


def pasta_texturas(nativ):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(nativ) / "pipeline"))
    import datadir
    return Path(datadir.library_dir(str(Path(nativ).resolve()))) / "decrypted" / os.environ.get("DISGAEA3_TITULO", "PCSB00098") / "texturas"


def acha_realesrgan(dado):
    if dado: return dado if Path(dado).is_file() else fim(f"nao existe: {dado}")
    local = os.environ.get("LOCALAPPDATA", "")
    d2 = os.environ.get("D2_SETTINGS_DIR") or os.path.join(local, "DisgaeaD2Recomp")
    for d in (AQUI / "ferramentas" / "realesrgan", Path(d2) / "ferramentas" / "realesrgan"):
        for n in ("realesrgan-ncnn-vulkan.exe", "realesrgan-ncnn-vulkan"):
            if (d / n).is_file(): return str(d / n)
    return shutil.which("realesrgan-ncnn-vulkan")


def escala(w, h):
    """8x nas pequenas (retratos e icones), 4x nas medias, 2x nas grandes; as que ja sao grandes ficam como estao"""
    if w * h <= 128 * 128: return 8
    if w * h <= 512 * 512: return 4
    if w * h <= 1024 * 1800: return 2
    return 0


def passadas(w, h):
    """duas passadas de IA onde o resultado da 2a cabe na memoria; uma nas texturas grandes"""
    return 2 if 256 * (w + 2 * BORDA) * (h + 2 * BORDA) <= P2_MAX else 1


def ruido_relativo(img):
    """fracao de pixels vizinhos com gradiente pequeno mas nao nulo (1..12): alta em fundos e fotos, ~0 em arte 2D"""
    w, h = img.size; px = img.load(); n = mid = 0
    for y in range(h - 1):
        for x in range(w - 1):
            r, g, b, a = px[x, y]
            if a < 200: continue
            r1, g1, b1, a1 = px[x + 1, y]
            if a1 < 200: continue
            r2, g2, b2, a2 = px[x, y + 1]
            if a2 < 200: continue
            d = max(abs(r - r1), abs(g - g1), abs(b - b1), abs(r - r2), abs(g - g2), abs(b - b2))
            n += 1
            if 0 < d <= 12: mid += 1
    return mid / float(n) if n else 0.0


def modelo_auto(img):
    """arte 2D usa o modelo de anime; fundo/superficie com ruido ou textura fotografica usa o x4plus"""
    r = ruido_relativo(img)
    return ("realesrgan-x4plus" if r >= RUIDO else "realesrgan-x4plus-anime"), r


def nitidez(s, modelo):
    """unsharp leve depois de juntar a imagem: raio em pixels da escala final"""
    raio = 1.4 if s >= 8 else 1.0 if s == 4 else 0.7
    pct = 55 if s >= 8 else 45
    if modelo == "realesrgan-x4plus": pct -= 5
    return raio, pct, 2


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


def roda_esr(exe, entrada, saida, modelo):
    r = subprocess.run([exe, "-i", str(entrada), "-o", str(saida), "-n", modelo, "-s", "4", "-f", "png"],
                       cwd=str(Path(exe).parent), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if r.returncode: fim("o Real-ESRGAN falhou: " + r.stderr.decode("utf-8", "replace")[-400:])


def tamanho_png(path):
    from PIL import Image
    with Image.open(path) as im: return im.size


def ampliar_fonte(img, alvo, Image):
    """atlas de fonte: Lanczos (forma fiel) + contraste suave no alfa (borda limpa); a IA de Real-ESRGAN deforma as letras"""
    r, g, b, a = img.split()
    r = r.resize(alvo, Image.LANCZOS); g = g.resize(alvo, Image.LANCZOS); b = b.resize(alvo, Image.LANCZOS)
    a = a.resize(alvo, Image.LANCZOS)
    lut = [max(0, min(255, int(round((v / 255.0 - 0.10) / 0.80 * 255)))) for v in range(256)]
    return Image.merge("RGBA", (r, g, b, a.point(lut)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nativ", help="pasta ProjectNativ"); ap.add_argument("--pasta", type=Path, help="pasta texturas (em vez de --nativ)")
    ap.add_argument("--motor", choices=("auto", "realesrgan", "lanczos"), default="auto")
    ap.add_argument("--realesrgan"); ap.add_argument("--modelo", default="auto", help="auto, realesrgan-x4plus-anime ou realesrgan-x4plus")
    ap.add_argument("--refazer", action="store_true", help="refaz tambem as que ja existem"); ap.add_argument("--limite", type=int, default=0)
    a = ap.parse_args()
    try: from PIL import Image, ImageFilter
    except ImportError: fim("falta o Pillow (o Ampliar Texturas HD.bat instala)")
    if not a.pasta and not a.nativ: fim("informe --nativ ou --pasta")
    raiz = a.pasta or pasta_texturas(a.nativ); src, dst = raiz / "originais", raiz / "hd"
    if not src.is_dir(): fim(f"nao ha texturas salvas em {src}\nNo jogo: F10 > Game > Salvar texturas originais, e jogue um pouco")
    exe = acha_realesrgan(a.realesrgan) if a.motor != "lanczos" else None
    if a.motor == "realesrgan" and not exe: fim("Real-ESRGAN nao encontrado")
    print("Motor:", f"Real-ESRGAN ({exe})" if exe else "Lanczos (Real-ESRGAN nao encontrado)" if a.motor == "auto" else "Lanczos")
    print("Modelo:", a.modelo, "| 2 passadas + unsharp; escala 8x/4x/2x")
    marca = "_ia" if exe else "_lz"
    dst.mkdir(parents=True, exist_ok=True)
    feitas = {}
    for p in dst.glob("*.png"): feitas.setdefault(p.name[:16], []).append(p)
    lista, grandes = [], 0
    for p in sorted(src.glob("*.png")):
        m = NOME.match(p.name)
        if not m: continue
        w, h = int(m[2]), int(m[3]); fonte = m[1] in FONTES; s = ESCALA_FONTE.get(m[1]) or escala(w, h)
        if not s: grandes += 1; continue
        ja = feitas.get(m[1], [])
        if m[1] in MANUAIS and ja: continue   # logo remasterizado fica preservado
        # refaz com IA o que so tinha Lanczos; o que voce mesmo editou (outro nome) nunca e tocado
        if any(not q.stem.endswith(("_ia", "_lz")) for q in ja): continue
        if fonte:
            # fonte so vale como pronta se existir o _lz na escala certa; _ia e sempre regenerado
            if ja and not a.refazer and any(q.stem.endswith("_lz") and tamanho_png(q) == (w * s, h * s) for q in ja): continue
        elif ja and not a.refazer and exe:
            if any(q.stem.endswith("_ia") and tamanho_png(q) == (w * s, h * s) for q in ja): continue
        elif ja and not a.refazer and not exe and any(q.stem.endswith("_lz") for q in ja): continue
        lista.append((p, w, h, s, m[5] == "r", m[6] == "r", ja, fonte))
    if a.limite: lista = lista[:a.limite]
    print(f"{len(lista)} texturas para ampliar; {grandes} ja sao grandes e ficam como estao")
    n = 0
    for i in range(0, len(lista), LOTE):
        lote = lista[i:i + LOTE]
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); (t / "src").mkdir(); jobs = []
            for p, w, h, s, ru, rv, ja, fonte in lote:
                img = Image.open(p).convert("RGBA")
                alfa = img.getchannel("A"); lo, hi = alfa.getextrema()
                if hi == 0 or all(x == y for x, y in img.getextrema()): continue   # vazia ou de uma cor so
                if fonte:
                    jobs.append(dict(k=str(len(jobs)), p=p, w=w, h=h, s=s, fonte=True, ja=ja, out=ampliar_fonte(img, (w * s, h * s), Image)))
                    continue
                if exe and a.modelo == "auto":
                    modelo, r = modelo_auto(img)
                else:
                    modelo, r = (a.modelo if a.modelo != "auto" else "realesrgan-x4plus-anime"), 0.0
                rgb = com_borda(preenche(img, Image) if lo < 255 else img.convert("RGB"), ru, rv, Image)
                al = com_borda(alfa, ru, rv, Image) if lo < 255 else None
                ia_alfa = bool(exe) and al is not None and not alfa_suave(alfa)   # alfa em gradiente fica em Lanczos
                k = str(len(jobs))
                if exe:
                    rgb.save(t / "src" / (k + "c.png"))
                    if ia_alfa: al.convert("RGB").save(t / "src" / (k + "a.png"))
                jobs.append(dict(k=k, p=p, w=w, h=h, s=s, modelo=modelo, ruido=r, passes=passadas(w, h) if exe else 0,
                                 rgb=rgb, al=al, ia_alfa=ia_alfa, arq={}, ja=ja))
            if exe and jobs:
                streams = []
                for j in jobs:
                    if j.get("fonte"): continue
                    streams.append((j["k"] + "c", j)); cur = streams[-1][0]; j["arq"]["c"] = t / "src" / (cur + ".png")
                    if j["ia_alfa"]:
                        streams.append((j["k"] + "a", j)); j["arq"]["a"] = t / "src" / (streams[-1][0] + ".png")
                maxp = max((j.get("passes", 0) for j in jobs), default=0)
                for ps in range(1, maxp + 1):
                    modelos = sorted({j["modelo"] for _, j in streams if j["passes"] >= ps})
                    for modelo in modelos:
                        sel = [(nome, j) for nome, j in streams if j["modelo"] == modelo and j["passes"] >= ps]
                        din = t / f"in{ps}_{modelo}"; dout = t / f"out{ps}_{modelo}"; din.mkdir(); dout.mkdir()
                        for nome, j in sel: shutil.copyfile(j["arq"]["c" if nome.endswith("c") else "a"], din / (nome + ".png"))
                        roda_esr(exe, din, dout, modelo)
                        for nome, j in sel:
                            f = dout / (nome + ".png")
                            if not f.is_file(): fim(f"o Real-ESRGAN nao gerou {j['p'].name}")
                            j["arq"]["c" if nome.endswith("c") else "a"] = f
            for j in jobs:
                p, w, h, s = j["p"], j["w"], j["h"], j["s"]
                if j.get("fonte"):
                    destino = dst / f"{p.stem}_lz.png"
                    tmp = destino.with_suffix(".tmp"); j["out"].save(tmp, "PNG", compress_level=4); os.replace(tmp, destino)
                    for q in j["ja"]:
                        if q.name != destino.name and q.exists(): q.unlink()
                    n += 1
                    continue
                tam = ((w + 2 * BORDA) * s, (h + 2 * BORDA) * s)
                def pega(suf, img, ia):
                    if img is None: return None
                    if exe and ia:
                        with Image.open(j["arq"][suf]) as im: img = im.convert("RGB")
                    return img if img.size == tam else img.resize(tam, Image.LANCZOS)
                rgb = pega("c", j["rgb"], True); al = pega("a", j["al"], j["ia_alfa"])
                caixa = (BORDA * s, BORDA * s, (BORDA + w) * s, (BORDA + h) * s)
                out = rgb.convert("RGB").crop(caixa)
                if exe:
                    raio, pct, lim = nitidez(s, j["modelo"])
                    out = out.filter(ImageFilter.UnsharpMask(radius=raio, percent=pct, threshold=lim))
                out.putalpha(al.convert("L").crop(caixa) if al is not None else 255)
                destino = dst / f"{p.stem}{marca}.png"
                tmp = destino.with_suffix(".tmp"); out.save(tmp, "PNG", compress_level=4); os.replace(tmp, destino)
                for q in j["ja"]:
                    if q.name != destino.name and q.exists(): q.unlink()
                n += 1
        print(f"  {min(i + LOTE, len(lista))}/{len(lista)}", flush=True)
    print(f"Pronto: {n} texturas novas em {dst}\nFeche e abra o jogo para usar.")


if __name__ == "__main__": main()
