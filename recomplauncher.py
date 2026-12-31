# -*- coding: utf-8 -*-
"""O port aberto pelo RecompLauncher (https://recomplauncher.com): o que o recomplauncher.json da raiz chama.

  iniciar.py --preparar --jogo=<...> [--atualizacao=<...>] [--licenca=<...>] [--firmware=<...>] [--texturas=<...>] [--pixel=<...>]
      o Easy Setup deles: sem janela, sem perguntas, com linhas "progress <0-1> <texto>". Sai com 0 quando o jogo esta pronto.
      Um arquivo errado vira "wrong-input <id> <motivo>", e a pessoa troca so aquele. Os textos sao em ingles: aparecem na tela deles.
  iniciar.py --jogar
      o Play deles: abre o jogo direto e so termina quando ele fecha (a copia dos saves e feita nessa hora).

O RecompLauncher passa RECOMPLAUNCHER_DATA (recompdata, dentro da pasta do jogo): tudo que o port grava vai para la. usa_pasta_de_dados()
aponta o Nativ e o preparar.py para ela. Fora do RecompLauncher nada disto muda.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TITULOS = ("PCSB00098", "PCSE00022")
SEM_JOGO = 20                        # exit_codes do recomplauncher.json
# o que muda o jogo montado: igual ao da ultima vez, nao ha nada a refazer
_FONTES = ("preparar.py", "regioes.py", "traduzir.py", "packs", "traducao")


def usa_pasta_de_dados(port):
    """biblioteca, configuracoes e extracao temporaria dentro de recompdata; devolve a pasta, ou None fora do RecompLauncher.
    Sem a variavel, vale a recompdata ja preparada: e a pessoa abrindo por fora o launcher que o RecompLauncher instalou."""
    d = os.environ.get("RECOMPLAUNCHER_DATA") or ((Path(port) / "recompdata" / "setup.json").is_file() and Path(port) / "recompdata")
    if not d:
        return None
    d = Path(d).resolve()
    os.environ["RECOMPLAUNCHER_DATA"] = str(d)        # (preparar.py)
    os.environ["DISGAEA3_CACHE"] = str(d / "cache" / "dump")
    os.environ["ATIV_DUMP"] = str(d / "library")
    os.environ["ATIV_PREFS"] = str(d / "settings")
    os.environ["RECOMP_SETTINGS_SHARED"] = str(d / "settings" / "settings.ini")
    for p in (d / "library", d / "settings"):
        p.mkdir(parents=True, exist_ok=True)
    return d


# ---- Easy Setup
def _diz(texto):
    print(texto, flush=True)


def _progresso(n, texto):
    _diz(f"progress {n:.2f} {texto}")


def versao_do_preparo(port, nativ_ver=""):
    """o resumo de tudo que entra no jogo montado, menos a copia da pessoa"""
    h = hashlib.sha256(nativ_ver.encode())
    for nome in _FONTES:
        p = Path(port) / nome
        for f in sorted(p.rglob("*")) if p.is_dir() else [p]:
            if f.is_file() and "__pycache__" not in f.parts:
                h.update(f.relative_to(port).as_posix().encode() + b"\0" + hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()


def identidade(caminho):
    """a mesma copia de antes? caminho, tamanho e data (numa pasta, os do START.dat e do param.sfo)"""
    if not caminho:
        return None
    p = Path(caminho)
    alvos = [p]
    if p.is_dir():
        alvos = sorted(q for t in ("", *TITULOS, *(t + "_patch" for t in TITULOS), "patch")
                       for q in (p / t / "Data" / "START.dat", p / t / "sce_sys" / "param.sfo", p / t / "eboot.bin") if q.is_file())
    return [str(p), [[q.stat().st_size, q.stat().st_mtime_ns] for q in alvos if q.exists()]]


# (o que o preparar.py escreve, quanto ja andou, o texto na tela)
_ETAPAS = (
    ("Executavel 1.01 conferido", 0.12, "Update 1.01 checked"),
    ("Copiando o jogo", 0.14, "Copying the game's files"),
    ("Pack instalado", 0.22, "Reading the game's program"),
    ("Gerando traducao", 0.26, "Building the Portuguese text"),
    ("Instalando firmware", 0.30, "Reading the firmware modules"),
    ("O jogo ja esta importado", 0.30, "Updating the game"),
    ("== ready", 0.35, "Updating the game's code"),
    ("== analyze", 0.35, "Analyzing the game's code"),
    ("== recompile", 0.45, "Recompiling the game's code"),
    ("== build", 0.55, "Compiling the game (this is the longest step)"),
)


def _etapa(linha):
    return next(((n, t) for marca, n, t in _ETAPAS if linha.startswith(marca)), None)


def entrada_errada(erro, tem):
    """(o id da entrada do recomplauncher.json, o motivo) para um erro do preparar.py; None quando a culpa nao e de um arquivo"""
    if "falta a atualizacao 1.01" in erro or "nenhum executavel da atualizacao 1.01" in erro:
        return "update", "This game is version 1.00, or its program was modified. Choose the 1.01 update: its folder, a .zip/.vpk or the .pkg."
    if "PFS sem licenca" in erro:
        if tem.get("atualizacao", "").lower().endswith(".pkg"):
            return "license", "This update is encrypted. Choose your own game's license (work.bin or .rif)."
        return "game", "This copy is still encrypted and has no license in it. Choose a decrypted dump, or one with sce_sys/package/work.bin."
    if "licenca" in erro:
        return ("license" if tem.get("licenca") else "game"), "This license doesn't open the game. Choose the work.bin or .rif of the same copy."
    if "firmware" in erro:
        return "firmware", "The firmware could not be read. Choose the PS Vita's PSVUPDAT.PUP from Sony's website, not the PS3's."
    if re.search(r"este PKG|PKG invalido|extrair PKG|descriptografar PKG|atualizacao 1\.01|atualizacao extraida", erro):
        return ("update" if tem.get("atualizacao") else "game"), "This isn't the 1.01 update of the game, or it is incomplete. Both must be European (PCSB00098) or American (PCSE00022)."
    if re.search(r"PS3|dump|criptografad|START\.dat|ISO|ZIP|VPK|PKG", erro):
        return "game", "This isn't a readable PS Vita dump of Disgaea 3: Absence of Detention (PCSB00098 or PCSE00022)."
    return None


def _versao_em_uso(dados, titulo):
    """version/<titulo>: o recomplauncher.json escolhe por ele a pasta de logs (EU ou US)"""
    pasta = dados / "version"
    pasta.mkdir(parents=True, exist_ok=True)
    for t in TITULOS:
        if t == titulo:
            (pasta / t).write_text(t + "\n", encoding="ascii")
        else:
            (pasta / t).unlink(missing_ok=True)


def _abre(core, cmd):
    return subprocess.Popen(cmd, cwd=str(core.PORT_DIR), env=dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1"), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=core.NO_WINDOW)


def _texturas(core, registro, antes, tem, novos, packs):
    """os packs de textura escolhidos, com o jogo ja montado; e o fim do preparo"""
    paths = core.resolve_paths()
    for k in novos:
        _progresso(0.98, "Installing the texture pack")
        p = _abre(core, [sys.executable, str(core.PORT_DIR / "vita3k_pack.py"), "--origem", tem[k], "--pasta", str(paths["textures"]),
                         "--vita-data", str(Path(paths["app0"]) / "Data")])
        for linha in p.stdout:
            _diz(linha.rstrip())
        if p.wait():
            _diz(f"wrong-input {'textures' if k == 'texturas' else k} This texture pack could not be installed. Choose another file, or remove it: the game plays without it.")
            return 4
        antes["packs"] = {**(antes.get("packs") or {}), k: packs[k]}
        registro.write_text(json.dumps(antes, indent=1) + "\n", encoding="utf-8")
    _progresso(1, "Ready to play")
    return 0


def preparar(core, args):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")   # o cano do Windows vem em cp1252
    dados = core.DADOS_DIR
    if not core.NO_RECOMPLAUNCHER:
        _diz("--preparar is RecompLauncher's setup step: RECOMPLAUNCHER_DATA is not set.")
        return 2
    tem = {}
    for a in args:
        m = re.fullmatch(r"--(jogo|atualizacao|licenca|firmware|texturas|pixel)=(.+)", a)
        if m:
            tem[m[1]] = m[2]
    _progresso(0.01, "Checking your files")
    pronto, registro = dados / "ready.json", dados / "setup.json"   # ready.json so existe com o jogo pronto (prepare.done)
    try:
        antes = json.loads(registro.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        antes = {}
    versao = versao_do_preparo(core.PORT_DIR, core.NATIV_VER)
    copia = {k: identidade(tem.get(k)) for k in ("jogo", "atualizacao")}
    mesma = bool(antes) and (not tem.get("jogo") or copia == antes.get("copia"))   # sem a copia: a pessoa a apagou depois de montar
    packs = {k: identidade(tem[k]) for k in ("texturas", "pixel") if tem.get(k)}
    ja_postos = antes.get("packs") or {}
    novos = [k for k in packs if packs[k] != ja_postos.get(k)]
    titulo = antes.get("titulo")
    montado = False
    if titulo in core.TITULOS:
        core.usa_titulo(titulo)
        montado = mesma and pronto.is_file() and antes.get("versao") == versao and core.is_installed(core.resolve_paths())
        if montado and not novos:
            _progresso(1, "Already built")
            return 0

    nativ = core.find_nativ()
    if nativ is None:
        _diz("The ProjectNativ folder is missing from this release. Reinstall the game in RecompLauncher.")
        return 3
    for k, ident, tipos, motivo in (
            ("firmware", "firmware", ("firmware",), "This isn't the PS Vita's PSVUPDAT.PUP. The PS3's has the same name."),
            ("licenca", "license", ("licenca",), "This isn't a license of Disgaea 3: Absence of Detention (work.bin or .rif)."),
            ("atualizacao", "update", ("atualizacao",), "This isn't the 1.01 update of the game."),
            ("texturas", "textures", ("texturas",), "This isn't a texture pack. Choose vita3k_pack.zip."),
            ("pixel", "pixel", ("texturas",), "This isn't a texture pack. Choose pixel_perfeito_pack.zip.")):
        p = Path(tem[k]) if tem.get(k) else None
        if p and p.is_file() and core.tipo_instalacao(p) not in tipos:
            _diz(f"wrong-input {ident} {motivo}")
            return 4
    if montado:                        # so chegou um pack de texturas
        return _texturas(core, registro, antes, tem, novos, packs)
    cmd = [sys.executable, str(core.PORT_DIR / "preparar.py"), "--nativ", str(nativ)]
    # o jogo ja esta na biblioteca (outra versao do port, a mesma copia): monta de novo dali, sem a copia da pessoa
    if mesma and titulo in core.TITULOS and core.na_biblioteca(core.resolve_paths()):
        cmd += ["--da-biblioteca", titulo]
    elif tem.get("jogo"):
        cmd += [x for k, op in (("jogo", "--dump"), ("atualizacao", "--atualizacao"), ("licenca", "--licenca")) if tem.get(k) for x in (op, tem[k])]
    else:
        _diz("wrong-input game The game is no longer in RecompLauncher's folder. Choose your copy again.")
        return 4
    if tem.get("firmware"):
        cmd += ["--firmware", tem["firmware"]]

    pronto.unlink(missing_ok=True)     # um preparo interrompido nunca parece pronto
    _progresso(0.03, "Reading your copy")
    p = _abre(core, cmd)
    erro, ultima, n, texto, compilados = "", "", 0.02, "", 0
    for linha in p.stdout:
        linha = linha.rstrip()
        if not linha.strip():
            continue
        _diz(linha)
        ultima = linha.strip()
        if ultima.startswith("ERRO:"):
            erro = ultima[5:].strip()
        if e := _etapa(linha):
            n, texto = max(n, e[0]), e[1]
            compilados = 0
            _progresso(n, texto)
        elif n >= 0.35 and re.match(r"  \S.*\.(c|cpp)( \(|$)", linha):
            compilados += 1            # um arquivo compilado: anda devagar ate perto do fim, sem prometer o total
            if compilados % 10 == 0:
                _progresso(n + (0.97 - n) * compilados / (compilados + 150), texto)
        elif n < 0.12 and linha.startswith(("Extraindo", "Atualizacao", "Descriptografando", "Abrindo")):
            _progresso(0.05, "Unpacking your copy")
    rc = p.wait()
    if rc:
        erro = erro or ultima
        if ruim := entrada_errada(erro, tem):
            _diz("wrong-input {} {}".format(*ruim))
        _diz(f"The game could not be built. The port says: {erro}")
        _diz(f"The full log is preparar.log, in {dados}")
        return rc if 0 < rc < 126 else 1
    titulo = core.titulo_preparado() or titulo or TITULOS[0]
    cfg = core.load_config()
    core.usa_titulo(titulo, cfg)
    paths = core.resolve_paths()
    if not core.is_installed(paths):
        _diz("Setup stopped: the game was not built.")
        return 1
    core.apply_state(paths, dict(core.load_state(paths, cfg), native_res=False), cfg)   # a pagina do jogo no RecompLauncher mostra o que o port usa de verdade
    _versao_em_uso(dados, titulo)
    antes = {"titulo": titulo, "versao": versao, "copia": copia if tem.get("jogo") else antes.get("copia"), "packs": ja_postos if mesma else {}}
    registro.write_text(json.dumps(antes, indent=1) + "\n", encoding="utf-8")
    pronto.write_text(json.dumps({"title": titulo}) + "\n", encoding="ascii")
    shutil.rmtree(dados / "cache" / "dump", ignore_errors=True)   # o que saiu da ISO/ZIP: a biblioteca ja tem tudo
    return _texturas(core, registro, antes, tem, novos if mesma else list(packs), packs)


# ---- Play
def jogar(core):
    """abre o jogo e espera ele fechar; o codigo de saida e o do jogo"""
    cfg = core.load_config()
    core.escolhe_titulo(cfg)
    paths = core.resolve_paths()
    if not core.is_installed(paths):
        return SEM_JOGO
    state = core.load_state(paths, cfg)
    state["native_res"] = False        # a resolucao e a escolhida na pagina do jogo
    try:
        proc, logf, _cmd = core.launch_game(paths, state, cfg)
    except (OSError, RuntimeError) as e:
        core.log(f"jogar: {e}")
        return 1
    try:
        return proc.wait()
    finally:
        logf.close()
