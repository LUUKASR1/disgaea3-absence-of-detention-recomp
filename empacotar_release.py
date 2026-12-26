#!/usr/bin/env python3
"""Empacota a release do Windows do Disgaea 3 Port (zip, launcher, SHA256SUMS.txt e release_body.md).

O texto vem de docs/notas/<versao>.md. O APK tem release propria (android/construir_apk.py). O vita3k_pack.zip
so entra com --com-zip-texturas: o da v1.0.4 serve em todas as versoes.

Uso:
  python empacotar_release.py [--versao 1.0.4] [--com-zip-texturas]
"""
import argparse
import hashlib
import os
import re
import shutil
import zipfile
from pathlib import Path

PORT = Path(__file__).resolve().parent

EXCLUIR_DIR = {
    ".git", "android", "_build", "_diag", "dist", "saves_backup",
    "__pycache__", "texturas_vita3k", "_obra", "ferramentas/python",
}
EXCLUIR_ARQ = {
    "launcher_config.json", "vita3k_pack.zip", "Disgaea3-Vita3K-HD-Pack.zip",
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


def cria_zip_windows(destino: Path):
    tmp = destino.with_suffix(".tmp")
    arqs = sorted(p for p in PORT.rglob("*") if p.is_file() and deve_incluir(p))
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in arqs:
            z.write(p, f"port/{p.relative_to(PORT).as_posix()}")
    os.replace(tmp, destino)
    return len(arqs)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--versao", default=versao_padrao())
    ap.add_argument("--com-zip-texturas", action="store_true")
    a = ap.parse_args()

    out_dir = PORT / "_build" / "release" / f"v{a.versao}"
    out_dir.mkdir(parents=True, exist_ok=True)

    win_zip = out_dir / f"Disgaea3-Port-Windows-v{a.versao}.zip"
    n_arqs = cria_zip_windows(win_zip)
    print(f"Windows ZIP: {win_zip} ({n_arqs} arquivos, {win_zip.stat().st_size / (1024 * 1024):.1f} MB)")

    itens = [(win_zip.name, win_zip)]

    v3k_src = PORT / "vita3k_pack.zip"
    if a.com_zip_texturas and v3k_src.is_file():
        v3k_dst = out_dir / "vita3k_pack.zip"
        link_ou_copia(v3k_src, v3k_dst)
        itens.append(("vita3k_pack.zip", v3k_dst))
        print(f"Vita3K ZIP: {v3k_dst} ({v3k_dst.stat().st_size / (1024 * 1024):.1f} MB)")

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
