#!/usr/bin/env python3
"""Abre o dump do Disgaea 3 (PCSB00098 + PCSB00098_patch) como pastas ou como arquivo ISO, ZIP, VPK ou atualizacao PKG.

O preparar.py usa este modulo para instalar o jogo no Project Nativ sem exigir o dump descompactado.
- Pasta: aceita a pasta pai com PCSB00098/PCSB00098_patch, a pasta PCSB00098 (ou app0), a pasta do patch,
  ou uma pasta que tenha a ISO/ZIP/VPK (e/ou atualizacao .pkg) dentro.
- Arquivo: detecta ISO 9660 (com Joliet/Rock Ridge), ZIP/VPK ou PKG do PS Vita pelo conteudo, nao pela extensao.
- Da ISO/ZIP/VPK/PKG extrai so o necessario (Data/ e sce_sys/ do jogo; eboot/modulos/param.sfo do patch) na
  primeira vez para %LOCALAPPDATA%\\ProjectNativ\\vita_iso_cache. O arquivo original nunca e alterado e o
  cache pode ser apagado depois de preparar.
- Atualizacao em .pkg: extrai via vitadecrypt do Project Nativ; se o .pkg tiver camada PFS criptografada,
  procura automaticamente work.bin/.rif ao lado, no dump, na biblioteca do Nativ ou via --licenca.
- Recusa a ISO/PKG do PS3 com mensagem propria (a copia do PS3 serve so aos extras retratos_ps3.py/cenarios_ps3.py).
"""
import hashlib, os, re, shutil, struct, sys, tempfile, time, zipfile, zlib
from pathlib import Path

TITULOS = ("PCSB00098", "PCSE00022")   # a europeia e a americana (regioes.py)
TITLE = TITULOS[0]                      # a que esta sendo aberta: usa_titulo()
MODULOS = ("libc.suprx", "libfios2.suprx", "libult.suprx")
SETOR = 2048
CACHE = Path(os.environ.get("DISGAEA3_CACHE") or Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "ProjectNativ" / "vita_iso_cache")


class ErroFonte(Exception):
    """Problema que o usuario pode resolver (arquivo errado, criptografado, patch ausente)."""


class ErroPs3(ErroFonte):
    """ISO/pacote do PS3 passado no lugar do dump do PS Vita."""


def usa_titulo(titulo):
    global TITLE
    TITLE = titulo


def _titulo_no_sfo(dados):
    return next((t for t in TITULOS if t.encode() in dados), None) if dados[:4] == b"\0PSF" else None


def titulo_de(caminho):
    """PCSB00098 ou PCSE00022, pelo param.sfo do dump (pasta, ISO, ZIP ou VPK) ou pelo cabecalho do PKG; None se nao der para saber"""
    p = Path(os.path.expandvars(os.path.expanduser(str(caminho))))
    if p.is_file():
        try:
            if _eh_pkg(p):
                with open(p, "rb") as f:
                    cab = f.read(0x60)
                return next((t for t in TITULOS if t.encode() in cab), None)
            c = _abrir_conteudo(p)
        except ErroFonte:
            return None
        try:
            for k in sorted((k for k in c.itens if k.endswith("sce_sys/param.sfo")), key=len):
                if t := _titulo_no_sfo(c.ler_inicio(k, 8192)):
                    return t
        except ErroFonte:
            pass
        finally:
            c.fechar()
        return None
    if not p.is_dir():
        return None
    for d in (p, p / "app0"):
        sfo = d / "sce_sys" / "param.sfo"
        if sfo.is_file() and (t := _titulo_no_sfo(sfo.read_bytes()[:8192])):
            return t
    for t in TITULOS:
        if any((d / "Data" / "START.dat").is_file() for d in (p / t, p / "app" / t)):
            return t
    arqs = [x for x in p.iterdir() if x.is_file() and x.suffix.lower() in (".iso", ".zip", ".vpk")]
    for x in sorted(arqs, key=lambda x: -x.stat().st_size):
        if t := titulo_de(x):
            return t
    return None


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
    if cab == b"\x7fPKG":
        raise ErroFonte(f"{caminho.name}: arquivo PKG detectado (use como --atualizacao ou junto da pasta {TITLE})")
    raise ErroFonte(f"{caminho.name}: nao e ISO, ZIP, VPK nem PKG (conteudo nao reconhecido)")


def _eh_pkg(caminho):
    try:
        with open(caminho, "rb") as f:
            return f.read(4) == b"\x7fPKG"
    except OSError:
        return False


def _importar_vitadecrypt(nativ=None):
    cands = []
    if nativ:
        cands.append(Path(nativ))
    here = Path(__file__).resolve().parent
    for sub in here.parent.iterdir() if here.parent.is_dir() else ():
        if sub.is_dir() and "nativ" in sub.name.lower():
            cands.extend((sub, sub / "ProjectNativ", sub / "Project Nativ"))
    for base in cands:
        dec = base / "decrypt"
        pipe = base / "pipeline"
        if (dec / "vitadecrypt" / "pkg.py").is_file():
            for p in (str(dec), str(pipe)):
                if p not in sys.path:
                    sys.path.insert(0, p)
            break
    try:
        from vitadecrypt import game as GAME, pkg as PKG, rif as RIF  # type: ignore
        return GAME, PKG, RIF
    except Exception as e:
        raise ErroFonte(
            f"nao consegui carregar o leitor de PKG do Project Nativ ({e}). "
            "Execute pelo Python do Project Nativ ou passe --nativ <pasta do ProjectNativ>."
        )


def _ler_rif_valido(arq, RIF):
    try:
        sz = arq.stat().st_size
        if sz not in (RIF.RIF_SIZE, 2 * RIF.RIF_SIZE):
            return None
        raw = arq.read_bytes()[:RIF.RIF_SIZE]
        info = RIF.parse_rif(raw)
        return info if info.title_id == TITLE else None
    except Exception:
        return None


def _achar_licenca(pkg_path, info, extra_dirs, nativ, licenca, RIF):
    if licenca:
        lp = Path(os.path.expandvars(os.path.expanduser(str(licenca))))
        if lp.is_file():
            ri = _ler_rif_valido(lp, RIF)
            if ri is None:
                raise ErroFonte(f"{lp}: nao e um arquivo de licenca (.rif/work.bin) valido para {TITLE}")
            return lp
        if lp.is_dir():
            extra_dirs = [lp] + list(extra_dirs)
        else:
            raise ErroFonte(f"nao achei a licenca informada em {lp}")

    candidatos_dirs = []
    for d in list(extra_dirs) + [pkg_path.parent, pkg_path.parent.parent]:
        if d:
            dp = Path(d)
            if dp.is_dir():
                candidatos_dirs.append(dp)
                pkg_sub = dp / "sce_sys" / "package"
                if pkg_sub.is_dir():
                    candidatos_dirs.append(pkg_sub)

    # Biblioteca do Project Nativ (licenses/ e decrypted/PCSB00098/license.rif)
    if nativ:
        try:
            import datadir  # type: ignore
            lib = Path(datadir.library_dir(str(nativ)))
            lic_dir = lib / "licenses"
            if lic_dir.is_dir():
                cid_rif = lic_dir / f"{info.content_id}.rif"
                if cid_rif.is_file():
                    candidatos_dirs.insert(0, lic_dir)
                else:
                    candidatos_dirs.append(lic_dir)
            dec_rif = lib / "decrypted" / TITLE / "license.rif"
            if dec_rif.is_file():
                candidatos_dirs.append(dec_rif.parent)
        except Exception:
            pass

    vistos = set()
    achados = []
    for d in candidatos_dirs:
        key = str(d).lower()
        if key in vistos:
            continue
        vistos.add(key)
        try:
            itens = sorted(d.iterdir())
        except OSError:
            continue
        for f in itens:
            if not f.is_file():
                continue
            ri = _ler_rif_valido(f, RIF)
            if ri is not None:
                prio = 0 if ri.content_id == info.content_id else 1
                achados.append((prio, f.name.lower(), f))
    if achados:
        achados.sort(key=lambda x: (x[0], x[1]))
        return achados[0][2]
    return None


def _inspecionar_pkg(pkg_path, nativ=None):
    _GAME, PKG, _RIF = _importar_vitadecrypt(nativ)
    try:
        return PKG.peek_pkg(str(pkg_path))
    except PKG.PkgError as e:
        msg = str(e)
        if "ext-header" in msg or "unsupported content type" in msg:
            raise ErroPs3(
                f"{pkg_path.name}: este PKG nao parece ser uma atualizacao do PS Vita (pode ser um PKG de PS3 ou corrompido: {msg})."
            )
        raise ErroFonte(f"{pkg_path.name}: PKG invalido ({msg})")


def _copiar_patch_extraido(origem, destino):
    destino = Path(destino)
    for m in MODULOS:
        src = origem / "sce_module" / m
        if src.is_file():
            dst = destino / "sce_module" / m
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            elf = origem / "sce_module" / (m + ".elf")
            if elf.is_file():
                shutil.copy2(elf, destino / "sce_module" / (m + ".elf"))
    for rel in ("eboot.bin", "eboot.bin.elf", "mai_moe/eboot_origin.bin", "sce_sys/param.sfo"):
        src = origem.joinpath(*rel.split("/"))
        if src.is_file():
            dst = destino.joinpath(*rel.split("/"))
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def _resolver_pkg_patch(pkg_path, log, nativ=None, licenca=None, extra_dirs=()):
    pkg_path = Path(pkg_path)
    GAME, PKG, RIF = _importar_vitadecrypt(nativ)
    info = _inspecionar_pkg(pkg_path, nativ)
    if info.title_id and info.title_id != TITLE:
        raise ErroFonte(f"{pkg_path.name}: este PKG e do titulo {info.title_id}, nao de {TITLE}")
    if info.kind == "app":
        raise ErroFonte(
            f"{pkg_path.name}: este PKG e o jogo base ({info.title_id}), nao a atualizacao 1.01."
        )
    if info.kind != "patch":
        raise ErroFonte(f"{pkg_path.name}: este PKG e do tipo '{info.kind}', nao uma atualizacao 1.01.")

    destino = _cache_dir(pkg_path) / "patch"
    pronto_elf = (destino / "eboot.bin.elf").is_file() or (destino / "mai_moe" / "eboot_origin.bin").is_file()
    if not _faltas_patch(destino) and (pronto_elf or not _eboot_criptografado(destino / "eboot.bin")):
        log(f"Atualizacao .pkg (cache): {pkg_path.name} -> {destino}")
        return str(destino)

    log(f"Extraindo atualizacao .pkg ({pkg_path.name}, v{info.app_version or '?'}) -> {destino}")
    with tempfile.TemporaryDirectory(prefix="d3_pkg_") as td:
        tmp_raw = Path(td) / "raw"
        try:
            PKG.extract_pkg(str(pkg_path), str(tmp_raw))
        except PKG.PkgError as e:
            raise ErroFonte(f"{pkg_path.name}: erro ao extrair PKG ({e})")

        if not (tmp_raw / "sce_pfs" / "files.db").is_file() and _patch_dir_valido(tmp_raw):
            shutil.rmtree(destino, ignore_errors=True)
            _copiar_patch_extraido(tmp_raw, destino)
        else:
            wb_pkg = tmp_raw / "sce_sys" / "package" / "work.bin"
            rif_path = wb_pkg if _ler_rif_valido(wb_pkg, RIF) else _achar_licenca(pkg_path, info, extra_dirs, nativ, licenca, RIF)
            if rif_path is None:
                raise ErroFonte(
                    f"{pkg_path.name}: atualizacao .pkg protegida por PFS sem licenca (.rif/work.bin) de {TITLE}. "
                    "Coloque work.bin ou *.rif ao lado do .pkg (ou em sce_sys/package/work.bin do jogo), "
                    "importe a licenca no Project Nativ, ou passe --licenca <arquivo>."
                )
            tmp_dec = Path(td) / "dec"
            try:
                ginfo = GAME.convert_game(str(pkg_path), str(tmp_dec), license_path=str(rif_path))
            except Exception as e:
                raise ErroFonte(f"{pkg_path.name}: falha ao descriptografar PKG ({e})")
            if ginfo.selfs_failed:
                raise ErroFonte(
                    f"{pkg_path.name}: falha ao descriptografar {ginfo.selfs_failed} executavel(is) do PKG "
                    "(licenca incompatível ou arquivo corrompido)."
                )
            shutil.rmtree(destino, ignore_errors=True)
            _copiar_patch_extraido(tmp_dec, destino)

    faltas = _faltas_patch(destino)
    if faltas:
        raise ErroFonte(f"{pkg_path.name}: atualizacao extraida incompleta (falta {', '.join(faltas)})")
    return str(destino)


def _eboot_criptografado(p):
    try:
        with open(p, "rb") as f:
            b = f.read(4)
        return b not in (b"SCE\x00", b"\x7fELF")
    except OSError:
        return False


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
        if TITLE.lower() + "_patch" in r or "patch/" + TITLE.lower() in r:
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
        if r.endswith(TITLE.lower() + "/"):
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
            "Use um dump descriptografado do PS Vita, ou o criptografado com a licenca (work.bin)."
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


def _resolver_patch(entrada, log, nativ=None, licenca=None, extra_dirs=()):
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
    if _eh_pkg(p):
        return _resolver_pkg_patch(p, log, nativ=nativ, licenca=licenca, extra_dirs=extra_dirs)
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


def _achar_pkg_ou_zip_patch(diretorios):
    vistos = set()
    pkgs, zips = [], []
    for d in diretorios:
        dp = Path(d)
        if not dp.is_dir():
            continue
        for x in sorted(dp.iterdir()):
            if not x.is_file():
                continue
            k = str(x).lower()
            if k in vistos:
                continue
            vistos.add(k)
            suf = x.suffix.lower()
            if suf == ".pkg" or _eh_pkg(x):
                pkgs.append(x)
            elif suf in (".zip", ".vpk"):
                zips.append(x)
    return pkgs, zips


def _patch_de_candidatos(atualizacao, candidatos, log, contexto, nativ=None, licenca=None, extra_dirs=(), scan_dirs=(), fallback_base=None):
    if atualizacao:
        return _resolver_patch(atualizacao, log, nativ=nativ, licenca=licenca, extra_dirs=extra_dirs)
    vistos = set()
    erros = []
    for c in candidatos:
        c = Path(c)
        for tentativa in (c, Path(str(c) + ".zip"), Path(str(c) + ".vpk"), Path(str(c) + ".pkg")):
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
                    return _resolver_patch(tentativa, log, nativ=nativ, licenca=licenca, extra_dirs=extra_dirs)
                except ErroFonte as e:
                    erros.append(str(e))
    pkgs, zips = _achar_pkg_ou_zip_patch(scan_dirs)
    for arq in pkgs + zips:
        chave = str(arq).lower()
        if chave in vistos:
            continue
        vistos.add(chave)
        try:
            return _resolver_patch(arq, log, nativ=nativ, licenca=licenca, extra_dirs=extra_dirs)
        except ErroFonte as e:
            erros.append(str(e))
    if erros:
        for msg in erros:
            if "PFS sem licenca" in msg or "PKG" in msg:
                raise ErroFonte(msg)
    if fallback_base is not None:
        fb = Path(fallback_base)
        if fb.is_dir() and _patch_dir_valido(fb):
            return str(fb)
    raise ErroFonte(
        f"{contexto}: achei o jogo, mas falta a atualizacao 1.01 (pasta _patch ou .pkg/.zip/.vpk da 1.01). "
        "Coloque a pasta com _patch no fim (ou a atualizacao .pkg/.zip/.vpk) ao lado do port, ou passe --atualizacao <pasta|arquivo>."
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


def _abrir_com_licenca(app, patch, destino, log, nativ, licenca):
    """Jogo (e atualizacao, se houver) ainda criptografados, com a licenca do proprio dump: abre com o leitor do Nativ em destino/base e destino/patch."""
    GAME, _PKG, RIF = _importar_vitadecrypt(nativ)
    lic = next((Path(x) for x in (licenca, app / "sce_sys" / "package" / "work.bin") if x and Path(x).is_file()), None)
    if lic is None or _ler_rif_valido(lic, RIF) is None:
        raise ErroFonte(f"o dump de {TITLE} esta criptografado e protegido por PFS sem licenca (sce_sys/package/work.bin). Use --licenca <work.bin|.rif> do seu jogo.")
    for origem, nome in ((app, "base"), (patch, "patch")):
        if origem is None:
            continue
        saida, tmp = destino / nome, destino / (nome + ".parte")
        shutil.rmtree(tmp, ignore_errors=True)
        log(f"Abrindo {'a atualizacao' if nome == 'patch' else 'o jogo'} com a licenca do dump -> {saida}")
        try:
            info = GAME.convert_game(str(origem), str(tmp), license_path=str(lic))
        except Exception as e:
            shutil.rmtree(tmp, ignore_errors=True)
            raise ErroFonte(f"falha ao abrir {origem.name} com a licenca ({e})")
        if info.selfs_failed:
            raise ErroFonte(f"falha ao abrir {info.selfs_failed} executavel(is): a licenca nao e a deste dump ou ha arquivo corrompido")
        shutil.rmtree(saida, ignore_errors=True)
        os.rename(tmp, saida)


def _arquivo_com_licenca(conteudo, log, nativ, licenca):
    """ZIP/ISO com app/ (e patch/) criptografados; devolve (base, patch ou None)"""
    raizes = [k[:-len("sce_pfs/files.db")] for k in conteudo.itens if k.endswith("sce_pfs/files.db")]
    app = next((r for r in raizes if r + "data/start.dat" in conteudo.itens), None)
    if app is None:
        return None
    patch = next((r for r in raizes if r != app and r + "eboot.bin" in conteudo.itens and r + "sce_module/libc.suprx" in conteudo.itens), None)
    cache = _cache_dir(conteudo.caminho)
    base, pat = cache / "base", cache / "patch"
    if not ((base / "Data" / "START.dat").is_file() and (patch is None or _patch_dir_valido(pat))):
        cru = cache / "cru"
        for prefixo, nome in ((app, "app"), (patch, "patch")):
            if prefixo is not None:
                alvos = [a for k, a in conteudo.itens.items() if k.startswith(prefixo)]
                _extrair_alvos(conteudo, alvos, prefixo, cru / nome, "dump criptografado", log)
        _abrir_com_licenca(cru / "app", cru / "patch" if patch is not None else None, cache, log, nativ, licenca)
        shutil.rmtree(cru, ignore_errors=True)
    return base, pat if patch is not None else None


def _pasta_com_licenca(p, log, nativ, licenca):
    """o mesmo, em pastas: PCSE00022 (ou app/PCSE00022) com sce_pfs dentro; devolve (base, patch ou None) ou None"""
    app = next((d for d in (p, p / TITLE, p / "app" / TITLE) if (d / "sce_pfs" / "files.db").is_file() and (d / "Data" / "START.dat").is_file()), None)
    if app is None:
        return None
    vizinhas = (app.parent / (TITLE + "_patch"), app.parent.parent / "patch" / TITLE, p / "patch" / TITLE)
    patch = next((d for d in vizinhas if (d / "sce_pfs" / "files.db").is_file() and (d / "eboot.bin").is_file()), None)
    aberta = next((d for d in vizinhas if patch is None and _patch_dir_valido(d) and not (d / "sce_pfs").exists()), None)
    cache = _cache_dir(app / "Data" / "START.dat")
    base, pat = cache / "base", cache / "patch"
    if not ((base / "Data" / "START.dat").is_file() and (patch is None or _patch_dir_valido(pat))):
        _abrir_com_licenca(app, patch, cache, log, nativ, licenca)
    return base, pat if patch is not None else aberta


def _resolver_arquivo(arquivo, atualizacao, pastas_patch, log, nativ=None, licenca=None):
    arquivo = Path(arquivo)
    if _eh_pkg(arquivo):
        info = _inspecionar_pkg(arquivo, nativ)
        if info.kind == "patch":
            for cand_dir in [arquivo.parent, arquivo.parent.parent] + [Path(x).parent for x in pastas_patch] + list(pastas_patch):
                dp = Path(cand_dir)
                if not dp.is_dir():
                    continue
                if (dp / TITLE / "Data" / "START.dat").is_file():
                    jogo = str(dp / TITLE)
                    patch = _resolver_pkg_patch(arquivo, log, nativ=nativ, licenca=licenca, extra_dirs=[Path(jogo), dp, arquivo.parent])
                    return _validar_pastas(jogo, patch, log)
                if (dp / "Data" / "START.dat").is_file():
                    jogo = str(dp)
                    patch = _resolver_pkg_patch(arquivo, log, nativ=nativ, licenca=licenca, extra_dirs=[dp, dp.parent, arquivo.parent])
                    return _validar_pastas(jogo, patch, log)
                for arq in sorted(dp.iterdir()):
                    if arq.is_file() and arq.suffix.lower() in (".iso", ".zip", ".vpk") and arq.resolve() != arquivo.resolve():
                        try:
                            return _resolver_arquivo(arq, str(arquivo), pastas_patch, log, nativ=nativ, licenca=licenca)
                        except ErroFonte:
                            pass
            raise ErroFonte(
                f"{arquivo.name}: achei a atualizacao .pkg de {TITLE}, mas falta o jogo base ({TITLE} em pasta, ISO, ZIP ou VPK) ao lado."
            )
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
                f"{arquivo.name}: nao achei Data/START.dat do jogo dentro do arquivo."
            )
        aberto = _arquivo_com_licenca(conteudo, log, nativ, licenca)
        if aberto is not None:
            destino_base, patch = aberto
            if atualizacao or patch is None:
                patch = _patch_de_candidatos(
                    atualizacao, [arquivo.parent / (TITLE + "_patch"), arquivo.parent.parent / (TITLE + "_patch")] + list(pastas_patch), log, arquivo.name,
                    nativ=nativ, licenca=licenca, extra_dirs=[destino_base, arquivo.parent], scan_dirs=[arquivo.parent],
                )
            return _validar_pastas(destino_base, patch, log)
        chave_start = base + "data/start.dat"
        _checar_start(conteudo.ler_inicio(chave_start, 7), f"{arquivo.name}:{chave_start}")
        cache = _cache_dir(arquivo)
        destino_base = cache / "base"
        _extrair_base(conteudo, base, destino_base, log)
        candidatos = [arquivo.parent / (TITLE + "_patch"), arquivo.parent.parent / (TITLE + "_patch")] + list(pastas_patch)
        extra_dirs = [destino_base, arquivo.parent, arquivo.parent.parent] + [Path(x).parent for x in pastas_patch]
        if atualizacao:
            patch = _resolver_patch(atualizacao, log, nativ=nativ, licenca=licenca, extra_dirs=extra_dirs)
        elif prefixo_patch is not None and prefixo_patch != base:
            destino_patch = cache / "patch"
            _extrair_patch(conteudo, prefixo_patch, destino_patch, log)
            patch = str(destino_patch)
        else:
            fallback = None
            if prefixo_patch == base:
                destino_patch = cache / "patch"
                _extrair_patch(conteudo, prefixo_patch, destino_patch, log)
                fallback = destino_patch
            patch = _patch_de_candidatos(
                None, candidatos, log, arquivo.name, nativ=nativ, licenca=licenca,
                extra_dirs=extra_dirs, scan_dirs=[arquivo.parent] + [Path(x).parent for x in pastas_patch],
                fallback_base=fallback,
            )
        log(f"Arquivo do jogo: {arquivo}")
        log(f"Cache da extracao: {cache} (pode apagar depois de preparar)")
        return _validar_pastas(destino_base, patch, log)
    finally:
        conteudo.fechar()


def _resolver_pasta(p, atualizacao, pastas_patch, log, nativ=None, licenca=None):
    aberto = _pasta_com_licenca(p, log, nativ, licenca)
    if aberto is not None:
        base, patch = aberto
        if atualizacao or patch is None:
            patch = _patch_de_candidatos(
                atualizacao, [p / (TITLE + "_patch"), p.parent / (TITLE + "_patch")] + list(pastas_patch), log, str(p),
                nativ=nativ, licenca=licenca, extra_dirs=[base, p, p.parent], scan_dirs=[p, p.parent],
            )
        return _validar_pastas(base, patch, log)
    base_sub = p / TITLE
    if (base_sub / "Data" / "START.dat").is_file():
        extra_dirs = [base_sub, p, p.parent] + [Path(x).parent for x in pastas_patch]
        scan_dirs = [p] + [Path(x).parent for x in pastas_patch]
        patch = _patch_de_candidatos(
            atualizacao, [p / (TITLE + "_patch"), p.parent / (TITLE + "_patch")] + list(pastas_patch),
            log, str(p), nativ=nativ, licenca=licenca, extra_dirs=extra_dirs, scan_dirs=scan_dirs, fallback_base=base_sub,
        )
        return _validar_pastas(base_sub, patch, log)
    if (p / "Data" / "START.dat").is_file():
        extra_dirs = [p, p.parent] + [Path(x).parent for x in pastas_patch]
        scan_dirs = [p.parent] + [Path(x).parent for x in pastas_patch]
        patch = _patch_de_candidatos(
            atualizacao, [p.parent / (TITLE + "_patch")] + list(pastas_patch),
            log, str(p), nativ=nativ, licenca=licenca, extra_dirs=extra_dirs, scan_dirs=scan_dirs, fallback_base=p,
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
                return _resolver_arquivo(arq, atualizacao, extra, log, nativ=nativ, licenca=licenca)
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


def abrir(entrada, atualizacao=None, pastas_patch=(), log=print, nativ=None, licenca=None):
    """Resolve a fonte do jogo e da atualizacao 1.01.

    entrada: pasta do dump (pai, PCSB00098, app0 ou pasta com a ISO/ZIP/VPK) ou arquivo ISO/ZIP/VPK/PKG.
    atualizacao: pasta/arquivo opcional com a atualizacao 1.01 (pasta, ZIP, VPK ou PKG).
    pastas_patch: pastas extras onde procurar PCSB00098_patch (ex.: ao lado do port).
    nativ: pasta do Project Nativ (usada para descriptografar .pkg via vitadecrypt).
    licenca: arquivo/pasta opcional (.rif ou work.bin) para atualizacao .pkg com PFS.
    Devolve (pasta_base, pasta_patch) prontas para o preparar.py (pastas originais ou cache extraido).
    """
    p = Path(os.path.expandvars(os.path.expanduser(str(entrada))))
    extras = [Path(x) for x in (pastas_patch or ())]
    if p.is_dir():
        return _resolver_pasta(p, atualizacao, extras, log, nativ=nativ, licenca=licenca)
    if p.is_file():
        return _resolver_arquivo(p, atualizacao, extras, log, nativ=nativ, licenca=licenca)
    raise ErroFonte(f"nao achei o dump nem o arquivo em {p}")