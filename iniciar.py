#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Launcher do Disgaea 3 (PCSB00098) para o port nativo Project Nativ."""
import ctypes
import hashlib
import html
import json
import math
import mmap
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
import zipfile
from datetime import datetime
from pathlib import Path

import recomplauncher

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except Exception:
    tk = None

TITULOS = {"PCSB00098": "EU", "PCSE00022": "US"}   # as versoes que o port monta (regioes.py)
TITLE_ID = "PCSB00098"                            # a que esta em uso: escolhe_titulo()
GAME_NAME = "Disgaea 3: Absence of Detention"
FROZEN = bool(getattr(sys, "frozen", False))
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", "")) if FROZEN else Path(__file__).resolve().parent
PORT_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
DADOS_DIR = recomplauncher.usa_pasta_de_dados(PORT_DIR) or PORT_DIR   # instalado pelo RecompLauncher, tudo que o port grava vai para a pasta de dados dele
NO_RECOMPLAUNCHER = DADOS_DIR != PORT_DIR
CONFIG_PATH = DADOS_DIR / "launcher_config.json"
BACKUP_DIR = DADOS_DIR / "saves_backup"
LOG_PATH = DADOS_DIR / "launcher.log"
ENTRY_FALLBACK = {"PCSB00098": "0x812321bc", "PCSE00022": "0x81232278"}
DEFAULT_MODULES = ("libc", "libgxm_es4", "libgpu_es4", "libfios2", "libscemp4", "libsceavplayer")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DRY_RUN = os.environ.get("DISGAEA3_WATCHDOG_DRYRUN", "") == "1"


def log(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}\n")
    except OSError:
        pass


def python_command(nativ=None):
    cands = []
    if nativ:
        cands.append(Path(nativ) / "python" / "python.exe")
    cands.append(PORT_DIR / "ferramentas" / "python" / "python.exe")
    for cand in cands:
        if cand.is_file():
            return [str(cand)]
    me = Path(sys.executable).resolve()
    for name in ("python.exe", "python", "python3"):
        found = shutil.which(name)
        if found and Path(found).resolve() != me:
            return [found]
    py_launcher = shutil.which("py")
    if py_launcher:
        return [py_launcher, "-3"]
    return None


def read_ini(path):
    values = {}
    try:
        text = Path(path).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return values
    for line in text.splitlines():
        s = line.strip()
        if not s or s[0] in "#;" or "=" not in s:
            continue
        k, v = s.split("=", 1)
        values[k.strip()] = v.strip()
    return values


def write_ini(path, changes, tira=()):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        lines = ["# Disgaea 3 port launcher"]
    todo = dict(changes)
    out = []
    for line in lines:
        s = line.strip()
        if s and s[0] not in "#;" and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k in tira:
                continue
            if k in todo:
                out.append(f"{k} = {todo.pop(k)}")
                continue
        out.append(line)
    for k, v in todo.items():
        out.append(f"{k} = {v}")
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def find_nativ():
    env = os.environ.get("DISGAEA3_NATIV")
    if env and (Path(env) / "pipeline" / "vitarecomp.py").is_file():
        return Path(env).resolve()
    junto = PORT_DIR / "ProjectNativ"            # o que vem no ZIP do Windows; um ao lado da port, de antes, continua valendo
    junto = junto if (junto / "pipeline" / "vitarecomp.py").is_file() else None
    if NO_RECOMPLAUNCHER and junto:        # ao lado ficam os outros jogos do RecompLauncher
        return junto.resolve()
    parent = PORT_DIR.parent
    cands = []
    if parent.is_dir():
        for d in parent.iterdir():
            if not d.is_dir() or "nativ" not in d.name.lower():
                continue
            for sub in (d, d / "ProjectNativ", d / "Project Nativ"):
                if (sub / "pipeline" / "vitarecomp.py").is_file():
                    cands.append(sub)
            try:
                for sub in d.iterdir():
                    if sub.is_dir() and (sub / "pipeline" / "vitarecomp.py").is_file():
                        cands.append(sub)
            except OSError:
                pass
    if not cands:
        return junto and junto.resolve()
    return sorted(set(c.resolve() for c in cands), key=lambda p: str(p).lower(), reverse=True)[0]


def prefs_dir(nativ):
    if os.environ.get("ATIV_PREFS"):
        return Path(os.environ["ATIV_PREFS"])
    if nativ and (nativ / "portable.txt").is_file():
        return nativ / "settings"
    return Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming"))) / "ProjectNativ" / "Nativ"


def find_library(nativ):
    if os.environ.get("ATIV_DUMP"):
        return Path(os.environ["ATIV_DUMP"])
    if nativ and (nativ / "portable.txt").is_file():
        return nativ / "library"
    if nativ and (nativ / "dump").is_dir():
        return nativ / "dump"
    hub = read_ini(prefs_dir(nativ) / "hub.ini")
    if hub.get("library_dir") and Path(hub["library_dir"]).is_dir():
        return Path(hub["library_dir"])
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "ProjectNativ" / "Nativ" / "library"


def pack_modules(nativ):
    for p in ((nativ / "packs" / TITLE_ID / "pack.toml") if nativ else None, PORT_DIR / "packs" / "PCSB00098" / "pack.toml"):
        try:
            text = p.read_text(encoding="utf-8") if p else ""
        except OSError:
            continue
        m = re.search(r'^MODULES\s*=\s*"([^"]+)"', text, re.M)
        if m:
            return tuple(m.group(1).split())
    return DEFAULT_MODULES


def usa_titulo(titulo, cfg=None):
    global TITLE_ID
    TITLE_ID = titulo if titulo in TITULOS else "PCSB00098"
    if cfg is not None:
        cfg["titulo"] = TITLE_ID
        save_config(cfg)


def titulos_instalados():
    lib = find_library(find_nativ()) / "decrypted"
    return [t for t in TITULOS if (lib / t / "recomp" / "game_host.exe").is_file() and (lib / t / "app0" / "eboot.bin").is_file()]


def escolhe_titulo(cfg):
    """a versao usada da ultima vez, se ainda esta instalada; senao, a que estiver"""
    prontos = titulos_instalados()
    usa_titulo(cfg.get("titulo") if cfg.get("titulo") in prontos or not prontos else prontos[0])


def titulo_preparado():
    """a versao que o preparar.py acabou de montar, pelo log dele"""
    try:
        m = re.search(r"^Versao do jogo: (\w+)", (DADOS_DIR / "preparar.log").read_text(encoding="utf-8", errors="replace"), re.M)
    except OSError:
        return None
    return m[1] if m and m[1] in TITULOS else None


def resolve_paths(nativ=None):
    nativ = nativ or find_nativ()
    lib = find_library(nativ)
    base = lib / "decrypted" / TITLE_ID
    recomp = base / "recomp"
    pack = base / "app0" if (base / "app0" / "eboot.bin").is_file() else recomp / "fs" / "app0"   # a ligacao pode faltar: religa_jogo()
    return {
        "nativ": nativ, "lib": lib, "base": base, "recomp": recomp,
        "exe": recomp / "game_host.exe", "image": recomp / "game.img",
        "app0": pack, "settings": recomp / "settings.ini",
        "shared": prefs_dir(nativ) / "settings.ini",
        "saves": recomp / "fs" / "savedata0",
        "textures": base / "texturas", "orig": base / "texturas" / "originais",
        "hd": base / "texturas" / "hd", "pixel_perfeito": base / "texturas" / "pixel_perfeito",
        "vita3k": base / "texturas" / "vita3k",
        "session": recomp / "session.log",
        "prev": recomp / "session.prev.log",
        "start_pt": base / "traducao" / "START_pt.dat",
    }


def default_ui_lang():
    return "en"


def norm_ui_lang(value):
    t = str(value or "").strip().lower().replace("_", "-")
    if t in ("pt-br", "ptbr", "pt", "portugues", "português"):
        return "pt-BR"
    if t.startswith("en"):
        return "en"
    if t.startswith("es"):
        return "es"
    if t.startswith("ja") or t.startswith("jp"):
        return "ja"
    return None


def load_config():
    cfg = {"ui_lang": default_ui_lang(), "watchdog_enabled": True, "watchdog_minutes": 20, "native_res": False}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            cfg.update(data)
    except (OSError, ValueError):
        pass
    cfg["ui_lang"] = norm_ui_lang(cfg.get("ui_lang")) or default_ui_lang()
    return cfg


def save_config(cfg):
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as e:
        log(f"config: {e}")


def na_biblioteca(paths):
    """a copia do jogo na biblioteca serve para montar de novo sem o dump (preparar.py --da-biblioteca)"""
    b = Path(paths["base"])
    return all((b / f).is_file() for f in ("app0/eboot.bin.elf", "app0/Data/START.dat", "elf/eboot.bin.elf", "recomp/game.c"))


def args_da_biblioteca(paths):
    """os argumentos do preparar.py para montar de novo sem o dump, quando ele nao esta ao lado do port; [] se a copia da biblioteca nao serve"""
    return ["--da-biblioteca", TITLE_ID] if is_installed(paths) and na_biblioteca(paths) else []


# um texto que so existe no jogo montado com o codigo atual (packs/PCSB00098/d3_opcoes.c, 1.2.2). Troque quando uma versao nova mudar o jogo
# montado: atualizar so a pasta port nao o corrige, e muita gente nao sabe que precisa preparar de novo
MARCA_DO_JOGO = b"Closes the game and returns to the desktop."


def jogo_antigo(paths):
    """o jogo foi montado por uma versao anterior do port, sem as correcoes desta?"""
    try:
        with open(paths["exe"], "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            return m.find(MARCA_DO_JOGO) < 0
    except (OSError, ValueError):
        return False


def is_installed(paths):
    return bool(paths.get("exe") and paths["exe"].is_file() and paths["image"].is_file() and (paths["app0"] / "eboot.bin").is_file())


def screen_scale():
    h = 1080
    if os.name == "nt":
        try:
            h = int(ctypes.windll.user32.GetSystemMetrics(1)) or h
        except Exception:
            pass
    return max(1, min(6, (h + 543) // 544)), h


def monitor_hz():
    if os.name == "nt":
        try:
            user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
            user32.GetDC.restype = ctypes.c_void_p
            user32.GetDC.argtypes = [ctypes.c_void_p]
            user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            gdi32.GetDeviceCaps.argtypes = [ctypes.c_void_p, ctypes.c_int]
            hdc = user32.GetDC(None)
            hz = int(gdi32.GetDeviceCaps(hdc, 116)) if hdc else 0
            if hdc:
                user32.ReleaseDC(None, hdc)
            if 0 < hz < 1000:
                return hz
        except Exception:
            pass
    return 60


def norm_game_text(value):
    t = str(value or "").strip().lower().replace("_", "-")
    return "pt-BR" if t in ("pt-br", "ptbr", "pt", "portugues", "português") else "en"


def _mtime(path):
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return -1.0


CHAVES_DO_JOGO = ("skip_movies", "tex_nearest", "game_text")   # as que o launcher guarda no arquivo do proprio jogo


def load_state(paths, cfg):
    sh, gm = read_ini(paths["shared"]), read_ini(paths["settings"])
    gm = {**{k: sh[k] for k in CHAVES_DO_JOGO if k in sh}, **gm}   # mudadas dentro do jogo, elas passam para o arquivo comum
    def b(d, k, default):
        return str(d.get(k, "1" if default else "0")).strip() == "1"
    scale, _ = screen_scale()
    try:
        frv = int(str(sh.get("frame_rate", "60")).strip())
    except ValueError:
        frv = 60
    ini_newer = max(_mtime(paths["settings"]), _mtime(paths["shared"])) > _mtime(CONFIG_PATH) or NO_RECOMPLAUNCHER   # la, quem manda e a pagina do jogo
    ini_ui = norm_ui_lang(gm.get("ui_lang") or sh.get("ui_lang"))
    cfg_ui = norm_ui_lang(cfg.get("ui_lang"))
    ui_lang = (ini_ui if (ini_newer or not CONFIG_PATH.is_file()) and ini_ui else None) or cfg_ui or ini_ui or default_ui_lang()
    if CONFIG_PATH.is_file() and not ini_newer and cfg.get("game_text"):
        game_text = norm_game_text(cfg.get("game_text"))
    else:
        game_text = norm_game_text(gm.get("game_text", sh.get("game_text", cfg.get("game_text", "en"))))
    return {
        "ui_lang": ui_lang,
        "native_res": bool(cfg.get("native_res", False)),
        "render_scale": int(sh.get("render_scale", scale)) if str(sh.get("render_scale", scale)).isdigit() else scale,
        "aspect_ratio": sh.get("aspect_ratio", "native"),
        "hud_layout": sh.get("hud_layout", "edges"),
        "aspect": sh.get("aspect", "fit"),
        "fullscreen": b(sh, "fullscreen", True),
        "fsr": b(sh, "fsr", False),
        "post_aa": b(sh, "post_aa", True),
        "hd_textures": b(sh, "hd_textures", True),
        "tex_nearest": b(gm, "tex_nearest", False),
        "texture_dump": b(sh, "texture_dump", False),
        "full_res_world": b(sh, "full_res_world", True),
        "frame_gen": b(sh, "frame_gen", False),
        "sharpen": max(0.0, min(1.0, float(sh.get("sharpen", "0.35") or 0.35))),
        "frame_rate": 60 if frv >= 60 else 30,
        "skip_movies": b(gm, "skip_movies", True),
        "game_text": game_text,
        "watchdog_enabled": bool(cfg.get("watchdog_enabled", True)),
        "watchdog_minutes": int(cfg.get("watchdog_minutes", 20)) if str(cfg.get("watchdog_minutes", 20)).isdigit() else 20,
    }


def apply_state(paths, state, cfg):
    if state.get("native_res"):
        state["render_scale"], _ = screen_scale()
    shared = {
        "render_scale": int(state["render_scale"]),
        "aspect_ratio": state["aspect_ratio"],
        "hud_layout": state["hud_layout"],
        "aspect": state["aspect"],
        "fullscreen": 1 if state["fullscreen"] else 0,
        "fsr": 1 if state["fsr"] else 0,
        "post_aa": 0 if state["fsr"] else (1 if state.get("post_aa", True) else 0),
        "hd_textures": 1 if state["hd_textures"] else 0,
        "texture_dump": 1 if state["texture_dump"] else 0,
        "full_res_world": 1 if state["full_res_world"] else 0,
        "frame_gen": 1 if state["frame_gen"] else 0,
        "sharpen": f"{float(state['sharpen']):.2f}".rstrip("0").rstrip(".") or "0",
        "frame_rate": 60 if int(state.get("frame_rate", 60)) >= 60 else 30,
        "ui_lang": state["ui_lang"],
    }
    game = {
        "skip_movies": 1 if state["skip_movies"] else 0,
        "tex_nearest": 1 if state.get("tex_nearest") else 0,
        "ui_lang": state["ui_lang"],
        "game_language": "english_us",
        "game_text": norm_game_text(state.get("game_text")),
    }
    if NO_RECOMPLAUNCHER:              # um arquivo so, o que a pagina do jogo no RecompLauncher le e muda
        shared.update({k: game.pop(k) for k in CHAVES_DO_JOGO})
        write_ini(paths["settings"], game, tira=CHAVES_DO_JOGO)
    else:
        write_ini(paths["settings"], game)
    write_ini(paths["shared"], shared)
    cfg["ui_lang"] = state["ui_lang"]
    cfg["watchdog_enabled"] = bool(state["watchdog_enabled"])
    cfg["watchdog_minutes"] = int(state["watchdog_minutes"])
    cfg["native_res"] = bool(state["native_res"])
    cfg["game_text"] = norm_game_text(state.get("game_text"))
    save_config(cfg)


def resolve_entry(paths, cfg):
    version = ""
    try:
        version = (paths["base"] / "version").read_text(encoding="utf-8").strip()
    except OSError:
        pass
    version = f"{TITLE_ID} {version}"   # a entrada muda de uma versao do jogo para a outra
    if cfg.get("entry") and cfg.get("entry_version") == version:
        return cfg["entry"]
    data = paths["base"] / "analysis" / "eboot.data.json"
    entry = ENTRY_FALLBACK[TITLE_ID]
    try:
        d = json.loads(data.read_text(encoding="utf-8"))
        v = int(d["functions"]["module_start"]) & ~1
        entry = hex(v)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    cfg["entry"] = entry
    cfg["entry_version"] = version
    save_config(cfg)
    return entry


def game_env(paths, state, entry):
    env = os.environ.copy()
    mods = pack_modules(paths.get("nativ"))
    env.update({
        "RECOMP_TITLE": TITLE_ID,
        "RECOMP_GAME_NAME": GAME_NAME,
        "DISGAEA3_VERSAO": versao_instalada(),   # a versao que o RecompLauncher ve (packs/PCSB00098/d3_conquistas.c)
        "RECOMP_LOG": "0",
        "RECOMP_HITCH_LOG": "50",
        "RECOMP_STALL_PROF": "150",
        "RECOMP_ASPECT_HOOK": "1",
        "RECOMP_HUD_DRAWS": "2d",
        "RECOMP_FSR_SUPPORTED": "1",
        "RECOMP_D3_PAGE": "1",
        "RECOMP_GAME_OPTIONS": "frame_rate",
        "RECOMP_GAME_LANGUAGES": "english_us",
        "RECOMP_GAME_LANGUAGE": "english_us",
        "RECOMP_SKIP_MOVIES": "1" if state.get("skip_movies") else "0",
        "RECOMP_MODULES": ",".join(str(paths["recomp"] / (m + ".img")) for m in mods),
    })
    env.pop("RECOMP_D3_START", None)
    if norm_game_text(state.get("game_text")) == "pt-BR":
        start_pt = paths.get("start_pt")
        if start_pt and Path(start_pt).is_file():
            env["RECOMP_D3_START"] = str(Path(start_pt).resolve())
        else:
            log("game_text=pt-BR, mas START_pt.dat nao existe; usando o texto original em ingles")
    return env


def religa_jogo(paths):
    """O jogo le os arquivos por recomp/fs/app0, uma ligacao para a copia da biblioteca com o caminho absoluto. Ela e refeita quando a biblioteca
    mudou de lugar; num disco sem ligacoes (exFAT, e o Wine/Proton), vale o app0.link do Nativ (runtime/core/io.c), com o caminho relativo."""
    alvo, liga = paths["base"] / "app0", paths["recomp"] / "fs" / "app0"
    marca = liga.with_name("app0.link")
    if not (alvo / "eboot.bin").is_file() or os.path.realpath(liga) == os.path.realpath(alvo):
        return
    if liga.is_symlink():
        liga.unlink()
    elif os.path.lexists(liga):
        os.rmdir(liga)                 # tira a ligacao ou uma pasta vazia; numa pasta com arquivos ele falha e nada muda
    if marca.is_file():
        return
    liga.parent.mkdir(parents=True, exist_ok=True)
    try:
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(alvo), str(liga))
        else:
            os.symlink(alvo, liga)
    except OSError:
        if os.path.lexists(liga):      # o CreateJunction que falha deixa a pasta vazia
            os.rmdir(liga)
        marca.write_text(os.path.relpath(alvo, liga.parent) + "\n", encoding="utf-8")


def launch_game(paths, state, cfg):
    if not is_installed(paths):
        raise RuntimeError("instalacao_ausente")
    try:
        religa_jogo(paths)
    except OSError as e:
        log(f"ligacao do jogo: {e}")
    apply_state(paths, state, cfg)
    entry = resolve_entry(paths, cfg)
    paths["recomp"].mkdir(parents=True, exist_ok=True)
    if paths["session"].is_file():
        try:
            os.replace(paths["session"], paths["prev"])
        except OSError:
            pass
    logf = open(paths["session"], "ab")
    cmd = [str(paths["exe"]), "game.img", entry, "100000000000"]
    try:
        proc = subprocess.Popen(cmd, cwd=str(paths["recomp"]), env=game_env(paths, state, entry),
                                stdout=logf, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
    except Exception:
        logf.close()
        raise
    log(f"play pid={proc.pid} cmd={' '.join(cmd)} scale={state.get('render_scale')} skip={state.get('skip_movies')}")
    return proc, logf, cmd


# ---- relatorio de problema: logs, configuracoes e dados do PC em um ZIP local (nada e enviado)
REPORT_DIR = DADOS_DIR / "relatorios"
_REPORT_HEAD, _REPORT_TAIL = 1 << 20, 4 << 20   # de um log enorme vao o comeco e o fim


def _oculta_usuario(texto):
    """Troca o nome do usuario do Windows nos caminhos (C:\\Users\\nome): o relatorio costuma ir para uma issue publica."""
    return re.sub(r"(?i)([a-z]:[\\/]+(?:users|documents and settings)[\\/]+)[^\\/\r\n\"'<>|:*?]+", r"\1<usuario>", texto)


def _le_log(path):
    with open(path, "rb") as f:
        tam = f.seek(0, os.SEEK_END)
        f.seek(0)
        if tam <= _REPORT_HEAD + _REPORT_TAIL:
            data = f.read()
        else:
            data = f.read(_REPORT_HEAD)
            f.seek(tam - _REPORT_TAIL)
            data += b"\n\n[... %d bytes cortados ...]\n\n" % (tam - _REPORT_HEAD - _REPORT_TAIL) + f.read()
    return data.decode("utf-8", errors="replace")


def placas_de_video():
    """[(nome, versao do driver, data do driver)], pelo registro do Windows."""
    if os.name != "nt":
        return []
    import winreg
    out = []
    try:
        raiz = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}")
    except OSError:
        return out
    with raiz:
        for i in range(winreg.QueryInfoKey(raiz)[0]):
            nome = winreg.EnumKey(raiz, i)
            if not nome.isdigit():
                continue
            try:
                with winreg.OpenKey(raiz, nome) as k:
                    def valor(v):
                        try:
                            return str(winreg.QueryValueEx(k, v)[0])
                        except OSError:
                            return "?"
                    placa = (valor("DriverDesc"), valor("DriverVersion"), valor("DriverDate"))
            except OSError:
                continue
            if placa[0] != "?" and placa not in out:
                out.append(placa)
    return out


def info_relatorio(paths, cfg, rodando=False):
    linhas = [f"Disgaea 3 port {versao_instalada()}  ({TITLE_ID})", f"Data: {datetime.now():%Y-%m-%d %H:%M:%S}"]
    if os.name == "nt":
        v = sys.getwindowsversion()
        linhas.append(f"Windows: {v.major}.{v.minor}.{v.build}")
    linhas.append(f"CPU: {os.environ.get('PROCESSOR_IDENTIFIER', '?')} ({os.cpu_count()} threads)")
    placas = placas_de_video()
    linhas += [f"Placa de video: {n} | driver {v} | {d}" for n, v, d in placas] or ["Placa de video: ?"]
    linhas.append(f"Monitor: altura {screen_scale()[1]} px, {monitor_hz()} Hz")
    linhas.append(f"Instalado: {is_installed(paths)}   Jogo aberto agora: {bool(rodando)}")
    exe = _mtime(paths["exe"])
    linhas.append("game_host.exe: " + (f"{datetime.fromtimestamp(exe):%Y-%m-%d %H:%M:%S}" if exe > 0 else "ausente"))
    linhas.append(f"Nativ: {paths.get('nativ')}")
    linhas += ["", "Opcoes:"] + [f"  {k} = {v}" for k, v in sorted(load_state(paths, cfg).items())]
    return "\n".join(linhas) + "\n"


def criar_relatorio(paths, cfg, dest_dir=None, rodando=False):
    """Cria o ZIP do relatorio; devolve (caminho, nomes incluidos, nomes ausentes)."""
    dest_dir = Path(dest_dir or REPORT_DIR)
    dest_dir.mkdir(parents=True, exist_ok=True)
    arquivos = (
        ("session.log", paths["session"]), ("session.prev.log", paths["prev"]), ("gaps.json", paths["recomp"] / "gaps.json"),
        ("launcher.log", LOG_PATH), ("preparar.log", DADOS_DIR / "preparar.log"),
        ("preparar_launcher.log", DADOS_DIR / "preparar_launcher.log"),
        ("settings_jogo.ini", paths["settings"]), ("settings_geral.ini", paths["shared"]), ("launcher_config.json", CONFIG_PATH),
    )
    dest = dest_dir / f"disgaea3-relatorio-{datetime.now():%Y%m%d-%H%M%S}.zip"
    tmp = dest.with_suffix(".tmp")
    incluidos, ausentes = [], []
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for nome, origem in arquivos:
                try:
                    texto = _le_log(origem)
                except FileNotFoundError:
                    ausentes.append(nome)
                    continue
                except OSError as e:
                    ausentes.append(f"{nome} ({type(e).__name__})")
                    continue
                z.writestr(nome, _oculta_usuario(texto))
                incluidos.append(nome)
            info = info_relatorio(paths, cfg, rodando) + "\nArquivos ausentes: " + (", ".join(ausentes) or "nenhum") + "\n"
            z.writestr("info.txt", _oculta_usuario(info))
            incluidos.append("info.txt")
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
    return dest, incluidos, ausentes


_SAVE_FILE_RE = re.compile(r"^(?:data\d{4}_\d+\.bin|\.slot\d+)$")


def _valid_save_names(names):
    return any(re.fullmatch(r"data\d{4}_\d+\.bin", n) for n in names) and all(
        "/" not in n and "\\" not in n and n not in ("", ".", "..") for n in names
    )


def _save_esta_criptografado(data):
    """Detecta save ainda cifrado (PFS do PS Vita): alta entropia e quase sem bytes zero."""
    amostra = data[:65536]
    if len(amostra) < 1024:
        return False
    zeros = amostra.count(0) / len(amostra)
    if zeros >= 0.10:
        return False
    freq = [0] * 256
    for b in amostra:
        freq[b] += 1
    n = float(len(amostra))
    ent = -sum((c / n) * math.log2(c / n) for c in freq if c)
    return ent > 7.0


def _gera_slot_param(slot_id, total_bytes, when=None):
    """Gera um arquivo .slot<N> (0x34c bytes, SceAppUtilSaveDataSlotParam) para saves descriptografados sem metadados."""
    buf = bytearray(0x34c)
    title = b"Disgaea 3: Absence of Detention"
    sub = f"Slot {slot_id + 1}".encode("utf-8")
    detail = b"Save importado\n"
    icon = b"app0:/Data/savedata/ICON00.PNG"
    buf[0x04 : 0x04 + len(title)] = title
    buf[0x44 : 0x44 + len(sub)] = sub
    buf[0xc4 : 0xc4 + len(detail)] = detail
    buf[0x2c4 : 0x2c4 + len(icon)] = icon
    size_kb = max(3168, total_bytes // 1024 + 96)
    dt = when or datetime.now()
    struct.pack_into("<II", buf, 0x304, 0, size_kb)
    struct.pack_into("<6HI", buf, 0x30c, dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, 0)
    return bytes(buf)


def _completa_slots_save(files):
    """Valida se os saves nao estao criptografados e cria .slot<N> faltantes."""
    por_slot = {}
    for name, data in files.items():
        m = re.fullmatch(r"data(\d{4})_(\d+)\.bin", name)
        if not m:
            continue
        sid = int(m.group(1))
        por_slot.setdefault(sid, 0)
        por_slot[sid] += len(data)
        if m.group(2) == "0" and _save_esta_criptografado(data):
            raise RuntimeError("save_criptografado")
    out = dict(files)
    for sid, total_bytes in sorted(por_slot.items()):
        sname = f".slot{sid}"
        if sname not in out:
            out[sname] = _gera_slot_param(sid, total_bytes)
    return out


# Os trofeus vao no mesmo ZIP dos saves, em trofeus/<NPWR>/nativ_trophies.txt ("<id> <quando>" por linha). Restaurar so soma: nenhum
# trofeu ja conquistado some. O app do Android faz igual (LauncherActivity.java). Quem le um ZIP destes numa versao antiga ignora a pasta
TROFEUS_DE = {"PCSB00098": "NPWR02979_00", "PCSE00022": "NPWR02978_00"}


def _arq_trofeus(save_dir):
    """recomp/fs/savedata0 -> o nativ_trophies.txt do mesmo jogo"""
    return Path(save_dir).parent / "ux0" / "user" / "00" / "trophy" / "data" / TROFEUS_DE[TITLE_ID] / "nativ_trophies.txt"


def _le_trofeus_txt(data):
    """{id: quando}; linhas estranhas ficam de fora"""
    return {int(i): int(t) for i, t in re.findall(r"^(\d{1,3}) (\d{1,20})\s*$", data.decode("utf-8", "replace"), re.M) if int(i) < 128}


def junta_trofeus(save_dir, zip_path):
    """Soma aos daqui os trofeus do ZIP. Devolve quantos entraram; None se os do ZIP sao da outra versao do jogo."""
    de = {}
    with zipfile.ZipFile(zip_path, "r") as z:
        for info in z.infolist():
            m = re.search(r"(?:^|/)trofeus/(NPWR\d{5}_\d\d)/nativ_trophies\.txt$", info.filename.replace("\\", "/"))
            if m and info.file_size < 1 << 16:
                de[m[1]] = _le_trofeus_txt(z.read(info))
    novos = de.get(TROFEUS_DE[TITLE_ID])
    if novos is None:
        return None if any(de.values()) else 0
    f = _arq_trofeus(save_dir)
    tinha = _le_trofeus_txt(f.read_bytes()) if f.is_file() else {}
    juntos = dict(tinha)
    for i, t in novos.items():
        juntos[i] = min(t, juntos.get(i, t))   # nos dois: vale a data mais antiga
    if juntos != tinha:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".parte")
        tmp.write_bytes("".join(f"{i} {t}\n" for i, t in sorted(juntos.items())).encode())
        os.replace(tmp, f)
    return len(juntos) - len(tinha)


def zip_saves(save_dir, dest):
    save_dir = Path(save_dir)
    if not save_dir.is_dir():
        raise RuntimeError("sem_saves")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(save_dir.iterdir()):
            if f.is_file():
                z.write(f, f.name)
        tr = _arq_trofeus(save_dir)
        if tr.is_file():
            z.write(tr, f"trofeus/{tr.parent.name}/{tr.name}")
    return dest


def _read_save_zip(zip_path):
    files = {}
    with zipfile.ZipFile(zip_path, "r") as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            rel = info.filename.replace("\\", "/")
            if ".." in rel.split("/") or "__MACOSX/" in rel or "/sce_sys/" in f"/{rel.lower()}":
                continue
            base = rel.rsplit("/", 1)[-1]
            if not _SAVE_FILE_RE.match(base):
                continue
            files[base] = z.read(info)
    if not _valid_save_names(list(files)):
        raise RuntimeError("backup_invalido")
    return _completa_slots_save(files)


def _grava_saves(save_dir, files, mesclar=False):
    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if any(save_dir.iterdir()):
        zip_saves(save_dir, BACKUP_DIR / f"{TITLE_ID}_antes_de_restaurar_{datetime.now():%Y%m%d-%H%M%S}.zip")
    with tempfile.TemporaryDirectory() as td:
        for name, data in files.items():
            (Path(td) / name).write_bytes(data)
        if not mesclar:
            for f in list(save_dir.iterdir()):
                if f.is_file():
                    f.unlink()
        for name in files:
            shutil.copy2(Path(td) / name, save_dir / name)
    return len(files)


def restore_saves(save_dir, zip_path, mesclar=False):
    """(arquivos de save, trofeus que entraram ou None se eram da outra versao do jogo)"""
    n = _grava_saves(save_dir, _read_save_zip(zip_path), mesclar=mesclar)
    return n, junta_trofeus(save_dir, zip_path)


def import_save_folder(save_dir, folder, mesclar=False):
    folder = Path(folder)
    if (folder / "savedata0").is_dir():
        folder = folder / "savedata0"
    files = {}
    if folder.is_dir():
        for f in sorted(folder.rglob("*")):
            if not f.is_file():
                continue
            rel = f.relative_to(folder).as_posix()
            if "/sce_sys/" in f"/{rel.lower()}" or not _SAVE_FILE_RE.match(f.name):
                continue
            files[f.name] = f.read_bytes()
    if not _valid_save_names(list(files)):
        raise RuntimeError("pasta_invalida")
    return _grava_saves(save_dir, _completa_slots_save(files), mesclar=mesclar)


def export_saves(save_dir, dest_parent):
    dest = Path(dest_parent) / f"{TITLE_ID}_savedata0_{datetime.now():%Y%m%d-%H%M%S}"
    shutil.copytree(save_dir, dest)
    return dest


def save_summaries(save_dir):
    out = []
    save_dir = Path(save_dir)
    if not save_dir.is_dir():
        return out
    for m in sorted(save_dir.glob(".slot*")):
        try:
            raw = m.read_bytes().decode("utf-8", "ignore").replace("\x00", " ")
            raw = re.sub(r"\s+", " ", raw)
        except OSError:
            raw = ""
        ch = re.search(r"Ch\.\d+[^|]{0,46}", raw)
        pt = re.search(r"Play Time\s*\d{2}:\d{2}:\d{2}", raw)
        bits = [ch.group(0).strip() if ch else "", pt.group(0) if pt else ""]
        out.append((m.name, "  |  ".join(b for b in bits if b) or m.name))
    return out


_WIN32 = None
def win32_windows():
    global _WIN32
    if os.name != "nt":
        return None
    if _WIN32 is None:
        from ctypes import wintypes
        u = ctypes.windll.user32
        EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        u.EnumWindows.argtypes = [EnumProc, wintypes.LPARAM]
        u.EnumWindows.restype = wintypes.BOOL
        u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u.GetWindowThreadProcessId.restype = wintypes.DWORD
        u.IsWindowVisible.argtypes = [wintypes.HWND]
        u.IsWindowVisible.restype = wintypes.BOOL
        u.IsHungAppWindow.argtypes = [wintypes.HWND]
        u.IsHungAppWindow.restype = wintypes.BOOL
        u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
        _WIN32 = (u, EnumProc)
    return _WIN32


def window_state(pid):
    """(tem_janela_visivel, esta_sem_responder)"""
    w32 = win32_windows()
    if not w32:
        return True, False
    u, EnumProc = w32
    found = []
    def cb(hwnd, _lp):
        p = ctypes.c_ulong(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    u.EnumWindows(EnumProc(cb), 0)
    if not found:
        return False, False
    return True, any(bool(u.IsHungAppWindow(h)) for h in found)


def bring_to_front(pid):
    w32 = win32_windows()
    if not w32:
        return
    u, EnumProc = w32
    found = []
    def cb(hwnd, _lp):
        p = ctypes.c_ulong(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    u.EnumWindows(EnumProc(cb), 0)
    if found:
        u.ShowWindow(found[0], 9)
        try:
            u.SetForegroundWindow(found[0])
        except Exception:
            pass


T = {
    "tab_trophies": ("Troféus", "Trophies", "Trofeos"),
    "tab_news": ("Novidades", "What's new", "Novedades"),
    "tr_all": ("Todos", "All", "Todos"),
    "tr_got": ("Conquistados", "Earned", "Conseguidos"),
    "tr_missing": ("Faltando", "Missing", "Pendientes"),
    "tr_locked": ("Falta conquistar", "Not earned yet", "Sin conseguir"),
    "tr_none": ("A lista aparece depois de preparar o jogo.", "The list shows up after the game is prepared.", "La lista aparece después de preparar el juego."),
    "tr_P": ("Platina", "Platinum", "Platino"),
    "tr_G": ("Ouro", "Gold", "Oro"),
    "tr_S": ("Prata", "Silver", "Plata"),
    "tr_B": ("Bronze", "Bronze", "Bronce"),
    "theme_label": ("Tema", "Theme", "Tema"),
    "theme_dark": ("Escuro", "Dark", "Oscuro"),
    "theme_light": ("Claro", "Light", "Claro"),
    "news_update_card": ("Versão", "Version", "Versión"),
    "news_check": ("Procurar versão nova", "Check for a new version", "Buscar versión nueva"),
    "news_download": ("Abrir a página de download", "Open the download page", "Abrir la página de descarga"),
    "news_auto": ("Procurar ao abrir o launcher", "Check when the launcher opens", "Buscar al abrir el launcher"),
    "news_new": ("Há uma versão nova: {new}. Você tem a {cur}.", "There is a new version: {new}. You have {cur}.", "Hay una versión nueva: {new}. Tienes la {cur}."),
    "news_checking": ("Procurando...", "Checking...", "Buscando..."),
    "news_latest": ("Você tem a versão mais nova: {cur}.", "You have the newest version: {cur}.", "Tienes la versión más nueva: {cur}."),
    "news_fail": ("Não deu para procurar agora. Você tem a {cur}.", "Could not check right now. You have {cur}.", "No se pudo buscar ahora. Tienes la {cur}."),
    "news_current": ("Você tem a versão {cur}.", "You have version {cur}.", "Tienes la versión {cur}."),
    "subtitle": ("Port nativo — PCSB00098 (EU 1.01)", "Native port — PCSB00098 (EU 1.01)", "Port nativo — PCSB00098 (EU 1.01)"),
    "play": ("▶  Jogar", "▶  Play", "▶  Jugar"),
    "prepare": ("Preparar / Recompilar", "Prepare / Rebuild", "Preparar / Recompilar"),
    "preparing": ("Preparando...", "Preparing...", "Preparando..."),
    "upscaling": ("Ampliando texturas...", "Upscaling textures...", "Ampliando texturas..."),
    "importing_tex": ("Importando pack de texturas...", "Importing texture pack...", "Importando pack de texturas..."),
    "status_no_nativ": ("Project Nativ não encontrado ao lado da pasta port.", "Project Nativ was not found beside the port folder.", "No se encontró Project Nativ junto a la carpeta port."),
    "status_no_python": ("Python externo não encontrado. Extraia o Project Nativ ao lado da pasta port ou instale o Python 3.", "External Python not found. Extract Project Nativ next to the port folder or install Python 3.", "No se encontró Python externo. Extrae Project Nativ junto a la carpeta port o instala Python 3."),
    "status_not_ready": ("Jogo ainda não preparado. Clique em Preparar / Recompilar.", "Game is not prepared yet. Click Prepare / Rebuild.", "El juego aún no está preparado. Pulsa Preparar / Recompilar."),
    "status_ready": ("Pronto para jogar — {hd} HD — {pp} pixel perfeito — {orig} originais",
                     "Ready to play — {hd} HD — {pp} pixel-perfect — {orig} originals",
                     "Listo para jugar — {hd} HD — {pp} pixel perfecto — {orig} originales"),
    "status_running": ("Jogo em execução (PID {pid})", "Game running (PID {pid})", "Juego en ejecución (PID {pid})"),
    "ready_msg": ("Pronto.", "Ready.", "Listo."),
    "tab_graphics": ("Gráficos", "Graphics", "Gráficos"),
    "tab_game": ("Jogo e idiomas", "Game & languages", "Juego e idiomas"),
    "tab_saves": ("Saves", "Saves", "Partidas"),
    "tab_watchdog": ("Segurança", "Safety", "Seguridad"),
    "g_screen_card": ("Resolução e tela", "Resolution and screen", "Resolución y pantalla"),
    "g_native": ("Resolução nativa automática (escala pela tela)", "Automatic native resolution (scale from screen)", "Resolución nativa automática (escala según pantalla)"),
    "g_native_hint": ("Ao jogar, escolhe a menor escala que cobre a tela inteira (3× em 1440p). Desligada, vale a Escala interna: 6× é o máximo (6144×3264).", "When playing, picks the smallest scale that covers the whole screen (3× at 1440p). Off, the Internal scale applies: 6× is the maximum (6144×3264).", "Al jugar, elige la menor escala que cubre toda la pantalla (3× en 1440p). Desactivada, vale la Escala interna: 6× es el máximo (6144×3264)."),
    "g_scale": ("Escala interna", "Internal scale", "Escala interna"),
    "g_screen_info": ("Tela detectada: {h} px — escala {k}× ({w}×{hh})", "Detected screen: {h} px — {k}× scale ({w}×{hh})", "Pantalla detectada: {h} px — escala {k}× ({w}×{hh})"),
    "g_apply_now": ("Usar a resolução da tela agora", "Use the screen resolution now", "Usar la resolución de pantalla ahora"),
    "g_widescreen": ("Widescreen", "Widescreen", "Pantalla ancha"),
    "ws_native": ("Original 16:9", "Original 16:9", "Original 16:9"),
    "ws_219": ("21:9", "21:9", "21:9"),
    "ws_329": ("32:9", "32:9", "32:9"),
    "ws_window": ("Janela", "Window", "Ventana"),
    "g_hud": ("Layout do HUD", "HUD layout", "Diseño del HUD"),
    "hud_edges": ("Bordas", "Edges", "Bordes"),
    "hud_center": ("16:9 central", "16:9 centre", "16:9 central"),
    "hud_stretch": ("Esticado", "Stretched", "Estirado"),
    "g_fit": ("Preencher a tela", "Picture fit", "Ajuste de imagen"),
    "fit_fit": ("Ajustar (Fit)", "Fit", "Ajustar (Fit)"),
    "fit_stretch": ("Esticar (Stretch)", "Stretch", "Estirar (Stretch)"),
    "fit_fill": ("Preencher (Fill)", "Fill", "Rellenar (Fill)"),
    "g_quality_card": ("Qualidade de imagem", "Image quality", "Calidad de imagen"),
    "g_tex_mode": ("Modo de texturas", "Texture mode", "Modo de texturas"),
    "tm_hd": ("HD", "HD", "HD"),
    "tm_pp": ("Pixel perfeito", "Pixel-perfect", "Pixel perfecto"),
    "tm_orig": ("Original", "Original", "Original"),
    "g_dump": ("Salvar texturas originais para ampliar", "Save original textures for upscaling", "Guardar texturas originales para ampliar"),
    "g_fsr": ("FSR 3.1 (experimental)", "FSR 3.1 (experimental)", "FSR 3.1 (experimental)"),
    "g_fullres": ("Mundo em resolução total", "Full-resolution world", "Mundo a resolución completa"),
    "g_framegen": ("Geração de quadros", "Frame generation", "Generación de cuadros"),
    "g_fullscreen": ("Tela cheia", "Fullscreen", "Pantalla completa"),
    "g_sharpen": ("Nitidez", "Sharpening", "Nitidez"),
    "g_upscale": ("Ampliar texturas HD agora", "Upscale HD textures now", "Ampliar texturas HD ahora"),
    "g_import_zip": ("Importar pack (.zip)", "Import pack (.zip)", "Importar pack (.zip)"),
    "g_import_confirm": ("Substituir as texturas HD atuais por este pack (.zip)?\n(A fonte PT-BR é preservada.)",
                         "Replace current HD textures with this pack (.zip)?\n(The PT-BR font is preserved.)",
                         "¿Reemplazar las texturas HD actuales por este pack (.zip)?\n(La fuente PT-BR se conserva.)"),
    "tex_running": ("Feche o jogo antes de importar um pack de texturas.",
                    "Close the game before importing a texture pack.",
                    "Cierra el juego antes de importar un pack de texturas."),
    "g_open_tex": ("Abrir pasta de texturas", "Open textures folder", "Abrir carpeta de texturas"),
    "g_tex_info": ("HD: {hd} — Pixel perfeito: {pp} — originais: {orig} — motor: Real-ESRGAN se instalado; senão Lanczos.",
                   "HD: {hd} — Pixel-perfect: {pp} — originals: {orig} — engine: Real-ESRGAN if installed, otherwise Lanczos.",
                   "HD: {hd} — Pixel perfecto: {pp} — originales: {orig} — motor: Real-ESRGAN si está instalado; si no, Lanczos."),
    "game_open_card": ("Abertura e vídeos", "Opening and videos", "Apertura y vídeos"),
    "game_skip": ("Pular abertura e vídeos ao iniciar", "Skip opening and videos at startup", "Saltar apertura y vídeos al iniciar"),
    "game_skip_hint": ("Inicia direto no título: cerca de 15 s em vez de ~156 s neste PC. Pode ser mudado também no F10 > Game.", "Starts straight at the title: about 15 s instead of ~156 s on this PC. Also available in F10 > Game.", "Inicia directo en el título: unos 15 s en vez de ~156 s en este PC. También se cambia en F10 > Game."),
    "game_lang_card": ("Idiomas do port", "Port languages", "Idiomas del port"),
    "game_lang_ui": ("Idioma do launcher e da seção Disgaea 3 no F10", "Launcher and Disgaea 3 F10 section language", "Idioma del lanzador y de la sección Disgaea 3 en F10"),
    "game_f10_card": ("Opções dentro do jogo", "In-game options", "Opciones dentro del juego"),
    "game_f10_hint": ("Pressione F10 > Game: resolução nativa e interna (1× a 6×), 30/60 fps, taxa do monitor, widescreen, HUD, modo de texturas (HD / Pixel perfeito / Original), FSR, filtros, salvar texturas, pular abertura, idioma e cheats. O restante do menu F10 é a base em inglês do Nativ.",
                      "Press F10 > Game: native and internal resolution (1× to 6×), 30/60 fps, monitor refresh, widescreen, HUD, texture mode (HD / Pixel-perfect / Original), FSR, filters, save textures, skip opening, language and cheats. The rest of F10 is Nativ's English base menu.",
                      "Pulsa F10 > Game: resolución nativa e interna (1× a 6×), 30/60 fps, frecuencia del monitor, pantalla ancha, HUD, modo de texturas (HD / Pixel perfecto / Original), FSR, filtros, guardar texturas, saltar apertura, idioma y trucos. El resto de F10 es el menú base en inglés de Nativ."),
    "game_other": ("Outras opções do Nativ (anti-aliasing, anisotrópico, sombras, controles) continuam nas abas Display, Performance, Controls e Help do F10.", "Other Nativ options (anti-aliasing, anisotropic filter, shadows, controls) remain on F10's Display, Performance, Controls and Help tabs.", "Las demás opciones de Nativ (anti-aliasing, anisotrópico, sombras, controles) siguen en las pestañas Display, Performance, Controls y Help de F10."),
    "saves_card": ("Saves do port", "Port saves", "Partidas del port"),
    "saves_folder": ("Pasta: {path}", "Folder: {path}", "Carpeta: {path}"),
    "saves_note": ("Backups em ZIP ficam em port\\saves_backup. É o formato savedata0 do Nativ (não converte memory card do Vita).", "ZIP backups go to port\\saves_backup. This is Nativ's savedata0 format (it does not convert a Vita memory-card save).", "Las copias ZIP se guardan en port\\saves_backup. Es el formato savedata0 de Nativ (no convierte una tarjeta de memoria de Vita)."),
    "saves_backup": ("Fazer backup (.zip)", "Back up (.zip)", "Copiar (.zip)"),
    "saves_restore": ("Restaurar backup (.zip)", "Restore backup (.zip)", "Restaurar copia (.zip)"),
    "saves_export": ("Exportar pasta", "Export folder", "Exportar carpeta"),
    "saves_import": ("Importar backup (.zip)", "Import backup (.zip)", "Importar copia (.zip)"),
    "saves_open": ("Abrir pasta de saves", "Open saves folder", "Abrir carpeta de partidas"),
    "saves_refresh": ("Atualizar", "Refresh", "Actualizar"),
    "saves_empty": ("Nenhum save encontrado.", "No saves found.", "No se encontraron partidas."),
    "saves_confirm_restore": ("Você já tem saves nesta pasta.\n\n• Sim = Mesclar (adiciona/atualiza só os slots do ZIP)\n• Não = Substituir tudo (faz backup antes)\n• Cancelar = voltar", "You already have saves here.\n\n• Yes = Merge (adds/updates only the slots in the ZIP)\n• No = Replace all (backs up first)\n• Cancel = go back", "Ya tienes partidas guardadas.\n\n• Sí = Combinar (añade/actualiza solo los espacios del ZIP)\n• No = Reemplazar todo (hace copia antes)\n• Cancelar = volver"),
    "saves_confirm_import": ("Você já tem saves nesta pasta.\n\n• Sim = Mesclar (adiciona/atualiza só os slots do ZIP)\n• Não = Substituir tudo (faz backup antes)\n• Cancelar = voltar", "You already have saves here.\n\n• Yes = Merge (adds/updates only the slots in the ZIP)\n• No = Replace all (backs up first)\n• Cancel = go back", "Ya tienes partidas guardadas.\n\n• Sí = Combinar (añade/actualiza solo los espacios del ZIP)\n• No = Reemplazar todo (hace copia antes)\n• Cancelar = volver"),
    "saves_encrypted": ("Estes saves ainda estão criptografados (PFS do PS Vita). Exporte-os descriptografados pelo Vita Save Manager, Apollo Save Tool ou Vita3K antes de importar.", "These saves are still encrypted (PS Vita PFS). Export them decrypted with Vita Save Manager, Apollo Save Tool or Vita3K before importing.", "Estas partidas siguen cifradas (PFS de PS Vita). Expórtalas descifradas con Vita Save Manager, Apollo Save Tool o Vita3K antes de importar."),
    "saves_running": ("Feche o jogo antes de restaurar ou importar saves.", "Close the game before restoring or importing saves.", "Cierra el juego antes de restaurar o importar partidas."),
    "ok": ("Concluído", "Done", "Hecho"),
    "error": ("Erro", "Error", "Error"),
    "info": ("Informação", "Information", "Información"),
    "wd_card": ("Desligar o PC se o jogo travar", "Turn off the PC if the game hangs", "Apagar el PC si el juego se cuelga"),
    "wd_enable": ("Ativar watchdog durante o jogo aberto por este launcher", "Enable watchdog while the game is running from this launcher", "Activar watchdog mientras el juego se ejecuta desde este lanzador"),
    "wd_after": ("Tempo de espera (minutos)", "Timeout (minutes)", "Tiempo de espera (minutos)"),
    "wd_explain": ("Só conta como travamento: o processo continuar sem janela visível ou a janela ficar marcada como “Não está respondendo”. Ficar parado no título, numa cutscene ou num menu não dispara nada. Ao disparar, o Windows agenda o desligamento com 60 s para cancelar.", "Only counts as a hang: the process keeps running with no visible window, or its window is marked “Not Responding”. Idling at the title, in a cutscene or in a menu never triggers it. When triggered, Windows schedules shutdown with 60 s left to cancel.", "Solo cuenta como cuelgue: el proceso sigue sin ventana visible o su ventana queda marcada como “No responde”. Estar quieto en el título, una escena o un menú no lo activa. Al activarse, Windows programa el apagado con 60 s para cancelar."),
    "wd_cancel": ("Cancelar desligamento agendado", "Cancel scheduled shutdown", "Cancelar apagado programado"),
    "wd_off": ("Watchdog desligado.", "Watchdog is off.", "Watchdog desactivado."),
    "wd_waiting": ("Watchdog ativo: aguardando o jogo.", "Watchdog ready: waiting for the game.", "Watchdog activo: esperando el juego."),
    "wd_ok": ("Jogo respondendo normalmente.", "Game is responding normally.", "El juego responde con normalidad."),
    "wd_no_window": ("Sem janela visível há {s} s (limite {m} min).", "No visible window for {s} s (limit {m} min).", "Sin ventana visible desde hace {s} s (límite {m} min)."),
    "wd_hung": ("Janela sem responder há {s} s (limite {m} min).", "Window not responding for {s} s (limit {m} min).", "Ventana sin responder desde hace {s} s (límite {m} min)."),
    "wd_fired": ("Desligamento agendado pelo Windows: {s} s restantes. Cancele abaixo.", "Shutdown scheduled by Windows: {s} s left. Cancel below.", "Apagado programado por Windows: quedan {s} s. Cancela abajo."),
    "wd_dry": ("Watchdog em modo de teste: dispararia às {s} s (nenhum desligamento foi agendado).", "Watchdog test mode: it would fire at {s} s (no shutdown was scheduled).", "Watchdog en modo de prueba: se activaría a los {s} s (no se programó ningún apagado)."),
    "wd_restart": ("O watchdog reinicia a contagem a cada novo lançamento do jogo.", "The watchdog resets its timer on every new game launch.", "El watchdog reinicia el contador en cada nuevo lanzamiento del juego."),
    "running_msg": ("Jogo já está aberto. Trazendo a janela para frente.", "The game is already running. Bringing its window to the front.", "El juego ya está abierto. Trayendo la ventana al frente."),
    "starting_msg": ("Iniciando o jogo...", "Starting the game...", "Iniciando el juego..."),
    "task_prepare_done": ("Preparação concluída.", "Preparation finished.", "Preparación terminada."),
    "task_textures_done": ("Texturas ampliadas.", "Textures upscaled.", "Texturas ampliadas."),
    "task_vita3k_done": ("Pack de texturas importado.", "Texture pack imported.", "Pack de texturas importado."),
    "task_failed": ("A tarefa terminou com erro (código {code}). Veja {log}.", "Task failed (code {code}). See {log}.", "La tarea falló (código {code}). Mira {log}."),
}


T.update({
    "lang_label": ("Launcher", "Launcher", "Lanzador"),
    "lang_saved": ("Idioma do launcher alterado para {lang}.", "Launcher language changed to {lang}.", "Idioma del lanzador cambiado a {lang}."),
    "game_text_saved": ("Texto do jogo alterado para {lang} (vale ao iniciar o jogo).", "Game text changed to {lang} (applies on next game launch).", "Texto del juego cambiado a {lang} (se aplica al iniciar el juego)."),
    "g_framerate": ("Taxa de quadros", "Frame rate", "Tasa de fotogramas"),
    "g_refresh_info": ("Monitor: {hz} Hz detectado — a apresentação acompanha essa taxa automaticamente.",
                       "Monitor: {hz} Hz detected — presentation follows this rate automatically.",
                       "Monitor: {hz} Hz detectado — la presentación sigue esta frecuencia automáticamente."),
    "game_text_label": ("Texto do jogo", "Game text", "Texto del juego"),
    "game_text": ("Texto do jogo: PT-BR (tradução do port PS3) ou English (USA), aplicado na próxima inicialização. O launcher e o menu F10 continuam nos quatro idiomas.",
                  "Game text: PT-BR (translated from the PS3 port) or English (USA), applied on the next launch. The launcher and F10 menu stay in all four languages.",
                  "Texto del juego: PT-BR (traducción del port de PS3) o English (USA), aplicado en el próximo inicio. El lanzador y el menú F10 siguen en los cuatro idiomas."),
    "game_f10_hint": ("Pressione F10 > Game: resolução nativa e interna (1× a 6×), 30/60 fps, taxa do monitor, widescreen, HUD, modo de texturas (HD / Pixel perfeito / Original), FSR, filtros, salvar texturas, pular abertura, idioma e cheats. O restante do menu F10 é a base em inglês do Nativ.",
                      "Press F10 > Game: native and internal resolution (1× to 6×), 30/60 fps, monitor refresh, widescreen, HUD, texture mode (HD / Pixel-perfect / Original), FSR, filters, save textures, skip opening, language and cheats. The rest of F10 is Nativ's English base menu.",
                      "Pulsa F10 > Game: resolución nativa e interna (1× a 6×), 30/60 fps, frecuencia del monitor, pantalla ancha, HUD, modo de texturas (HD / Pixel perfecto / Original), FSR, filtros, guardar texturas, saltar apertura, idioma y trucos. El resto de F10 es el menú base en inglés de Nativ."),
    "game_exited": ("Jogo encerrado (código {code}).", "Game closed (code {code}).", "Juego cerrado (código {code})."),
    "confirm_cancel": ("Cancelar?", "Cancel?", "¿Cancelar?"),
    "task_running_close": ("Tarefa em andamento. Fechar mesmo assim?", "A task is running. Close anyway?", "Tarea en curso. ¿Cerrar de todos modos?"),
    "wd_close_launcher": ("O jogo continuará aberto, mas o watchdog será desativado. Fechar o launcher?",
                          "The game stays open, but the watchdog will be turned off. Close the launcher?",
                          "El juego seguirá abierto, pero el watchdog se desactivará. ¿Cerrar el lanzador?"),
    "all_files": ("Todos", "All files", "Todos"),
    "files_count": ("{n} arquivo(s)", "{n} file(s)", "{n} archivo(s)"),
})

T_JA = {
    "tab_trophies": "トロフィー",
    "tab_news": "更新情報",
    "tr_all": "すべて",
    "tr_got": "獲得済み",
    "tr_missing": "未獲得",
    "tr_locked": "未獲得",
    "tr_none": "ゲームの準備後に一覧が表示されます。",
    "tr_P": "プラチナ",
    "tr_G": "ゴールド",
    "tr_S": "シルバー",
    "tr_B": "ブロンズ",
    "theme_label": "テーマ",
    "theme_dark": "ダーク",
    "theme_light": "ライト",
    "news_update_card": "バージョン",
    "news_check": "新しいバージョンを確認",
    "news_download": "ダウンロードページを開く",
    "news_auto": "起動時に確認する",
    "news_new": "新しいバージョン {new} があります。現在は {cur} です。",
    "news_checking": "確認中...",
    "news_latest": "最新バージョンです: {cur}",
    "news_fail": "確認できませんでした。現在は {cur} です。",
    "news_current": "現在のバージョン: {cur}",
    "subtitle": "ネイティブ移植 — PCSB00098 (EU 1.01)",
    "play": "▶  プレイ",
    "prepare": "準備 / 再ビルド",
    "preparing": "準備中...",
    "upscaling": "テクスチャを拡大中...",
    "importing_tex": "テクスチャパックを読込中...",
    "status_no_nativ": "ポートフォルダーの隣に Project Nativ が見つかりません。",
    "status_no_python": "外部 Python が見つかりません。ポートフォルダーの隣に Project Nativ を展開するか、Python 3 をインストールしてください。",
    "status_not_ready": "ゲームの準備がまだ完了していません。「準備 / 再ビルド」をクリックしてください。",
    "status_ready": "プレイ可能 — HD {hd} 件 — ピクセルパーフェクト {pp} 件 — オリジナル {orig} 件",
    "status_running": "ゲーム実行中 (PID {pid})",
    "ready_msg": "準備完了。",
    "tab_graphics": "グラフィック",
    "tab_game": "ゲームと言語",
    "tab_saves": "セーブ",
    "tab_watchdog": "安全",
    "g_screen_card": "解像度と画面",
    "g_native": "自動ネイティブ解像度 (画面に合わせて拡大)",
    "g_native_hint": "プレイ時に画面全体を覆う最小の倍率を選びます (1440p では 3×)。オフの場合は内部倍率を使用します。最大 6× (6144×3264)。",
    "g_scale": "内部倍率",
    "g_screen_info": "検出した画面: {h} px — {k}× 倍率 ({w}×{hh})",
    "g_apply_now": "今すぐ画面解像度を使用",
    "g_widescreen": "ワイドスクリーン",
    "ws_native": "オリジナル 16:9",
    "ws_219": "21:9",
    "ws_329": "32:9",
    "ws_window": "ウィンドウ",
    "g_hud": "HUD レイアウト",
    "hud_edges": "端",
    "hud_center": "中央 16:9",
    "hud_stretch": "伸縮",
    "g_fit": "画面の収まり",
    "fit_fit": "フィット",
    "fit_stretch": "伸ばす",
    "fit_fill": "埋める",
    "g_quality_card": "画質",
    "g_tex_mode": "テクスチャモード",
    "tm_hd": "HD",
    "tm_pp": "ピクセルパーフェクト",
    "tm_orig": "オリジナル",
    "g_dump": "拡大用に元のテクスチャを保存",
    "g_fsr": "FSR 3.1 (実験的)",
    "g_fullres": "ワールドをフル解像度で描画",
    "g_framegen": "フレーム生成",
    "g_fullscreen": "フルスクリーン",
    "g_sharpen": "シャープネス",
    "g_upscale": "今すぐHDテクスチャを拡大",
    "g_import_zip": "パック読込 (.zip)",
    "g_import_confirm": "現在のHDテクスチャをこのパック (.zip) で置き換えますか？\n(PT-BR フォントは保持されます。)",
    "tex_running": "テクスチャパックをインポートする前にゲームを閉じてください。",
    "g_open_tex": "テクスチャフォルダーを開く",
    "g_tex_info": "HD: {hd} — ピクセルパーフェクト: {pp} — 元画像: {orig} — エンジン: Real-ESRGAN があれば使用、なければ Lanczos。",
    "game_open_card": "オープニングと動画",
    "game_skip": "起動時にオープニングと動画をスキップ",
    "game_skip_hint": "タイトルまで直接開始します (このPCでは約156秒が約15秒に)。F10 > Game からも変更できます。",
    "game_lang_card": "ポートの言語",
    "game_lang_ui": "ランチャーと F10 の Disgaea 3 セクションの言語",
    "game_text_label": "ゲーム内テキスト",
    "game_text": "ゲーム内テキスト: PT-BR（PS3版ポートの翻訳）と English (USA) を次回起動時に切り替えます。ランチャーと F10 メニューは4言語のままです。",
    "game_f10_card": "ゲーム内オプション",
    "game_f10_hint": "F10 > Game でネイティブ／内部解像度 (1×〜6×)、30/60 fps、モニターのリフレッシュレート、ワイドスクリーン、HUD、テクスチャモード (HD / ピクセルパーフェクト / オリジナル)、FSR、フィルター、テクスチャ保存、オープニング スキップ、言語、チートを変更できます。F10 のその他の部分は Nativ 標準の英語メニューです。",
    "game_other": "Nativ のその他の設定 (アンチエイリアス、異方性フィルター、影、操作) は F10 の Display、Performance、Controls、Help タブにあります。",
    "saves_card": "ポートのセーブ",
    "saves_folder": "フォルダー: {path}",
    "saves_note": "ZIP バックアップは port\\saves_backup に保存されます。Nativ の savedata0 形式です (Vita のメモリーカードセーブは変換しません)。",
    "saves_backup": "バックアップ (.zip)",
    "saves_restore": "バックアップを復元 (.zip)",
    "saves_export": "フォルダーをエクスポート",
    "saves_import": "バックアップをインポート (.zip)",
    "saves_open": "セーブフォルダーを開く",
    "saves_refresh": "更新",
    "saves_empty": "セーブが見つかりません。",
    "saves_confirm_restore": "既にセーブが存在します。\n\n• はい = 統合 (ZIP のスロットのみ追加・更新)\n• いいえ = すべて置き換え (先にバックアップ)\n• キャンセル = 戻る",
    "saves_confirm_import": "既にセーブが存在します。\n\n• はい = 統合 (ZIP のスロットのみ追加・更新)\n• いいえ = すべて置き換え (先にバックアップ)\n• キャンセル = 戻る",
    "saves_encrypted": "これらのセーブは暗号化されたままです (PS Vita PFS)。Vita Save Manager・Apollo Save Tool・Vita3K で復号してからインポートしてください。",
    "saves_running": "セーブを復元・インポートする前にゲームを閉じてください。",
    "ok": "完了",
    "error": "エラー",
    "info": "情報",
    "wd_card": "ゲームがフリーズしたらPCの電源を切る",
    "wd_enable": "このランチャーから実行中、ウォッチドッグを有効にする",
    "wd_after": "タイムアウト (分)",
    "wd_explain": "フリーズとして数えるのは、プロセスが続行中なのに可視ウィンドウがない場合、またはウィンドウが「応答なし」と表示された場合のみです。タイトル画面・カットシーン・メニューで停止しても作動しません。作動すると Windows が 60 秒の猶予付きでシャットダウンを予約します。",
    "wd_cancel": "予約されたシャットダウンをキャンセル",
    "wd_off": "ウォッチドッグはオフです。",
    "wd_waiting": "ウォッチドッグ有効: ゲームを待機中。",
    "wd_ok": "ゲームは正常に応答しています。",
    "wd_no_window": "{s} 秒間可視ウィンドウなし (上限 {m} 分)。",
    "wd_hung": "{s} 秒間応答なし (上限 {m} 分)。",
    "wd_fired": "Windows がシャットダウンを予約: 残り {s} 秒。下でキャンセルできます。",
    "wd_dry": "ウォッチドッグテストモード: {s} 秒で作動します (シャットダウンは予約されません)。",
    "wd_restart": "ウォッチドッグはゲームを起動するたびにタイマーをリセットします。",
    "running_msg": "ゲームはすでに実行中です。ウィンドウを前面に表示します。",
    "starting_msg": "ゲームを起動中...",
    "task_prepare_done": "準備が完了しました。",
    "task_textures_done": "テクスチャを拡大しました。",
    "task_vita3k_done": "テクスチャパックをインポートしました。",
    "task_failed": "タスクが失敗しました (コード {code})。{log} を確認してください。",
    "lang_label": "ランチャー",
    "lang_saved": "ランチャーの言語を {lang} に変更しました。",
    "game_text_saved": "ゲーム内テキストを {lang} に変更しました (次回起動時に反映)。",
    "g_framerate": "フレームレート",
    "g_refresh_info": "モニター: {hz} Hz を検出 — 表示はこのリフレッシュレートに自動追従します。",
    "game_f10_hint": "F10 > Game でネイティブ／内部解像度 (1×〜6×)、30/60 fps、モニターのリフレッシュレート、ワイドスクリーン、HUD、テクスチャモード (HD / ピクセルパーフェクト / オリジナル)、FSR、フィルター、テクスチャ保存、オープニング スキップ、言語、チートを変更できます。F10 のその他の部分は Nativ 標準の英語メニューです。",
    "game_exited": "ゲームが終了しました (コード {code})。",
    "confirm_cancel": "キャンセルしますか？",
    "task_running_close": "タスクが実行中です。このまま閉じますか？",
    "wd_close_launcher": "ゲームは開いたままですが、ウォッチドッグは無効になります。ランチャーを閉じますか？",
    "all_files": "すべてのファイル",
    "files_count": "{n} 個のファイル",
}


# ---- novidades e versao nova (novidades.json: a copia instalada, e a do repositorio)
REPO = "LUUKASR1/disgaea3-absence-of-detention-recomp"
PAGINA_RELEASES = f"https://github.com/{REPO}/releases/latest"
URL_NOVIDADES = os.environ.get("DISGAEA3_NOVIDADES_URL") or f"https://raw.githubusercontent.com/{REPO}/main/novidades.json"


def _versoes(txt):
    vs = json.loads(txt).get("versoes") or []
    return [v for v in vs if isinstance(v, dict) and re.fullmatch(r"\d+(\.\d+)+", str(v.get("versao", "")))]


def le_novidades():
    for raiz in (PORT_DIR, RESOURCE_DIR):
        try:
            return _versoes((raiz / "novidades.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return []


def _num(v):
    return tuple(int(x) for x in v.split("."))


def versao_instalada():
    vs = le_novidades()
    return vs[0]["versao"] if vs else "?"


def busca_novidades():
    """(a versao mais nova que a instalada ou None, deu certo?)"""
    if NO_RECOMPLAUNCHER:              # quem atualiza e o RecompLauncher
        return None, True
    try:
        with urllib.request.urlopen(urllib.request.Request(URL_NOVIDADES, headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as r:
            vs = _versoes(r.read(1 << 20).decode("utf-8"))
        aqui = versao_instalada()
        return (vs[0] if vs and aqui != "?" and _num(vs[0]["versao"]) > _num(aqui) else None), bool(vs)
    except Exception as e:
        log(f"novidades: {e}")
        return None, False


# ---- os trofeus: a lista e os icones vem do TROPHY.TRP do jogo da pessoa; as conquistas, do arquivo que o Nativ grava
def _trp(path):
    d = Path(path).read_bytes()
    if d[:4] != b"\xdc\xa2\x4d\x00":
        return {}
    n, es = int.from_bytes(d[0x10:0x14], "big"), int.from_bytes(d[0x14:0x18], "big")
    out = {}
    for i in range(min(n, 4096)):
        e = d[0x40 + i * es:0x40 + (i + 1) * es]
        o, s = int.from_bytes(e[32:40], "big"), int.from_bytes(e[40:48], "big")
        out[e[:32].split(b"\0")[0].decode("ascii", "replace")] = d[o:o + s]
    return out


def le_trofeus(paths):
    try:
        trp = next((Path(paths["app0"]) / "sce_sys" / "trophy").glob("*/TROPHY.TRP"))
        arqs = _trp(trp)
        xml = arqs["TROP.SFM"].decode("utf-8", "replace")
    except (OSError, StopIteration, KeyError):
        return []
    pt = []                                          # "como conquistar" em portugues: a mesma tabela da tela de dentro do jogo
    try:
        c = (PORT_DIR / "packs" / "PCSB00098" / "d3_opcoes.c").read_text(encoding="utf-8")
        m = re.search(r"tr_pt\[\d+\] = \{(.*?)\};", c, re.S)
        pt = [s if q else "" for q, s in re.findall(r'("((?:[^"\\]|\\.)*)"|\b0\b)', m.group(1)) for q in [q.startswith('"')]] if m else []
    except OSError:
        pass
    lista = []
    for m in re.finditer(r"<trophy ([^>]*)>(.*?)</trophy>", xml, re.S):
        at = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        tag = lambda k: html.unescape((re.search(rf"<{k}>(.*?)</{k}>", m.group(2), re.S) or [None, ""])[1]).replace("\n", " ").strip()
        i = int(at.get("id", 0))
        lista.append({"id": i, "grau": at.get("ttype", "B") if at.get("ttype") in ("P", "G", "S", "B") else "B", "nome": tag("name"), "texto": tag("detail"),
                      "pt": "", "png": arqs.get(f"TROP{i:03d}.PNG")})
    if len(pt) == len(lista):
        for t in lista:
            t["pt"] = pt[t["id"]]
    return lista


def le_conquistas(paths):
    """{id: quando}"""
    out = {}
    try:
        f = next((Path(paths["recomp"]) / "fs" / "ux0" / "user" / "00" / "trophy" / "data").glob("*/nativ_trophies.txt"))
        for ln in f.read_text().splitlines():
            i, tick = ln.split()[:2]
            out[int(i)] = datetime.fromtimestamp(int(tick) / 1e6 - 62135596800)
    except (OSError, StopIteration, ValueError, OverflowError):
        pass
    return out


def redefinir_trofeus(paths, dest_dir=None):
    """Apaga os trofeus conquistados deste PC, com uma copia antes; devolve (quantos, copia ou None)."""
    base = Path(paths["recomp"]) / "fs" / "ux0" / "user" / "00" / "trophy" / "data"
    dest_dir = Path(dest_dir or BACKUP_DIR / "trofeus")   # em subpasta: a lista de backups de saves so olha os ZIPs de saves_backup
    total, copia = 0, None
    for f in sorted(base.glob("*/nativ_trophies.txt")):
        data = f.read_bytes()
        n = sum(1 for ln in data.splitlines() if ln.strip())
        if n:
            dest_dir.mkdir(parents=True, exist_ok=True)
            copia = dest_dir / f"{f.parent.name}_{datetime.now():%Y%m%d-%H%M%S}.txt"
            copia.write_bytes(data)
            if copia.read_bytes() != data:
                raise OSError(f"backup: {copia}")
        f.unlink()
        total += n
    return total, copia


# ---- instalacao rapida: reconhece cada arquivo pelo conteudo e monta os argumentos do preparar.py
def tipo_instalacao(path):
    """jogo, atualizacao, licenca, firmware, texturas, licenca_outra, compactado ou desconhecido"""
    path = Path(path)
    tam = path.stat().st_size
    with open(path, "rb") as f:
        cab = f.read(64)
        f.seek(16 * 2048 + 1)
        iso = f.read(5) == b"CD001"
    if iso:
        return "jogo"
    if cab[:4] == b"\x7fPKG":
        return "atualizacao"                     # o preparar.py confere se e mesmo a 1.01 e explica quando nao e
    if cab[:5] == b"SCEUF":                      # o PS3 usa a mesma marca; no do Vita a versao (0x03740011) vem logo depois
        return "firmware" if 0x01000000 <= int.from_bytes(cab[16:20], "little") < 0x04000000 else "firmware_ps3"
    if cab[:4] == b"Rar!" or cab[:6] == b"7z\xbc\xaf\x27\x1c":
        return "compactado"
    if tam in (512, 1024) and re.match(rb"[A-Z]{2}\d{4}-[A-Z]{4}\d{5}_", cab[16:]):
        return "licenca" if any(t.encode() in cab[16:] for t in TITULOS) else "licenca_outra"
    if cab[:2] == b"PK":
        try:
            with zipfile.ZipFile(path) as z:
                nomes = [n.replace("\\", "/").lower() for n in z.namelist()]
        except (zipfile.BadZipFile, OSError):
            return "desconhecido"
        if any(n.endswith("data/start.dat") for n in nomes) or any("ps3_game/" in n for n in nomes):
            return "jogo"                        # o de PS3 tambem: o preparar.py diz por que ele nao serve
        if any(n.endswith("sce_module/libc.suprx") for n in nomes):
            return "atualizacao"
        if any(n.endswith((".pkg", ".iso", ".vpk", ".rif", "work.bin", ".pup")) for n in nomes):
            return "compactado"
        if any(n.endswith((".png", "index.bin")) for n in nomes):
            return "texturas"
    return "desconhecido"


def planeja_instalacao(arquivos):
    """(plano {tipo: caminho}, problemas [(motivo, nome)])"""
    plano, problemas = {}, []
    for a in dict.fromkeys(Path(x).resolve() for x in arquivos):
        try:
            tipo = tipo_instalacao(a)
        except OSError:
            tipo = "desconhecido"
        if tipo not in ("jogo", "atualizacao", "licenca", "firmware"):
            problemas.append((tipo, a.name))
        elif tipo in plano:
            problemas.append(("repetido", a.name))
        else:
            plano[tipo] = a
    return plano, problemas


def args_instalacao(plano):
    ops = {"jogo": "--dump", "atualizacao": "--atualizacao", "licenca": "--licenca", "firmware": "--firmware"}
    return [x for tipo, op in ops.items() if tipo in plano for x in (op, str(plano[tipo]))]


# ---- o que falta para instalar: o Project Nativ e, se so o .exe foi baixado, o resto do port. O jogo e o firmware sao sempre da pessoa
NATIV_VER, NATIV_TAM = "0.1.6", 257364652
NATIV_URL = f"https://github.com/TheLostPantheon/nativ/releases/download/v{NATIV_VER}/ProjectNativ-v{NATIV_VER}-windows.zip"
NATIV_SHA = "d011c22923e062fe492c2f00e9e3bf6ff75c449e3b599c3e80632086ff3d4cfd"   # SHA256SUMS da release oficial
PAGINA_FIRMWARE = "https://www.playstation.com/en-us/support/hardware/psvita/system-software/"


class ErroBaixar(Exception):
    """motivo: espaco, hash, caminho, rede, versao ou cancelado (os textos estao no launcher_d2.py)"""


def _abre_url(url, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout)


def baixa_zip(url, sha, pasta, nome, avisa, parar, precisa=0, maior=0):
    """Baixa um ZIP, confere o SHA-256 e extrai em pasta/nome. Nada aparece com o nome final antes de estar completo."""
    if NO_RECOMPLAUNCHER:              # la, o port e o Nativ vem inteiros na release e so ele troca os arquivos
        raise ErroBaixar("recomplauncher")
    pasta = Path(pasta); dest = pasta / nome
    tmp_zip, tmp_dir = pasta / "_d3_baixando.zip", pasta / "_d3_extraindo"
    if maior and len(str(dest)) + 1 + maior > 250:
        raise ErroBaixar("caminho")
    if shutil.disk_usage(pasta).free < precisa:
        raise ErroBaixar("espaco")
    shutil.rmtree(tmp_dir, ignore_errors=True)   # sobras de um download interrompido
    try:
        try:
            h, feito = hashlib.sha256(), 0
            with _abre_url(url) as r, open(tmp_zip, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                while bloco := r.read(1 << 18):
                    if parar():
                        raise ErroBaixar("cancelado")
                    f.write(bloco); h.update(bloco); feito += len(bloco)
                    avisa("baixar", feito, total)
        except OSError as e:
            log(f"download {url}: {e}")
            raise ErroBaixar("espaco" if getattr(e, "errno", 0) == 28 else "rede") from e
        if h.hexdigest() != sha:
            raise ErroBaixar("rede" if total and feito < total else "hash")
        with zipfile.ZipFile(tmp_zip) as z:
            itens = z.infolist()
            for i, item in enumerate(itens, 1):
                if parar():
                    raise ErroBaixar("cancelado")
                z.extract(item, tmp_dir)
                if i % 50 == 0 or i == len(itens):
                    avisa("extrair", i, len(itens))
        for tentativa in range(10):              # o antivirus pode segurar a pasta recem-criada por um instante
            try:
                os.rename(tmp_dir, dest)
                break
            except PermissionError:
                if tentativa == 9:
                    raise
                time.sleep(1)
    finally:
        tmp_zip.unlink(missing_ok=True)
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return dest


def instala_nativ(avisa, parar, pasta=None):
    pasta = Path(pasta or PORT_DIR.parent)
    base = f"ProjectNativ-v{NATIV_VER}-windows"
    nome = next(n for n in [base] + [f"{base}-{i}" for i in range(2, 100)] if not (pasta / n).exists())
    return baixa_zip(NATIV_URL, NATIV_SHA, pasta, nome, avisa, parar, precisa=1500 << 20, maior=120)


def port_incompleto():
    """so o Disgaea3Launcher.exe foi baixado, sem o resto da pasta port"""
    return FROZEN and not (PORT_DIR / "preparar.py").is_file()


def port_ao_lado():
    """o launcher da pasta port desta mesma versao, ja extraida ao lado do .exe solto, ou None"""
    for d in (PORT_DIR / "port", PORT_DIR / f"Disgaea3-Port-{versao_instalada()}" / "port"):
        try:
            if (d / "preparar.py").is_file() and (d / "Disgaea3Launcher.exe").is_file() \
                    and json.loads((d / "novidades.json").read_text(encoding="utf-8"))["versoes"][0]["versao"] == versao_instalada():
                return d / "Disgaea3Launcher.exe"
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            pass
    return None


def zip_ao_lado():
    """o ZIP completo desta versao, ja baixado: ao lado do .exe solto ou em Downloads"""
    nome = f"Disgaea3-Port-Windows-v{versao_instalada()}.zip"
    for f in (PORT_DIR / nome, Path.home() / "Downloads" / nome):
        try:
            with zipfile.ZipFile(f) as z:
                if "port/preparar.py" in z.namelist():
                    return f
        except (OSError, zipfile.BadZipFile):
            pass
    return None


def abre_port(exe):
    subprocess.Popen([str(exe)], cwd=str(Path(exe).parent), env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))


def instala_port(avisa, parar):
    """Extrai o ZIP desta versao que ja esta no PC, ou baixa; devolve o launcher de dentro dele."""
    ver = versao_instalada()
    pronto = PORT_DIR / f"Disgaea3-Port-{ver}" / "port" / "Disgaea3Launcher.exe"
    if pronto.is_file():
        return pronto
    if local := zip_ao_lado():
        with open(local, "rb") as f:
            sha = hashlib.file_digest(f, "sha256").hexdigest()
        baixa_zip(local.as_uri(), sha, PORT_DIR, pronto.parent.parent.name, avisa, parar, precisa=1700 << 20, maior=125)
        return pronto
    base, nome = f"https://github.com/{REPO}/releases/download/v{ver}/", f"Disgaea3-Port-Windows-v{ver}.zip"
    try:
        with _abre_url(base + "SHA256SUMS.txt") as r:
            somas = dict(reversed(ln.split()) for ln in r.read(65536).decode("utf-8").splitlines() if ln.strip())
        sha = somas[nome]
    except (OSError, ValueError, KeyError) as e:
        log(f"SHA256SUMS da {ver}: {e}")
        raise ErroBaixar("versao" if getattr(e, "code", 0) == 404 else "rede") from e
    baixa_zip(base + nome, sha, PORT_DIR, pronto.parent.parent.name, avisa, parar, precisa=1700 << 20, maior=125)
    return pronto


def titulo_do_jogo(arquivo):
    """PCSB00098 ou PCSE00022, pelo param.sfo do ZIP/VPK; None numa ISO (quem diz e o preparar.py)"""
    try:
        with zipfile.ZipFile(arquivo) as z:
            for n in sorted((n for n in z.namelist() if n.replace("\\", "/").lower().endswith("sce_sys/param.sfo")), key=len):
                dados = z.read(n)
                if t := next((t for t in TITULOS if t.encode() in dados), None):
                    return t
    except (zipfile.BadZipFile, OSError, RuntimeError):
        pass
    return None


def pasta_atualizacao(p, titulo=None):
    """a pasta da atualizacao 1.01 em p (ela mesma, ou PCSB00098_patch/PCSE00022_patch dentro dela), ou None; com titulo, so a dessa versao"""
    p = Path(p)
    def serve(d):
        dados = (d / "sce_sys" / "param.sfo").read_bytes() if titulo else b""
        return not titulo or not any(t.encode() in dados for t in TITULOS if t != titulo)
    for d in (p, *(p / f"{t}_patch" for t in TITULOS), p / "patch"):
        if all((d / f).is_file() for f in ("sce_module/libc.suprx", "sce_module/libfios2.suprx", "sce_module/libult.suprx", "sce_sys/param.sfo")) \
                and ((d / "eboot.bin").is_file() or (d / "mai_moe" / "eboot_origin.bin").is_file()) and serve(d):
            return d
    return None


def falta_atualizacao(jogo):
    """o ZIP/VPK so tem o jogo base, sem os modulos da atualizacao (numa ISO nao da para saber aqui: quem diz e o preparar.py)"""
    try:
        with zipfile.ZipFile(jogo) as z:
            return not any(n.replace("\\", "/").lower().endswith("sce_module/libc.suprx") for n in z.namelist())
    except (zipfile.BadZipFile, OSError):
        return False


def acha_atualizacao(pastas=(), titulo=None):
    """a 1.01 ao lado dos arquivos escolhidos, do port ou em Downloads: a pasta, ou um ZIP/VPK so com ela"""
    dirs = list(dict.fromkeys([*map(Path, pastas), PORT_DIR.parent, PORT_DIR, Path.home() / "Downloads"]))
    for d in dirs:
        for t in ([titulo] if titulo else TITULOS):
            if achada := pasta_atualizacao(d / f"{t}_patch", titulo):
                return achada
    for d in dirs:
        try:
            for f in sorted([*d.glob("*.zip"), *d.glob("*.vpk")]):
                if tipo_instalacao(f) == "atualizacao" and titulo in (None, titulo_do_jogo(f)):
                    return f
        except OSError:
            pass
    return None


def erro_sem_atualizacao(erro):
    return "falta a atualizacao 1.01" in erro or "nenhum executavel da atualizacao 1.01" in erro


def erro_sem_licenca(erro):
    return "PFS sem licenca" in erro


def dump_ao_lado():
    """ha um dump onde o preparar.py procura sozinho (ao lado do port ou dentro dele)?"""
    for d in (PORT_DIR.parent, PORT_DIR):
        if any((d / t / "Data" / "START.dat").is_file() for t in TITULOS) or (d / "Data" / "START.dat").is_file():
            return True
        try:
            if any(tipo_instalacao(f) == "jogo" for g in ("*.iso", "*.zip", "*.vpk") for f in d.glob(g)):
                return True
        except OSError:
            pass
    return False


def tem_firmware(paths):
    return any((Path(paths["lib"]) / "firmware").glob("*/os0/us/libgxm_es4.suprx.elf"))


def acha_firmware(pastas=()):
    """o PSVUPDAT.PUP ao lado do port, ao lado dos arquivos escolhidos ou na pasta Downloads"""
    for d in dict.fromkeys([*map(Path, pastas), PORT_DIR, PORT_DIR.parent, Path.home() / "Downloads"]):
        try:
            for f in sorted(d.glob("*.pup")):
                if tipo_instalacao(f) == "firmware":
                    return f
        except OSError:
            pass
    return None


def erro_do_preparo(desde=0.0, pasta=None):
    """O motivo da falha, para mostrar ao usuario: a ultima linha ERRO do preparar.log ou, se o preparar.py nem comecou
    (o log e de antes de `desde`), a ultima linha do que o Python escreveu."""
    pasta = Path(pasta or DADOS_DIR)
    log_prep = pasta / "preparar.log"
    try:
        if _mtime(log_prep) >= desde - 2:
            linhas = log_prep.read_text(encoding="utf-8", errors="replace").splitlines()
            erro = next((ln.strip()[5:].strip() for ln in reversed(linhas) if ln.strip().startswith("ERRO:")), "")
            if erro:
                return erro
        linhas = (pasta / "preparar_launcher.log").read_text(encoding="utf-8", errors="replace").splitlines()
        return next((ln.strip() for ln in reversed(linhas) if ln.strip()), "")
    except OSError:
        return ""


class Launcher(tk.Tk if tk else object):
    # paleta gotica obsidian / prata / ouro / carmesim (mesma identidade do Disgaea D2 e do Android 1.6.x)
    BG, PANEL, PANEL2 = "#0a0c12", "#11141e", "#161a26"
    BORDER = "#3e4554"
    FG, MUTED, ACCENT, ACCENT2, GOLD, CYAN, DANGER = (
        "#f2eee4", "#b5bdcb", "#c83246", "#a32638", "#d9a648", "#38bdf8", "#c83246"
    )
    # o tema escuro segue o visual gotico do D2; o banner do topo fica escuro nos dois, por causa da arte
    TEMAS = {
        "escuro": dict(FIELD="#0e1119", FIELD_OFF="#131722", LIST="#0d1018", BTN="#222631", BTN_H="#2b3042", BTN_OFF="#151821", BTN_OFF_FG="#6f7787",
                       TAB="#131722", TAB_H="#1d2230", BAR="#11141e", FOOT="#0c0f16", PILL="#0a0c12", EDGE="#06080d", TROUGH="#090b10", IND_H="#2b3042"),
        "claro": dict(BG="#eef0f4", PANEL="#ffffff", PANEL2="#e4e7ee", BORDER="#b8bfcc", FG="#161922", MUTED="#555d6e", ACCENT="#b02638", ACCENT2="#8a1c2a",
                      GOLD="#8f6514", CYAN="#0369a1", DANGER="#b02638", FIELD="#f7f8fa", FIELD_OFF="#e8ebf0", LIST="#ffffff", BTN="#e2e6ee", BTN_H="#d1d7e2",
                      BTN_OFF="#eceef3", BTN_OFF_FG="#969fae", TAB="#dde1ea", TAB_H="#d1d7e2", BAR="#ffffff", FOOT="#f4f6f9", PILL="#eef0f4", EDGE="#ccd2dd",
                      TROUGH="#dfe3ec", IND_H="#d1d7e2"),
    }
    LANG_LABELS = {"en": "English", "pt-BR": "Português (Brasil)", "es": "Español", "ja": "日本語"}
    GAME_TEXT_LABELS = {"en": "English (USA)", "pt-BR": "Português (Brasil)"}
    FONT = "Segoe UI"

    def __init__(self):
        super().__init__()
        self.title("Disgaea 3: Absence of Detention — Netherworld Launcher")
        self.geometry("1020x820")
        self.minsize(940, 740)
        self.configure(bg=self.BG)
        self.cfg = load_config()
        self.paths = resolve_paths()
        self.state = load_state(self.paths, self.cfg)
        self._pick_font()
        self._images = []
        self.aba = 0
        self.tr_lista, self.tr_icones, self.tr_filtro = None, {}, 0
        self.versao_nova, self.nova_estado = None, ""
        self._hero_bg = self._hero_icon = None
        self._load_theme_assets()
        self.proc = self.logf = None
        self.task_proc = None
        self.task_kind = None
        self.wd_fired = False
        self.no_window_since = None
        self.hung_since = None
        self.shutdown_until = None
        self._style()
        self._vars()
        self._build()
        self.after(1200, self._poll)
        if self.cfg.get("avisar_versao", True):
            self.after(1500, self._procura_versao)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _asset_path(self, *parts):
        roots = []
        if self.paths.get("app0"):
            roots.append(Path(self.paths["app0"]) / "sce_sys")
        roots.append(PORT_DIR.parent / TITLE_ID / "sce_sys")
        roots.append(PORT_DIR / "assets")
        if RESOURCE_DIR != PORT_DIR:
            roots.append(RESOURCE_DIR / "assets")
        for root in roots:
            cand = root.joinpath(*parts)
            if cand.is_file():
                return cand
        return None

    def _load_theme_assets(self):
        self._images.clear()
        if os.name == "nt":
            ico_win = self._asset_path("disgaea3.ico")
            if ico_win:
                try:
                    self.iconbitmap(default=str(ico_win))
                except tk.TclError:
                    pass
        ico = self._asset_path("icon0.png") or self._asset_path("launcher_icon.png")
        if ico:
            try:
                im = tk.PhotoImage(file=str(ico))
                self._hero_icon = im
                self._images.append(im)
                self.iconphoto(True, im)
            except tk.TclError:
                pass
        bg = self._asset_path("livearea", "contents", "background.png")
        if bg:
            try:
                im = tk.PhotoImage(file=str(bg))
                self._hero_bg = im
                self._images.append(im)
            except tk.TclError:
                pass

    def _pick_font(self):
        fam = "Segoe UI"
        if self.state.get("ui_lang") == "ja":
            try:
                import tkinter.font as tkfont
                have = set(tkfont.families(self))
                fam = next((f for f in ("Yu Gothic UI", "Yu Gothic", "Meiryo UI", "Meiryo", "MS Gothic") if f in have), "Yu Gothic UI")
            except Exception:
                fam = "Yu Gothic UI"
        self.FONT = fam

    def _tema(self):
        """as cores do tema escolhido, por cima das da classe"""
        for k in ("BG", "PANEL", "PANEL2", "BORDER", "FG", "MUTED", "ACCENT", "ACCENT2", "GOLD", "CYAN", "DANGER"):
            setattr(self, k, getattr(Launcher, k))
        for k, v in self.TEMAS.get(self.cfg.get("tema"), self.TEMAS["escuro"]).items():
            setattr(self, k, v)
        self.configure(bg=self.BG)

    def _style(self):
        self._tema()
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        self.option_add("*TCombobox*Listbox.background", self.LIST)
        self.option_add("*TCombobox*Listbox.foreground", self.FG)
        self.option_add("*TCombobox*Listbox.selectBackground", self.ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        st.configure("TFrame", background=self.BG)
        st.configure("Panel.TFrame", background=self.PANEL)
        st.configure("TLabel", background=self.BG, foreground=self.FG, font=(self.FONT, 10))
        st.configure("Panel.TLabel", background=self.PANEL, foreground=self.FG, font=(self.FONT, 10))
        st.configure("Muted.TLabel", background=self.PANEL, foreground=self.MUTED, font=(self.FONT, 9))
        st.configure("TCheckbutton", background=self.PANEL, foreground=self.FG, font=(self.FONT, 10),
                     indicatorcolor=self.LIST, indicatorrelief="flat", indicatordiameter=14)
        st.map("TCheckbutton", background=[("active", self.PANEL)], foreground=[("disabled", self.MUTED)],
               indicatorcolor=[("selected", self.GOLD), ("!selected", self.LIST), ("active", self.IND_H)])
        st.configure("TRadiobutton", background=self.PANEL, foreground=self.FG, font=(self.FONT, 9),
                     indicatorcolor=self.LIST, indicatorrelief="flat", indicatordiameter=13)
        st.map("TRadiobutton", background=[("active", self.PANEL)],
               indicatorcolor=[("selected", self.ACCENT), ("!selected", self.LIST), ("active", self.IND_H)])
        st.configure("TButton", background=self.BTN, foreground=self.FG, padding=(12, 8), borderwidth=1,
                     bordercolor=self.BORDER, focuscolor=self.BORDER, font=(self.FONT, 9, "bold"))
        st.map("TButton", background=[("active", self.BTN_H), ("disabled", self.BTN_OFF)],
               foreground=[("disabled", self.BTN_OFF_FG)], bordercolor=[("active", self.GOLD)])
        st.configure("Primary.TButton", background=self.ACCENT, foreground="#f2eee4", padding=(24, 11),
                     borderwidth=1, bordercolor="#d9a648", focuscolor="#f0c35e", font=(self.FONT, 11, "bold"))
        st.map("Primary.TButton", background=[("active", self.ACCENT2), ("disabled", "#421720")],
               foreground=[("disabled", "#8e95a3")], bordercolor=[("active", "#f0c35e"), ("disabled", "#5c2a34")])
        st.configure("Danger.TButton", background="#5f1320", foreground="#f2eee4", padding=(12, 8),
                     borderwidth=1, bordercolor="#7c1828", font=(self.FONT, 9, "bold"))
        st.map("Danger.TButton", background=[("active", "#a32638")], bordercolor=[("active", self.GOLD)])
        st.configure("TNotebook", background=self.BG, borderwidth=0, tabmargins=(2, 6, 2, 0))
        st.configure("TNotebook.Tab", background=self.TAB, foreground=self.MUTED, padding=(18, 9),
                     borderwidth=1, bordercolor=self.BORDER, font=(self.FONT, 10, "bold"))
        st.map("TNotebook.Tab", background=[("selected", self.PANEL), ("active", self.TAB_H)],
               foreground=[("selected", self.GOLD), ("active", self.FG)],
               expand=[("selected", (0, 2, 0, 0))])
        st.configure("TLabelframe", background=self.PANEL, bordercolor=self.BORDER,
                     lightcolor=self.BORDER, darkcolor=self.EDGE, relief="solid", borderwidth=1)
        st.configure("TLabelframe.Label", background=self.PANEL, foreground=self.GOLD, font=(self.FONT, 10, "bold"))
        st.configure("TCombobox", fieldbackground=self.FIELD, background=self.BTN, foreground=self.FG,
                     arrowcolor=self.GOLD, bordercolor=self.BORDER, lightcolor=self.BORDER, darkcolor=self.EDGE, padding=5)
        st.map("TCombobox", fieldbackground=[("readonly", self.FIELD), ("disabled", self.FIELD_OFF)],
               foreground=[("readonly", self.FG), ("disabled", self.MUTED)])
        st.configure("TSpinbox", fieldbackground=self.FIELD, background=self.BTN, foreground=self.FG,
                     arrowcolor=self.GOLD, bordercolor=self.BORDER, padding=5)
        st.configure("Horizontal.TScale", background=self.PANEL, troughcolor=self.TROUGH,
                     sliderrelief="flat", bordercolor=self.BORDER)
        st.configure("Vertical.TScrollbar", background=self.BTN, troughcolor=self.TROUGH,
                     arrowcolor=self.GOLD, bordercolor=self.BORDER)

    def _tab_novidades(self, root):
        wrap = tk.Frame(root, bg=self.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        c = self._card(wrap, self.t("news_update_card")); c.pack(fill="x", pady=(0, 10))
        self.lbl_nova = tk.Label(c, text="", bg=self.PANEL, fg=self.FG, font=(self.FONT, 10, "bold"), justify="left", wraplength=860)
        self.lbl_nova.pack(anchor="w")
        r = tk.Frame(c, bg=self.PANEL); r.pack(anchor="w", pady=(8, 0))
        ttk.Button(r, text=self.t("news_check"), command=lambda: self._procura_versao(True)).pack(side="left")
        self.btn_baixar = ttk.Button(r, text=self.t("news_download"), command=lambda: webbrowser.open(PAGINA_RELEASES))
        ttk.Checkbutton(c, text=self.t("news_auto"), variable=self.v_avisar, command=self._muda_avisar).pack(anchor="w", pady=(8, 0))
        c2 = self._card(wrap, self.t("tab_news")); c2.pack(fill="both", expand=True)
        sb = ttk.Scrollbar(c2, orient="vertical")
        self.txt_nov = tk.Text(c2, bg=self.PANEL, fg=self.FG, font=(self.FONT, 10), wrap="word", borderwidth=0, highlightthickness=0, yscrollcommand=sb.set, padx=4, spacing3=4, height=8)
        sb.configure(command=self.txt_nov.yview); sb.pack(side="right", fill="y"); self.txt_nov.pack(side="left", fill="both", expand=True)
        self.txt_nov.tag_configure("v", foreground=self.GOLD, font=(self.FONT, 12, "bold"), spacing1=8)
        self.txt_nov.tag_configure("i", lmargin1=8, lmargin2=20)
        self._mostra_novidades()

    def _mostra_novidades(self):
        if not hasattr(self, "txt_nov") or not self.txt_nov.winfo_exists():
            return
        nova = self.versao_nova
        if nova:
            txt = self.t("news_new").format(new=nova["versao"], cur=versao_instalada())
        else:
            txt = self.t({"procurando": "news_checking", "ok": "news_latest", "erro": "news_fail"}.get(self.nova_estado, "news_current")).format(cur=versao_instalada())
        self.lbl_nova.configure(text=txt, fg=self.ACCENT2 if nova else self.FG)
        if nova:
            self.btn_baixar.pack(side="left", padx=(8, 0))
        else:
            self.btn_baixar.pack_forget()
        w = self.txt_nov; w.configure(state="normal"); w.delete("1.0", "end")
        for v in ([nova] if nova else []) + le_novidades():
            w.insert("end", f"{v['versao']}   {v.get('data', '')}\n", "v")
            notas = v.get("notas") or {}
            for n in notas.get(self.state.get("ui_lang")) or notas.get("en") or []:
                w.insert("end", f"•  {n}\n", "i")
        w.configure(state="disabled")
        if hasattr(self, "nb"):
            self.nb.tab(self.aba_nov, text="  ◆ " + self.t("tab_news") + (" ●  " if nova else "  "))

    def _muda_avisar(self):
        self.cfg["avisar_versao"] = bool(self.v_avisar.get())
        save_config(self.cfg)

    def _procura_versao(self, pedido=False):
        """le o novidades.json do repositorio em outra thread; nada e enviado nem baixado alem dele"""
        if self.nova_estado == "procurando":
            return
        self.nova_estado = "procurando"; self._mostra_novidades()
        caixa = []
        threading.Thread(target=lambda: caixa.append(busca_novidades()), daemon=True).start()

        def ve():
            if not caixa:
                self.after(200, ve); return
            self.versao_nova, ok = caixa[0]
            self.nova_estado = "ok" if ok else "erro" if pedido else ""
            self._mostra_novidades()
            if self.versao_nova:
                self.msg_var.set(self.t("news_new").format(new=self.versao_nova["versao"], cur=versao_instalada()))
        self.after(200, ve)

    def _tab_trofeus(self, root):
        wrap = tk.Frame(root, bg=self.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        topo = tk.Frame(wrap, bg=self.PANEL, highlightbackground=self.BORDER, highlightthickness=1, padx=14, pady=10); topo.pack(fill="x", pady=(0, 8))
        self.lbl_tr = tk.Label(topo, text="", bg=self.PANEL, fg=self.GOLD, font=(self.FONT, 13, "bold")); self.lbl_tr.pack(side="left")
        cb = ttk.Combobox(topo, values=[self.t("tr_all"), self.t("tr_got"), self.t("tr_missing")], state="readonly", width=16)
        cb.current(self.tr_filtro); cb.pack(side="right")
        def muda(_e):
            self.tr_filtro = cb.current(); self._mostra_trofeus()
        cb.bind("<<ComboboxSelected>>", muda)
        self.barra_tr = tk.Canvas(topo, height=12, bg=self.TROUGH, highlightthickness=1, highlightbackground=self.BORDER); self.barra_tr.pack(side="left", fill="x", expand=True, padx=16)
        self.barra_tr.bind("<Configure>", lambda _e: self._barra_trofeus())
        meio = tk.Frame(wrap, bg=self.PANEL, highlightbackground=self.BORDER, highlightthickness=1); meio.pack(fill="both", expand=True)
        sb = ttk.Scrollbar(meio, orient="vertical"); sb.pack(side="right", fill="y")
        self.cv_tr = tk.Canvas(meio, bg=self.PANEL, highlightthickness=0, yscrollcommand=sb.set, yscrollincrement=16); self.cv_tr.pack(side="left", fill="both", expand=True)
        sb.configure(command=self.cv_tr.yview)
        self.cv_tr.bind("<MouseWheel>", lambda e: self.cv_tr.yview_scroll(-e.delta // 30, "units"))
        self.cv_tr.bind("<Configure>", lambda _e: self._mostra_trofeus())
        self.tr_pct = 0.0
        self._mostra_trofeus()

    def _barra_trofeus(self):
        c = self.barra_tr; c.delete("all")
        c.create_rectangle(0, 0, int(c.winfo_width() * self.tr_pct), 20, fill=self.GOLD, outline="")

    def _mostra_trofeus(self):
        c = getattr(self, "cv_tr", None)
        if not c or not c.winfo_exists():
            return
        c.delete("all")
        if self.tr_lista is None:
            self.tr_lista = le_trofeus(self.paths)
        feitos = le_conquistas(self.paths)
        for t in self.tr_lista:                      # o jogo grava so os de quem jogou; os outros vem do pacote
            t["quando"] = feitos.get(t["id"])
        if not self.tr_lista:
            self.lbl_tr.configure(text=""); self.tr_pct = 0.0; self._barra_trofeus()
            c.create_text(20, 24, anchor="w", text=self.t("tr_none"), fill=self.MUTED, font=(self.FONT, 10)); c.configure(scrollregion=(0, 0, 1, 1)); return
        pts = {"P": 0, "G": 90, "S": 30, "B": 15}
        tem = [t for t in self.tr_lista if t["quando"] is not None]
        self.tr_pct = sum(pts[t["grau"]] for t in tem) / max(1, sum(pts[t["grau"]] for t in self.tr_lista))
        self.lbl_tr.configure(text=f"{len(tem)}/{len(self.tr_lista)}   {self.tr_pct * 100:.0f}%"); self._barra_trofeus()
        cores = {"P": self.CYAN, "G": self.GOLD, "S": self.MUTED, "B": "#b8692e"}
        larg, y = max(400, c.winfo_width()), 8
        pt = self.state.get("ui_lang") == "pt-BR"
        for t in self.tr_lista:
            ok = t["quando"] is not None
            if (self.tr_filtro == 1 and not ok) or (self.tr_filtro == 2 and ok):
                continue
            img = self._icone_trofeu(t, ok)
            if img:
                c.create_image(12, y, anchor="nw", image=img)
            c.create_text(76, y + 2, anchor="nw", text=t["nome"], fill=self.FG if ok else self.MUTED, font=(self.FONT, 11, "bold"))
            c.create_text(76, y + 24, anchor="nw", text=(pt and t["pt"]) or t["texto"], fill=self.FG if ok else self.MUTED, font=(self.FONT, 9), width=larg - 270)
            c.create_text(larg - 14, y + 4, anchor="ne", text=self.t("tr_" + t["grau"]), fill=cores[t["grau"]], font=(self.FONT, 10, "bold"))
            c.create_text(larg - 14, y + 26, anchor="ne", text=t["quando"].strftime("%d/%m/%Y %H:%M" if pt else "%Y-%m-%d %H:%M") if ok else self.t("tr_locked"), fill=self.MUTED, font=(self.FONT, 9))
            y += 64
            c.create_line(12, y - 6, larg - 12, y - 6, fill=self.BORDER)
        c.configure(scrollregion=(0, 0, larg, y))

    def _icone_trofeu(self, t, ok):
        """o icone do proprio pacote de trofeus, em cinza enquanto falta"""
        k = (t["id"], ok)
        if k not in self.tr_icones:
            img = None
            if t["png"]:
                try:
                    img = tk.PhotoImage(data=t["png"]); n = max(1, round(img.width() / 52)); img = img.subsample(n, n)
                    if not ok:
                        img.configure(palette="256")
                except tk.TclError:
                    img = None
            self.tr_icones[k] = img
        return self.tr_icones[k]

    def _vars(self):
        s = self.state
        self.v_lang = tk.StringVar(value=self.LANG_LABELS.get(s["ui_lang"], self.LANG_LABELS["pt-BR"]))
        self.v_game_text = tk.StringVar(value=self.GAME_TEXT_LABELS.get(s.get("game_text", "en"), self.GAME_TEXT_LABELS["en"]))
        self.v_native = tk.BooleanVar(value=s["native_res"])
        self.v_render = tk.StringVar(value=str(s["render_scale"]))
        self.v_ws = tk.StringVar(value=s["aspect_ratio"])
        self.v_hud = tk.StringVar(value=s["hud_layout"])
        self.v_fit = tk.StringVar(value=s["aspect"])
        self.v_fullscreen = tk.BooleanVar(value=s["fullscreen"])
        self.v_fsr = tk.BooleanVar(value=s["fsr"])
        self.v_texmode = tk.StringVar(value="pp" if s.get("tex_nearest") else ("hd" if s["hd_textures"] else "orig"))
        self.v_dump = tk.BooleanVar(value=s["texture_dump"])
        self.v_fullres = tk.BooleanVar(value=s["full_res_world"])
        self.v_framegen = tk.BooleanVar(value=s["frame_gen"])
        self.v_sharpen = tk.DoubleVar(value=s["sharpen"] * 100.0)
        self.v_fps = tk.StringVar(value="60" if int(s.get("frame_rate", 60)) >= 60 else "30")
        self.v_skip = tk.BooleanVar(value=s["skip_movies"])
        self.v_avisar = tk.BooleanVar(value=bool(self.cfg.get("avisar_versao", True)))
        self.v_wd = tk.BooleanVar(value=s["watchdog_enabled"])
        self.v_wdmin = tk.StringVar(value=str(s["watchdog_minutes"]))
        self.msg_var = tk.StringVar(value="")
        self.wd_status_var = tk.StringVar(value="")

    def t(self, key):
        vals = T.get(key)
        if not vals:
            return key
        lang = self.state.get("ui_lang", "pt-BR")
        if lang == "ja":
            return T_JA.get(key, vals[1])
        idx = {"pt-BR": 0, "en": 1, "es": 2}.get(lang, 0)
        return vals[idx]

    def _collect_state(self):
        s = self.state
        s["ui_lang"] = next((k for k, v in self.LANG_LABELS.items() if v == self.v_lang.get()), s["ui_lang"])
        s["game_text"] = "pt-BR" if self.v_game_text.get() == self.GAME_TEXT_LABELS["pt-BR"] else "en"
        s["native_res"] = bool(self.v_native.get())
        try:
            s["render_scale"] = max(1, min(6, int(self.v_render.get())))
        except ValueError:
            s["render_scale"] = 3
        s["aspect_ratio"] = self.v_ws.get() or "native"
        s["hud_layout"] = self.v_hud.get() or "edges"
        s["aspect"] = self.v_fit.get() or "fit"
        s["fullscreen"] = bool(self.v_fullscreen.get())
        s["fsr"] = bool(self.v_fsr.get())
        tm = self.v_texmode.get()
        s["hd_textures"] = tm in ("hd", "pp")
        s["tex_nearest"] = tm == "pp"
        s["texture_dump"] = bool(self.v_dump.get())
        s["full_res_world"] = bool(self.v_fullres.get())
        s["frame_gen"] = bool(self.v_framegen.get())
        s["sharpen"] = max(0.0, min(1.0, float(self.v_sharpen.get()) / 100.0))
        s["frame_rate"] = 60 if self.v_fps.get() == "60" else 30
        s["skip_movies"] = bool(self.v_skip.get())
        s["watchdog_enabled"] = bool(self.v_wd.get())
        try:
            s["watchdog_minutes"] = max(1, min(240, int(self.v_wdmin.get())))
        except ValueError:
            s["watchdog_minutes"] = 20
        return s

    def _persist_lang(self, ui_lang=None, game_text=None):
        if ui_lang is not None:
            self.cfg["ui_lang"] = ui_lang
        if game_text is not None:
            self.cfg["game_text"] = game_text
        save_config(self.cfg)
        if self.paths.get("nativ"):
            try:
                if ui_lang is not None:
                    write_ini(self.paths["settings"], {"ui_lang": ui_lang})
                    write_ini(self.paths["shared"], {"ui_lang": ui_lang})
                if game_text is not None:
                    write_ini(self.paths["settings"], {"game_text": game_text})
            except OSError:
                pass

    def _lang_changed(self, _event=None):
        prev = self.state.get("ui_lang")
        self._collect_state()
        lang = self.state.get("ui_lang")
        if not lang or lang == prev:
            return
        self._persist_lang(ui_lang=lang)
        self._pick_font()
        self._style()
        self._vars()
        self._build()
        self.msg_var.set(self.t("lang_saved").format(lang=self.LANG_LABELS.get(lang, lang)))

    def _muda_tema(self, tema):
        if tema == self.cfg.get("tema", "escuro"):
            return
        self._collect_state()
        self.cfg["tema"] = tema
        save_config(self.cfg)
        self._style()
        self._vars()
        self._build()

    def _game_text_changed(self, _event=None):
        prev = self.state.get("game_text")
        self._collect_state()
        gt = norm_game_text(self.state.get("game_text"))
        if gt == prev:
            return
        self.state["game_text"] = gt
        self._persist_lang(game_text=gt)
        if hasattr(self, "msg_var"):
            self.msg_var.set(self.t("game_text_saved").format(lang=self.GAME_TEXT_LABELS.get(gt, gt)))

    def _sync_from_ini(self):
        if not self.paths.get("settings"):
            return
        gm = read_ini(self.paths["settings"])
        ui = norm_ui_lang(gm.get("ui_lang"))
        gt = norm_game_text(gm["game_text"]) if "game_text" in gm else None
        changed_ui = bool(ui and ui != self.state.get("ui_lang"))
        changed_gt = bool(gt and gt != self.state.get("game_text"))
        if not changed_ui and not changed_gt:
            return
        if changed_ui:
            self.state["ui_lang"] = ui
            self.cfg["ui_lang"] = ui
        if changed_gt:
            self.state["game_text"] = gt
            self.cfg["game_text"] = gt
            if hasattr(self, "v_game_text"):
                self.v_game_text.set(self.GAME_TEXT_LABELS.get(gt, self.GAME_TEXT_LABELS["en"]))
        save_config(self.cfg)
        if changed_ui:
            self._pick_font()
            self._style()
            self._vars()
            self._build()

    def _redraw_hero(self, _event=None):
        c = self.hero
        c.delete("all")
        w = max(900, c.winfo_width() or 1020)
        h = 158
        # Fundo obsidian estilo D2 + faixas laterais Geo-Panel
        c.create_rectangle(0, 0, w, h, fill="#0c0f16", outline="")
        if self._hero_bg:
            # Posiciona o elenco principal de Disgaea 3 (metade esquerda de background.png) no painel direito do banner
            split_x = max(465, int(w * 0.45))
            c.create_image(split_x - 38, -142, anchor="nw", image=self._hero_bg)
            # Mascara diagonal escura cobrindo o lado esquerdo sobre a emenda da arte
            c.create_polygon(0, 0, split_x + 42, 0, split_x - 24, h, 0, h, fill="#0c0f16", outline="")
            c.create_line(split_x + 42, 0, split_x - 24, h, fill=Launcher.ACCENT, width=3)
            c.create_line(split_x + 50, 0, split_x - 16, h, fill=Launcher.GOLD, width=2)
            c.create_line(split_x + 56, 0, split_x - 10, h, fill=Launcher.BORDER, width=1)
        else:
            # Emblemas geometricos Geo-Panel caso o dump ainda nao tenha sido extraido
            for dx, col in ((w - 220, "#181c28"), (w - 135, "#28141a"), (w - 55, "#142030")):
                c.create_polygon(dx, 24, dx + 52, 76, dx, 128, dx - 52, 76, fill=col, outline=Launcher.BORDER, width=1)

        # Barras superior/inferior (carmesim + prata/ouro)
        c.create_rectangle(0, 0, w, 3, fill=Launcher.ACCENT, outline="")
        c.create_rectangle(0, h - 2, w, h, fill=Launcher.GOLD, outline="")

        # Retrato/icone do Mao com moldura dourada e carmesim (1:1 de sce_sys/icon0.png)
        x_txt = 24
        if self._hero_icon:
            c.create_rectangle(20, 14, 150, 144, fill="#07090e", outline=Launcher.GOLD, width=2)
            c.create_rectangle(17, 11, 153, 147, outline=Launcher.ACCENT, width=1)
            c.create_image(21, 15, anchor="nw", image=self._hero_icon)
            x_txt = 170

        # Titulo e selo do port
        c.create_text(x_txt + 1, 31, anchor="w", text="DISGAEA 3", fill="#05070b", font=(self.FONT, 23, "bold"))
        c.create_text(x_txt, 30, anchor="w", text="DISGAEA 3", fill=Launcher.GOLD, font=(self.FONT, 23, "bold"))
        c.create_text(x_txt, 62, anchor="w", text="ABSENCE OF DETENTION", fill="#f0c35e", font=(self.FONT, 12, "bold"))
        c.create_text(x_txt, 90, anchor="w", text=self.t("subtitle"), fill=Launcher.FG, font=(self.FONT, 9))
        # Pequenos losangos decorativos (carmesim, ouro, ciano, prata)
        for i, col in enumerate((Launcher.ACCENT, Launcher.GOLD, Launcher.CYAN, Launcher.MUTED)):
            bx = x_txt + i * 18
            c.create_polygon(bx, 116, bx + 6, 122, bx, 128, bx - 6, 122, fill=col, outline="")
        c.create_text(x_txt + 78, 122, anchor="w", text="PCSB00098  •  EVIL ACADEMY EDITION",
                      fill=Launcher.MUTED, font=(self.FONT, 8, "bold"))

    def _build(self):
        for w in self.winfo_children():
            w.destroy()
        hero_wrap = tk.Frame(self, bg=self.BG)
        hero_wrap.pack(fill="x")
        self.hero = tk.Canvas(hero_wrap, height=158, bg="#0c0f16", highlightthickness=0, bd=0)
        self.hero.pack(fill="x")
        self.hero.bind("<Configure>", self._redraw_hero)

        # Caixa de idioma flutuando no canto superior direito (Launcher + Texto do jogo)
        cf = tk.Frame(hero_wrap, bg="#11141e", highlightbackground=Launcher.BORDER, highlightthickness=1, padx=8, pady=5)
        cf.place(relx=1.0, x=-14, y=12, anchor="ne")
        tk.Label(cf, text=self.t("lang_label"), bg="#11141e", fg=Launcher.GOLD, font=(self.FONT, 8, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8))
        cb = ttk.Combobox(cf, textvariable=self.v_lang, values=list(self.LANG_LABELS.values()), state="readonly", width=17)
        cb.grid(row=1, column=0, pady=(2, 0), padx=(0, 8))
        cb.bind("<<ComboboxSelected>>", self._lang_changed)
        tk.Label(cf, text=self.t("game_text_label"), bg="#11141e", fg=Launcher.GOLD, font=(self.FONT, 8, "bold")).grid(row=0, column=1, sticky="w")
        gcb_top = ttk.Combobox(cf, textvariable=self.v_game_text, values=list(self.GAME_TEXT_LABELS.values()), state="readonly", width=17)
        gcb_top.grid(row=1, column=1, pady=(2, 0))
        gcb_top.bind("<<ComboboxSelected>>", self._game_text_changed)
        tk.Label(cf, text=self.t("theme_label"), bg="#11141e", fg=Launcher.GOLD, font=(self.FONT, 8, "bold")).grid(row=0, column=2, sticky="w", padx=(8, 0))
        tcb = ttk.Combobox(cf, values=[self.t("theme_dark"), self.t("theme_light")], state="readonly", width=8)
        tcb.current(1 if self.cfg.get("tema") == "claro" else 0); tcb.grid(row=1, column=2, pady=(2, 0), padx=(8, 0))
        tcb.bind("<<ComboboxSelected>>", lambda _e: self._muda_tema("claro" if tcb.current() else "escuro"))

        bar = tk.Frame(self, bg=self.BAR, padx=20, pady=12, highlightbackground=self.BORDER, highlightthickness=1)
        bar.pack(fill="x", padx=18, pady=(10, 4))
        self.btn_play = ttk.Button(bar, text=self.t("play"), style="Primary.TButton", command=self._play)
        self.btn_play.pack(side="left")
        self.btn_prepare = ttk.Button(bar, text=self.t("prepare"), command=self._prepare)
        self.btn_prepare.pack(side="left", padx=(10, 0))
        pill = tk.Frame(bar, bg=self.PILL, highlightbackground=self.BORDER, highlightthickness=1, padx=12, pady=8)
        pill.pack(side="left", fill="x", expand=True, padx=(16, 0))
        self.lbl_dot = tk.Label(pill, text="●", bg=self.PILL, fg=self.GOLD, font=(self.FONT, 10))
        self.lbl_dot.pack(side="left", padx=(0, 8))
        self.lbl_status = tk.Label(pill, text="", bg=self.PILL, fg=self.FG, font=(self.FONT, 9), anchor="w")
        self.lbl_status.pack(side="left", fill="x", expand=True)

        self.nb = nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=18, pady=(6, 4))
        f1, f2, f3, f4, f5, f6 = (tk.Frame(nb, bg=self.BG) for _ in range(6))
        nb.add(f1, text="  ◆ " + self.t("tab_graphics") + "  ")
        nb.add(f2, text="  ◆ " + self.t("tab_game") + "  ")
        nb.add(f3, text="  ◆ " + self.t("tab_saves") + "  ")
        nb.add(f5, text="  ◆ " + self.t("tab_trophies") + "  ")
        nb.add(f4, text="  ◆ " + self.t("tab_watchdog") + "  ")
        nb.add(f6, text="  ◆ " + self.t("tab_news") + "  ")
        self.aba_nov = f6
        self._tab_graphics(f1)
        self._tab_game(f2)
        self._tab_saves(f3)
        self._tab_watchdog(f4)
        self._tab_trofeus(f5)
        self._tab_novidades(f6)
        nb.select(self.aba)
        def aba(_e):
            self.aba = nb.index("current")
            if self.aba == 3:                        # o jogo pode ter dado trofeus com o launcher aberto
                self._mostra_trofeus()
        nb.bind("<<NotebookTabChanged>>", aba)
        foot = tk.Frame(self, bg=self.FOOT, padx=20, pady=8, highlightbackground=self.BORDER, highlightthickness=1)
        foot.pack(fill="x", padx=18, pady=(2, 12))
        tk.Label(foot, textvariable=self.msg_var, bg=self.FOOT, fg=self.GOLD, font=(self.FONT, 9, "bold"), anchor="w").pack(fill="x")
        self._redraw_hero()
        self._update_status()
        self._update_wd_label()

    def _card(self, parent, title):
        f = ttk.LabelFrame(parent, text="  ◆ " + title + "  ", padding=12)
        return f

    def _hint(self, parent, text, wraplength=410):
        return tk.Label(parent, text=text, bg=self.PANEL, fg=self.MUTED, font=(self.FONT, 9), justify="left", wraplength=wraplength)

    def _update_status(self):
        if not hasattr(self, "lbl_status"):
            return
        if not self.paths.get("nativ"):
            txt, dot = self.t("status_no_nativ"), self.DANGER
        elif not is_installed(self.paths):
            txt, dot = self.t("status_not_ready"), self.GOLD
        else:
            hd = self._hd_count()
            pp = sum(1 for _ in self.paths["pixel_perfeito"].glob("*.png")) if self.paths["pixel_perfeito"].is_dir() else 0
            orig = sum(1 for _ in self.paths["orig"].glob("*.png")) if self.paths["orig"].is_dir() else 0
            txt, dot = self.t("status_ready").format(hd=hd, pp=pp, orig=orig), ("#38bdf8" if self._game_running() else "#4ade80")
        self.lbl_status.configure(text=txt)
        if hasattr(self, "lbl_tex_info"):
            self.lbl_tex_info.configure(text=self._tex_info())
        if hasattr(self, "lbl_dot"):
            self.lbl_dot.configure(fg=dot)
        if hasattr(self, "btn_play"):
            self.btn_play.configure(state="normal" if is_installed(self.paths) and not self.task_proc else "disabled")
        if hasattr(self, "btn_prepare"):
            busy = bool(self.task_proc) or bool(self.proc and self.proc.poll() is None)
            self.btn_prepare.configure(state="disabled" if busy or not self.paths.get("nativ") else "normal",
                                       text=self.t("preparing") if self.task_proc and self.task_kind == "prepare" else self.t("prepare"))

    def _tab_graphics(self, root):
        wrap = tk.Frame(root, bg=self.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        wrap.grid_columnconfigure(0, weight=1, uniform="g")
        wrap.grid_columnconfigure(1, weight=1, uniform="g")
        wrap.grid_rowconfigure(0, weight=1)
        left, right = tk.Frame(wrap, bg=self.BG), tk.Frame(wrap, bg=self.BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        c1 = self._card(left, self.t("g_screen_card")); c1.pack(fill="x", pady=(0, 10))
        c1.grid_columnconfigure(1, weight=1)
        ttk.Checkbutton(c1, text=self.t("g_native"), variable=self.v_native, command=self._toggle_native).grid(row=0, column=0, columnspan=2, sticky="w")
        self._hint(c1, self.t("g_native_hint")).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))
        tk.Label(c1, text=self.t("g_scale"), bg=self.PANEL, fg=self.FG).grid(row=2, column=0, sticky="w", pady=3)
        self.cb_scale = ttk.Combobox(c1, textvariable=self.v_render, values=[str(i) for i in range(1, 7)], state="readonly", width=5)
        self.cb_scale.grid(row=2, column=1, sticky="w", pady=3)
        self.cb_scale.configure(state="disabled" if self.v_native.get() else "readonly")
        k, hpx = screen_scale()
        tk.Label(c1, text=self.t("g_screen_info").format(h=hpx, k=k, w=960 * k, hh=544 * k),
                 bg=self.PANEL, fg=self.MUTED, font=(self.FONT, 9)).grid(row=3, column=0, columnspan=2, sticky="w", pady=(2, 6))
        ttk.Button(c1, text=self.t("g_apply_now"), command=self._use_screen_res).grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 8))

        tk.Label(c1, text=self.t("g_widescreen"), bg=self.PANEL, fg=self.FG, font=(self.FONT, 9, "bold")).grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 2))
        wr = tk.Frame(c1, bg=self.PANEL); wr.grid(row=6, column=0, columnspan=2, sticky="w")
        for i, (txt, val) in enumerate(((self.t("ws_native"), "native"), ("21:9", "21:9"), ("32:9", "32:9"), (self.t("ws_window"), "window"))):
            ttk.Radiobutton(wr, text=txt, value=val, variable=self.v_ws).pack(side="left", padx=(0, 10))
        tk.Label(c1, text=self.t("g_hud"), bg=self.PANEL, fg=self.FG, font=(self.FONT, 9, "bold")).grid(row=7, column=0, columnspan=2, sticky="w", pady=(8, 2))
        hr = tk.Frame(c1, bg=self.PANEL); hr.grid(row=8, column=0, columnspan=2, sticky="w")
        for txt, val in ((self.t("hud_edges"), "edges"), (self.t("hud_center"), "16:9"), (self.t("hud_stretch"), "stretch")):
            ttk.Radiobutton(hr, text=txt, value=val, variable=self.v_hud).pack(side="left", padx=(0, 10))
        tk.Label(c1, text=self.t("g_fit"), bg=self.PANEL, fg=self.FG, font=(self.FONT, 9, "bold")).grid(row=9, column=0, columnspan=2, sticky="w", pady=(8, 2))
        fr = tk.Frame(c1, bg=self.PANEL); fr.grid(row=10, column=0, columnspan=2, sticky="w")
        for txt, val in ((self.t("fit_fit"), "fit"), (self.t("fit_stretch"), "stretch"), (self.t("fit_fill"), "fill")):
            ttk.Radiobutton(fr, text=txt, value=val, variable=self.v_fit).pack(side="left", padx=(0, 10))
        tk.Label(c1, text=self.t("g_framerate"), bg=self.PANEL, fg=self.FG, font=(self.FONT, 9, "bold")).grid(row=11, column=0, columnspan=2, sticky="w", pady=(8, 2))
        fpsr = tk.Frame(c1, bg=self.PANEL); fpsr.grid(row=12, column=0, columnspan=2, sticky="w")
        for txt, val in (("30 fps", "30"), ("60 fps", "60")):
            ttk.Radiobutton(fpsr, text=txt, value=val, variable=self.v_fps).pack(side="left", padx=(0, 10))
        self._hint(c1, self.t("g_refresh_info").format(hz=monitor_hz())).grid(row=13, column=0, columnspan=2, sticky="w", pady=(5, 0))

        c2 = self._card(right, self.t("g_quality_card")); c2.pack(fill="x", pady=(0, 10))
        tk.Label(c2, text=self.t("g_tex_mode"), bg=self.PANEL, fg=self.FG, font=(self.FONT, 9, "bold")).pack(anchor="w", pady=(0, 2))
        tmr = tk.Frame(c2, bg=self.PANEL); tmr.pack(fill="x", pady=(0, 6))
        for txt, val in ((self.t("tm_hd"), "hd"), (self.t("tm_pp"), "pp"), (self.t("tm_orig"), "orig")):
            ttk.Radiobutton(tmr, text=txt, value=val, variable=self.v_texmode).pack(side="left", padx=(0, 10))
        for txt, var in ((self.t("g_dump"), self.v_dump), (self.t("g_fsr"), self.v_fsr),
                         (self.t("g_fullres"), self.v_fullres), (self.t("g_framegen"), self.v_framegen), (self.t("g_fullscreen"), self.v_fullscreen)):
            ttk.Checkbutton(c2, text=txt, variable=var).pack(anchor="w", pady=2)
        tk.Label(c2, text=self.t("g_sharpen"), bg=self.PANEL, fg=self.FG).pack(anchor="w", pady=(8, 0))
        sr = tk.Frame(c2, bg=self.PANEL); sr.pack(fill="x")
        self.lbl_sharpen = tk.Label(sr, text=f"{self.v_sharpen.get():.0f}%", bg=self.PANEL, fg=self.MUTED, width=5)
        self.lbl_sharpen.pack(side="right")
        ttk.Scale(sr, from_=0, to=100, variable=self.v_sharpen, orient="horizontal",
                  command=lambda v: self.lbl_sharpen.configure(text=f"{float(v):.0f}%")).pack(side="left", fill="x", expand=True)
        br = tk.Frame(c2, bg=self.PANEL); br.pack(fill="x", pady=(12, 0))
        ttk.Button(br, text=self.t("g_upscale"), command=self._upscale).pack(side="left")
        ttk.Button(br, text=self.t("g_import_zip"), command=self._import_tex_zip).pack(side="left", padx=(8, 0))
        br2 = tk.Frame(c2, bg=self.PANEL); br2.pack(fill="x", pady=(6, 0))
        ttk.Button(br2, text=self.t("g_open_tex"), command=self._open_textures).pack(side="left")
        self.lbl_tex_info = self._hint(c2, self._tex_info())
        self.lbl_tex_info.pack(anchor="w", pady=(8, 0))

    def _hd_count(self):
        hd = sum(1 for _ in self.paths["hd"].glob("*.png")) if self.paths["hd"].is_dir() else 0
        v3k_dir = self.paths.get("vita3k")
        if v3k_dir and (v3k_dir / "index.bin").is_file():
            hd += sum(1 for _ in v3k_dir.glob("*.png"))
        return hd

    def _tex_info(self):
        hd = self._hd_count()
        pp = sum(1 for _ in self.paths["pixel_perfeito"].glob("*.png")) if self.paths["pixel_perfeito"].is_dir() else 0
        orig = sum(1 for _ in self.paths["orig"].glob("*.png")) if self.paths["orig"].is_dir() else 0
        return self.t("g_tex_info").format(hd=hd, pp=pp, orig=orig)

    def _toggle_native(self):
        if hasattr(self, "cb_scale"):
            self.cb_scale.configure(state="disabled" if self.v_native.get() else "readonly")
        if self.v_native.get():
            k, _ = screen_scale()
            self.v_render.set(str(k))

    def _use_screen_res(self):
        k, _ = screen_scale()
        self.v_native.set(True)
        self.v_render.set(str(k))
        self._toggle_native()
        self.msg_var.set(self.t("g_screen_info").format(h=screen_scale()[1], k=k, w=960 * k, hh=544 * k))

    def _tab_game(self, root):
        wrap = tk.Frame(root, bg=self.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        wrap.grid_columnconfigure(0, weight=1, uniform="g")
        wrap.grid_columnconfigure(1, weight=1, uniform="g")
        wrap.grid_rowconfigure(0, weight=1)
        left, right = tk.Frame(wrap, bg=self.BG), tk.Frame(wrap, bg=self.BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        c1 = self._card(left, self.t("game_open_card")); c1.pack(fill="x", pady=(0, 10))
        ttk.Checkbutton(c1, text=self.t("game_skip"), variable=self.v_skip).pack(anchor="w")
        self._hint(c1, self.t("game_skip_hint")).pack(anchor="w", pady=(4, 0))
        c2 = self._card(left, self.t("game_lang_card")); c2.pack(fill="x")
        tk.Label(c2, text=self.t("game_lang_ui"), bg=self.PANEL, fg=self.FG, justify="left", wraplength=410).pack(anchor="w")
        cb = ttk.Combobox(c2, textvariable=self.v_lang, values=list(self.LANG_LABELS.values()), state="readonly", width=24)
        cb.pack(anchor="w", pady=(5, 8))
        cb.bind("<<ComboboxSelected>>", self._lang_changed)
        tk.Label(c2, text=self.t("game_text_label"), bg=self.PANEL, fg=self.FG, justify="left", wraplength=410).pack(anchor="w", pady=(6, 0))
        gcb = ttk.Combobox(c2, textvariable=self.v_game_text, values=list(self.GAME_TEXT_LABELS.values()), state="readonly", width=24)
        gcb.pack(anchor="w", pady=(5, 8))
        gcb.bind("<<ComboboxSelected>>", self._game_text_changed)
        self._hint(c2, self.t("game_text")).pack(anchor="w")

        c3 = self._card(right, self.t("game_f10_card")); c3.pack(fill="x", pady=(0, 10))
        self._hint(c3, self.t("game_f10_hint")).pack(anchor="w")
        self._hint(c3, self.t("game_other")).pack(anchor="w", pady=(8, 0))

    def _tab_saves(self, root):
        wrap = tk.Frame(root, bg=self.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        wrap.grid_columnconfigure(0, weight=3)
        wrap.grid_columnconfigure(1, weight=1)
        wrap.grid_rowconfigure(0, weight=1)
        c1 = self._card(wrap, self.t("saves_card")); c1.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        tk.Label(c1, text=self.t("saves_folder").format(path=str(self.paths["saves"])), bg=self.PANEL, fg=self.MUTED,
                 font=(self.FONT, 9), wraplength=540, justify="left").pack(anchor="w", pady=(0, 8))
        lf = tk.Frame(c1, bg=self.PANEL); lf.pack(fill="both", expand=True)
        sb = ttk.Scrollbar(lf, orient="vertical")
        self.save_list = tk.Listbox(lf, bg=self.FIELD, fg=self.FG, selectbackground=self.ACCENT, selectforeground="#ffffff",
                                    borderwidth=0, highlightthickness=1, highlightbackground=self.BORDER, font=("Consolas", 9),
                                    yscrollcommand=sb.set)
        sb.configure(command=self.save_list.yview)
        self.save_list.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self._refresh_saves()
        c2 = self._card(wrap, self.t("saves_backup")); c2.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        for txt, cmd in ((self.t("saves_backup"), self._save_backup), (self.t("saves_restore"), self._save_restore),
                         (self.t("saves_export"), self._save_export), (self.t("saves_import"), self._save_import),
                         (self.t("saves_open"), self._open_saves), (self.t("saves_refresh"), self._refresh_saves)):
            ttk.Button(c2, text=txt, command=cmd).pack(fill="x", pady=3)
        self._hint(wrap, self.t("saves_note"), 600).grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def _tab_watchdog(self, root):
        wrap = tk.Frame(root, bg=self.BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)
        c = self._card(wrap, self.t("wd_card")); c.pack(fill="x")
        ttk.Checkbutton(c, text=self.t("wd_enable"), variable=self.v_wd, command=self._update_wd_label).pack(anchor="w")
        r = tk.Frame(c, bg=self.PANEL); r.pack(anchor="w", pady=10)
        tk.Label(r, text=self.t("wd_after") + ":", bg=self.PANEL, fg=self.FG).pack(side="left")
        ttk.Spinbox(r, from_=1, to=240, textvariable=self.v_wdmin, width=6).pack(side="left", padx=(8, 0))
        self._hint(c, self.t("wd_explain")).pack(anchor="w", pady=(2, 10))
        self.lbl_wd_status = tk.Label(c, textvariable=self.wd_status_var, bg=self.PANEL, fg=self.ACCENT2,
                                      font=(self.FONT, 10, "bold"), justify="left", wraplength=800)
        self.lbl_wd_status.pack(anchor="w", pady=(0, 10))
        ttk.Button(c, text=self.t("wd_cancel"), style="Danger.TButton", command=self._cancel_shutdown).pack(anchor="w")
        self._hint(c, self.t("wd_restart")).pack(anchor="w", pady=(10, 0))

    def _refresh_saves(self):
        if not hasattr(self, "save_list"):
            return
        self.save_list.delete(0, "end")
        save_dir = self.paths["saves"]
        rows = save_summaries(save_dir)
        if rows:
            for name, desc in rows:
                self.save_list.insert("end", f"  {desc}   [{name}]")
        else:
            self.save_list.insert("end", "  " + self.t("saves_empty"))
        files = sorted(save_dir.glob("data0000_*.bin")) if save_dir.is_dir() else []
        if files:
            self.save_list.insert("end", "")
            for f in files:
                try:
                    mb = f.stat().st_size / (1024 * 1024)
                except OSError:
                    mb = 0.0
                self.save_list.insert("end", f"  {f.name}  —  {mb:.1f} MB")

    def _game_running(self):
        return bool(self.proc and self.proc.poll() is None)

    def _play(self):
        if self.task_proc:
            self.msg_var.set(self.t("starting_msg"))
            return
        if self._game_running():
            bring_to_front(self.proc.pid)
            self.msg_var.set(self.t("running_msg"))
            return
        self._collect_state()
        if self.state["native_res"]:
            self.state["render_scale"], _ = screen_scale()
            self.v_render.set(str(self.state["render_scale"]))
        self.msg_var.set(self.t("starting_msg"))
        try:
            self.proc, self.logf, _cmd = launch_game(self.paths, self.state, self.cfg)
        except Exception as e:
            self.proc = self.logf = None
            log(f"play falhou: {e}")
            messagebox.showerror(self.t("error"), str(e))
            return
        self.wd_fired = False
        self.no_window_since = None
        self.hung_since = None
        self.shutdown_until = None
        self.msg_var.set(self.t("status_running").format(pid=self.proc.pid))
        self._update_status()
        self._update_wd_label()

    def _run_task(self, kind, script, args, log_name):
        if not self.paths.get("nativ"):
            messagebox.showerror(self.t("error"), self.t("status_no_nativ"))
            return
        if self.task_proc:
            return
        cmd = python_command(self.paths.get("nativ"))
        if not cmd:
            messagebox.showerror(self.t("error"), self.t("status_no_python"))
            return
        log_path = DADOS_DIR / log_name
        logf = open(log_path, "wb")
        try:
            self.task_proc = subprocess.Popen(cmd + [str(script)] + args, cwd=str(PORT_DIR), stdout=logf,
                                              stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        except Exception as e:
            logf.close()
            messagebox.showerror(self.t("error"), str(e))
            return
        self.task_logf = logf
        self.task_kind = kind
        self.msg_var.set(self.t("preparing") if kind == "prepare" else self.t("importing_tex") if kind == "vita3k" else self.t("upscaling"))
        self._update_status()

    def _prepare(self):
        if self._game_running():
            messagebox.showinfo(self.t("info"), self.t("saves_running"))
            return
        da_bib = [] if dump_ao_lado() else args_da_biblioteca(self.paths)
        self._run_task("prepare", PORT_DIR / "preparar.py", ["--nativ", str(self.paths["nativ"])] + da_bib, "preparar_launcher.log")

    def _upscale(self):
        self._run_task("textures", PORT_DIR / "ampliar_texturas.py", ["--nativ", str(self.paths["nativ"])], "ampliar_launcher.log")

    def _import_tex_zip(self):
        if self._game_running():
            messagebox.showwarning(self.t("info"), self.t("tex_running")); return
        f = filedialog.askopenfilename(title=self.t("g_import_zip"), filetypes=[("ZIP", "*.zip"), (self.t("all_files"), "*.*")])
        if not f:
            return
        if not messagebox.askyesno(self.t("g_import_zip"), self.t("g_import_confirm")):
            return
        args = ["--origem", f, "--pasta", str(self.paths["textures"])]
        vdata = self.paths["app0"] / "Data"
        if vdata.is_dir():
            args += ["--vita-data", str(vdata)]
        self._run_task("vita3k", PORT_DIR / "vita3k_pack.py", args, "vita3k_launcher.log")

    def _open_textures(self):
        try:
            self.paths["textures"].mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.paths["textures"]))
        except Exception as e:
            messagebox.showerror(self.t("error"), str(e))

    def _open_saves(self):
        try:
            self.paths["saves"].mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.paths["saves"]))
        except Exception as e:
            messagebox.showerror(self.t("error"), str(e))

    def _save_backup(self):
        try:
            if not self.paths["saves"].is_dir() or not any(self.paths["saves"].iterdir()):
                raise RuntimeError(self.t("saves_empty"))
            dest = BACKUP_DIR / f"{TITLE_ID}_saves_{datetime.now():%Y%m%d-%H%M%S}.zip"
            zip_saves(self.paths["saves"], dest)
            messagebox.showinfo(self.t("ok"), f"{dest}")
        except Exception as e:
            messagebox.showerror(self.t("error"), str(e))

    def _restaura_zip_ui(self, title_key, msg_key):
        if self._game_running():
            messagebox.showwarning(self.t("info"), self.t("saves_running")); return
        f = filedialog.askopenfilename(title=self.t(title_key), filetypes=[("ZIP", "*.zip"), (self.t("all_files"), "*.*")])
        if not f:
            return
        tem_saves = self.paths["saves"].is_dir() and any(self.paths["saves"].iterdir())
        if tem_saves:
            r = messagebox.askyesnocancel(self.t(title_key), self.t(msg_key))
            if r is None:
                return
            mesclar = bool(r)
        else:
            mesclar = False
        try:
            n, _tr = restore_saves(self.paths["saves"], f, mesclar=mesclar)
            self._refresh_saves()
            messagebox.showinfo(self.t("ok"), self.t("files_count").format(n=n))
        except RuntimeError as e:
            msg = self.t("saves_encrypted") if str(e) == "save_criptografado" else str(e)
            messagebox.showerror(self.t("error"), msg)
        except Exception as e:
            messagebox.showerror(self.t("error"), str(e))

    def _save_restore(self):
        self._restaura_zip_ui("saves_restore", "saves_confirm_restore")

    def _save_export(self):
        if not self.paths["saves"].is_dir():
            messagebox.showwarning(self.t("info"), self.t("saves_empty")); return
        d = filedialog.askdirectory(title=self.t("saves_export"))
        if not d:
            return
        try:
            dest = export_saves(self.paths["saves"], d)
            messagebox.showinfo(self.t("ok"), str(dest))
        except Exception as e:
            messagebox.showerror(self.t("error"), str(e))

    def _save_import(self):
        self._restaura_zip_ui("saves_import", "saves_confirm_import")

    def _update_wd_label(self):
        if not hasattr(self, "wd_status_var"):
            return
        try:
            self._collect_state()
        except Exception:
            pass
        now = time.time()
        if self.shutdown_until:
            self.wd_status_var.set(self.t("wd_fired").format(s=max(0, int(round(self.shutdown_until - now)))))
        elif self.wd_fired:
            self.wd_status_var.set(self.t("wd_dry").format(s=0))
        elif not self.state["watchdog_enabled"]:
            self.wd_status_var.set(self.t("wd_off"))
        elif not self._game_running():
            self.wd_status_var.set(self.t("wd_waiting"))
        elif self.hung_since:
            self.wd_status_var.set(self.t("wd_hung").format(s=int(now - self.hung_since), m=self.state["watchdog_minutes"]))
        elif self.no_window_since:
            self.wd_status_var.set(self.t("wd_no_window").format(s=int(now - self.no_window_since), m=self.state["watchdog_minutes"]))
        else:
            self.wd_status_var.set(self.t("wd_ok"))

    def _watchdog_tick(self):
        if not self.state["watchdog_enabled"]:
            self.no_window_since = self.hung_since = None
            return
        if self.wd_fired or not self._game_running():
            return
        visible, hung = window_state(self.proc.pid)
        now = time.time()
        limit = max(0.05, float(self.state["watchdog_minutes"])) * 60.0
        if visible:
            self.no_window_since = None
        elif self.no_window_since is None:
            self.no_window_since = now
        if hung:
            if self.hung_since is None:
                self.hung_since = now
        else:
            self.hung_since = None
        if self.no_window_since and now - self.no_window_since >= limit:
            self._trigger_watchdog("no_window", now - self.no_window_since)
        elif self.hung_since and now - self.hung_since >= limit:
            self._trigger_watchdog("hung", now - self.hung_since)

    def _trigger_watchdog(self, reason, elapsed):
        self.wd_fired = True
        mins = self.state["watchdog_minutes"]
        if DRY_RUN or os.environ.get("DISGAEA3_WATCHDOG_NOOP") == "1":
            log(f"watchdog dry-run reason={reason} elapsed={elapsed:.1f}s limit={mins}min pid={self.proc.pid}")
            self.msg_var.set(self.t("wd_dry").format(s=int(elapsed)))
            self._update_wd_label()
            return
        comment = f"Disgaea 3 sem resposta por {mins} min. Desligamento em 60s. Cancele no launcher ou com shutdown /a."
        try:
            r = subprocess.run(["shutdown", "/s", "/t", "60", "/c", comment], capture_output=True, text=True, creationflags=NO_WINDOW)
            if r.returncode == 0:
                self.shutdown_until = time.time() + 60
                log(f"watchdog shutdown scheduled reason={reason} elapsed={elapsed:.1f}s limit={mins}min pid={self.proc.pid}")
                self.msg_var.set(self.t("wd_fired").format(s=60))
            else:
                log(f"watchdog shutdown falhou rc={r.returncode} {r.stderr.strip()}")
                self.msg_var.set(r.stderr.strip() or f"shutdown rc={r.returncode}")
        except Exception as e:
            log(f"watchdog shutdown erro: {e}")
            self.msg_var.set(str(e))
        self._update_wd_label()

    def _cancel_shutdown(self):
        if not self.shutdown_until and not self.wd_fired:
            self.msg_var.set(self.t("wd_off"))
            return
        if self.shutdown_until and not DRY_RUN and os.environ.get("DISGAEA3_WATCHDOG_NOOP") != "1":
            try:
                subprocess.run(["shutdown", "/a"], capture_output=True, text=True, creationflags=NO_WINDOW)
            except Exception as e:
                log(f"watchdog cancel erro: {e}")
        log("watchdog cancelado")
        self.shutdown_until = None
        self.wd_fired = False
        self.no_window_since = None
        self.hung_since = None
        self.msg_var.set(self.t("wd_waiting") if self.state["watchdog_enabled"] else self.t("wd_off"))
        self._update_wd_label()

    def _poll(self):
        try:
            if self.task_proc and self.task_proc.poll() is not None:
                rc, kind = self.task_proc.returncode, self.task_kind
                self.task_proc = None
                try:
                    self.task_logf.close()
                except Exception:
                    pass
                self.task_kind = None
                if kind == "prepare":
                    self.paths = resolve_paths()
                if rc == 0:
                    self.msg_var.set(self.t("task_prepare_done") if kind == "prepare" else self.t("task_vita3k_done") if kind == "vita3k" else self.t("task_textures_done"))
                else:
                    lname = "preparar_launcher.log" if kind == "prepare" else "vita3k_launcher.log" if kind == "vita3k" else "ampliar_launcher.log"
                    self.msg_var.set(self.t("task_failed").format(code=rc, log=str(DADOS_DIR / lname)))
                self._update_status()
                if hasattr(self, "lbl_sharpen"):
                    pass
            if self.proc and self.proc.poll() is not None:
                rc = self.proc.returncode
                try:
                    self.logf.close()
                except Exception:
                    pass
                self.proc = self.logf = None
                self.no_window_since = self.hung_since = None
                log(f"game exited rc={rc}")
                self.msg_var.set(self.t("game_exited").format(code=rc))
                self._sync_from_ini()
                self._update_status()
            if self._game_running():
                self._collect_state()
                self._watchdog_tick()
            self._update_wd_label()
        finally:
            self.after(1200, self._poll)

    def _on_close(self):
        if self.shutdown_until:
            if messagebox.askyesno(self.t("wd_cancel"), self.t("wd_fired").format(s=max(0, int(self.shutdown_until - time.time()))) + "\n\n" + self.t("confirm_cancel")):
                self._cancel_shutdown()
            else:
                return
        if self.task_proc:
            if messagebox.askyesno(self.t("info"), self.t("task_running_close")):
                try:
                    self.task_proc.terminate()
                except Exception:
                    pass
            else:
                return
        if self._game_running() and self.state.get("watchdog_enabled"):
            if not messagebox.askyesno(self.t("info"), self.t("wd_close_launcher")):
                return
        self.destroy()


def enable_dpi():
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def selftest():
    print("[selftest] iniciando")
    assert set(T_JA) == set(T), (sorted(set(T) - set(T_JA)), sorted(set(T_JA) - set(T)))
    for key, vals in T.items():
        assert any(vals) and isinstance(T_JA[key], str) and T_JA[key]
        ph = lambda x: sorted(re.findall(r"\{[a-z_]+\}", x))
        assert ph(T_JA[key]) == ph(vals[1]), ("placeholders", key, ph(T_JA[key]), ph(vals[1]))
    print(f"[selftest] idiomas {len(T)} chaves (PT-BR/EN/ES/JA) ok")
    td = Path(tempfile.mkdtemp(prefix="d3launcher_"))
    try:
        ini = td / "s.ini"
        write_ini(ini, {"a": "1", "b": "dois"})
        write_ini(ini, {"a": "2", "c": "3"})
        vals = read_ini(ini)
        assert vals == {"a": "2", "b": "dois", "c": "3"}, vals
        write_ini(ini, {"a": "4"}, tira=("b",))
        assert read_ini(ini) == {"a": "4", "c": "3"}
        for erro, quer in (("falta a atualizacao 1.01", "update"), ("x: PFS sem licenca", "game"), ("falha ao instalar o firmware", "firmware"), ("nao achei o dump", "game"), ("a etapa build falhou", None)):
            assert (recomplauncher.entrada_errada(erro, {}) or (None,))[0] == quer, erro
        andou, visto = recomplauncher.Andamento(), []
        for ln in ("Extraindo o jogo de x.iso: 9 arquivo(s)", "  extracao: 50% (1/2 MB)", "Copiando o jogo para x", "  andamento: 100%", "Pack instalado em x", "== analyze", "eboot: 9 functions, 1 imports",
                   "== recompile", "9 functions, 1 imports, 9 instructions, 0 unsupported -> x", "== build", "  clang game.c", "  andamento: 50%", "Extraindo de novo", "  andamento: 100%", "Pronto! Abra"):
            andou.linha(ln)
            visto.append((round(andou.n, 3), andou.etapa))
        assert visto == sorted(visto, key=lambda v: v[0]) and visto[1][1] == "extrair" and visto[11] == (0.76, "compilar") and visto[-1] == (0.98, "terminar"), visto
        andou = recomplauncher.Andamento("textures", 0.0, 1.0)
        andou.linha("  30/40")
        assert andou.n == 0.75
        assert MARCA_DO_JOGO in b"".join(f.read_bytes() for f in (PORT_DIR / "packs" / "PCSB00098").glob("*.c")) or not (PORT_DIR / "packs").is_dir()
        for conteudo, velho in ((b"x" * 99, True), (b"x" * 99 + MARCA_DO_JOGO + b"\0", False)):
            (td / "g.exe").write_bytes(conteudo)
            assert jogo_antigo({"exe": td / "g.exe"}) is velho
        rb = td / "bib"
        for f in ("app0/eboot.bin", "recomp/fs/x"):
            (rb / f).parent.mkdir(parents=True, exist_ok=True); (rb / f).write_bytes(b"x")
        religa_jogo({"base": rb, "recomp": rb / "recomp"})
        assert (rb / "recomp" / "fs" / "app0" / "eboot.bin").is_file() or (rb / "recomp" / "fs" / "app0.link").is_file()
        print("[selftest] ini ok")
        assert le_novidades() and set(le_novidades()[0]["notas"]) == {"pt-BR", "en", "es", "ja"}
        tr = le_trofeus(resolve_paths())
        print(f"[selftest] versao {versao_instalada()}, {len(tr)} trofeus, {sum(1 for x in tr if x['png'])} icones")
        sd = td / "savedata0"; sd.mkdir()
        (sd / "data0000_0.bin").write_bytes(b"abc" * 100)
        (sd / ".slot0").write_text("Ch.1 Teste  Play Time00:01:02", encoding="utf-8")
        z = zip_saves(sd, td / "b.zip")
        assert len(_read_save_zip(z)) == 2
        rows = save_summaries(sd)
        assert rows and "Ch.1" in rows[0][1], rows
        (sd / "data0000_0.bin").write_bytes(b"changed")
        restore_saves(sd, z)
        assert (sd / "data0000_0.bin").read_bytes() == b"abc" * 100
        imp = td / "import"; imp.mkdir()
        (imp / "data0000_0.bin").write_bytes(b"imported")
        (imp / ".slot0").write_bytes(b"slot")
        import_save_folder(sd, imp)
        assert (sd / "data0000_0.bin").read_bytes() == b"imported"
        ex = export_saves(sd, td / "export")
        assert (ex / "data0000_0.bin").read_bytes() == b"imported"
        pc, cel = (td / x / "fs" / "savedata0" for x in ("pc", "cel"))
        for d, t in ((cel, b"0 50\n5 70\n9 90\n"), (pc, b"0 60\n7 10\n")):
            d.mkdir(parents=True); (d / "data0001_0.bin").write_bytes(b"abc" * 9)
            _arq_trofeus(d).parent.mkdir(parents=True); _arq_trofeus(d).write_bytes(t)
        z = zip_saves(cel, td / "cel.zip")
        assert restore_saves(pc, z) == (2, 2) and _arq_trofeus(pc).read_bytes() == b"0 50\n5 70\n7 10\n9 90\n"
        assert restore_saves(pc, z) == (2, 0) and restore_saves(td / "novo" / "fs" / "savedata0", z) == (2, 3)
        with zipfile.ZipFile(td / "outra.zip", "w") as zz:
            zz.writestr("data0001_0.bin", b"abc"); zz.writestr("trofeus/NPWR99999_00/nativ_trophies.txt", "1 1\n")
        assert restore_saves(pc, td / "outra.zip") == (2, None) and len(_le_trofeus_txt(_arq_trofeus(pc).read_bytes())) == 4
        print("[selftest] saves ok")
        rc = td / "recomp"; rc.mkdir()
        (rc / "session.log").write_bytes(b"open C:\\Users\\Fulano de Tal\\x.dat\n" + b"a" * (_REPORT_HEAD + _REPORT_TAIL) + b"\nfim do log\n")
        write_ini(rc / "settings.ini", {"skip_movies": "0"})
        fake = dict(resolve_paths(), recomp=rc, session=rc / "session.log", prev=rc / "session.prev.log", settings=rc / "settings.ini", shared=rc / "nada.ini")
        rel, inc, aus = criar_relatorio(fake, load_config(), td / "rel")
        with zipfile.ZipFile(rel) as zr:
            assert zr.testzip() is None and set(zr.namelist()) == set(inc) and "session.prev.log" in aus
            s = zr.read("session.log").decode("utf-8")
            assert "Fulano" not in s and "<usuario>\\x.dat" in s and "bytes cortados" in s and s.endswith("fim do log\n")
            assert "skip_movies = False" in zr.read("info.txt").decode("utf-8")
        assert _oculta_usuario('"C:\\\\Users\\\\Ana\\\\y"') == '"C:\\\\Users\\\\<usuario>\\\\y"'
        tdir = rc / "fs" / "ux0" / "user" / "00" / "trophy" / "data" / "NPWR02979_00"; tdir.mkdir(parents=True)
        (tdir / "nativ_trophies.txt").write_bytes(b"0 63902000000000000\n5 63902000000000000\n")
        assert len(le_conquistas(fake)) == 2
        n, cop = redefinir_trofeus(fake, td / "tr")
        assert n == 2 and cop.read_bytes().startswith(b"0 6390") and not le_conquistas(fake) and redefinir_trofeus(fake, td / "tr") == (0, None)
        rif = lambda t: bytes(16) + f"EP0001-{t}_00-0000000000000000".encode().ljust(48, b"\0") + bytes(448)
        def zip_de(nome, *itens):
            with zipfile.ZipFile(td / nome, "w") as zz:
                for i in itens: zz.writestr(i, b"x")
            return td / nome
        (td / "work.bin").write_bytes(rif(TITLE_ID)); (td / "outra.bin").write_bytes(rif("PCSE00999")); (td / "us.bin").write_bytes(rif("PCSE00022")); (td / "lixo.bin").write_bytes(bytes(512))
        (td / "p.pkg").write_bytes(b"\x7fPKG" + bytes(200)); (td / "f.PUP").write_bytes(b"SCEUF" + bytes(11) + (0x03740011).to_bytes(4, "little") + bytes(99)); (td / "ps3.PUP").write_bytes(b"SCEUF" + bytes(99)); (td / "j.iso").write_bytes(bytes(32769) + b"CD001" + bytes(99))
        jz = zip_de("jogo.zip", "PCSB00098/Data/START.dat", "PCSB00098_patch/sce_module/libc.suprx")
        casos = {td / "work.bin": "licenca", td / "us.bin": "licenca", td / "outra.bin": "licenca_outra", td / "lixo.bin": "desconhecido", td / "p.pkg": "atualizacao", td / "f.PUP": "firmware", td / "ps3.PUP": "firmware_ps3",
                 td / "j.iso": "jogo", jz: "jogo", zip_de("u.zip", "PCSB00098_patch/sce_module/libc.suprx"): "atualizacao", zip_de("t.zip", "a/1.png"): "texturas",
                 zip_de("c.zip", "x.pkg", "work.bin"): "compactado"}
        for arq, quer in casos.items():
            assert tipo_instalacao(arq) == quer, (arq.name, tipo_instalacao(arq), quer)
        pl, pr = planeja_instalacao([jz, jz, td / "p.pkg", td / "work.bin", td / "f.PUP", td / "j.iso"])
        assert pr == [("repetido", "j.iso")] and args_instalacao(pl)[::2] == ["--dump", "--atualizacao", "--licenca", "--firmware"]
        (td / "preparar.log").write_text("ERRO: antigo\n", encoding="utf-8"); (td / "preparar_launcher.log").write_text("falhou agora\n\n", encoding="utf-8")
        assert erro_do_preparo(0, td) == "antigo" and erro_do_preparo(time.time() + 60, td) == "falhou agora"
        assert acha_firmware([td]) == td / "f.PUP"
        base = zip_de("base.zip", "Data/START.dat", "eboot.bin")
        assert falta_atualizacao(base) and not falta_atualizacao(jz) and not falta_atualizacao(td / "j.iso")
        pat = td / "vizinha" / "PCSB00098_patch"
        for f in ("sce_module/libc.suprx", "sce_module/libfios2.suprx", "sce_module/libult.suprx", "sce_sys/param.sfo"):
            (pat / f).parent.mkdir(parents=True, exist_ok=True); (pat / f).write_bytes(b"x")
        assert pasta_atualizacao(pat) is None
        (pat / "eboot.bin").write_bytes(b"x")
        assert pasta_atualizacao(pat) == pat == pasta_atualizacao(pat.parent) == acha_atualizacao([pat.parent])
        (pat / "sce_sys" / "param.sfo").write_bytes(b"\0PSF PCSB00098")
        assert pasta_atualizacao(pat, "PCSB00098") == pat and pasta_atualizacao(pat, "PCSE00022") is None
        with zipfile.ZipFile(td / "us.zip", "w") as zz:
            zz.writestr("app/PCSE00022/sce_sys/param.sfo", b"\0PSF PCSE00022")
        assert titulo_do_jogo(td / "us.zip") == "PCSE00022" and titulo_do_jogo(base) is None
        falso = zip_de("n.zip", "ProjectNativ/pipeline/vitarecomp.py"); soma = hashlib.sha256(falso.read_bytes()).hexdigest(); passos = []
        dn = baixa_zip(falso.as_uri(), soma, td, "Nativ-x", lambda *a: passos.append(a), lambda: False)
        assert (dn / "ProjectNativ" / "pipeline" / "vitarecomp.py").is_file() and {p[0] for p in passos} == {"baixar", "extrair"}
        for ruim, motivo, para in (("0" * 64, "hash", False), (soma, "cancelado", True)):
            try:
                baixa_zip(falso.as_uri(), ruim, td, "Nativ-y", lambda *a: None, lambda: para)
                assert False
            except ErroBaixar as e:
                assert str(e) == motivo
        assert not (td / "Nativ-y").exists() and not list(td.glob("_d3_*"))
        print("[selftest] trofeus e instalacao rapida ok")
        print(f"[selftest] relatorio ok, {len(placas_de_video())} placa(s) de video")
        if os.name == "nt":
            py_cmd = python_command()
            if py_cmd:
                p = subprocess.Popen(py_cmd + ["-c", "import time; time.sleep(8)"], creationflags=NO_WINDOW)
                try:
                    time.sleep(0.8)
                    visible, hung = window_state(p.pid)
                    print(f"[selftest] janela do processo sem janela: visible={visible} hung={hung}")
                    assert visible is False
                finally:
                    p.terminate(); p.wait(timeout=5)
            else:
                print("[selftest] python externo ausente; teste de janela pulado")
        paths = resolve_paths(); cfg = load_config(); st = load_state(paths, cfg)
        print("[selftest] nativ:", paths["nativ"])
        print("[selftest] library:", paths["lib"])
        print("[selftest] instalado:", is_installed(paths))
        if paths.get("nativ"):
            entry = resolve_entry(paths, cfg)
            env = game_env(paths, st, entry)
            print(f"[selftest] entry={entry} skip={env.get('RECOMP_SKIP_MOVIES')} modules={len(env.get('RECOMP_MODULES','').split(','))}")
        print("[selftest] OK")
    finally:
        shutil.rmtree(td, ignore_errors=True)


def cli_streams():
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        stream = open(DADOS_DIR / "launcher_cli.log", "w", encoding="utf-8")
    except OSError:
        return
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def main():
    args = sys.argv[1:]
    if any(a in args for a in ("--selftest", "--print-paths", "--launch", "--preparar", "--jogar")):
        cli_streams()
    if "--selftest" in args:
        selftest()
        return
    if "--preparar" in args:
        sys.exit(recomplauncher.preparar(sys.modules[__name__], args))
    if "--jogar" in args:
        sys.exit(recomplauncher.jogar(sys.modules[__name__]))
    cfg = load_config()
    escolhe_titulo(cfg)
    paths = resolve_paths()
    if "--print-paths" in args:
        print(json.dumps({k: (str(v) if v is not None else None) for k, v in paths.items()}, ensure_ascii=False, indent=2))
        return
    if "--launch" in args:
        if not is_installed(paths):
            print(json.dumps({"error": "instalacao_ausente"}), file=sys.stderr)
            sys.exit(2)
        state = load_state(paths, cfg)
        proc, logf, cmd = launch_game(paths, state, cfg)
        logf.close()
        print(json.dumps({"pid": proc.pid, "cmd": cmd, "skip_movies": state.get("skip_movies"),
                          "render_scale": state.get("render_scale")}, ensure_ascii=False))
        return
    if port_incompleto() and not args and (exe := port_ao_lado()):   # o .exe solto, com a pasta port ao lado: o certo e o de la
        log(f"launcher solto: abrindo {exe}")
        abre_port(exe)
        return
    enable_dpi()
    use_classic = "--classic" in args
    if not use_classic:
        try:
            import launcher_d2
            app = launcher_d2.LauncherD2(sys.modules[__name__])
            if "--dump-tabs" in args:
                out_dir = Path(args[args.index("--dump-tabs") + 1])
                out_dir.mkdir(parents=True, exist_ok=True)
                app.update_idletasks()
                for pg in ("home", "trophy", "news", "video", "ctrl", "saves", "extras"):
                    app.page = pg
                    im = app._render()
                    im.save(out_dir / f"{pg}.png")
                app.destroy()
                return
            app.mainloop()
            return
        except Exception as e:
            log(f"launcher_d2 fallback para classico: {e}")
    app = Launcher()
    app.mainloop()


if __name__ == "__main__":
    main()
