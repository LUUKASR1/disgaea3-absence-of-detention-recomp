"""Diferenca entre dois arquivos: o app leva so o que a fonte PT-BR tem de novo, e a monta sobre a fonte do jogo do usuario."""
import struct, zlib
B = 8


def faz(velho, novo):
    ind = {}
    for i in range(0, len(velho) - B + 1): ind.setdefault(velho[i:i + B], i)
    ops, lit, i = [], bytearray(), 0
    def solta():
        if lit: ops.append(struct.pack("<II", 0xffffffff, len(lit)) + bytes(lit)); lit.clear()
    while i < len(novo):
        j = i if velho[i:i + B] == novo[i:i + B] and i + B <= len(novo) else ind.get(novo[i:i + B]) if i + B <= len(novo) else None
        n = 0
        if j is not None:
            while i + n < len(novo) and j + n < len(velho) and velho[j + n] == novo[i + n]: n += 1
        if n >= 16: solta(); ops.append(struct.pack("<II", j, n)); i += n
        else: lit.append(novo[i]); i += 1
    solta(); r = zlib.compress(struct.pack("<III", len(novo), zlib.crc32(velho), zlib.crc32(novo)) + b"".join(ops), 9)
    assert aplica(velho, r) == novo; return r


def aplica(velho, r):
    r = zlib.decompress(r); tam, cv, cn = struct.unpack_from("<III", r); p, out = 12, bytearray()
    if zlib.crc32(velho) != cv: raise ValueError("a fonte do jogo e diferente da esperada")
    while p < len(r):
        j, n = struct.unpack_from("<II", r, p); p += 8
        if j == 0xffffffff: out += r[p:p + n]; p += n
        else: out += velho[j:j + n]
    if len(out) != tam or zlib.crc32(out) != cn: raise ValueError("remendo ruim")
    return bytes(out)
