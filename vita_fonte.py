#!/usr/bin/env python3
"""Abre o dump do Disgaea 3 (PCSB00098 + PCSB00098_patch) como pastas ou como arquivo ISO, ZIP ou VPK.

O preparar.py usa este modulo para instalar o jogo no Project Nativ sem exigir o dump descompactado.
- Pasta: aceita a pasta pai com PCSB00098/PCSB00098_patch, a pasta PCSB00098 (ou app0), a pasta do patch,
  ou uma pasta que tenha a ISO/ZIP/VPK dentro.
- Arquivo: detecta ISO 9660 (com Joliet/Rock Ridge) ou ZIP/VPK pelo conteudo, nao pela extensao.
- Da ISO/ZIP/VPK extrai so o necessario (Data/ e sce_sys/ do jogo; eboot/modulos/param.sfo do patch) na
  primeira vez para %LOCALAPPDATA%\\ProjectNativ\\vita_iso_cache. O arquivo original nunca e alterado e o
  cache pode ser apagado depois de preparar.
- Recusa a ISO do PS3 com mensagem propria (ela so serve aos extras opcionais retratos_ps3.py/cenarios_ps3.py).
"""
import hashlib, os, re, shutil, struct, time, zipfile, zlib
from pathlib import Path

TITLE = "PCSB00098"
MODULOS = ("libc.suprx", "libfios2.suprx", "libult.suprx")
SETOR = 2048
CACHE = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "ProjectNativ" / "vita_iso_cache"


class ErroFonte(Exception):
    """Problema que o usuario pode resolver (arquivo errado, criptografado, patch ausente)."""


class ErroPs3(ErroFonte):
    """ISO/pacote do PS3 passado no lugar do dump do PS Vita."""


def _limpa(nome):
    return re.sub(r'[<>:"/\\|?*]', "_", nome)


def _norm(p):
    p = p.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    p = p.lstrip("/")
    p = re.sub(r"/{2,}", "/", p)
    return p


class _Arq:
    __slots__ = ("nome", "chave", "tam", "dados")

    def __init__(self, nome, chave, tam, dados):
        self.nome, self.chave, self.tam, self.dados = nome, chave, tam, dados


class _Conteudo:
    def __init__(self, caminho):
        self.caminho = Path(caminho)
        self.itens = {}

    def tamanho(self, chave):
        return self.itens[chave].tam

    def ler_inicio(self, chave, n):
        out = bytearray()
        for bloco in self.pedacos(chave):
            falta = n - len(out)
            if falta <= 0:
                break
            out.extend(bloco[:falta])
            if len(out) >= n:
                break
        return bytes(out)

    def fechar(self):
        pass


class _ZipConteudo(_Conteudo):
    def __init__(self, caminho):
        super().__init__(caminho)
        try:
            self._zf = zipfile.ZipFile(caminho)
        except (zipfile.BadZipFile, OSError) as e:
            raise ErroFonte(f"{Path(caminho).name}: nao parece um ZIP/VPK valido ({e})")
        for info in self._zf.infolist():
            nome = _norm(info.filename)
            if not nome or nome.endswith("/") or info.is_dir():
                continue
            chave = nome.lower()
            if chave in self.itens:
                continue
            self.itens[chave] = _Arq(nome, chave, info.file_size, info)

    def pedacos(self, chave, bloco=1 << 20):
        arq = self.itens[chave]
        info = arq.dados
        if info.flag_bits & 0x1:
            raise ErroFonte(f"{self.caminho.name}: {arq.nome} esta protegido por senha")
        try:
            with self._zf.open(info, "r") as f:
                while True:
                    b = f.read(bloco)
                    if not b:
                        break
                    yield b
        except (zipfile.BadZipFile, zlib.error, EOFError, OSError) as e:
            raise ErroFonte(f"{self.caminho.name}: erro ao ler {arq.nome} ({e})")

    def fechar(self):
        try:
            self._zf.close()
        except Exception:
            pass


class _IsoConteudo(_Conteudo):
    """Leitor ISO 9660 com Joliet (nomes longos) e Rock Ridge (NM), incluindo arquivos em varias extensoes."""

    def __init__(self, caminho):
        super().__init__(caminho)
        if self.caminho.stat().st_size < 17 * SETOR:
            raise ErroFonte(f"{self.caminho.name}: arquivo pequeno demais para ser uma ISO")
        padrao = joliet = None
        with open(self.caminho, "rb") as f:
            for setor in range(16, 48):
                f.seek(setor * SETOR)
                v = f.read(SETOR)
                if len(v) < SETOR or v[1:6] != b"CD001":
                    if setor == 16:
                        raise ErroFonte(f"{self.caminho.name}: nao parece uma ISO ISO9660")
                    break
                tipo = v[0]
                if tipo == 255:
                    break
                if tipo == 1 and padrao is None:
                    padrao = (struct.unpack_from("<I", v, 156 + 2)[0], struct.unpack_from("<I", v, 156 + 10)[0])
                elif tipo == 2 and v[88:91] in (b"%/@", b"%/C", b"%/E"):
                    joliet = (struct.unpack_from("<I", v, 156 + 2)[0], struct.unpack_from("<I", v, 156 + 10)[0])
        raiz = joliet or padrao
        if not raiz:
            raise ErroFonte(f"{self.caminho.name}: ISO sem indice de diretorios")
        self._joliet = joliet is not None
        self._vistos = set()
        self._pasta(raiz[0], raiz[1], "", 0)

    @staticmethod
    def _rock_ridge(su):
        pedacos = []
        p = 0
        while p + 4 <= len(su):
            l = su[p + 2]
            if l < 4 or p + l > len(su):
                break
            if su[p:p + 2] == b"NM" and l > 5:
                pedacos.append(su[p + 5:p + l].decode("utf-8", "replace"))
            p += l
        return "".join(pedacos) if pedacos else None

    def _guarda(self, nome, extensoes):
        nome = _norm(nome)
        chave = nome.lower()
        if not nome or chave in self.itens:
            return
        self.itens[chave] = _Arq(nome, chave, sum(t for _l, t in extensoes), list(extensoes))

    def _pasta(self, lba, tam, base, nivel):
        if nivel > 32 or lba in self._vistos or tam > (64 << 20):
            return
        self._vistos.add(lba)
        with open(self.caminho, "rb") as f:
            f.seek(lba * SETOR)
            dados = f.read(tam)
        p = 0
        aberto = None
        while p < len(dados):
            l = dados[p]
            if l == 0:
                p = (p // SETOR + 1) * SETOR
                continue
            if l < 34 or p + l > len(dados):
                break
            r = dados[p:p + l]
            flags = r[25]
            setor = struct.unpack_from("<I", r, 2)[0] + r[1]
            tamanho = struct.unpack_from("<I", r, 10)[0]
            nl = r[32]
            nome_b = r[33:33 + nl]
            if nome_b in (b"\x00", b"\x01"):
                p += l
                continue
            if self._joliet:
                nome = nome_b.decode("utf-16-be", "replace")
            else:
                nome = nome_b.decode("latin1")
                rr = self._rock_ridge(r[33 + nl + (1 if nl % 2 == 0 else 0):])
                if rr is not None:
                    nome = rr
            nome = nome.split(";", 1)[0]
            if nome.endswith("."):
                nome = nome[:-1]
            nome = nome.strip("/")
            if not nome:
                p += l
                continue
            caminho = base + nome
            if flags & 2:
                self._pasta(setor, tamanho, caminho + "/", nivel + 1)
            else:
                if aberto is not None and aberto[0] == caminho:
                    aberto[1].append((setor, tamanho))
                    aberto[2] += tamanho
                else:
                    if aberto is not None:
                        self._guarda(aberto[0], aberto[1])
                    aberto = [caminho, [(setor, tamanho)], tamanho]
                if not (flags & 0x80):
                    self._guarda(aberto[0], aberto[1])
                    aberto = None
            p += l
        if aberto is not None:
            self._guarda(aberto[0], aberto[1])

    def pedacos(self, chave, bloco=1 << 20):
        arq = self.itens[chave]
        try:
            with open(self.caminho, "rb") as f:
                for lba, tam in arq.dados:
                    f.seek(lba * SETOR)
                    restante = tam
                    while restante > 0:
                        b = f.read(min(bloco, restante))
                        if not b:
                            raise ErroFonte(f"{self.caminho.name}: ISO truncada em {arq.nome}")
                        restante -= len(b)
                        yield b
        except OSError as e:
            raise ErroFonte(f"{self.caminho.name}: erro ao ler {arq.nome} ({e})")


def _abrir_conteudo(caminho):
    caminho = Path(caminho)
    try:
        tam = caminho.stat().st_size
        with open(caminho, "rb") as f:
            cab = f.read(4)
            cd = b""
            if tam >= 17 * SETOR:
                f.seek(16 * SETOR + 1)
                cd = f.read(5)
    except OSError as e:
        raise ErroFonte(f"nao consegui abrir {caminho}: {e}")
    if cd == b"CD001":
        return _IsoConteudo(caminho)
    if cab[:2] == b"PK":
        return _ZipConteudo(caminho)
    raise ErroFonte(f"{caminho.name}: nao e ISO, ZIP nem VPK (conteudo nao reconhecido)")


def _prefixo_patch(conteudo):
    chaves = conteudo.itens.keys()
    achados = []
    for k in chaves:
        if not k.endswith("sce_module/libc.suprx"):
            continue
        root = k[:-len("sce_module/libc.suprx")]
        if not all(root + "sce_module/" + m in chaves for m in MODULOS):
            continue
        if not (root + "eboot.bin" in chaves or root + "mai_moe/eboot_origin.bin" in chaves):
            continue
        if root + "sce_sys/param.sfo" not in chaves:
            continue
        achados.append(root)

    def peso(root):
        r = root.lower()
        if "pcsb00098_patch" in r:
            return 0
        if "patch" in r:
            return 1
        return 2

    achados = sorted(set(achados), key=lambda r: (peso(r), len(r), r))
    return achados[0] if achados else None


def _detectar(conteudo):
    """Devolve (prefixo_base, prefixo_patch_ou_None, tem_marcadores_ps3)."""
    chaves = conteudo.itens.keys()
    ps3 = any(k.startswith("ps3_game/") or "/ps3_game/" in k or k.endswith("ps3_disc.sfb") for k in chaves)
    bases = []
    for k in chaves:
        if not k.endswith("data/start.dat"):
            continue
        root = k[:-len("data/start.dat")]
        if "ps3_game" in root.split("/"):
            continue
        bases.append(root)

    def peso(root):
        r = root.lower()
        if r.endswith("pcsb00098/"):
            return 0
        if r == "app0/":
            return 1
        if r == "":
            return 2
        if r.endswith("app0/"):
            return 3
        return 4

    unicos = sorted(set(bases), key=lambda r: (peso(r), len(r), r))
    com_param = [r for r in unicos if r + "sce_sys/param.sfo" in chaves]
    base = (com_param or unicos)[0] if unicos else None
    if ps3 and (base is None or base + "sce_sys/param.sfo" not in chaves):
        return None, None, True
    patch = _prefixo_patch(conteudo)
    if patch == base:
        patch = None
    return base, patch, ps3


def _relativo(arq, prefixo):
    partes = [p for p in arq.nome.split("/") if p]
    if any(p in ("..", ".") for p in partes) or any(":" in p for p in partes):
        raise ErroFonte(f"caminho invalido no arquivo: {arq.nome}")
    n = len([p for p in prefixo.split("/") if p])
    return "/".join(partes[n:])


def _checar_start(inicio, origem):
    if inicio[:7] != b"NISPACK":
        raise ErroFonte(
            f"{origem}: Data/START.dat ainda esta criptografado (esperado NISPACK). "
            "Use um dump descriptografado do PS Vita PCSB00098."
        )


def _copiar_arq(conteudo, arq, destino):
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".parte")
    total = 0
    try:
        with open(tmp, "wb") as g:
            for b in conteudo.pedacos(arq.chave):
                g.write(b)
                total += len(b)
        if total != arq.tam:
            raise ErroFonte(
                f"{conteudo.caminho.name}: {arq.nome} corrompido (esperado {arq.tam} bytes, lidos {total})"
            )
        os.replace(tmp, destino)
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def _extrair_alvos(conteudo, alvos, prefixo, destino, descricao, log):
    destino = Path(destino)
    faltam = []
    for arq in alvos:
        rel = _relativo(arq, prefixo)
        if not rel:
            continue
        d = destino.joinpath(*rel.split("/"))
        if d.is_file() and d.stat().st_size == arq.tam:
            continue
        faltam.append((arq, d))
    if not faltam:
        return
    total = sum(arq.tam for arq, _d in faltam)
    destino.mkdir(parents=True, exist_ok=True)
    livres = shutil.disk_usage(destino).free
    if livres < total + (128 << 20):
        raise ErroFonte(
            f"falta espaco para extrair {descricao} em {destino}: "
            f"precisa de {(total + (128 << 20)) / 1e9:.1f} GB livres, ha {livres / 1e9:.1f} GB"
        )
    mb = total / (1 << 20)
    log(f"Extraindo {descricao} de {conteudo.caminho.name}: {len(faltam)} arquivo(s), {mb:.1f} MB -> {destino}")
    feito = 0
    ult = 0
    t0 = time.monotonic()
    for arq, d in faltam:
        _copiar_arq(conteudo, arq, d)
        feito += arq.tam
        if total and (feito - ult >= (128 << 20) or time.monotonic() - t0 > 5):
            log(f"  extracao: {feito * 100 // total}% ({feito / (1 << 20):.0f}/{mb:.0f} MB)")
            ult = feito
            t0 = time.monotonic()
    log(f"  extracao concluida ({total / (1 << 20):.1f} MB).")


def _extrair_base(conteudo, prefixo, destino, log):
    alvos = [
        arq for k, arq in conteudo.itens.items()
        if k.startswith(prefixo + "data/") or k.startswith(prefixo + "sce_sys/")
    ]
    _extrair_alvos(conteudo, alvos, prefixo, destino, "dados do jogo", log)


def _extrair_patch(conteudo, prefixo, destino, log):
    necessarios = {prefixo + "sce_module/" + m for m in MODULOS}
    necessarios |= {
        prefixo + "eboot.bin",
        prefixo + "mai_moe/eboot_origin.bin",
        prefixo + "sce_sys/param.sfo",
    }
    alvos = [conteudo.itens[k] for k in sorted(necessarios) if k in conteudo.itens]
    _extrair_alvos(conteudo, alvos, prefixo, destino, "atualizacao 1.01", log)


def _cache_dir(arquivo):
    arquivo = Path(arquivo)
    st = arquivo.stat()
    resumo = hashlib.sha1(f"{st.st_size}:{st.st_mtime_ns}".encode("ascii")).hexdigest()[:8]
    chave = f"{_limpa(arquivo.stem)}_{st.st_size >> 20}MB_{resumo}"
    return CACHE / chave


def _faltas_patch(pasta):
    pasta = Path(pasta)
    faltas = []
    for m in MODULOS:
        if not (pasta / "sce_module" / m).is_file():
            faltas.append("sce_module/" + m)
    if not ((pasta / "eboot.bin").is_file() or (pasta / "mai_moe" / "eboot_origin.bin").is_file()):
        faltas.append("eboot.bin ou mai_moe/eboot_origin.bin")
    if not (pasta / "sce_sys" / "param.sfo").is_file():
        faltas.append("sce_sys/param.sfo")
    return faltas


def _patch_dir_valido(pasta):
    return not _faltas_patch(pasta)


def _achar_pasta_patch(p):
    for c in (p, p / (TITLE + "_patch"), p / "patch"):
        if c.is_dir() and _patch_dir_valido(c):
            return c
    return None


def _resolver_patch(entrada, log):
    p = Path(entrada)
    if p.is_dir():
        achada = _achar_pasta_patch(p)
        if achada is not None:
            return str(achada)
        raise ErroFonte(
            f"a atualizacao 1.01 nao esta completa em {p}: falta {', '.join(_faltas_patch(p)) or 'estrutura esperada'} "
            "(precisa de sce_module/libc, libfios2, libult, eboot e sce_sys/param.sfo)."
        )
    if not p.is_file():
        raise ErroFonte(f"nao achei a atualizacao 1.01 em {p}")
    conteudo = _abrir_conteudo(p)
    try:
        prefixo = _prefixo_patch(conteudo)
        if prefixo is None:
            raise ErroFonte(
                f"{p.name}: nao achei a atualizacao 1.01 dentro do arquivo "
                "(sce_module/libc.suprx, libfios2.suprx, libult.suprx, eboot e sce_sys/param.sfo)."
            )
        destino = _cache_dir(p) / "patch"
        _extrair_patch(conteudo, prefixo, destino, log)
        faltas = _faltas_patch(destino)
        if faltas:
            raise ErroFonte(f"{p.name}: atualizacao extraida incompleta (falta {', '.join(faltas)})")
        return str(destino)
    finally:
        conteudo.fechar()


def _patch_de_candidatos(atualizacao, candidatos, log, contexto):
    if atualizacao:
        return _resolver_patch(atualizacao, log)
    vistos = set()
    erros = []
    for c in candidatos:
        c = Path(c)
        for tentativa in (c, Path(str(c) + ".zip"), Path(str(c) + ".vpk")):
            chave = str(tentativa).lower()
            if chave in vistos:
                continue
            vistos.add(chave)
            if tentativa.is_dir():
                achada = _achar_pasta_patch(tentativa)
                if achada is not None:
                    return str(achada)
            elif tentativa.is_file():
                try:
                    return _resolver_patch(tentativa, log)
                except ErroFonte as e:
                    erros.append(str(e))
    raise ErroFonte(
        f"{contexto}: achei o jogo, mas falta a atualizacao 1.01 (pasta PCSB00098_patch). "
        "Coloque a pasta PCSB00098_patch ao lado do arquivo/port, ou passe --atualizacao <pasta|zip|vpk>."
    )


def _validar_pastas(jogo, patch, log):
    jogo = Path(jogo)
    patch = Path(patch)
    start = jogo / "Data" / "START.dat"
    if not start.is_file():
        alt = jogo / "data" / "start.dat"
        if alt.is_file():
            start = alt
        else:
            raise ErroFonte(f"nao achei Data/START.dat em {jogo}")
    with open(start, "rb") as f:
        _checar_start(f.read(7), str(jogo))
    faltas = _faltas_patch(patch)
    if faltas:
        raise ErroFonte(f"atualizacao 1.01 incompleta em {patch}: falta {', '.join(faltas)}")
    return str(jogo), str(patch)


def _resolver_arquivo(arquivo, atualizacao, pastas_patch, log):
    arquivo = Path(arquivo)
    conteudo = _abrir_conteudo(arquivo)
    try:
        base, prefixo_patch, ps3 = _detectar(conteudo)
        if base is None:
            if ps3:
                raise ErroPs3(
                    f"{arquivo.name}: esta e uma ISO/pacote do PS3 (PS3_GAME/PS3_DISC.SFB), nao o dump do PS Vita. "
                    "O port do Windows instala o dump do PS Vita PCSB00098 1.01; a copia do PS3 serve so para os "
                    "extras opcionais retratos_ps3.py e cenarios_ps3.py."
                )
            raise ErroFonte(
                f"{arquivo.name}: nao achei Data/START.dat do jogo (PCSB00098) dentro do arquivo."
            )
        chave_start = base + "data/start.dat"
        _checar_start(conteudo.ler_inicio(chave_start, 7), f"{arquivo.name}:{chave_start}")
        cache = _cache_dir(arquivo)
        destino_base = cache / "base"
        _extrair_base(conteudo, base, destino_base, log)
        if prefixo_patch is not None:
            destino_patch = cache / "patch"
            _extrair_patch(conteudo, prefixo_patch, destino_patch, log)
            patch = str(destino_patch)
        else:
            candidatos = [arquivo.parent / (TITLE + "_patch"), arquivo.parent.parent / (TITLE + "_patch")] + list(pastas_patch)
            patch = _patch_de_candidatos(atualizacao, candidatos, log, arquivo.name)
        log(f"Arquivo do jogo: {arquivo}")
        log(f"Cache da extracao: {cache} (pode apagar depois de preparar)")
        return _validar_pastas(destino_base, patch, log)
    finally:
        conteudo.fechar()


def _resolver_pasta(p, atualizacao, pastas_patch, log):
    base_sub = p / TITLE
    if (base_sub / "Data" / "START.dat").is_file():
        patch = _patch_de_candidatos(
            atualizacao, [p / (TITLE + "_patch"), p.parent / (TITLE + "_patch")] + list(pastas_patch), log, str(p)
        )
        return _validar_pastas(base_sub, patch, log)
    if (p / "Data" / "START.dat").is_file():
        patch = _patch_de_candidatos(
            atualizacao, [p.parent / (TITLE + "_patch")] + list(pastas_patch), log, str(p)
        )
        return _validar_pastas(p, patch, log)
    if _patch_dir_valido(p) and (p.parent / TITLE / "Data" / "START.dat").is_file():
        return _validar_pastas(p.parent / TITLE, p, log)

    cands = [
        x for x in p.iterdir()
        if x.is_file() and x.suffix.lower() in (".iso", ".zip", ".vpk")
    ]
    if cands:
        ordenados = sorted(cands, key=lambda x: (-x.stat().st_size, x.name))
        erros = []
        for arq in ordenados:
            extra = [p / (TITLE + "_patch")] + list(pastas_patch)
            try:
                return _resolver_arquivo(arq, atualizacao, extra, log)
            except ErroFonte as e:
                erros.append((arq, e))
        for arq, e in erros:
            if isinstance(e, ErroPs3):
                raise e
        if erros:
            raise erros[0][1]
    raise ErroFonte(
        f"nao achei o dump do PS Vita em {p}. Coloque as pastas PCSB00098 e PCSB00098_patch, "
        "ou uma ISO/ZIP/VPK do dump do PS Vita (ou arraste o arquivo sobre Preparar Disgaea 3.bat). "
        "A ISO do PS3 nao serve para instalar o port do Windows."
    )


def abrir(entrada, atualizacao=None, pastas_patch=(), log=print):
    """Resolve a fonte do jogo e da atualizacao 1.01.

    entrada: pasta do dump (pai, PCSB00098, app0 ou pasta com a ISO/ZIP/VPK) ou arquivo ISO/ZIP/VPK.
    atualizacao: pasta/arquivo opcional com a atualizacao 1.01 (PCSB00098_patch).
    pastas_patch: pastas extras onde procurar PCSB00098_patch (ex.: ao lado do port).
    Devolve (pasta_base, pasta_patch) prontas para o preparar.py (pastas originais ou cache extraido).
    """
    p = Path(os.path.expandvars(os.path.expanduser(str(entrada))))
    extras = [Path(x) for x in (pastas_patch or ())]
    if p.is_dir():
        return _resolver_pasta(p, atualizacao, extras, log)
    if p.is_file():
        return _resolver_arquivo(p, atualizacao, extras, log)
    raise ErroFonte(f"nao achei o dump nem o arquivo em {p}")