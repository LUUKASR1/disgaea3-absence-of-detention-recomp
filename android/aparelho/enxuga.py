#!/usr/bin/env python3
"""Deixa o C gerado pelo Nativ leve de compilar, sem mudar o que ele faz (o clang levava minutos e mais de 1 GB por arquivo).

O conversor traduz um "tbb/tbh" (o switch do ARM) como um salto que pode cair em qualquer instrucao da funcao: um switch com um caso
por instrucao, que impede o compilador de juntar qualquer coisa. Mas a tabela do tbb/tbh esta no proprio programa (a imagem .img):
aqui cada um desses saltos passa a listar so os destinos da sua tabela. Os outros saltos calculados continuam como estavam, e um
destino fora da lista segue pelo mesmo caminho de antes (o "default" do conversor).

uso: python enxuga.py <pasta recomp> <saida>
"""
import bisect, glob, os, re, struct, sys

TABELA = re.compile(r"\{ uint32_t t = 0x([0-9a-f]+)u \+ 2 \* RD(8|16)\(0x([0-9a-f]+)u \+ (?:2 \* )?[^;{}]*?\); JUMP\(t\); \}")


class Memoria:
    """A imagem do programa (mkimage.py do Nativ: "VRIM", blocos de endereco, tamanho e bytes)."""
    def __init__(self, caminho):
        b = open(caminho, "rb").read(); assert b[:4] == b"VRIM", caminho
        n, p, self.blocos = struct.unpack_from("<I", b, 4)[0], 8, []
        for _ in range(n):
            ini, tam, tem = struct.unpack_from("<III", b, p); p += 12
            if tem: self.blocos.append((ini, b[p:p + tam])); p += tam
        self.blocos.sort(key=lambda x: x[0]); self.inis = [x[0] for x in self.blocos]

    def le(self, a, n):
        i = bisect.bisect_right(self.inis, a) - 1
        if i < 0: return None
        ini, b = self.blocos[i]; r = b[a - ini:a - ini + n]
        return int.from_bytes(r, "little") if len(r) == n else None


def destinos(mem, tab, tam, rotulos):
    """Os destinos possiveis da tabela. Ela acaba, no maximo, no primeiro codigo para onde aponta (os destinos ficam todos depois
    dela); ler alem do fim so acrescenta casos que nunca acontecem."""
    alvos, limite, a = set(), None, tab
    while limite is None or a < limite:
        v = mem.le(a, tam)
        if v is None or a - tab > 0x20000: return None   # tabela fora da imagem: fica como estava
        t = tab + 2 * v
        if t in rotulos:
            alvos.add(t)
            if t > tab: limite = t if limite is None else min(limite, t)
        a += tam
    return sorted(alvos)


def funcao(linhas, mem, conta):
    """linhas: uma funcao inteira, de "void fn_..." ate a chave que fecha"""
    try: j = linhas.index("jump:")
    except ValueError: return linhas
    fim = next((k for k in range(j + 2, len(linhas)) if linhas[k].startswith("\tdefault:")), None)
    if fim is None or not linhas[j + 1].startswith("\tswitch ("): return linhas
    rotulos = {int(l[2:10], 16) for l in linhas[:j] if l.startswith("L_")}; outros, novas = 0, []
    for l in linhas[:j]:
        if "JUMP(" in l:
            m = TABELA.search(l); alvos = None
            if m and l.count("JUMP(") == 1 and m[1] == m[3]: alvos = destinos(mem, int(m[1], 16), int(m[2]) // 8, rotulos)
            if alvos:
                casos = " ".join(f"case 0x{t:x}u: goto L_{t:08x};" for t in alvos)
                l = l.replace("JUMP(t);", f"c->r[15] = t; switch (t) {{ {casos} }} goto jump;"); conta["tabelas"] += 1; conta["destinos"] += len(alvos)
            else: outros += 1; conta["outros"] += 1
        novas.append(l)
    if outros: return novas + linhas[j:]
    conta["funcoes"] += 1; return novas + linhas[j:j + 2] + linhas[fim:]


def texto(t, mem, conta):
    out, atual = [], None
    for l in t.split("\n"):
        if atual is None:
            if re.match(r"(?:static )?void fn_\w+\(Cpu \*c\) \{$", l): atual = [l]
            else: out.append(l)
        else:
            atual.append(l)
            if l == "}": out += funcao(atual, mem, conta); atual = None
    assert atual is None, "funcao sem fim"
    return "\n".join(out)


def pedacos(t, alvo):
    """O arquivo em pedacos de uns "alvo" bytes, cada um compilavel sozinho: corta so onde comecam as macros de uma funcao."""
    partes = re.split(r"(?m)^(?=#define RSO )", t); cab, r, atual = partes[0], [], ""
    for b in partes[1:]:
        if atual and len(atual) + len(b) > alvo: r.append(cab + atual); atual = ""
        atual += b
    corpo_cab = re.search(r"(?m)^(?:static )?void fn_", cab)   # funcoes antes da primeira macro: so no primeiro pedaco
    if corpo_cab:
        so_cab = cab[:corpo_cab.start()]; r = [cab] + [so_cab + x[len(cab):] for x in r] + ([so_cab + atual] if atual else [])
    elif atual or not r: r.append(cab + atual)
    return r


def nova_conta(): return {"tabelas": 0, "destinos": 0, "outros": 0, "funcoes": 0}


def main():
    ent, sai = sys.argv[1:3]; os.makedirs(sai, exist_ok=True); conta = nova_conta()
    for img in sorted(glob.glob(os.path.join(glob.escape(ent), "*.img"))):
        n = os.path.splitext(os.path.basename(img))[0]; base = "game" if n == "game" else "mod_" + n; mem = Memoria(img)
        for f in sorted(glob.glob(os.path.join(glob.escape(ent), base + "_part*.c"))):
            with open(f, encoding="utf-8") as i, open(os.path.join(sai, os.path.basename(f)), "w", encoding="utf-8", newline="\n") as o: o.write(texto(i.read(), mem, conta))
    print(conta)


if __name__ == "__main__": main()
