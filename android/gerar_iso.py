#!/usr/bin/env python3
"""Junta os dados do seu Disgaea 3 (e as texturas HD deste PC) em uma ISO para o launcher do Android instalar.

Copie a ISO para o aparelho (cartao SD, pasta Download, rede...) e, no app: Dados do jogo > Escolher arquivos.
A ISO contem o seu jogo: e para uso pessoal, nao distribua.

Vao junto o programa do jogo (eboot.bin e sce_module da atualizacao 1.01), que o app converte no aparelho, e o PSVUPDAT.PUP, se estiver
ao lado da pasta port (ou em --firmware).

uso: python android/gerar_iso.py [--sem-texturas] [--titulo PCSE00022] [--firmware PSVUPDAT.PUP] [--saida dist/Disgaea3-Android-dados.iso]
"""
import argparse, os, shutil, struct, sys, time

AQUI = os.path.dirname(os.path.abspath(__file__)); PORT = os.path.dirname(AQUI); TITULOS = ("PCSB00098", "PCSE00022")   # a europeia e a americana
S = 2048


class No:
    def __init__(self, nome, pai=None, arq=None):
        self.nome, self.pai, self.arq, self.filhos = nome, pai, arq, []; self.tam = os.path.getsize(arq) if arq else 0; self.setor = 0; self.dirs = {}


def poe(raiz, rel, arq):
    n = raiz; *ps, f = rel.split("/")
    for p in ps:
        prox = next((x for x in n.filhos if x.nome == p and not x.arq), None)
        if not prox: prox = No(p, n); n.filhos.append(prox)
        n = prox
    n.filhos.append(No(f, n, arq))


def monta(lib, texturas, firmware=None):
    raiz = No(""); raiz.pai = raiz
    def pasta(local, rel, filtro=lambda f: True):
        for d, ds, fs in os.walk(local):
            ds.sort()
            for f in sorted(fs):
                if filtro(f): poe(raiz, rel + "/" + os.path.relpath(os.path.join(d, f), local).replace(os.sep, "/"), os.path.join(d, f))
    app0 = os.path.join(lib, "app0")
    if not os.path.isfile(os.path.join(app0, "Data", "START.dat")): sys.exit(f"Falta {app0}: rode Preparar Disgaea 3.bat")
    pasta(os.path.join(app0, "Data"), "app0/Data")
    for f in ("param.sfo", "icon0.png", "pic0.png"):
        if os.path.isfile(os.path.join(app0, "sce_sys", f)): poe(raiz, "app0/sce_sys/" + f, os.path.join(app0, "sce_sys", f))
    pasta(os.path.join(app0, "sce_sys", "trophy"), "app0/sce_sys/trophy")
    if not os.path.isfile(os.path.join(app0, "eboot.bin")): sys.exit("Falta o eboot.bin na biblioteca: rode Preparar Disgaea 3.bat")
    poe(raiz, "app0/eboot.bin", os.path.join(app0, "eboot.bin")); pasta(os.path.join(app0, "sce_module"), "app0/sce_module", lambda f: f.endswith(".suprx"))
    if firmware: poe(raiz, "PSVUPDAT.PUP", firmware)
    if texturas:
        for t in ("hd", "pixel_perfeito"): pasta(os.path.join(lib, "texturas", t), "texturas/" + t, lambda f: f.endswith(".png"))
        pasta(os.path.join(lib, "texturas", "vita3k"), "texturas/vita3k", lambda f: f.endswith(".png") or f in ("index.bin", "map.txt"))
    return raiz


def nomes(pasta, joliet):
    """Os filhos na ordem do ISO 9660, com o nome gravado: UCS-2 no Joliet; maiusculas, curto e unico no indice basico."""
    r, vistos = [], set()
    for f in pasta.filhos:
        if joliet: b = f.nome.encode("utf-16-be"); assert len(f.nome) <= 64, f.nome
        else:
            base, _, ext = f.nome.partition(".") if f.arq else (f.nome, "", ""); lim = lambda t, n: "".join(c if c.isascii() and c.isalnum() else "_" for c in t.upper())[:n]
            a, e, i = lim(base, 24), lim(ext, 3), 0; b = a
            while (b, e) in vistos: i += 1; b = f"{a[:20]}{i:04d}"
            vistos.add((b, e)); b = (f"{b}.{e};1" if f.arq else b).encode()
        r.append((b, f))
    return sorted(r, key=lambda x: x[0])


def dois(n): return struct.pack("<I", n) + struct.pack(">I", n)
def dois16(n): return struct.pack("<H", n) + struct.pack(">H", n)


def registro(nome, setor, tam, pasta, t):
    n = 33 + len(nome) + (len(nome) + 1) % 2
    return (bytes([n, 0]) + dois(setor) + dois(tam) + bytes([t.tm_year - 1900, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, 0, 2 if pasta else 0, 0, 0]) + dois16(1) + bytes([len(nome)]) + nome).ljust(n, b"\0")


def setores(regs):
    out = bytearray()   # um registro nunca atravessa dois setores
    for r in regs:
        if len(out) % S + len(r) > S: out.extend(b"\0" * (S - len(out) % S))
        out.extend(r)
    return bytes(out).ljust((len(out) + S - 1) // S * S, b"\0")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sem-texturas", action="store_true"); p.add_argument("--saida", default=os.path.join(PORT, "dist", "Disgaea3-Android-dados.iso"))
    p.add_argument("--biblioteca", default=os.path.join(os.environ.get("ATIV_DUMP") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "ProjectNativ", "Nativ", "library"), "decrypted"), help="a pasta decrypted do Nativ, ou a do titulo dentro dela")
    p.add_argument("--titulo", choices=TITULOS, help="sem isto: a que estiver preparada neste PC (a europeia, se forem as duas)")
    p.add_argument("--firmware", default=os.path.join(os.path.dirname(PORT), "PSVUPDAT.PUP")); x = p.parse_args()
    if not os.path.isdir(os.path.join(x.biblioteca, "app0")): x.biblioteca = os.path.join(x.biblioteca, x.titulo or next((t for t in TITULOS if os.path.isfile(os.path.join(x.biblioteca, t, "app0", "eboot.bin"))), TITULOS[0]))
    print("Jogo:", x.biblioteca); fw = x.firmware if os.path.isfile(x.firmware) else None
    if not fw: print("Sem PSVUPDAT.PUP: escolha-o a parte, no app")
    raiz = monta(x.biblioteca, not x.sem_texturas, fw); agora = time.localtime(); pastas = [raiz]
    for d in pastas: pastas.extend(f for f in d.filhos if not f.arq)   # em largura: a ordem da tabela de caminhos
    arqs = [f for d in pastas for f in d.filhos if f.arq]; total = sum(f.tam for f in arqs)
    if any(f.tam >= 1 << 32 for f in arqs): sys.exit("arquivo com 4 GB ou mais: nao cabe em ISO 9660")
    os.makedirs(os.path.dirname(os.path.abspath(x.saida)), exist_ok=True)
    if shutil.disk_usage(os.path.dirname(os.path.abspath(x.saida))).free < total + (64 << 20): sys.exit(f"Falta espaco: a ISO tera {total / 1e9:.1f} GB")

    # 16: indice basico, 17: Joliet, 18: fim; depois, para cada um, as tabelas de caminhos (L e M) e as pastas; por fim os arquivos
    prox = 19; planos = []
    for j in (False, True):
        num = {id(d): i + 1 for i, d in enumerate(pastas)}; filhos = {id(d): nomes(d, j) for d in pastas}; meu = {id(f): b for d in pastas for b, f in filhos[id(d)]}; caminhos = []
        for d in pastas: caminhos.append((b"\0" if d is raiz else meu[id(d)], d, num[id(d.pai)]))
        tam_t = sum(8 + len(n) + len(n) % 2 for n, _, _ in caminhos); nt = (tam_t + S - 1) // S; tl = prox; tm = prox + nt; prox += 2 * nt
        for d in pastas:
            tam = len(setores([registro(b"\0", 0, 0, True, agora), registro(b"\1", 0, 0, True, agora)] + [registro(b, 0, 0, not f.arq, agora) for b, f in filhos[id(d)]]))
            d.dirs[j] = (prox, tam); prox += tam // S
        planos.append((j, filhos, caminhos, tam_t, tl, tm))
    for f in arqs: f.setor = prox; prox += (f.tam + S - 1) // S
    fim = prox

    def descritor(j, tam_t, tl, tm):
        def tx(s, n): return s.encode("utf-16-be").ljust(n, b"\0")[:n] if j else s.encode().ljust(n)[:n]
        data = time.strftime("%Y%m%d%H%M%S00", agora).encode() + b"\0"; vazia = b"0" * 16 + b"\0"
        v = bytes([2 if j else 1]) + b"CD001\1\0" + tx("", 32) + tx("DISGAEA3", 32) + bytes(8) + dois(fim) + (b"%/E" if j else b"").ljust(32, b"\0") + dois16(1) * 2 + dois16(S) + dois(tam_t)
        v += struct.pack("<II", tl, 0) + struct.pack(">II", tm, 0) + registro(b"\0", *raiz.dirs[j], True, agora) + tx("", 128 * 4) + tx("", 37 * 3) + data + data + vazia + vazia + b"\1\0"
        return v.ljust(S, b"\0")
    parcial = x.saida + ".parte"; feito, ult = 0, 0
    with open(parcial, "wb") as o:
        o.write(bytes(16 * S))
        for j, _, _, tt, tl, tm in planos: o.write(descritor(j, tt, tl, tm))
        o.write((b"\xffCD001\1").ljust(S, b"\0"))
        for j, filhos, caminhos, tt, tl, tm in planos:
            for ordem in "<>": o.write(b"".join(bytes([len(n), 0]) + struct.pack(ordem + "IH", d.dirs[j][0], pai) + n + b"\0" * (len(n) % 2) for n, d, pai in caminhos).ljust((tt + S - 1) // S * S, b"\0"))
            for d in pastas:
                assert o.tell() == d.dirs[j][0] * S
                o.write(setores([registro(b"\0", *d.dirs[j], True, agora), registro(b"\1", *d.pai.dirs[j], True, agora)] + [registro(b, *((f.setor, f.tam) if f.arq else f.dirs[j]), not f.arq, agora) for b, f in filhos[id(d)]]))
        for f in arqs:
            assert o.tell() == f.setor * S
            with open(f.arq, "rb") as i: shutil.copyfileobj(i, o, 1 << 22)
            if o.tell() != f.setor * S + f.tam: sys.exit(f"{f.arq} mudou durante a copia")
            o.write(bytes(-f.tam % S)); feito += f.tam
            if feito - ult > 256 << 20: ult = feito; print(f"  {feito * 100 // total}%", flush=True)
    os.replace(parcial, x.saida); print(f"ISO: {x.saida} ({os.path.getsize(x.saida) / 1e9:.2f} GB, {len(arqs)} arquivos)")


if __name__ == "__main__": main()
