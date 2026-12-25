#!/usr/bin/env python3
"""Empacota a release completa do Disgaea 3 Port (Windows, Android APK, pack Vita3K, SHA256SUMS.txt e release_body.md).

Uso:
  python empacotar_release.py [--versao 1.0.4] [--sem-zip-texturas]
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


def versao_android():
    import json
    nov = json.loads((PORT / "android" / "novidades.json").read_text(encoding="utf-8"))
    return nov["versoes"][0]["versao"]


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


def gera_release_md(versao, ver_android, itens):
    tams = {nome: f"{path.stat().st_size / (1024 * 1024):.1f} MB" for nome, path in itens}
    hashes = {nome: sha256_arquivo(path) for nome, path in itens}
    linhas_dl = []
    descs = {
        f"Disgaea3-Port-Windows-v{versao}.zip": (
            "Port completo para Windows (`port/`): `Disgaea3Launcher.exe`, scripts, packs, tradução PT-BR, assets, docs e Real-ESRGAN. **Não inclui dump do jogo, Project Nativ nem `ferramentas/python`.**"
        ),
        "vita3k_pack.zip": (
            "Pack opcional de texturas HD do Vita3K (3.348 PNGs únicos + `index.bin` + `map.txt`). Funciona **no Windows e no Android**."
        ),
        "Disgaea3-Android-arm64.apk": (
            f"APK nativo ARM64 para Android (v{ver_android}), sem arquivos do jogo; aceita também o `vita3k_pack.zip` direto no instalador."
        ),
        "Disgaea3Launcher.exe": (
            f"Launcher avulso para Windows (`v{versao}.0`)."
        ),
        "SHA256SUMS.txt": (
            "Checksums SHA-256 dos arquivos desta release."
        ),
    }
    for nome, _ in itens:
        linhas_dl.append(f"| **{nome}** | {tams[nome]} | {descs.get(nome, '')} |")
    linhas_dl.append(f"| **SHA256SUMS.txt** | — | {descs['SHA256SUMS.txt']} |")
    tabela = "\n".join(linhas_dl)
    sums = "\n".join(f"{hashes[nome]}  {nome}" for nome, _ in itens)

    return f"""# Disgaea 3: Absence of Detention — Native Port v{versao}

**Windows x64 & Android ARM64** · PS Vita **PCSB00098 1.01** (pastas, **ISO/ZIP/VPK** ou atualização **.pkg**) · **60 fps** · **Tradução PT-BR** · **Texturas HD (Vita3K / PS3)** e **Pixel perfeito**.

![Banner](https://raw.githubusercontent.com/LUUKASR1/disgaea3-absence-of-detention-recomp/main/docs/images/banner.png)

## 🇧🇷 Instalação rápida

### 🖥️ Windows
1. Extraia `Disgaea3-Port-Windows-v{versao}.zip` (pasta `port/`) e o `ProjectNativ-v0.1.6-windows.zip` lado a lado.
2. Coloque seu dump do Vita (`PCSB00098` + `PCSB00098_patch`, ou ISO/ZIP/VPK) e o `PSVUPDAT.PUP` ao lado da pasta `port/`.
3. *(Opcional, texturas HD)* Deixe o `vita3k_pack.zip` dentro ou ao lado da pasta `port/` — ou importe depois em **Importar pack (.zip)** na aba *Gráficos* do launcher.
4. Execute **`Preparar Disgaea 3.bat`** (ele instala o firmware, compila o jogo, gera a tradução PT-BR e instala o pack de texturas automaticamente) e abra **`Disgaea3Launcher.exe`**.

### 📱 Android
1. Instale o **`Disgaea3-Android-arm64.apk`** (v{ver_android}).
2. Em **Dados do jogo**, escolha sua ISO/ZIP/VPK (ou pasta) do Vita + `PSVUPDAT.PUP` e toque em **MONTAR O JOGO**.
3. *(Opcional, texturas HD)* Ainda em **Dados do jogo**, toque em **Escolher ISO, ZIP ou VPK** e selecione o mesmo **`vita3k_pack.zip`** — o app instala as 3.348 texturas em `texturas/vita3k/` preservando a fonte PT-BR.

---

## 🇺🇸 Quick install

- **Windows:** Extract `Disgaea3-Port-Windows-v{versao}.zip` beside `ProjectNativ-v0.1.6-windows`, place your Vita dump (`PCSB00098` 1.01 or ISO/ZIP/VPK), `PSVUPDAT.PUP` and optionally `vita3k_pack.zip` beside (or inside) `port/`, run **`Preparar Disgaea 3.bat`**, then launch **`Disgaea3Launcher.exe`** (you can also import `vita3k_pack.zip` anytime via **Import pack (.zip)** in *Graphics*).
- **Android:** Install **`Disgaea3-Android-arm64.apk`**, select your Vita ISO/ZIP/VPK + `PSVUPDAT.PUP` in **Game data**, tap **BUILD GAME**, and optionally select **`vita3k_pack.zip`** in **Choose ISO, ZIP or VPK** to install the 3,348 HD textures.

---

## 📦 Downloads

| File / Arquivo | Size | Description / Descrição |
|---|---:|---|
{tabela}

## 🔐 SHA-256

```text
{sums}
```
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--versao", default=versao_padrao())
    ap.add_argument("--sem-zip-texturas", action="store_true")
    a = ap.parse_args()

    out_dir = PORT / "_build" / "release" / f"v{a.versao}"
    out_dir.mkdir(parents=True, exist_ok=True)

    win_zip = out_dir / f"Disgaea3-Port-Windows-v{a.versao}.zip"
    n_arqs = cria_zip_windows(win_zip)
    print(f"Windows ZIP: {win_zip} ({n_arqs} arquivos, {win_zip.stat().st_size / (1024 * 1024):.1f} MB)")

    itens = [(win_zip.name, win_zip)]

    v3k_src = PORT / "vita3k_pack.zip"
    if not a.sem_zip_texturas and v3k_src.is_file():
        v3k_dst = out_dir / "vita3k_pack.zip"
        link_ou_copia(v3k_src, v3k_dst)
        itens.append(("vita3k_pack.zip", v3k_dst))
        print(f"Vita3K ZIP: {v3k_dst} ({v3k_dst.stat().st_size / (1024 * 1024):.1f} MB)")

    apk_src = PORT / "dist" / "Disgaea3-Android-arm64.apk"
    if apk_src.is_file():
        apk_dst = out_dir / "Disgaea3-Android-arm64.apk"
        link_ou_copia(apk_src, apk_dst)
        itens.append(("Disgaea3-Android-arm64.apk", apk_dst))
        print(f"Android APK: {apk_dst} ({apk_dst.stat().st_size / (1024 * 1024):.1f} MB)")

    exe_src = PORT / "Disgaea3Launcher.exe"
    if exe_src.is_file():
        exe_dst = out_dir / "Disgaea3Launcher.exe"
        link_ou_copia(exe_src, exe_dst)
        itens.append(("Disgaea3Launcher.exe", exe_dst))

    sums_path = out_dir / "SHA256SUMS.txt"
    sums_txt = "\n".join(f"{sha256_arquivo(p)}  {nome}" for nome, p in itens) + "\n"
    sums_path.write_text(sums_txt, encoding="utf-8")

    md_path = out_dir / "release_body.md"
    md_path.write_text(gera_release_md(a.versao, versao_android(), itens), encoding="utf-8")
    print(f"Release pronta em: {out_dir}")


if __name__ == "__main__":
    main()
