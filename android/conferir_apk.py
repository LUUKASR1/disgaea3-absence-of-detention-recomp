#!/usr/bin/env python3
"""Confere que o APK nao leva nada do jogo: procura nele trechos do executavel, dos modulos, dos dados e dos textos da copia deste PC.

Os programas de terceiros (clang, LLVM, Python, SDL...) so sao comparados com os do kit: tem de ser os mesmos, byte a byte. Todo o resto
do APK (e de dentro do ferramentas.zip) e lido descomprimido e procurado: de cada arquivo do jogo saem amostras de 48 bytes, uma a cada
48; basta uma aparecer para reprovar (sequencias como um alfabeto ou uma tabela de caracteres nao contam). Os textos originais em
ingles sao procurados tambem por inteiro.

uso: python android/conferir_apk.py [apk]
"""
import hashlib, io, json, os, sys, zipfile
AQUI = os.path.dirname(os.path.abspath(__file__)); PORT = os.path.dirname(AQUI); sys.path[:0] = [PORT, AQUI]
N, PASSO = 48, 48


def dentro(caminho):
    r = []
    with zipfile.ZipFile(caminho) as z:
        for i in z.infolist():
            b = z.read(i)
            if i.filename.endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(b)) as y: r += [(i.filename + "!" + j.filename, y.read(j)) for j in y.infolist()]
            else: r.append((i.filename, b))
    return r


def progressao(a):   # 1, 2, 3... em 1, 2 ou 4 bytes: indices, alfabetos, tabelas de caracteres
    for n in (1, 2, 4):
        for ordem in ("little", "big"):
            for ini in range(n):
                v = [int.from_bytes(a[i:i + n], ordem) for i in range(ini, len(a) - n + 1, n)]; d = [y - x for x, y in zip(v, v[1:])]
                if max(map(d.count, set(d))) >= 0.7 * len(d): return True
    return False


def amostras(b, s, nome):
    for i in range(0, len(b) - N, PASSO):
        a = b[i:i + N]
        if len(set(a)) >= 12: s.setdefault(a, nome)


def do_jogo(lib, s, traduzir):
    for p in ("elf", "recomp"):
        for f in os.listdir(os.path.join(lib, p)) if os.path.isdir(os.path.join(lib, p)) else ():
            if f.endswith((".elf", ".img")): amostras(open(os.path.join(lib, p, f), "rb").read(), s, f)
    d = open(os.path.join(lib, "app0", "Data", "START.dat"), "rb").read(); amostras(d, s, "START.dat"); ent = {n: d[o:o + t] for n, o, t, _ in traduzir.nispack_read(d)[1]}
    for n, b in ent.items():
        if n.endswith(".lzs"):
            try: amostras(traduzir.lzs_read(b), s, "START.dat/" + n)
            except Exception: pass
    for f in ("icon0.png", "pic0.png", "param.sfo"):
        p = os.path.join(lib, "app0", "sce_sys", f)
        if os.path.isfile(p): amostras(open(p, "rb").read(), s, f)


def main():
    apk = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PORT, "dist", "Disgaea3-Android-arm64.apk")
    lib = os.path.join(os.environ.get("ATIV_DUMP") or os.path.join(os.environ["LOCALAPPDATA"], "ProjectNativ", "Nativ", "library"), "decrypted"); s = {}; import traduzir
    libs = [os.path.join(lib, t) for t in ("PCSB00098", "PCSE00022") if os.path.isfile(os.path.join(lib, t, "app0", "Data", "START.dat"))]
    if not libs: sys.exit("nenhuma copia do jogo preparada neste PC para comparar")
    for x in libs: do_jogo(x, s, traduzir)
    M = json.load(open(traduzir.MAPAS, encoding="utf-8")); textos = {k.encode() for k in list(M["talk"]) + list(M["program"]) if len(k) >= 24}
    kit = os.environ.get("DISGAEA3_ANDROID_KIT") or r"C:\Android\disgaea3-kit"; terceiros = set()
    for base in ("aparelho/pacotes", "aparelho/python", "sdl/aar", "ndk"):
        for p, _, fs in os.walk(os.path.join(kit, base)):
            if base == "ndk" and "sysroot" not in p and "lib" + os.sep + "clang" not in p: continue
            for f in fs:
                if base != "ndk" or f.endswith((".h", ".o", ".so", ".a")) and ("include" in p or os.sep + "29" in p or f.startswith("libclang_rt.builtins-aarch64")): terceiros.add(hashlib.sha256(open(os.path.join(p, f), "rb").read()).digest())
    import construir_apk; nativ = construir_apk.acha_nativ(); terceiros.add(hashlib.sha256(open(os.path.join(nativ, "decrypt", "nidmap.tsv"), "rb").read()).digest())   # os nomes publicos do VitaSDK
    ruins, arqs = [], dentro(apk); total = iguais = 0; chaves = set(s)
    for nome, b in arqs:
        total += len(b)
        if hashlib.sha256(b).digest() in terceiros: iguais += 1; continue
        achou = {b[i:i + N] for i in range(len(b) - N)} & chaves
        achou = {a for a in achou if not progressao(a)}
        if achou: ruins.append((nome, len(achou), sorted({s[a] for a in achou})[:4], next(iter(achou))))
        if nome.endswith((".json", ".txt", ".py", ".dex", ".toml")):
            if nome.endswith("traducao.json"):   # aqui conta a fala inteira: um nome proprio dentro de uma fala traduzida nao e texto original
                t = [k for k in textos if b'"' + k + b'"' in b]
            else: t = [k for k in textos if k in b]
            if t: ruins.append((nome, len(t), ["texto original"], t[0]))
    print(f"{len(arqs)} arquivos, {total / 1e6:.0f} MB, {iguais} de terceiros identicos aos do kit; {len(s)} amostras de {' e '.join(map(os.path.basename, libs))} e {len(textos)} textos do jogo")
    for r in ruins: print("  ACHADO", r)
    print("REPROVADO" if ruins else "LIMPO: nada do jogo no APK"); return 1 if ruins else 0


if __name__ == "__main__": sys.exit(main())
