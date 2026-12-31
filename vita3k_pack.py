#!/usr/bin/env python3
"""Copia, indexa, empacota em ZIP e instala um pack de texturas do Vita3K para o Disgaea 3 Port (Project Nativ).

O nome de cada PNG e a assinatura que o Vita3K calcula da textura e da paleta. O texpack.c calcula a mesma em jogo, entao
todos os arquivos precisam ir junto, inclusive os que tem a mesma imagem com nomes diferentes (sao paletas diferentes).
O index.bin so serve as versoes antigas do port (casavam por semelhanca) e para o launcher saber que o pack esta la.

Uso:
  python vita3k_pack.py --origem <pasta_PCSB00098 | arquivo.zip> --nativ <pasta ProjectNativ>
  python vita3k_pack.py --origem <pasta_PCSB00098 | arquivo.zip> --pasta <pasta texturas>
  python vita3k_pack.py --origem <pasta_PCSB00098 | arquivo.zip> --empacotar-zip <saida.zip>
"""
import argparse
import hashlib
import io
import os
import re
import shutil
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))

import ampliar_texturas as at

HEX16 = re.compile(r"^([0-9a-fA-F]{16})(?:[^0-9a-fA-F].*)?\.png$")
PP_NAME = re.compile(r"^[0-9a-fA-F]{16}_\d+x\d+_f[0-9a-fA-F]{2}_[rc]{2}.*\.png$")
MAGIC = b"V3KI"
VERSION = 1
MAX_DIM = 8192
FONTES = at.FONTES


def _importa_pil():
    try:
        from PIL import Image
        return Image
    except ImportError:
        ferr = AQUI / "ferramentas" / "python"
        if ferr.is_dir() and str(ferr) not in sys.path:
            sys.path.insert(0, str(ferr))
            try:
                from PIL import Image
                return Image
            except ImportError:
                pass
        raise RuntimeError("Pillow nao instalado (rode Ampliar Texturas HD.bat para baixar em port/ferramentas/python).")


def _limpa_hd_substituindo(hd_dir, log=print):
    if not hd_dir.is_dir():
        return 0
    removidos = 0
    for p in list(hd_dir.glob("*.png")):
        if p.name[:16].lower() in FONTES:
            continue
        try:
            p.unlink()
            removidos += 1
        except OSError:
            pass
    if removidos:
        log(f"Removidas {removidos} texturas antigas de texturas/hd (fontes PT-BR preservadas).")
    return removidos


def _le_index_bin(path):
    data = Path(path).read_bytes()
    if len(data) < 16 or data[:4] != MAGIC:
        raise RuntimeError(f"index.bin invalido: {path}")
    ver, cnt, _ = struct.unpack("<III", data[4:16])
    if ver != VERSION:
        raise RuntimeError(f"versao nao suportada de index.bin: {ver}")
    entries = []
    pos = 16
    for _ in range(cnt):
        if pos + 1040 > len(data):
            break
        vk, vw, vh, flags = struct.unpack("<QHHI", data[pos : pos + 16])
        sig = data[pos + 16 : pos + 1040]
        entries.append((vk, vw, vh, flags, sig))
        pos += 1040
    return entries


def _escreve_index_bin(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        f.write(MAGIC + struct.pack("<III", VERSION, len(entries), 0))
        for vk, vw, vh, flags, sig in entries:
            f.write(struct.pack("<QHHI", vk, vw, vh, flags))
            f.write(sig)
    os.replace(tmp, path)


def _eh_pack_convertido_dir(p):
    return (p / "index.bin").is_file() or (p / "vita3k" / "index.bin").is_file()


def _tamanho_png(p):
    with open(p, "rb") as f:
        c = f.read(24)
    if len(c) < 24 or c[:8] != b"\x89PNG\r\n\x1a\n" or c[12:16] != b"IHDR":
        raise ValueError(p.name)
    return struct.unpack(">II", c[16:24])


def _prepara_diretorio_vita3k(src_root, dst_v3k, log=print):
    """Copia todos os PNGs do pack bruto e gera o index.bin (uma entrada por imagem diferente)."""
    try:
        Image = _importa_pil()
        box = getattr(Image, "Resampling", Image).BOX
    except RuntimeError:
        Image = None   # o Python do Project Nativ vem sem o Pillow; so as versoes antigas do port usavam a assinatura do index.bin
    arquivos = []
    for p in sorted(src_root.rglob("*.png")):
        m = HEX16.match(p.name)
        if m:
            arquivos.append((m.group(1).lower(), p))
    if not arquivos:
        raise RuntimeError(f"Nenhuma textura PNG com hash de 16 digitos encontrada em {src_root}")

    log(f"Indexando {len(arquivos)} PNGs do pack Vita3K...")
    dst_v3k.mkdir(parents=True, exist_ok=True)
    for old in list(dst_v3k.glob("*.png")):
        old.unlink()
    for aux in ("index.bin", "map.txt", "misses.txt", "misses_v2.txt", "misses_v3.txt", "misses_v4.txt"):
        ap = dst_v3k / aux
        if ap.is_file():
            ap.unlink()

    vistos_md5 = {}
    vistos_vk = set()
    entries = []
    dups = 0
    ignorados = 0
    for idx, (hex_str, p) in enumerate(arquivos, 1):
        if idx % 100 == 0:
            log(f"  {idx}/{len(arquivos)} processadas ({len(entries)} unicas)...")
        vk = int(hex_str, 16)
        if vk in vistos_vk:
            continue
        vistos_vk.add(vk)
        try:
            if Image is None:
                w, h = _tamanho_png(p)
                if not (0 < w <= MAX_DIM and 0 < h <= MAX_DIM):
                    raise ValueError(p.name)
                shutil.copy2(p, dst_v3k / f"{vk:016x}.png")
                entries.append((vk, w, h, 1, bytes(1024)))
                continue
            with Image.open(p) as im:
                w, h = im.size
                if w < 1 or h < 1 or w > MAX_DIM or h > MAX_DIM:
                    ignorados += 1
                    continue
                shutil.copy2(p, dst_v3k / f"{vk:016x}.png")
                rgba = im.convert("RGBA")
                raw = rgba.tobytes()
                md5 = hashlib.md5(raw).digest()
                if md5 in vistos_md5:
                    dups += 1
                    continue
                lo, hi = rgba.getchannel("A").getextrema()
                if hi == 0 or all(a == b for a, b in rgba.getextrema()):
                    ignorados += 1
                    continue
                sig16 = rgba.convert("RGBa").resize((16, 16), box).tobytes()
                has_alpha = 1 if lo < 255 else 0
        except Exception:
            ignorados += 1
            continue

        vistos_md5[md5] = vk
        entries.append((vk, w, h, has_alpha, sig16))

    _escreve_index_bin(dst_v3k / "index.bin", entries)
    n = len(list(dst_v3k.glob("*.png")))
    log(f"Pack Vita3K pronto: {n} texturas ({len(entries)} imagens diferentes, {dups} repetidas em outra paleta).")
    return n


def _instala_zip_preconvertido(z, dst_v3k, prefixo, log=print):
    dst_v3k.mkdir(parents=True, exist_ok=True)
    for old in list(dst_v3k.glob("*.png")):
        old.unlink()
    for aux in ("index.bin", "map.txt", "misses.txt", "misses_v2.txt", "misses_v3.txt", "misses_v4.txt"):
        ap = dst_v3k / aux
        if ap.is_file():
            ap.unlink()

    n_png = 0
    itens = z.infolist()
    for idx, info in enumerate(itens, 1):
        if idx % 100 == 0:
            log(f"  {idx}/{len(itens)} copiadas...")
        if info.is_dir():
            continue
        nome = info.filename.replace("\\", "/").lstrip("/")
        if prefixo and not nome.startswith(prefixo):
            continue
        rel = nome[len(prefixo) :]
        if "/" in rel or not rel or rel in (".", ".."):
            continue
        if rel == "index.bin" or HEX16.match(rel):
            alvo = dst_v3k / rel.lower()
            with z.open(info, "r") as src, open(alvo, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            if rel.lower().endswith(".png"):
                n_png += 1

    entries = _le_index_bin(dst_v3k / "index.bin")
    log(f"Pack Vita3K importado do ZIP: {n_png} PNGs ({len(entries)} entradas no indice).")
    return n_png


def _instala_pixel_perfeito_zip(z, pasta_texturas, log=print):
    dst_pp = Path(pasta_texturas) / "pixel_perfeito"
    dst_pp.mkdir(parents=True, exist_ok=True)
    n_png = 0
    itens = z.infolist()
    for idx, info in enumerate(itens, 1):
        if idx % 100 == 0:
            log(f"  {idx}/{len(itens)} copiadas...")
        if info.is_dir():
            continue
        rel = info.filename.replace("\\", "/").lstrip("/")
        base = rel.rsplit("/", 1)[-1]
        if not PP_NAME.match(base) and "/pixel_perfeito/" not in f"/{rel.lower()}":
            continue
        if not base.lower().endswith(".png"):
            continue
        alvo = dst_pp / base
        tmp = alvo.with_suffix(".tmp")
        with z.open(info, "r") as src, open(tmp, "wb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
        os.replace(tmp, alvo)
        n_png += 1
    log(f"Pack Pixel perfeito importado do ZIP: {n_png} PNGs.")
    return n_png


def _instala_pixel_perfeito_dir(origem, pasta_texturas, log=print):
    src_pp = origem / "pixel_perfeito" if (origem / "pixel_perfeito").is_dir() else origem
    dst_pp = Path(pasta_texturas) / "pixel_perfeito"
    dst_pp.mkdir(parents=True, exist_ok=True)
    n_png = 0
    itens = sorted(src_pp.iterdir())
    for idx, f in enumerate(itens, 1):
        if idx % 100 == 0:
            log(f"  {idx}/{len(itens)} copiadas...")
        if f.is_file() and f.name.lower().endswith(".png") and (PP_NAME.match(f.name) or src_pp.name.lower() == "pixel_perfeito"):
            alvo = dst_pp / f.name
            tmp = alvo.with_suffix(".tmp")
            shutil.copy2(f, tmp)
            os.replace(tmp, alvo)
            n_png += 1
    log(f"Pack Pixel perfeito copiado: {n_png} PNGs.")
    return n_png


def _eh_origem_pixel_perfeito(origem):
    if origem.is_dir():
        if _eh_pack_convertido_dir(origem):
            return False
        if (origem / "pixel_perfeito").is_dir() and not (origem / "vita3k").is_dir():
            return any((origem / "pixel_perfeito").glob("*.png"))
        if origem.name.lower() == "pixel_perfeito":
            return any(origem.glob("*.png"))
        return False
    if origem.is_file() and origem.suffix.lower() == ".zip":
        with zipfile.ZipFile(origem, "r") as z:
            nomes = [i.filename.replace("\\", "/").lstrip("/") for i in z.infolist() if not i.is_dir()]
        if any(n == "index.bin" or n.endswith("/index.bin") or "/vita3k/" in f"/{n.lower()}" for n in nomes):
            return False
        return any("/pixel_perfeito/" in f"/{n.lower()}" and n.lower().endswith(".png") for n in nomes) or (
            any(PP_NAME.match(n.rsplit("/", 1)[-1]) for n in nomes)
            and not any(re.fullmatch(r"[0-9a-fA-F]{16}\.png", n.rsplit("/", 1)[-1]) for n in nomes)
        )
    return False


def instalar(origem, pasta_texturas, substituir=True, log=print):
    """Instala um pack Vita3K (ou Pixel perfeito) em <pasta_texturas>/vita3k (ou pixel_perfeito).

    O que estava la so sai depois de o pack novo entrar inteiro: um arquivo errado ou cortado nao apaga nada."""
    origem = Path(origem)
    pasta_texturas = Path(pasta_texturas)
    if _eh_origem_pixel_perfeito(origem):
        if origem.is_dir():
            return _instala_pixel_perfeito_dir(origem, pasta_texturas, log=log)
        with zipfile.ZipFile(origem, "r") as z:
            return _instala_pixel_perfeito_zip(z, pasta_texturas, log=log)
    dst_v3k, novo, velho = (pasta_texturas / n for n in ("vita3k", "vita3k.novo", "vita3k.velho"))
    shutil.rmtree(novo, ignore_errors=True)
    if velho.is_dir():
        if dst_v3k.is_dir():
            shutil.rmtree(velho, ignore_errors=True)
        else:
            velho.rename(dst_v3k)
    try:
        n = _instala_em(Path(origem), novo, log)
        if not n:
            raise RuntimeError(f"Nenhuma textura do Vita3K em {origem}")
        if dst_v3k.is_dir():
            dst_v3k.rename(velho)
        novo.rename(dst_v3k)
    finally:
        shutil.rmtree(novo, ignore_errors=True)
        if velho.is_dir() and not dst_v3k.is_dir():
            velho.rename(dst_v3k)
    shutil.rmtree(velho, ignore_errors=True)
    if substituir:
        _limpa_hd_substituindo(pasta_texturas / "hd", log=log)
    return n


def _instala_em(origem, dst_v3k, log):
    if origem.is_dir():
        if _eh_pack_convertido_dir(origem):
            src_v3k = origem / "vita3k" if (origem / "vita3k" / "index.bin").is_file() else origem
            dst_v3k.mkdir(parents=True, exist_ok=True)
            for old in list(dst_v3k.glob("*.png")):
                old.unlink()
            for aux in ("index.bin", "map.txt", "misses.txt", "misses_v2.txt", "misses_v3.txt", "misses_v4.txt"):
                ap = dst_v3k / aux
                if ap.is_file():
                    ap.unlink()
            n_png = 0
            itens = list(src_v3k.iterdir())
            for idx, f in enumerate(itens, 1):
                if idx % 100 == 0:
                    log(f"  {idx}/{len(itens)} copiadas...")
                if not f.is_file():
                    continue
                if f.name == "index.bin" or HEX16.match(f.name):
                    shutil.copy2(f, dst_v3k / f.name.lower())
                    if f.name.lower().endswith(".png"):
                        n_png += 1
            entries = _le_index_bin(dst_v3k / "index.bin")
            log(f"Pack Vita3K copiado: {n_png} PNGs.")
            return n_png
        cnt = _prepara_diretorio_vita3k(origem, dst_v3k, log=log)
        return cnt

    if origem.is_file() and origem.suffix.lower() == ".zip":
        with zipfile.ZipFile(origem, "r") as z:
            nomes = [i.filename.replace("\\", "/").lstrip("/") for i in z.infolist() if not i.is_dir()]
            idx_hits = [n for n in nomes if n == "index.bin" or n.endswith("/index.bin")]
            if idx_hits:
                pref = idx_hits[0][: -len("index.bin")]
                cnt = _instala_zip_preconvertido(z, dst_v3k, pref, log=log)
                return cnt
            png_hits = [n for n in nomes if HEX16.match(n.rsplit("/", 1)[-1])]
            if not png_hits:
                raise RuntimeError("O ZIP nao contem index.bin nem texturas PNG do Vita3K (16 digitos hex).")
            dst_v3k.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dst_v3k) as td:   # no mesmo disco das texturas
                td_p = Path(td)
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    rel = info.filename.replace("\\", "/").lstrip("/")
                    base = rel.rsplit("/", 1)[-1]
                    if not HEX16.match(base):
                        continue
                    alvo = td_p / f"{base[:16].lower()}.png"
                    # Caso existam nomes repetidos em pastas diferentes, o primeiro ou unico prevalece;
                    # mantem estrutura por indice para deduplicar por conteudo depois.
                    if alvo.exists():
                        alvo = td_p / f"{base[:16].lower()}_{len(list(td_p.glob('*.png')))}.png"
                    with z.open(info, "r") as src, open(alvo, "wb") as dst:
                        shutil.copyfileobj(src, dst, 1 << 20)
                cnt = _prepara_diretorio_vita3k(td_p, dst_v3k, log=log)
                return cnt

    raise RuntimeError(f"Origem nao suportada: {origem}")


def completar(origem, dst_v3k, log=print):
    """Acrescenta a um pack ja instalado os PNGs que as versoes anteriores descartavam por terem imagem repetida."""
    origem, dst_v3k = Path(origem), Path(dst_v3k)
    if not origem.is_dir() or _eh_pack_convertido_dir(origem):
        return 0
    n = 0
    for p in origem.rglob("*.png"):
        m = HEX16.match(p.name)
        if m and not (dst_v3k / f"{m.group(1).lower()}.png").is_file():
            shutil.copy2(p, dst_v3k / f"{m.group(1).lower()}.png")
            n += 1
    for velho in ("map.txt", "misses.txt", "misses_v2.txt", "misses_v3.txt", "misses_v4.txt"):
        (dst_v3k / velho).unlink(missing_ok=True)
    if n:
        log(f"Pack Vita3K completado: mais {n} texturas.")
    return n


def acha_pack_bruto():
    """A pasta original do pack (PNGs com o nome do Vita3K), se estiver ao lado do port."""
    for cand in (AQUI / "texturas_vita3k", AQUI.parent / "PCSB00098" / "PCSB00098", AQUI / "PCSB00098" / "PCSB00098"):
        if cand.is_dir() and not _eh_pack_convertido_dir(cand):
            return cand
    return None


def empacotar_zip(origem, zip_saida, log=print):
    """Converte (se necessario) e gera um ZIP pronto para importar no launcher."""
    origem = Path(origem)
    zip_saida = Path(zip_saida)
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        if origem.is_dir() and _eh_pack_convertido_dir(origem):
            v3k_dir = origem / "vita3k" if (origem / "vita3k" / "index.bin").is_file() else origem
        else:
            v3k_dir = td_p / "vita3k"
            instalar(origem, td_p, substituir=False, log=log)
        zip_saida.parent.mkdir(parents=True, exist_ok=True)
        tmp = zip_saida.with_suffix(".tmp")
        arqs = [f for f in sorted(v3k_dir.iterdir()) if f.is_file() and (f.name == "index.bin" or HEX16.match(f.name))]
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
            for f in arqs:
                z.write(f, f"vita3k/{f.name}")
        os.replace(tmp, zip_saida)
        mb = zip_saida.stat().st_size / (1024 * 1024)
        log(f"ZIP gerado: {zip_saida} ({len(arqs)} arquivos, {mb:.1f} MB)")
        return zip_saida


def empacotar_pixel_perfeito_zip(origem, zip_saida, log=print):
    """Empacota a pasta pixel_perfeito em um ZIP pronto para importar no PC ou no Android."""
    origem = Path(origem)
    src_pp = origem / "pixel_perfeito" if (origem / "pixel_perfeito").is_dir() else origem
    arqs = sorted(f for f in src_pp.iterdir() if f.is_file() and f.name.lower().endswith(".png"))
    if not arqs:
        raise RuntimeError(f"Nenhuma textura PNG encontrada em {src_pp}")
    zip_saida = Path(zip_saida)
    zip_saida.parent.mkdir(parents=True, exist_ok=True)
    tmp = zip_saida.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in arqs:
            z.write(f, f"pixel_perfeito/{f.name}")
    os.replace(tmp, zip_saida)
    mb = zip_saida.stat().st_size / (1024 * 1024)
    log(f"ZIP Pixel perfeito gerado: {zip_saida} ({len(arqs)} arquivos, {mb:.1f} MB)")
    return zip_saida


def acha_pack_pixel_perfeito():
    raiz = AQUI.parent
    for cand in (
        AQUI / "pixel_perfeito_pack.zip",
        raiz / "pixel_perfeito_pack.zip",
        AQUI / "texturas_pixel_perfeito",
    ):
        if cand.exists():
            return cand
    return None


def acha_pack_padrao():
    raiz = AQUI.parent
    for cand in (
        AQUI / "texturas_vita3k",
        AQUI / "vita3k_pack.zip",
        AQUI / "Disgaea3-Vita3K-HD-Pack.zip",
        raiz / "vita3k_pack.zip",
        raiz / "Disgaea3-Vita3K-HD-Pack.zip",
        raiz / "PCSB00098" / "PCSB00098",
        AQUI / "PCSB00098" / "PCSB00098",
    ):
        if cand.exists():
            return cand
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--origem", help="pasta do pack Vita3K (ex.: PCSB00098/PCSB00098) ou arquivo .zip")
    ap.add_argument("--nativ", help="pasta ProjectNativ (para localizar texturas/ e app0/Data/)")
    ap.add_argument("--pasta", type=Path, help="pasta texturas (em vez de --nativ)")
    ap.add_argument("--vita-data", type=Path, help=argparse.SUPPRESS)
    ap.add_argument("--empacotar-zip", type=Path, help="gera um ZIP pronto para distribuicao/importacao")
    ap.add_argument("--empacotar-pixel-perfeito", type=Path, help="gera pixel_perfeito_pack.zip a partir de --origem")
    ap.add_argument("--nao-substituir", action="store_true", help="mantem texturas antigas em texturas/hd")
    a = ap.parse_args()

    if a.empacotar_pixel_perfeito:
        if not a.origem:
            sys.exit("ERRO: informe --origem com a pasta pixel_perfeito")
        empacotar_pixel_perfeito_zip(a.origem, a.empacotar_pixel_perfeito)
        return

    origem = Path(a.origem) if a.origem else acha_pack_padrao()
    if not origem or not origem.exists():
        sys.exit("ERRO: informe --origem (pasta ou .zip do pack Vita3K)")

    if a.empacotar_zip:
        empacotar_zip(origem, a.empacotar_zip)
        return

    if not a.pasta and not a.nativ:
        sys.exit("ERRO: informe --nativ, --pasta ou --empacotar-zip")

    raiz = a.pasta or at.pasta_texturas(a.nativ)
    instalar(origem, raiz, substituir=not a.nao_substituir)


if __name__ == "__main__":
    main()
