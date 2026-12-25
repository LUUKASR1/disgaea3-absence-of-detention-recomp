#!/usr/bin/env python3
"""Baixa para o kit as ferramentas que rodam no Android: clang, lld, capstone e pycryptodome (Termux) e o Python (python.org).

Sao programas livres ja compilados para Android; o construir_apk.py os poe no APK, para o aparelho montar o jogo sozinho.
Cada pacote e conferido pelo SHA-256 da lista do repositorio, e o Python pelo SHA-256 anotado aqui. Cerca de 95 MB.

uso: python android/baixar_ferramentas.py [--kit C:\\Android\\disgaea3-kit]
"""
import argparse, concurrent.futures, hashlib, io, lzma, os, sys, tarfile, urllib.request

TERMUX = "https://packages.termux.dev/apt/termux-main/"
PACOTES = "clang lld libllvm libcompiler-rt capstone python-pycryptodomex libc++ libffi libiconv libandroid-glob libxml2 liblzma ncurses zlib zstd".split()
PYTHON, PYTHON_SHA = "3.14.11", "7d4ee7897a964d7045a4f0938d19491583a5e747165d69ad25dfa038189e8ab4"


def pega(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "curl/8"}), timeout=120) as r: return r.read()


def baixa(u, sha, destino):
    if os.path.isfile(destino):
        with open(destino, "rb") as f: b = f.read()
        if hashlib.sha256(b).hexdigest() == sha: return b
    b = pega(u)
    if hashlib.sha256(b).hexdigest() != sha: raise SystemExit(f"{u}: o SHA-256 nao confere")
    with open(destino, "wb") as f: f.write(b)
    return b


def extrai(deb, dst):
    """So os arquivos de verdade: os links do pacote nao servem no Windows, e o construir_apk.py escolhe cada arquivo pelo nome."""
    p = 8   # .deb: um "ar" com control.tar e data.tar
    while p < len(deb):
        nome, n = deb[p:p + 16].decode().strip().rstrip("/"), int(deb[p + 48:p + 58]); corpo = deb[p + 60:p + 60 + n]; p += 60 + n + (n & 1)
        if not nome.startswith("data.tar"): continue
        with tarfile.open(fileobj=io.BytesIO(lzma.decompress(corpo))) as z:
            for m in z:
                if not m.isfile(): continue
                r = m.name.lstrip("./").removeprefix("data/data/com.termux/files/usr/")
                if ".." in r.split("/") or ":" in r: raise SystemExit(f"nome estranho no pacote: {m.name}")
                q = os.path.join(dst, r); os.makedirs(os.path.dirname(q), exist_ok=True)
                with open(q, "wb") as f: f.write(z.extractfile(m).read())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kit", default=os.environ.get("DISGAEA3_ANDROID_KIT") or r"C:\Android\disgaea3-kit"); x = p.parse_args()
    base = os.path.join(x.kit, "aparelho"); bx = os.path.join(base, "baixados"); os.makedirs(bx, exist_ok=True); lista = {}
    for b in pega(TERMUX + "dists/stable/main/binary-aarch64/Packages").decode().split("\n\n"):
        d = dict(l.split(": ", 1) for l in b.splitlines() if ": " in l and l[0] != " ")
        if "Package" in d: lista[d["Package"]] = d
    def um(n):
        d = lista[n]; dst = os.path.join(base, "pacotes", n); marca = os.path.join(dst, "versao.txt")
        b = baixa(TERMUX + d["Filename"], d["SHA256"], os.path.join(bx, os.path.basename(d["Filename"]).replace(":", "_")))
        if not (os.path.isfile(marca) and open(marca).read() == d["Version"]):
            if os.path.isdir(dst): import shutil; shutil.rmtree(dst)
            extrai(b, dst); open(marca, "w").write(d["Version"])
        return f"{n} {d['Version']}"
    def python():
        n = f"python-{PYTHON}-aarch64-linux-android.tar.gz"; b = baixa(f"https://www.python.org/ftp/python/{PYTHON}/{n}", PYTHON_SHA, os.path.join(bx, n)); dst = os.path.join(base, "python")
        if not os.path.isdir(dst):
            with tarfile.open(fileobj=io.BytesIO(b)) as z: z.extractall(dst, filter="data")
        return "python " + PYTHON
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        for f in [ex.submit(python)] + [ex.submit(um, n) for n in PACOTES]: print(f.result(), flush=True)


if __name__ == "__main__": sys.exit(main())
