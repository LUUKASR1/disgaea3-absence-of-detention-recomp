#!/usr/bin/env python3
"""Converte, indexa, empacota em ZIP e instala um pack de texturas do Vita3K para o Disgaea 3 Port (Project Nativ).

Uso:
  python vita3k_pack.py --origem <pasta_PCSB00098 | arquivo.zip> --nativ <pasta ProjectNativ>
  python vita3k_pack.py --origem <pasta_PCSB00098 | arquivo.zip> --pasta <pasta texturas>
  python vita3k_pack.py --origem <pasta_PCSB00098 | arquivo.zip> --empacotar-zip <saida.zip> [--vita-data <pasta Data>]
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
import cenarios_ps3 as cp
import retratos_ps3 as rp

HEX16 = re.compile(r"^([0-9a-fA-F]{16})(?:[^0-9a-fA-F].*)?\.png$")
MAGIC = b"V3KI"
VERSION = 1
MAX_DIM = 8192
LADOS_VALIDOS = cp.LADOS_VALIDOS
FONTES = at.FONTES


def _sig16(im_rgba):
    """Assinatura 16x16 em alfa pre-multiplicado (RGBa), equivalente a compute_sig16 em texpack.c."""
    return im_rgba.convert("RGBa").resize((16, 16), im_rgba.__class__.Resampling.BOX if hasattr(im_rgba.__class__, "Resampling") else 4).tobytes()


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


def _sig4_from_16(sig16):
    Image = _importa_pil()
    box = getattr(Image, "Resampling", Image).BOX
    return Image.frombytes("RGBA", (16, 16), sig16).resize((4, 4), box).tobytes()


def _active_diff(sig_a, sig_b):
    tot = cnt = 0
    for i in range(0, 1024, 4):
        if sig_a[i + 3] > 2 or sig_b[i + 3] > 2:
            tot += (
                abs(sig_a[i] - sig_b[i])
                + abs(sig_a[i + 1] - sig_b[i + 1])
                + abs(sig_a[i + 2] - sig_b[i + 2])
                + abs(sig_a[i + 3] - sig_b[i + 3])
            )
            cnt += 4
    return (tot / cnt) if cnt else 999.0


def _aspect_ok(sw, sh, vw, vh):
    if vw * 10 < sw * 8 or vh * 10 < sh * 8:
        return False
    a1, a2 = sw * vh, sh * vw
    return abs(a1 - a2) * 5 <= max(a1, a2)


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


def _mapear_estatico(vita_data, entries, log=print):
    """Mapeia texturas .txp conhecidas de START.dat e MAP.dat para map.txt."""
    if not vita_data or not (Path(vita_data) / "START.dat").is_file():
        return {}
    Image = _importa_pil()

    vita_data = Path(vita_data)
    box = getattr(Image, "Resampling", Image).BOX
    prepared = []
    for vk, vw, vh, flags, sig16 in entries:
        prepared.append((vk, vw, vh, sig16, _sig4_from_16(sig16)))

    def match_txp(vw, vh, lin, pal):
        im = Image.frombytes("P", (vw, vh), lin)
        im.putpalette(pal, "RGBA")
        im_rgba = im.convert("RGBA")
        lo, hi = im_rgba.getchannel("A").getextrema()
        if hi == 0 or all(a == b for a, b in im_rgba.getextrema()):
            return None
        sig = im_rgba.convert("RGBa").resize((16, 16), box).tobytes()
        s4 = _sig4_from_16(sig)
        cands = []
        for vk, pw, ph, psig, ps4 in prepared:
            if not _aspect_ok(vw, vh, pw, ph):
                continue
            d4 = sum(abs(a - b) for a, b in zip(s4, ps4))
            cands.append((d4, vk, psig))
        if not cands:
            return None
        cands.sort(key=lambda x: x[0])
        best_d, best_vk = 999.0, None
        for _, vk, psig in cands[:12]:
            d = _active_diff(sig, psig)
            if d < best_d:
                best_d, best_vk = d, vk
        return best_vk if best_d <= 4.5 else None

    def fast_varre_txps(buf):
        out = []
        pos = 4
        while True:
            idx = buf.find(b"\x00\x01\x00\x00", pos)
            if idx < 0:
                break
            off = idx - 4
            if off % 4 == 0:
                w, h = struct.unpack("<HH", buf[off : off + 4])
                if w in LADOS_VALIDOS and h in LADOS_VALIDOS:
                    res = cp._decodifica_vita_txp(buf, off, Image)
                    if res:
                        out.append(res)
            pos = idx + 4
        return out

    mapa = {}
    start_b = (vita_data / "START.dat").read_bytes()
    start = cp._nis_bytes(start_b, be=False)
    # Pular font.txp/font.lzs (a fonte PT-BR fica protegida em hd/)
    v_tex = cp._nis_bytes(rp.lzs(start["texture.lzs"]), be=False)
    for nome, buf in v_tex.items():
        if "font" in nome:
            continue
        res = cp._decodifica_vita_txp(buf, 0, Image)
        if not res:
            continue
        vw, vh, lin, pals = res
        for pal in pals:
            nk = cp._chave_p8(pal, lin, vw, vh)
            if nk in mapa or nk in FONTES:
                continue
            vk = match_txp(vw, vh, lin, pal)
            if vk is not None:
                mapa[nk] = vk

    for arch in ("obj3d.lzs", "shipobj.lzs", "cube_test.lzs"):
        if arch not in start:
            continue
        for vw, vh, lin, pals in fast_varre_txps(rp.lzs(start[arch])):
            for pal in pals:
                nk = cp._chave_p8(pal, lin, vw, vh)
                if nk in mapa or nk in FONTES:
                    continue
                vk = match_txp(vw, vh, lin, pal)
                if vk is not None:
                    mapa[nk] = vk

    mve = cp._nis_index(vita_data / "MAP.dat", be=False)
    for mk in sorted(mve):
        vraw = rp.lzs(cp._le_fatia(vita_data / "MAP.dat", *mve[mk]))
        for vw, vh, lin, pals in fast_varre_txps(vraw):
            for pal in pals:
                nk = cp._chave_p8(pal, lin, vw, vh)
                if nk in mapa or nk in FONTES:
                    continue
                vk = match_txp(vw, vh, lin, pal)
                if vk is not None:
                    mapa[nk] = vk

    log(f"Mapeamento estatico inicial: {len(mapa)} texturas casadas em START.dat/MAP.dat.")
    return mapa


def _escreve_map_txt(path, mapa):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        for nk, vk in sorted(mapa.items()):
            f.write(f"{nk} {vk:016x}\n")
    os.replace(tmp, path)


def _eh_pack_convertido_dir(p):
    return (p / "index.bin").is_file() or (p / "vita3k" / "index.bin").is_file()


def _prepara_diretorio_vita3k(src_root, dst_v3k, vita_data=None, log=print):
    """Le PNGs brutos do Vita3K de src_root, deduplica, gera index.bin e copia para dst_v3k."""
    Image = _importa_pil()

    box = getattr(Image, "Resampling", Image).BOX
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
    for aux in ("index.bin", "map.txt", "misses.txt"):
        ap = dst_v3k / aux
        if ap.is_file():
            ap.unlink()

    vistos_md5 = {}
    vistos_vk = set()
    entries = []
    dups = 0
    ignorados = 0
    for idx, (hex_str, p) in enumerate(arquivos, 1):
        vk = int(hex_str, 16)
        if vk in vistos_vk:
            continue
        try:
            with Image.open(p) as im:
                w, h = im.size
                if w < 1 or h < 1 or w > MAX_DIM or h > MAX_DIM:
                    ignorados += 1
                    continue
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
        vistos_vk.add(vk)
        out_png = dst_v3k / f"{vk:016x}.png"
        shutil.copy2(p, out_png)
        entries.append((vk, w, h, has_alpha, sig16))
        if idx % 500 == 0:
            log(f"  {idx}/{len(arquivos)} processadas ({len(entries)} unicas)...")

    _escreve_index_bin(dst_v3k / "index.bin", entries)
    mapa = _mapear_estatico(vita_data, entries, log=log) if vita_data else {}
    if mapa:
        _escreve_map_txt(dst_v3k / "map.txt", mapa)
    log(f"Pack Vita3K pronto: {len(entries)} texturas unicas ({dups} duplicadas removidas, {ignorados} ignoradas).")
    return len(entries), len(mapa)


def _instala_zip_preconvertido(z, dst_v3k, prefixo, vita_data=None, log=print):
    dst_v3k.mkdir(parents=True, exist_ok=True)
    for old in list(dst_v3k.glob("*.png")):
        old.unlink()
    for aux in ("index.bin", "map.txt", "misses.txt"):
        ap = dst_v3k / aux
        if ap.is_file():
            ap.unlink()

    n_png = 0
    for info in z.infolist():
        if info.is_dir():
            continue
        nome = info.filename.replace("\\", "/").lstrip("/")
        if prefixo and not nome.startswith(prefixo):
            continue
        rel = nome[len(prefixo) :]
        if "/" in rel or not rel or rel in (".", ".."):
            continue
        if rel in ("index.bin", "map.txt") or HEX16.match(rel):
            alvo = dst_v3k / rel.lower()
            with z.open(info, "r") as src, open(alvo, "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            if rel.lower().endswith(".png"):
                n_png += 1

    entries = _le_index_bin(dst_v3k / "index.bin")
    if not (dst_v3k / "map.txt").is_file() and vita_data:
        mapa = _mapear_estatico(vita_data, entries, log=log)
        if mapa:
            _escreve_map_txt(dst_v3k / "map.txt", mapa)
    log(f"Pack Vita3K importado do ZIP: {n_png} PNGs ({len(entries)} entradas no indice).")
    return len(entries), 0


def instalar(origem, pasta_texturas, vita_data=None, substituir=True, log=print):
    """Instala um pack Vita3K (pasta bruta, pasta convertida ou .zip) em <pasta_texturas>/vita3k."""
    origem = Path(origem)
    pasta_texturas = Path(pasta_texturas)
    dst_v3k = pasta_texturas / "vita3k"
    hd_dir = pasta_texturas / "hd"

    if substituir:
        _limpa_hd_substituindo(hd_dir, log=log)

    if origem.is_dir():
        if _eh_pack_convertido_dir(origem):
            src_v3k = origem / "vita3k" if (origem / "vita3k" / "index.bin").is_file() else origem
            dst_v3k.mkdir(parents=True, exist_ok=True)
            for old in list(dst_v3k.glob("*.png")):
                old.unlink()
            for aux in ("index.bin", "map.txt", "misses.txt"):
                ap = dst_v3k / aux
                if ap.is_file():
                    ap.unlink()
            n_png = 0
            for f in src_v3k.iterdir():
                if not f.is_file():
                    continue
                if f.name in ("index.bin", "map.txt") or HEX16.match(f.name):
                    shutil.copy2(f, dst_v3k / f.name.lower())
                    if f.name.lower().endswith(".png"):
                        n_png += 1
            entries = _le_index_bin(dst_v3k / "index.bin")
            if not (dst_v3k / "map.txt").is_file() and vita_data:
                mapa = _mapear_estatico(vita_data, entries, log=log)
                if mapa:
                    _escreve_map_txt(dst_v3k / "map.txt", mapa)
            log(f"Pack Vita3K copiado: {n_png} PNGs.")
            return len(entries)
        cnt, _ = _prepara_diretorio_vita3k(origem, dst_v3k, vita_data=vita_data, log=log)
        return cnt

    if origem.is_file() and origem.suffix.lower() == ".zip":
        with zipfile.ZipFile(origem, "r") as z:
            nomes = [i.filename.replace("\\", "/").lstrip("/") for i in z.infolist() if not i.is_dir()]
            idx_hits = [n for n in nomes if n == "index.bin" or n.endswith("/index.bin")]
            if idx_hits:
                pref = idx_hits[0][: -len("index.bin")]
                cnt, _ = _instala_zip_preconvertido(z, dst_v3k, pref, vita_data=vita_data, log=log)
                return cnt
            png_hits = [n for n in nomes if HEX16.match(n.rsplit("/", 1)[-1])]
            if not png_hits:
                raise RuntimeError("O ZIP nao contem index.bin nem texturas PNG do Vita3K (16 digitos hex).")
            with tempfile.TemporaryDirectory() as td:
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
                cnt, _ = _prepara_diretorio_vita3k(td_p, dst_v3k, vita_data=vita_data, log=log)
                return cnt

    raise RuntimeError(f"Origem nao suportada: {origem}")


def empacotar_zip(origem, zip_saida, vita_data=None, log=print):
    """Converte (se necessario) e gera um ZIP pronto para importar no launcher."""
    origem = Path(origem)
    zip_saida = Path(zip_saida)
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        if origem.is_dir() and _eh_pack_convertido_dir(origem):
            v3k_dir = origem / "vita3k" if (origem / "vita3k" / "index.bin").is_file() else origem
        else:
            v3k_dir = td_p / "vita3k"
            instalar(origem, td_p, vita_data=vita_data, substituir=False, log=log)
        zip_saida.parent.mkdir(parents=True, exist_ok=True)
        tmp = zip_saida.with_suffix(".tmp")
        arqs = [f for f in sorted(v3k_dir.iterdir()) if f.is_file() and (f.name in ("index.bin", "map.txt") or HEX16.match(f.name))]
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
            for f in arqs:
                z.write(f, f"vita3k/{f.name}")
        os.replace(tmp, zip_saida)
        mb = zip_saida.stat().st_size / (1024 * 1024)
        log(f"ZIP gerado: {zip_saida} ({len(arqs)} arquivos, {mb:.1f} MB)")
        return zip_saida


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
    ap.add_argument("--vita-data", type=Path, help="pasta Data do Vita para mapeamento estatico inicial")
    ap.add_argument("--empacotar-zip", type=Path, help="gera um ZIP pronto para distribuicao/importacao")
    ap.add_argument("--nao-substituir", action="store_true", help="mantem texturas antigas em texturas/hd")
    a = ap.parse_args()

    origem = Path(a.origem) if a.origem else acha_pack_padrao()
    if not origem or not origem.exists():
        sys.exit("ERRO: informe --origem (pasta ou .zip do pack Vita3K)")

    if a.empacotar_zip:
        vdata = a.vita_data
        if not vdata and (origem.parent / "Data" / "START.dat").is_file():
            vdata = origem.parent / "Data"
        empacotar_zip(origem, a.empacotar_zip, vita_data=vdata)
        return

    if not a.pasta and not a.nativ:
        sys.exit("ERRO: informe --nativ, --pasta ou --empacotar-zip")

    raiz = a.pasta or at.pasta_texturas(a.nativ)
    vdata = a.vita_data
    if not vdata and (raiz.parent / "app0" / "Data" / "START.dat").is_file():
        vdata = raiz.parent / "app0" / "Data"
    elif not vdata and (origem.parent / "Data" / "START.dat").is_file():
        vdata = origem.parent / "Data"

    instalar(origem, raiz, vita_data=vdata, substituir=not a.nao_substituir)


if __name__ == "__main__":
    main()
