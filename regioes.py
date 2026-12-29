#!/usr/bin/env python3
"""As versoes do Disgaea 3 que o port monta: a europeia (PCSB00098) e a americana (PCSE00022), as duas na 1.01.

O pack e um so (packs/PCSB00098). O executavel americano e o mesmo programa, com 192 bytes a mais de codigo e a area de dados em
outro lugar: o pack dele e gerado daqui, trocando cada endereco. Os do codigo foram achados comparando as instrucoes dos dois
executaveis (todas iguais em volta de cada ponto); os dos dados tem um deslocamento unico, o mesmo das referencias movw/movt.
Um endereco novo no pack que nao esteja na tabela interrompe o preparo: e preciso acrescenta-lo aqui.
"""
import re
import shutil
from pathlib import Path

EU, US = "PCSB00098", "PCSE00022"
TITULOS = (EU, US)
NOME = {EU: "EU", US: "US"}
NPWR = {EU: "NPWR02979_00", US: "NPWR02978_00"}
# o eboot.bin da 1.01 ja aberto
SHA = {EU: "e294b8b2837a3f4ee19bb0539d0a03f7c93c3c9b6fc75185637074c06e3bb9e8",
       US: "99d13a7d74cb227c1dfcc41ea1a83de38f599f50e1c1eda85d4b7a6ad70780ff"}
DADOS_EU, DADOS_US = 0x83600000, 0x8127e000
CODIGO_US = {   # EU 1.01: US 1.01
    0x8100088e: 0x8100088e, 0x810009ac: 0x810009ac, 0x81000b16: 0x81000b16, 0x81000bac: 0x81000bac,
    0x81000cd0: 0x81000cd0, 0x81008c2c: 0x81008cf0, 0x81008db4: 0x81008e78, 0x8101fe3c: 0x8101ff00,
    0x810206d2: 0x81020796, 0x810214fe: 0x810215c2, 0x810222f0: 0x810223b4, 0x81022312: 0x810223d6,
    0x81022b4a: 0x81022c0e, 0x81022bba: 0x81022c7e, 0x8102e65e: 0x8102e722, 0x81036fae: 0x8103706a,
    0x8103ce8a: 0x8103cf46, 0x8103cf74: 0x8103d030, 0x8103ecac: 0x8103ed68, 0x8103f882: 0x8103f93e,
    0x81041092: 0x8104114e, 0x81041112: 0x810411ce, 0x8105e538: 0x8105e5f4, 0x81086a7c: 0x81086b38,
    0x8109bb7a: 0x8109bc36, 0x810a4848: 0x810a4904, 0x810bacf6: 0x810badb2, 0x810bafa8: 0x810bb064,
    0x810c136c: 0x810c1428, 0x810c2266: 0x810c2322, 0x810c2c26: 0x810c2ce2, 0x810c329a: 0x810c3356,
    0x810c59ec: 0x810c5aa8, 0x810c5fc0: 0x810c607c, 0x810c6298: 0x810c6354, 0x810cf7c4: 0x810cf880,
    0x8120dbd0: 0x8120dc8c, 0x81231f1c: 0x81231fd8, 0x8125d844: 0x8125d904, 0x81260c18: 0x81260cd8,
}
_END = re.compile(r"\b(0x|fn_|FUN_)(8[1-5][0-9a-fA-F]{6})(?![0-9a-fA-F])")   # o numero e o nome da funcao no codigo gerado
_SEM_ENDERECO = ("xxhash.h", "v3k_iguais.h", "d3_fx.c")   # tabelas e hashes


def endereco_us(eu):
    if eu >= DADOS_EU:
        return eu - DADOS_EU + DADOS_US
    if eu not in CODIGO_US:
        raise KeyError(f"endereco 0x{eu:08x} do pack europeu sem par na tabela americana (regioes.py)")
    return CODIGO_US[eu]


def texto_us(texto):
    t = _END.sub(lambda m: f"{m[1]}{endereco_us(int(m[2], 16)):08x}", texto)
    return t.replace(SHA[EU], SHA[US]).replace(NPWR[EU], NPWR[US]).replace(EU, US).replace('REGION = "EU"', 'REGION = "US"')


def instala_pack(titulo, aqui, nativ):
    """poe o pack de `titulo` no Nativ; devolve a pasta"""
    src, dst = Path(aqui) / "packs" / EU, Path(nativ) / "packs" / titulo
    if titulo == EU:
        shutil.copytree(src, dst, dirs_exist_ok=True)
        return dst
    for p in sorted(src.rglob("*")):
        if not p.is_file():
            continue
        q = dst / p.relative_to(src); q.parent.mkdir(parents=True, exist_ok=True)
        dados = p.read_bytes()
        if p.suffix in (".c", ".h", ".inc", ".toml") and p.name not in _SEM_ENDERECO:
            dados = texto_us(dados.decode("utf-8")).encode("utf-8")
        if not (q.is_file() and q.read_bytes() == dados):   # sem mudar a data a toa: o Nativ recompila pelo que mudou
            q.write_bytes(dados)
    return dst
