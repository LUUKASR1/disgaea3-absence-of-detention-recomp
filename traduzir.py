#!/usr/bin/env python3
"""Gera a copia traduzida de Data/START.dat (PT-BR) sem alterar o dump original.

Le o START.dat descriptografado do dump, troca apenas os arquivos de texto e a fonte
PT-BR, e grava START_pt.dat na biblioteca do Nativ. O runtime escolhe esse arquivo
quando o launcher/F10 estiver em Portugues (Brasil).
"""
import argparse, json, os, re, struct, sys, unicodedata
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MAPAS = AQUI / "traducao" / "mapas.json"
FONTES = AQUI / "traducao" / "fontes"
NOME_START = "START.dat"

TALK_RX = re.compile(rb"\x01((?:[\x20-\x7e\t\n]|[\xc2-\xf4][\x80-\xbf]{1,3})+)\x00\x00\x00")
TOKEN_RX = re.compile(r"%[0-9]*[a-z]")

# O motor Vita converte o texto para CP932 antes de consultar font.ffm. Os acentos usam 32 letras cirilicas que nenhum
# texto do jogo usa e que o motor nao troca por icones (0x8782, por exemplo, vira um R de marca registrada); na fonte
# PT-BR elas apontam para os glifos acentuados. As larguras delas ficam em packs/PCSB00098/hooks.c (d3_acentos): mude juntos.
CARRIERS = "АБВГЕТФХЦЧЩЪЫЬЮЯавгдезиклмнопрсу"
ACENTOS = dict(zip("ÀÁÂÃÇÉÊÍÓÔÕÚÜÑàáâãçéêíóôõúüñ¡¿ªº", CARRIERS))

LAYOUT_TABELAS = {
    "charhelp.dat": [(0, 40, 128), (128, 40, 256), (256, 42, 386)],
    "committee.dat": [(8, 18, 68), (68, 9, 131), (131, 54, 296), (296, 54, 461), (461, 54, 626)],
    "ge.dat": [(0, 14, 90), (90, 55, 604)],
    "WISH.dat": [(12, 31, 108), (108, 63, 336)],
    "ship.dat": [(10, 18, 70), (70, 40, 193), (193, 40, 316), (316, 40, 440)],
    "teacher.dat": [(12, 18, 72), (72, 18, 132), (132, 40, 324), (324, 40, 516), (516, 46, 708)],
}


def fim(msg):
    raise RuntimeError(msg)


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"'),
                 ("\u2014", "-"), ("\u2015", "-"), ("\u2013", "-"), ("\u2026", "..."),
                 ("\u3000", " "), ("\u00a0", " ")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def norm_tab(s):
    return re.sub(r"\s+", " ", re.sub(r"[\u0370-\u03ff]+", "", norm(s))).strip()


def japones(s):
    return any(0x3040 <= ord(c) <= 0x30ff or 0x3400 <= ord(c) <= 0x9fff or 0xff66 <= ord(c) <= 0xff9f for c in s)


def fullwidth(s, tokens=False):
    def c1(c):
        if c in ACENTOS:
            return ACENTOS[c]
        o = ord(c)
        if c == " ":
            return "\u3000"
        if 0x21 <= o <= 0x7e:
            return chr(o + 0xFEE0)
        return c

    if not tokens:
        return "".join(c1(c) for c in s)
    out = []
    pos = 0
    for m in TOKEN_RX.finditer(s):
        out.append("".join(c1(c) for c in s[pos:m.start()]))
        out.append(m.group())
        pos = m.end()
    out.append("".join(c1(c) for c in s[pos:]))
    return "".join(out)


def lzs_read(b):
    if len(b) < 16:
        fim("LZS curto")
    usize, csize, esc = struct.unpack_from("<III", b, 4)
    esc &= 0xff
    out = bytearray()
    p = 16
    end = min(len(b), 4 + csize) if csize else len(b)
    while len(out) < usize and p < end:
        c = b[p]; p += 1
        if c != esc:
            out.append(c); continue
        if p >= end:
            fim("LZS truncado")
        d = b[p]; p += 1
        if d == esc:
            out.append(esc); continue
        if d > esc:
            d -= 1
        if p >= end or d == 0 or d > len(out):
            fim("LZS invalido")
        n = b[p]; p += 1
        s = len(out) - d
        for k in range(n):
            out.append(out[s + k])
    if len(out) != usize:
        fim(f"LZS aberto com {len(out)} bytes, esperava {usize}")
    return bytes(out)


def lzs_write(raw, ext, esc):
    esc &= 0xff
    eb = bytes([esc])
    stream = raw.replace(eb, eb + eb)
    return bytes(ext[:4]) + struct.pack("<III", len(raw), 12 + len(stream), esc) + stream


def nispack_read(b):
    if b[:8] != b"NISPACK\x00":
        fim("NISPACK invalido")
    n = struct.unpack_from("<I", b, 12)[0]
    entries = []
    for i in range(n):
        e = 0x10 + i * 0x2c
        if e + 0x2c > len(b):
            fim("tabela NISPACK truncada")
        nome = b[e:e + 0x20].split(b"\0", 1)[0].decode("ascii")
        off, tam, h = struct.unpack_from("<3I", b, e + 0x20)
        entries.append((nome, off, tam, h))
    return b[:16], entries


def nispack_build(header, entries, dados):
    n = len(entries)
    out = bytearray(header)
    out.extend(b"\x00" * (n * 0x2c))
    for i, (nome, _off, _tam, h) in enumerate(entries):
        if len(out) % 0x800:
            out.extend(b"\x00" * (0x800 - len(out) % 0x800))
        corpo = dados[nome]
        off = len(out)
        out.extend(corpo)
        e = 0x10 + i * 0x2c
        nome_b = nome.encode("ascii")[:0x1f]
        out[e:e + 0x20] = nome_b + b"\x00" * (0x20 - len(nome_b))
        struct.pack_into("<3I", out, e + 0x20, off, len(corpo), h)
    return bytes(out)


def nispack_validar(data, header, entries):
    orig = nispack_build(header, entries, {n: data[o:o + s] for n, o, s, _h in entries})
    if orig != data:
        fim("round-trip do NISPACK nao bateu com o original")


def traduz_talk(data, mp):
    if len(data) < 8:
        fim("talk.dat curto")
    hdr = data[:8]
    n = struct.unpack_from("<I", data, 0)[0]
    base = 8 + n * 56
    if base > len(data):
        fim("tabela de talk.dat truncada")
    rows = [list(struct.unpack_from("<14I", data, 8 + i * 56)) for i in range(n)]
    offs = sorted({r[0] for r in rows})
    if not offs or offs[0] != 0:
        fim("talk.dat sem offset inicial")

    ms = list(TALK_RX.finditer(data, base))
    groups = []
    start = 0
    for i in range(1, len(ms)):
        if ms[i].start() != ms[i - 1].end():
            groups.append((start, i)); start = i
    groups.append((start, len(ms)))

    eventos = []
    for a, b in groups:
        try:
            textos = [norm(ms[j].group(1).decode("utf-8")) for j in range(a, b)]
        except UnicodeDecodeError:
            continue
        pt = mp.get(" ".join(textos))
        if not pt:
            continue
        bloco = bytearray()
        for linha in pt:
            enc = fullwidth(linha).encode("utf-8")
            bloco.extend(b"\x01" + enc + b"\x00\x00\x00")
        eventos.append((ms[a].start(), ms[b - 1].end(), bytes(bloco)))

    novo_pool = bytearray()
    mapa_off = {}
    ev = 0
    for i, rel in enumerate(offs):
        ini = base + rel
        fim_seg = base + (offs[i + 1] if i + 1 < len(offs) else len(data) - base)
        mapa_off[rel] = len(novo_pool)
        pos = ini
        while ev < len(eventos) and eventos[ev][0] < fim_seg:
            s, e, bloco = eventos[ev]
            if s < ini or e > fim_seg:
                fim("grupo de texto cruzou o limite de um script")
            novo_pool.extend(data[pos:s])
            novo_pool.extend(bloco)
            pos = e
            ev += 1
        novo_pool.extend(data[pos:fim_seg])
    if ev != len(eventos):
        fim("evento de traducao fora do pool")

    tab = bytearray()
    for r in rows:
        r[0] = mapa_off[r[0]]
        tab.extend(struct.pack("<14I", *r))
    return hdr + bytes(tab) + bytes(novo_pool), len(eventos)


def traduz_tabela(nome, data, mp, ge_rows):
    if len(data) < 8 or nome not in LAYOUT_TABELAS:
        return data, 0
    n = struct.unpack_from("<I", data, 0)[0]
    stride = (len(data) - 8) // n
    campos = LAYOUT_TABELAS[nome]
    out = bytearray(data)
    aplicados = 0
    for i in range(n):
        base = 8 + i * stride
        for fi, (ini, cap, fim_c) in enumerate(campos):
            alvo = None
            if nome == "ge.dat":
                linha = ge_rows.get(str(i))
                if linha and fi < len(linha) and linha[fi]:
                    alvo = linha[fi]
            if alvo is None:
                raw = bytes(out[base + ini:base + fim_c]).split(b"\0", 1)[0]
                if not raw:
                    continue
                try:
                    txt = raw.decode("utf-8")
                except UnicodeDecodeError:
                    continue
                if japones(txt):
                    continue
                alvo = mp.get(norm_tab(txt))
            if not alvo:
                continue
            alvo = alvo.replace("\x00", "")
            if len(alvo) > cap:
                fim(f"{nome} linha {i} campo {fi}: {len(alvo)} chars > {cap}")
            enc = fullwidth(alvo).encode("utf-8")
            if len(enc) >= fim_c - ini:
                fim(f"{nome} linha {i} campo {fi}: bytes demais")
            out[base + ini:base + fim_c] = b"\x00" * (fim_c - ini)
            out[base + ini:base + ini + len(enc)] = enc
            aplicados += 1
    return bytes(out), aplicados


def traduz_prog(data, mp):
    if len(data) < 4:
        return data, 0
    n = struct.unpack_from("<H", data, 0)[0]
    pos = 2
    out = bytearray(data[:2])
    aplicados = 0
    for _ in range(n):
        if pos + 2 > len(data):
            fim("INPROGRAMTXTDB truncado")
        L = struct.unpack_from("<H", data, pos)[0]
        corpo = data[pos + 2:pos + 2 + L]
        if len(corpo) != L or not corpo.endswith(b"\x00\x00"):
            fim("registro invalido em INPROGRAMTXTDB")
        pos += 2 + L
        try:
            txt = corpo[:-2].decode("utf-8")
        except UnicodeDecodeError:
            txt = ""
        alvo = None
        lead = trail = ""
        if txt and not japones(txt):
            lead = txt[:len(txt) - len(txt.lstrip("\u3000 "))]
            trail = txt[len(txt.rstrip("\u3000 ")):]
            alvo = mp.get(norm(txt))
        if alvo:
            if alvo.startswith((" ", "\u3000")):
                lead = ""
            if alvo.endswith((" ", "\u3000")):
                trail = ""
            enc = fullwidth(lead + alvo + trail, tokens=True).encode("utf-8")
            corpo = enc + b"\x00\x00"
            aplicados += 1
        if len(corpo) > 0xffff:
            fim("registro de INPROGRAMTXTDB grande demais")
        out.extend(struct.pack("<H", len(corpo)))
        out.extend(corpo)
    if pos != len(data) - 8 or any(data[pos:]):
        fim("rodape inesperado em INPROGRAMTXTDB")
    out.extend(data[pos:])
    return bytes(out), aplicados


def traduz_database(lzs_data, mapas, relat):
    raw = lzs_read(lzs_data)
    header, entries = nispack_read(raw)
    nispack_validar(raw, header, entries)
    dados = {n: raw[o:o + s] for n, o, s, _h in entries}

    contas = {}
    for nome in ("charhelp.dat", "committee.dat", "ge.dat", "WISH.dat", "ship.dat", "teacher.dat"):
        if nome not in dados:
            continue
        mp = mapas["tables"].get(nome[:-4], {})
        dados[nome], contas[nome] = traduz_tabela(nome, dados[nome], mp, mapas.get("ge_rows", {}))
    if "INPROGRAMTXTDB.dat" in dados:
        dados["INPROGRAMTXTDB.dat"], contas["INPROGRAMTXTDB.dat"] = traduz_prog(dados["INPROGRAMTXTDB.dat"], mapas.get("program", {}))

    novo_raw = nispack_build(header, entries, dados)
    novo_lzs = lzs_write(novo_raw, lzs_data[:4], lzs_data[12])
    if lzs_read(novo_lzs) != novo_raw:
        fim("database.lzs recompilado nao validou")
    relat.append(f"database.lzs: {', '.join(f'{k}={v}' for k, v in contas.items() if v)}")
    return novo_lzs


def gerar(start, saida, mapas=MAPAS, font_lzs=FONTES / "font.lzs", font_ffm=FONTES / "font.ffm"):
    start = Path(start); saida = Path(saida)
    mapas = Path(mapas); font_lzs = Path(font_lzs); font_ffm = Path(font_ffm)
    for p in (start, mapas, font_lzs, font_ffm):
        if not p.is_file():
            fim(f"arquivo nao encontrado: {p}")

    data = start.read_bytes()
    header, entries = nispack_read(data)
    nispack_validar(data, header, entries)
    dados = {n: data[o:o + s] for n, o, s, _h in entries}
    M = json.loads(mapas.read_text(encoding="utf-8"))
    relat = []

    if "database.lzs" in dados:
        dados["database.lzs"] = traduz_database(dados["database.lzs"], M, relat)
    else:
        fim("START.dat sem database.lzs")

    if "talk.dat" in dados:
        dados["talk.dat"], falas = traduz_talk(dados["talk.dat"], M.get("talk", {}))
        relat.append(f"talk.dat: {falas} grupos traduzidos")
    dados["font.lzs"] = font_lzs.read_bytes()
    dados["font.ffm"] = font_ffm.read_bytes()
    relat.append("fonte PT-BR (font.lzs + font.ffm) instalada")

    novo = nispack_build(header, entries, dados)
    saida.parent.mkdir(parents=True, exist_ok=True)
    tmp = saida.with_suffix(saida.suffix + ".tmp")
    tmp.write_bytes(novo)
    os.replace(tmp, saida)
    relat.append(f"START_pt.dat: {len(novo)} bytes")
    return relat


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", required=True, help="pasta do dump ou caminho do Data/START.dat")
    ap.add_argument("--saida", required=True, help="caminho do START_pt.dat")
    ap.add_argument("--mapas", default=str(MAPAS))
    ap.add_argument("--font-lzs", default=str(FONTES / "font.lzs"))
    ap.add_argument("--font-ffm", default=str(FONTES / "font.ffm"))
    a = ap.parse_args()
    s = Path(a.start)
    if s.is_dir():
        s = s / "Data" / NOME_START
    for linha in gerar(s, a.saida, a.mapas, a.font_lzs, a.font_ffm):
        print(linha, flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ERRO:", e, file=sys.stderr)
        sys.exit(1)
