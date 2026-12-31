#!/usr/bin/env python3
"""Empacota a release do Disgaea 3 Port (Windows, Android APK, packs de textura, SHA256SUMS.txt e release_body.md).

O texto vem de docs/notas/<versao>.md.
Use --unificado para gerar tudo junto no mesmo release (Windows + Android + vita3k_pack.zip + pixel_perfeito_pack.zip).

Uso:
  python empacotar_release.py [--versao 1.1.1] [--com-zip-texturas] [--com-android] [--unificado]
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

PORT = Path(__file__).resolve().parent
if str(PORT) not in sys.path:
    sys.path.insert(0, str(PORT))

EXCLUIR_DIR = {
    ".git", "android", "_build", "_diag", "dist", "saves_backup", "relatorios",
    "__pycache__", "texturas_vita3k", "_obra", "ferramentas/python", "ProjectNativ", "recompdata",
}
EXCLUIR_ARQ = {
    "launcher_config.json", "vita3k_pack.zip", "pixel_perfeito_pack.zip", "Disgaea3-Vita3K-HD-Pack.zip",
    "PCSE00022_descriptografado_port.zip",
}
EXCLUIR_EXT = {".log", ".pyc", ".pyo", ".spec", ".keystore"}


def versao_padrao():
    txt = (PORT / "assets" / "launcher_version.txt").read_text(encoding="utf-8")
    m = re.search(r"FileVersion',\s*'(\d+\.\d+\.\d+)", txt)
    return m.group(1) if m else "1.0.4"


def deve_incluir(p: Path):
    rel = p.relative_to(PORT).as_posix()
    partes = rel.split("/")
    for d in EXCLUIR_DIR:
        if rel == d or rel.startswith(d + "/") or any(pt == d for pt in partes[:-1]):
            return False
    if p.name in EXCLUIR_ARQ:
        return False
    if p.suffix.lower() in EXCLUIR_EXT:
        return False
    return True


def sha256_arquivo(p: Path):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def link_ou_copia(src: Path, dst: Path):
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def nativ_oficial():
    """o ZIP do Project Nativ que vai dentro do ZIP do Windows: baixado uma vez para _build e conferido pelo SHA-256 da release oficial.
    O Easy Setup do RecompLauncher nao pode baixar nada, entao tudo que ele usa tem de estar na release."""
    from iniciar import NATIV_SHA, NATIV_URL
    f = PORT / "_build" / NATIV_URL.rsplit("/", 1)[1]
    if not f.is_file():
        f.parent.mkdir(parents=True, exist_ok=True)
        print("Baixando", NATIV_URL)
        tmp = f.with_suffix(".baixando")
        with urllib.request.urlopen(NATIV_URL) as r, open(tmp, "wb") as g:
            shutil.copyfileobj(r, g, 1 << 20)
        os.replace(tmp, f)
    if sha256_arquivo(f) != NATIV_SHA:
        raise SystemExit(f"{f} nao confere com o SHA-256 da release oficial. Apague o arquivo e rode de novo.")
    return f


def cria_zip_windows(destino: Path, nativ: Path | None = None):
    tmp = destino.with_suffix(".tmp")
    arqs = sorted(p for p in PORT.rglob("*") if p.is_file() and deve_incluir(p))
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in arqs:
            z.write(p, f"port/{p.relative_to(PORT).as_posix()}")
        if nativ:
            with zipfile.ZipFile(nativ) as n:
                for i in n.infolist():
                    if not i.is_dir():
                        novo = zipfile.ZipInfo("port/" + i.filename, i.date_time)
                        novo.compress_type, novo.external_attr = zipfile.ZIP_DEFLATED, i.external_attr
                        with n.open(i) as r, z.open(novo, "w") as w:
                            shutil.copyfileobj(r, w, 1 << 20)
                        arqs.append(i.filename)
    os.replace(tmp, destino)
    return len(arqs)


def _pasta_pixel_perfeito_padrao():
    base = os.environ.get("ATIV_DUMP") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "ProjectNativ", "Nativ", "library")
    p = Path(base) / "decrypted" / "PCSB00098" / "texturas" / "pixel_perfeito"
    return p if p.is_dir() and any(p.glob("*.png")) else None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--versao", default=versao_padrao())
    ap.add_argument("--com-zip-texturas", action="store_true")
    ap.add_argument("--sem-nativ", action="store_true", help="ZIP do Windows sem o Project Nativ (o Easy Setup do RecompLauncher precisa dele la dentro)")
    ap.add_argument("--com-android", action="store_true")
    ap.add_argument("--unificado", action="store_true", help="inclui Windows, Android APK, vita3k_pack.zip e pixel_perfeito_pack.zip")
    ap.add_argument("--pixel-perfeito", type=Path, help="pasta pixel_perfeito ou ZIP pronto")
    a = ap.parse_args()
    if a.unificado:
        a.com_zip_texturas = True
        a.com_android = True

    out_dir = PORT / "_build" / "release" / f"v{a.versao}"
    out_dir.mkdir(parents=True, exist_ok=True)

    win_zip = out_dir / f"Disgaea3-Port-Windows-v{a.versao}.zip"
    n_arqs = cria_zip_windows(win_zip, None if a.sem_nativ else nativ_oficial())
    print(f"Windows ZIP: {win_zip} ({n_arqs} arquivos, {win_zip.stat().st_size / (1024 * 1024):.1f} MB)")

    itens = [(win_zip.name, win_zip)]

    if a.com_android:
        apk_src = PORT / "dist" / "Disgaea3-Android-arm64.apk"
        if not apk_src.is_file():
            raise SystemExit(f"APK nao encontrado em {apk_src}. Rode: python android/construir_apk.py")
        apk_dst = out_dir / apk_src.name
        link_ou_copia(apk_src, apk_dst)
        itens.append((apk_dst.name, apk_dst))
        print(f"Android APK: {apk_dst} ({apk_dst.stat().st_size / (1024 * 1024):.1f} MB)")

    if a.com_zip_texturas:
        v3k_src = next((p for p in (PORT / "vita3k_pack.zip", PORT.parent / "vita3k_pack.zip") if p.is_file()), None)
        if v3k_src:
            v3k_dst = out_dir / "vita3k_pack.zip"
            link_ou_copia(v3k_src, v3k_dst)
            itens.append(("vita3k_pack.zip", v3k_dst))
            print(f"Vita3K ZIP: {v3k_dst} ({v3k_dst.stat().st_size / (1024 * 1024):.1f} MB)")

        pp_dst = out_dir / "pixel_perfeito_pack.zip"
        pp_src = a.pixel_perfeito or next((p for p in (PORT / "pixel_perfeito_pack.zip", PORT.parent / "pixel_perfeito_pack.zip") if p.is_file()), None)
        if pp_src and pp_src.is_file():
            link_ou_copia(pp_src, pp_dst)
            itens.append(("pixel_perfeito_pack.zip", pp_dst))
            print(f"Pixel perfeito ZIP: {pp_dst} ({pp_dst.stat().st_size / (1024 * 1024):.1f} MB)")
        else:
            pp_dir = pp_src if (pp_src and pp_src.is_dir()) else _pasta_pixel_perfeito_padrao()
            if pp_dir:
                import vita3k_pack
                vita3k_pack.empacotar_pixel_perfeito_zip(pp_dir, pp_dst)
                itens.append(("pixel_perfeito_pack.zip", pp_dst))

    exe_src = PORT / "Disgaea3Launcher.exe"
    if exe_src.is_file():
        exe_dst = out_dir / "Disgaea3Launcher.exe"
        link_ou_copia(exe_src, exe_dst)
        itens.append(("Disgaea3Launcher.exe", exe_dst))

    sums_path = out_dir / "SHA256SUMS.txt"
    sums_txt = "\n".join(f"{sha256_arquivo(p)}  {nome}" for nome, p in itens) + "\n"
    sums_path.write_text(sums_txt, encoding="utf-8")

    md_path = out_dir / "release_body.md"
    shutil.copyfile(PORT / "docs" / "notas" / f"{a.versao}.md", md_path)
    print(f"Release pronta em: {out_dir}")


if __name__ == "__main__":
    main()
