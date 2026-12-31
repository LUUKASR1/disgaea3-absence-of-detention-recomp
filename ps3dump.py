#!/usr/bin/env python3
"""Le a pasta Data de uma copia do PS3 (pasta ou ISO ISO9660 do disco).

O dump descriptografado do PS3 (BLUS30181/BLES00452) guarda os arquivos do jogo
em PS3_GAME/USRDIR/Data: START.dat, BG.dat e MAP/mpXXX/mapXXXXX.lzs. A ISO do
disco tem os mesmos arquivos, em maiusculas: PS3_GAME/USRDIR/DATA/START.DAT.
Este modulo acha a pasta Data (ou o arquivo pedido dentro da ISO) e, quando a
fonte e uma ISO, extrai so o que o script pede para
%LOCALAPPDATA%\\ProjectNativ\\ps3_iso_cache na primeira vez. A ISO nunca e
alterada e as execucoes seguintes reaproveitam o cache.

O que abrir() aceita:
  - a ISO do disco (.iso)
  - uma pasta que tenha a ISO dentro
  - a pasta Data do PS3 (a que tem START.dat)
  - a pasta do jogo (com PS3_GAME/USRDIR/Data, USRDIR/Data ou Data)
  - o proprio START.dat
"""
import os, re, struct
from pathlib import Path

SETOR = 2048
CACHE = Path(os.environ.get("DISGAEA3_CACHE") or Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "ProjectNativ" / "ps3_iso_cache")


def _limpa(nome):
    return re.sub(r'[<>:"/\\|?*]', "_", nome)


class _Iso:
    """Leitor minimo de ISO9660: diretorios e setores de 2048 bytes, sem Rock Ridge."""

    def __init__(self, caminho):
        self.caminho = Path(caminho)
        with open(self.caminho, "rb") as f:
            f.seek(16 * SETOR)
            pvd = f.read(SETOR)
        if len(pvd) < SETOR or pvd[1:6] != b"CD001":
            raise ValueError(f"{self.caminho.name} nao parece uma ISO ISO9660")
        self.setor = struct.unpack("<H", pvd[128:130])[0] or SETOR
        raiz = pvd[156:190]
        self.lba_raiz = struct.unpack("<I", raiz[2:6])[0]
        self.tam_raiz = struct.unpack("<I", raiz[10:14])[0]
        self._indice = None

    def _registros(self, lba, tam):
        with open(self.caminho, "rb") as f:
            f.seek(lba * self.setor)
            dados = f.read(tam)
        i = 0
        while i < len(dados):
            n = dados[i]
            if n == 0:
                i = (i // self.setor + 1) * self.setor
                continue
            r = dados[i:i + n]
            i += n
            if len(r) < 33:
                break
            nl = r[32]
            nome = r[33:33 + nl]
            if nome in (b"\x00", b"\x01"):
                continue
            nome = nome.decode("ascii", "replace").split(";", 1)[0].rstrip(".").lower()
            yield nome, struct.unpack("<I", r[2:6])[0], struct.unpack("<I", r[10:14])[0], bool(r[25] & 2)

    def indice(self):
        """{'caminho/relativo/arquivo': (lba, tamanho, eh_pasta)} em minusculas."""
        if self._indice is None:
            out = {}
            pilha = [("", self.lba_raiz, self.tam_raiz)]
            while pilha:
                base, lba, tam = pilha.pop()
                for nome, l2, t2, eh_pasta in self._registros(lba, tam):
                    caminho = base + nome
                    out[caminho] = (l2, t2, eh_pasta)
                    if eh_pasta:
                        pilha.append((caminho + "/", l2, t2))
            self._indice = out
        return self._indice

    def prefixo_data(self):
        idx = self.indice()
        for p in ("ps3_game/usrdir/data/", "usrdir/data/", "data/"):
            if p + "start.dat" in idx:
                return p
        return None

    def copia(self, lba, tam, destino):
        tmp = destino.with_name(destino.name + ".tmp")
        with open(self.caminho, "rb") as f, open(tmp, "wb") as g:
            f.seek(lba * self.setor)
            restante = tam
            while restante > 0:
                bloco = f.read(min(8 * 1024 * 1024, restante))
                if not bloco:
                    raise ValueError(f"{self.caminho.name}: ISO truncada")
                g.write(bloco)
                restante -= len(bloco)
        os.replace(tmp, destino)


class Ps3Data:
    """A pasta Data do PS3: um diretorio de verdade ou o cache extraido de uma ISO."""

    def __init__(self, pasta, iso=None):
        self.pasta = Path(pasta)
        self._iso = iso
        self._idx = iso.indice() if iso else None
        self._prefixo = iso.prefixo_data() if iso else None

    def _da_iso(self, rel, quiet=False):
        lba, tam, _ = self._idx[self._prefixo + rel]
        destino = self.pasta / rel
        if destino.is_file() and destino.stat().st_size == tam:
            return destino
        destino.parent.mkdir(parents=True, exist_ok=True)
        if not quiet:
            print(f"Extraindo {rel} da ISO ({tam / (1024 * 1024):.1f} MB) para {destino.parent} ...", flush=True)
        self._iso.copia(lba, tam, destino)
        return destino

    def arquivo(self, nome):
        """Caminho local de um arquivo de Data (ex.: START.dat, BG.dat)."""
        rel = nome.lower()
        if self._iso is None:
            for p in (self.pasta / nome, self.pasta / rel):
                if p.is_file():
                    return p
            raise FileNotFoundError(f"nao achei {nome} em {self.pasta}")
        chave = self._prefixo + rel
        if chave not in self._idx or self._idx[chave][2]:
            raise FileNotFoundError(f"nao achei {nome} na ISO {self._iso.caminho.name}")
        return self._da_iso(rel)

    def mapas(self, nomes=None):
        """Caminhos dos MAP\\mpXXX\\mapXXXXX.lzs (todos, ou so os nomes dados em minusculas)."""
        if self._iso is None:
            raiz = self.pasta / "MAP"
            if not raiz.is_dir():
                return []
            arqs = sorted(p for p in raiz.rglob("*") if p.is_file() and p.suffix.lower() == ".lzs")
            if nomes:
                arqs = [p for p in arqs if p.name.lower() in nomes]
            return arqs
        chaves = sorted(k for k, v in self._idx.items()
                        if k.startswith(self._prefixo + "map/") and not v[2] and k.endswith(".lzs"))
        alvos = []
        for k in chaves:
            rel = k[len(self._prefixo):]
            if nomes and rel.rsplit("/", 1)[-1] not in nomes:
                continue
            alvos.append(rel)
        pend = [r for r in alvos if not (self.pasta / r).is_file()
                or (self.pasta / r).stat().st_size != self._idx[self._prefixo + r][1]]
        if pend:
            mb = sum(self._idx[self._prefixo + r][1] for r in pend) / (1024 * 1024)
            print(f"Extraindo {len(pend)} mapa(s) da ISO ({mb:.1f} MB) para {self.pasta} ...", flush=True)
        return [self._da_iso(r, quiet=True) for r in alvos]


def _pasta_data(p):
    for c in (p, p / "Data", p / "USRDIR" / "Data", p / "PS3_GAME" / "USRDIR" / "Data", p / "PS3_GAME" / "USRDIR"):
        if (c / "START.dat").is_file() or (c / "start.dat").is_file():
            return c
    return None


def _de_iso(caminho):
    iso = _Iso(caminho)
    if not iso.prefixo_data():
        raise ValueError(f"{caminho.name}: ISO sem PS3_GAME/USRDIR/DATA/START.DAT (a ISO pode estar cifrada)")
    cache = CACHE / _limpa(f"{caminho.stem}_{caminho.stat().st_size >> 20}MB")
    cache.mkdir(parents=True, exist_ok=True)
    return Ps3Data(cache, iso)


def abrir(entrada):
    p = Path(entrada).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"nao achei o dump do PS3 em {p}")
    if p.is_file():
        if p.suffix.lower() == ".iso":
            return _de_iso(p)
        if p.name.lower() == "start.dat":
            return Ps3Data(p.parent)
        raise ValueError(f"{p} nao e uma ISO nem o START.dat do PS3")
    data = _pasta_data(p)
    if data is not None:
        return Ps3Data(data)
    isos = sorted(p.glob("*.iso")) + sorted(p.glob("*/*.iso")) + sorted(p.glob("*/*/*.iso"))
    if isos:
        return _de_iso(isos[0])
    raise FileNotFoundError(
        f"nao achei START.dat nem uma ISO em {p}. Passe a ISO do PS3, a pasta do jogo ou a pasta Data "
        "(PS3_GAME\\USRDIR\\Data)."
    )
