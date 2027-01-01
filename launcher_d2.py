#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Visual gotico Disgaea D2 / PS3 1.8.0 (obsidiana, prata, ouro e carmesim) para o launcher de Windows."""
from __future__ import annotations

import ctypes
import hashlib
import io
import os
import re
import struct
import subprocess
import time
import tkinter as tk
import unicodedata
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageTk


# ---------------------------------------------------------------------------
# Paletas (escuro = identico ao PS3 1.8.0 / Android 1.6.x; claro = prata neutro)
# ---------------------------------------------------------------------------

DARK = dict(
    name="escuro",
    base=(10, 12, 18),
    panel=(16, 20, 30, 218),
    panel_solid=(16, 20, 30, 240),
    row=(22, 26, 38, 224),
    row_hover=(36, 42, 58, 236),
    btn=(34, 38, 49, 235),
    btn_hover=(46, 52, 68, 245),
    border_top=(217, 166, 72, 215),
    border_bot=(200, 50, 70, 120),
    row_border=(72, 80, 98, 170),
    row_border_hover=(217, 166, 72, 215),
    crimson_top=(200, 50, 70, 245),
    crimson_bot=(124, 24, 40, 245),
    crimson_h_top=(224, 62, 84, 250),
    crimson_h_bot=(150, 30, 48, 250),
    crimson_edge_top=(240, 195, 94, 235),
    crimson_edge_bot=(200, 50, 70, 175),
    gold=(217, 166, 72),
    gold_hi=(240, 195, 94),
    fg=(242, 238, 228),
    soft=(181, 189, 203),
    dim=(126, 134, 150),
    cyan=(56, 189, 248),
    green=(74, 222, 128),
    bronze=(184, 105, 46),
    hex_bg="#0a0c12",
    hex_panel="#11141e",
    hex_fg="#f2eee4",
    hex_soft="#b5bdcb",
    hex_gold="#d9a648",
    hex_accent="#c83246",
    hex_border="#3e4554",
    trough=(12, 14, 22, 210),
    shade_home=110,
    shade_sub=195,
    diamond=(217, 166, 72, 230),
    badge_bg=(16, 20, 30, 220),
    on_crimson=(255, 252, 246),
)

LIGHT = dict(
    name="claro",
    base=(238, 240, 244),
    panel=(255, 255, 255, 228),
    panel_solid=(255, 255, 255, 244),
    row=(244, 246, 250, 236),
    row_hover=(231, 235, 243, 245),
    btn=(230, 234, 242, 240),
    btn_hover=(214, 220, 232, 248),
    border_top=(168, 120, 28, 210),
    border_bot=(176, 38, 56, 135),
    row_border=(180, 188, 202, 195),
    row_border_hover=(168, 120, 28, 215),
    crimson_top=(186, 40, 58, 245),
    crimson_bot=(132, 24, 38, 245),
    crimson_h_top=(208, 52, 72, 250),
    crimson_h_bot=(152, 30, 46, 250),
    crimson_edge_top=(232, 184, 78, 235),
    crimson_edge_bot=(176, 38, 56, 180),
    gold=(143, 101, 20),
    gold_hi=(168, 120, 28),
    fg=(22, 25, 34),
    soft=(78, 86, 102),
    dim=(124, 132, 148),
    cyan=(3, 105, 161),
    green=(22, 145, 74),
    bronze=(160, 88, 30),
    hex_bg="#eef0f4",
    hex_panel="#ffffff",
    hex_fg="#161922",
    hex_soft="#4e5666",
    hex_gold="#8f6514",
    hex_accent="#b02638",
    hex_border="#b4bcca",
    trough=(218, 222, 232, 220),
    shade_home=90,
    shade_sub=195,
    diamond=(168, 120, 28, 220),
    badge_bg=(255, 255, 255, 228),
    on_crimson=(255, 252, 246),
)

# ---------------------------------------------------------------------------
# Traducoes extras da nova interface (PT-BR, EN, ES, JA)
# ---------------------------------------------------------------------------

UI = {
    "nav_home":    ("Início", "Home", "Inicio", "ホーム"),
    "nav_tr":      ("Troféus", "Trophies", "Trofeos", "トロフィー"),
    "nav_news":    ("Novidades", "What's new", "Novedades", "更新情報"),
    "nav_video":   ("Vídeo", "Video", "Vídeo", "映像"),
    "nav_ctrl":    ("Controles", "Controls", "Controles", "操作"),
    "nav_saves":   ("Saves", "Saves", "Partidas", "セーブ"),
    "nav_extras":  ("Extras", "Extras", "Extras", "その他"),
    "light":       ("Claro", "Light", "Claro", "ライト"),
    "dark":        ("Escuro", "Dark", "Oscuro", "ダーク"),
    "play":        ("JOGAR", "PLAY", "JUGAR", "ゲーム開始"),
    "running":     ("JOGO ABERTO", "GAME RUNNING", "JUEGO ABIERTO", "起動中"),
    "prepare":     ("PREPARAR", "PREPARE", "PREPARAR", "準備"),
    "preparing":   ("PREPARANDO...", "PREPARING...", "PREPARANDO...", "準備中..."),
    "latest_save": ("Último save", "Latest save", "Última partida", "最新のセーブ"),
    "no_save":     ("Nenhum save ainda. Bom jogo!", "No saves yet. Have fun!", "Aún no hay partidas. ¡A jugar!", "セーブはまだありません。"),
    "trophies":    ("Troféus", "Trophies", "Trofeos", "トロフィー"),
    "to_plat":     ("% até a platina", "% to platinum", "% al platino", "% プラチナまで"),
    "see_news":    ("Veja o que mudou na {v}", "See what's new in {v}", "Ver novedades de {v}", "{v} の変更点"),
    "hint_foot":   ("No jogo, F10 ou Start+Select abre tudo.", "In game, F10 or Start+Select opens it all.",
                    "En el juego, F10 o Start+Select abre todo.", "ゲーム中はF10（またはStart+Select）で設定を開けます。"),
    "all":         ("Todos", "All", "Todos", "すべて"),
    "got":         ("Conquistados", "Earned", "Obtenidos", "獲得済み"),
    "missing":     ("Faltando", "Locked", "Faltan", "未獲得"),
    "locked":      ("Bloqueado", "Locked", "Bloqueado", "未獲得"),
    "no_tr":       ("Nenhum troféu encontrado (prepare o jogo primeiro).", "No trophies found (prepare the game first).",
                    "No se encontraron trofeos (prepara el juego primero).", "トロフィーが見つかりません。"),
    "cur_save":    ("Save atual", "Current save", "Partida actual", "現在のセーブ"),
    "backup_now":  ("Fazer backup agora", "Back up now", "Hacer copia ahora", "今すぐバックアップ"),
    "saves_dir":   ("Pasta dos saves", "Saves folder", "Carpeta de partidas", "セーブフォルダー"),
    "import_zip":  ("Importar (.zip)", "Import (.zip)", "Importar (.zip)", "インポート"),
    "export_zip":  ("Exportar (.zip)", "Export (.zip)", "Exportar (.zip)", "エクスポート"),
    "backups":     ("Backups", "Backups", "Copias", "バックアップ"),
    "backup_info": ("Uma cópia dos saves e dos troféus é feita antes de cada partida, quando algo mudou. As 20 últimas automáticas ficam guardadas.",
                    "A copy of your saves and trophies is made before every session when something changed. The newest 20 are kept.",
                    "Se hace una copia antes de cada sesión si algo cambió. Se guardan las 20 últimas automáticas.",
                    "変更があれば起動前に自動コピーします。最新20個を保存します。"),
    "restore":     ("Restaurar", "Restore", "Restaurar", "復元"),
    "preset":      ("Predefinição", "Preset", "Preajuste", "プリセット"),
    "p_light":     ("Leve", "Light", "Ligero", "軽い"),
    "p_rec":       ("Recomendado", "Recommended", "Recomendado", "おすすめ"),
    "p_max":       ("Máximo", "Maximum", "Máximo", "最高"),
    "p_custom":    ("Personalizado", "Custom", "Personalizado", "カスタム"),
    "game_lang":   ("Idioma do jogo", "Game language", "Idioma del juego", "ゲームの言語"),
    "display":     ("Tela cheia", "Fullscreen", "Pantalla completa", "フルスクリーン"),
    "on":          ("Ligado", "On", "Activado", "オン"),
    "off":         ("Desligado", "Off", "Desactivado", "オフ"),
    "native_res":  ("Acompanhar tela", "Match display", "Ajustar pantalla", "画面に合わせる"),
    "int_res":     ("Resolução interna", "Internal resolution", "Resolución interna", "内部解像度"),
    "aspect":      ("Formato da tela", "Screen shape", "Formato de pantalla", "画面の比率"),
    "hud":         ("Posição do HUD", "HUD layout", "Posición del HUD", "HUD配置"),
    "fit":         ("Ajuste da imagem", "Picture fit", "Ajuste de imagen", "映像フィット"),
    "fps":         ("Taxa de quadros", "Frame rate", "Fotogramas", "フレームレート"),
    "fps_60":      ("60 FPS", "60 FPS", "60 FPS", "60 FPS"),
    "fps_mon":     ("Do monitor", "Match monitor", "Del monitor", "モニター同期"),
    "tex_mode":    ("Personagens e texturas", "Sprites and textures", "Personajes y texturas", "キャラとテクスチャ"),
    "tm_hd":       ("HD", "HD", "HD", "HD"),
    "tm_pp":       ("Pixel perfeito", "Pixel perfect", "Píxel perfecto", "ドット表示"),
    "tm_orig":     ("Original Vita", "Original Vita", "Original Vita", "Vitaオリジナル"),
    "fsr":         ("FSR 3.1 (ampliação)", "FSR 3.1 (upscaler)", "FSR 3.1 (escalado)", "FSR 3.1"),
    "fullres":     ("Render full-res", "Full-res rendering", "Render full-res", "フル解像度描画"),
    "framegen":    ("Quadros extras (fluidez)", "Extra frames (smooth)", "Fotogramas extra", "フレーム補間"),
    "dump":        ("Extrair texturas (dump)", "Dump textures", "Volcar texturas", "テクスチャ保存"),
    "sharpen":     ("Nitidez", "Sharpness", "Nitidez", "シャープネス"),
    "apply_res":   ("Aplicar resolução do monitor", "Use monitor resolution", "Usar resolución del monitor", "モニター解像度を適用"),
    "upscale":     ("Ampliar texturas (IA)", "Upscale textures (AI)", "Ampliar texturas (IA)", "AI高解像度化"),
    "pack_zip":    ("Importar pack HD (.zip)", "Import HD pack (.zip)", "Importar pack HD (.zip)", "HDパック(.zip)"),
    "open_tex":    ("Pasta de texturas", "Textures folder", "Carpeta de texturas", "テクスチャフォルダー"),
    "skip_intro":  ("Pular abertura", "Skip intro movies", "Saltar intro", "OPスキップ"),
    "ctrl_head":   ("No controle, tudo já funciona. No teclado, o padrão é este; para trocar, use Opções > Teclas, no jogo.",
                    "Controllers work automatically. These are the default keys; change them in Options > Keys, in the game.",
                    "El mando funciona sin configurar. Estas son las teclas por defecto; se cambian en Options > Keys, en el juego.",
                    "コントローラーは設定不要です。以下は初期設定のキーで、ゲーム内の Options > Keys で変更できます。"),
    "ex_prep":     ("Preparar / Recompilar", "Prepare / Rebuild", "Preparar / Recompilar", "準備 / 再構築"),
    "ex_prep_d":   ("Monta ou atualiza o jogo a partir do dump Vita", "Builds or updates the game from your Vita dump",
                    "Monta o actualiza el juego desde tu dump", "Vitaダンプからゲームを構築"),
    "ex_short":    ("Atalho na área de trabalho", "Desktop shortcut", "Acceso directo", "デスクトップに作成"),
    "ex_short_d":  ("Cria um atalho para este launcher", "Creates a shortcut to this launcher",
                    "Crea un acceso directo a este launcher", "ランチャーのショートカットを作成"),
    "ex_short_ok": ("Atalho criado na área de trabalho.", "Shortcut created on the Desktop.",
                    "Acceso directo creado en el escritorio.", "デスクトップに作成しました。"),
    "ex_saves_d":  ("Abre a pasta dos saves no Explorador", "Opens the saves in Explorer",
                    "Abre la carpeta de partidas", "セーブフォルダーを開く"),
    "ex_tex_d":    ("Abre a pasta de texturas HD / Vita3K", "Opens the HD / Vita3K textures folder",
                    "Abre la carpeta de texturas HD", "テクスチャフォルダーを開く"),
    "ex_pack_d":   ("Importa vita3k_pack.zip ou pixel_perfeito_pack.zip", "Imports vita3k_pack.zip or pixel_perfeito_pack.zip",
                    "Importa packs HD o píxel perfecto", "HDパックをインポート"),
    "ex_cache":    ("Limpar cache de vídeo", "Clear video cache", "Vaciar caché de vídeo", "映像キャッシュ消去"),
    "ex_cache_d":  ("Resolve imagem estranha após trocar placa/driver", "Fixes odd visuals after GPU or driver updates",
                    "Arregla fallos tras cambiar GPU o driver", "GPU変更後の表示乱れを解消"),
    "ex_cache_ok": ("Cache de vídeo limpo.", "Video cache cleared.", "Caché de vídeo vaciada.", "キャッシュを消去しました。"),
    "ex_logs":     ("Criar relatório (logs)", "Create report (logs)", "Crear informe (registros)", "レポート作成 (ログ)"),
    "ex_logs_d":   ("Junta logs, opções e placa de vídeo em um ZIP", "Packs logs, settings and GPU info into a ZIP",
                    "Reúne registros, opciones y GPU en un ZIP", "ログ・設定・GPU情報をZIPに保存"),
    "ex_logs_ok":  ("Relatório criado:\n{p}\n\nEnvie esse ZIP junto com a descrição do problema. Nada foi enviado automaticamente.",
                    "Report created:\n{p}\n\nSend this ZIP along with a description of the problem. Nothing was sent automatically.",
                    "Informe creado:\n{p}\n\nEnvía este ZIP junto con la descripción del problema. No se ha enviado nada automáticamente.",
                    "レポートを作成しました:\n{p}\n\n問題の説明と一緒にこのZIPを送ってください。自動送信はされていません。"),
    "ex_logs_no":  ("Aviso: o session.log não foi encontrado. Abra o jogo pelo launcher, repita o problema e crie o relatório de novo.",
                    "Warning: session.log was not found. Start the game from the launcher, reproduce the problem and create the report again.",
                    "Aviso: no se encontró session.log. Abre el juego desde el launcher, repite el problema y crea el informe de nuevo.",
                    "警告: session.log が見つかりません。ランチャーからゲームを起動して問題を再現し、もう一度レポートを作成してください。"),
    "ex_quick":    ("Instalação rápida", "Quick install", "Instalación rápida", "クイックインストール"),
    "ex_quick_d":  ("Escolha ISO, ZIP, VPK, PKG, work.bin e PUP de uma vez", "Pick ISO, ZIP, VPK, PKG, work.bin and PUP at once",
                    "Elige ISO, ZIP, VPK, PKG, work.bin y PUP a la vez", "ISO・ZIP・VPK・PKG・work.bin・PUPをまとめて選択"),
    "qi_types":    ("Arquivos do jogo", "Game files", "Archivos del juego", "ゲームファイル"),
    "qi_jogo":     ("Jogo", "Game", "Juego", "ゲーム本体"),
    "qi_atualizacao": ("Atualização 1.01", "1.01 update", "Actualización 1.01", "アップデート 1.01"),
    "qi_licenca":  ("Licença", "License", "Licencia", "ライセンス"),
    "qi_firmware": ("Firmware", "Firmware", "Firmware", "ファームウェア"),
    "qi_nogame":   ("Nenhum arquivo do jogo foi escolhido. Vou procurar o dump ao lado da pasta port.",
                    "No game file was picked. The launcher will look for the dump next to the port folder.",
                    "No elegiste ningún archivo del juego. Se buscará el dump junto a la carpeta port.",
                    "ゲーム本体が選択されていません。port フォルダーの隣からダンプを探します。"),
    "qi_go":       ("Instalar agora? Pode levar vários minutos. Os arquivos originais não são alterados.",
                    "Install now? This can take several minutes. The original files are not changed.",
                    "¿Instalar ahora? Puede tardar varios minutos. Los archivos originales no se modifican.",
                    "今すぐインストールしますか？数分かかることがあります。元のファイルは変更されません。"),
    "qi_nativ":    ("Também vou baixar o Project Nativ {v} ({mb} MB, do GitHub oficial) para:\n{p}\nEle ocupa cerca de 1 GB.",
                    "Project Nativ {v} ({mb} MB, from the official GitHub) will also be downloaded to:\n{p}\nIt takes about 1 GB.",
                    "También se descargará Project Nativ {v} ({mb} MB, del GitHub oficial) en:\n{p}\nOcupa cerca de 1 GB.",
                    "Project Nativ {v} ({mb} MB、公式 GitHub) もダウンロードします。保存先:\n{p}\n約 1 GB 使用します。"),
    "qi_nativ_q":  ("Baixar agora?", "Download now?", "¿Descargar ahora?", "今すぐダウンロードしますか？"),
    "qi_up":       ("O jogo escolhido não traz a atualização 1.01, e o port precisa dela.\n\nSim: escolher a pasta da atualização (PCSB00098_patch / PCSE00022_patch)\n"
                    "Não: escolher um arquivo (.pkg, .zip ou .vpk)",
                    "The game you picked doesn't include the 1.01 update, and the port needs it.\n\nYes: choose the update folder (PCSB00098_patch / PCSE00022_patch)\n"
                    "No: choose a file (.pkg, .zip or .vpk)",
                    "El juego elegido no incluye la actualización 1.01, y el port la necesita.\n\nSí: elegir la carpeta de la actualización (PCSB00098_patch / PCSE00022_patch)\n"
                    "No: elegir un archivo (.pkg, .zip o .vpk)",
                    "選択したゲームにはアップデート 1.01 が含まれていません。移植版にはこれが必要です。\n\nはい: アップデートのフォルダー (PCSB00098_patch / PCSE00022_patch) を選ぶ\n"
                    "いいえ: ファイル (.pkg・.zip・.vpk) を選ぶ"),
    "qi_up_bad":   ("Isto não é a atualização 1.01 completa do Disgaea 3 (PCSB00098 / PCSE00022):\n{p}", "This is not the complete Disgaea 3 (PCSB00098 / PCSE00022) 1.01 update:\n{p}",
                    "Esto no es la actualización 1.01 completa de Disgaea 3 (PCSB00098 / PCSE00022):\n{p}", "Disgaea 3 (PCSB00098 / PCSE00022) の完全なアップデート 1.01 ではありません:\n{p}"),
    "qi_lic":      ("Esta atualização .pkg é criptografada e só abre com a licença do seu próprio jogo (work.bin ou .rif, feita no seu PS Vita).\n\n"
                    "Sim: escolher a licença\nNão: usar a atualização já descriptografada (pasta PCSB00098_patch / PCSE00022_patch)",
                    "This .pkg update is encrypted and only opens with your own game's license (work.bin or .rif, made on your PS Vita).\n\n"
                    "Yes: choose the license\nNo: use an already decrypted update (PCSB00098_patch / PCSE00022_patch folder)",
                    "Esta actualización .pkg está cifrada y solo se abre con la licencia de tu propio juego (work.bin o .rif, creada en tu PS Vita).\n\n"
                    "Sí: elegir la licencia\nNo: usar la actualización ya descifrada (carpeta PCSB00098_patch / PCSE00022_patch)",
                    "この .pkg アップデートは暗号化されており、お持ちのゲームのライセンス (PS Vita で作成した work.bin または .rif) が必要です。\n\n"
                    "はい: ライセンスを選ぶ\nいいえ: 復号済みのアップデート (PCSB00098_patch / PCSE00022_patch フォルダー) を使う"),
    "qi_lic_bad":  ("Este arquivo não é uma licença do Disgaea 3 (PCSB00098 / PCSE00022):\n{p}", "This file is not a Disgaea 3 (PCSB00098 / PCSE00022) license:\n{p}",
                    "Este archivo no es una licencia de Disgaea 3 (PCSB00098 / PCSE00022):\n{p}", "Disgaea 3 (PCSB00098 / PCSE00022) のライセンスではありません:\n{p}"),
    "qi_fw":       ("Falta o firmware do PS Vita (PSVUPDAT.PUP). Ele é da Sony e só precisa ser baixado uma vez.\n\nAbrir a página oficial da PlayStation agora? "
                    "Depois de baixar, clique de novo em Instalação rápida e escolha os mesmos arquivos: o launcher acha o firmware na pasta Downloads.",
                    "The PS Vita firmware (PSVUPDAT.PUP) is missing. It comes from Sony and only needs to be downloaded once.\n\nOpen the official PlayStation page now? "
                    "After downloading it, click Quick install again and pick the same files: the launcher finds the firmware in your Downloads folder.",
                    "Falta el firmware de PS Vita (PSVUPDAT.PUP). Es de Sony y solo hay que descargarlo una vez.\n\n¿Abrir ahora la página oficial de PlayStation? "
                    "Después de descargarlo, pulsa otra vez Instalación rápida y elige los mismos archivos: el launcher encuentra el firmware en Descargas.",
                    "PS Vita のファームウェア (PSVUPDAT.PUP) がありません。ソニーが配布しており、ダウンロードは一度だけで済みます。\n\nPlayStation 公式ページを開きますか？"
                    "ダウンロード後、もう一度クイックインストールで同じファイルを選んでください。ダウンロードフォルダーから自動で見つけます。"),
    "qi_port":     ("Só o launcher foi baixado; faltam os outros arquivos do port. Baixar o port {v} completo (cerca de 75 MB) para esta pasta e abrir por ele?\n{p}",
                    "Only the launcher was downloaded; the other port files are missing. Download the full {v} port (about 75 MB) to this folder and open it from there?\n{p}",
                    "Solo se descargó el launcher; faltan los demás archivos del port. ¿Descargar el port {v} completo (unos 75 MB) en esta carpeta y abrirlo desde allí?\n{p}",
                    "ランチャーのみで、移植版の他のファイルがありません。{v} の完全版 (約 75 MB) をこのフォルダーにダウンロードして開きますか？\n{p}"),
    "dl_baixar":   ("Baixando: {pct}% ({a} de {b} MB)", "Downloading: {pct}% ({a} of {b} MB)", "Descargando: {pct}% ({a} de {b} MB)", "ダウンロード中: {pct}% ({a} / {b} MB)"),
    "dl_extrair":  ("Extraindo: {pct}%", "Extracting: {pct}%", "Extrayendo: {pct}%", "展開中: {pct}%"),
    "pr_ler":       ("Lendo os seus arquivos", "Reading your files", "Leyendo tus archivos", "ファイルを読込中"),
    "pr_extrair":   ("Extraindo a sua cópia", "Unpacking your copy", "Extrayendo tu copia", "コピーを展開中"),
    "pr_conferir":  ("Atualização 1.01 conferida", "Update 1.01 checked", "Actualización 1.01 comprobada", "更新 1.01 を確認しました"),
    "pr_copiar":    ("Copiando os arquivos do jogo", "Copying the game's files", "Copiando los archivos del juego", "ゲームのファイルをコピー中"),
    "pr_importar":  ("Lendo o programa do jogo", "Reading the game's program", "Leyendo el programa del juego", "ゲーム本体を読込中"),
    "pr_atualizar": ("Atualizando o jogo", "Updating the game", "Actualizando el juego", "ゲームを更新中"),
    "pr_traducao":  ("Gerando a tradução", "Building the translation", "Generando la traducción", "翻訳を作成中"),
    "pr_texturas":  ("Instalando as texturas", "Installing the textures", "Instalando las texturas", "テクスチャを導入中"),
    "pr_firmware":  ("Lendo o firmware", "Reading the firmware", "Leyendo el firmware", "ファームウェアを読込中"),
    "pr_analisar":  ("Analisando o código do jogo", "Analyzing the game's code", "Analizando el código del juego", "ゲームのコードを解析中"),
    "pr_recompilar":("Recompilando o código do jogo", "Recompiling the game's code", "Recompilando el código del juego", "ゲームのコードを変換中"),
    "pr_compilar":  ("Compilando (etapa mais longa)", "Compiling (the longest step)", "Compilando (la etapa más larga)", "コンパイル中（最も長い工程）"),
    "pr_terminar":  ("Terminando", "Finishing", "Terminando", "仕上げ中"),
    "dl_btn":      ("BAIXANDO", "DOWNLOADING", "DESCARGANDO", "ダウンロード中"),
    "dl_parar":    ("Há um download em andamento. Cancelar?", "A download is in progress. Cancel it?", "Hay una descarga en curso. ¿Cancelarla?", "ダウンロード中です。中止しますか？"),
    "dl_e_espaco": ("Falta espaço no disco. Libere pelo menos 1,5 GB e tente de novo.", "Not enough disk space. Free at least 1.5 GB and try again.",
                    "Falta espacio en el disco. Libera al menos 1,5 GB e inténtalo de nuevo.", "ディスクの空き容量が不足しています。1.5 GB 以上空けてから再試行してください。"),
    "dl_e_hash":   ("O arquivo baixado não confere com o original e foi apagado. Tente de novo.", "The downloaded file doesn't match the original and was deleted. Try again.",
                    "El archivo descargado no coincide con el original y se eliminó. Inténtalo de nuevo.", "ダウンロードしたファイルが元のファイルと一致しないため削除しました。再試行してください。"),
    "dl_e_caminho": ("O caminho da pasta é longo demais para o Windows. Mova a pasta port para um lugar mais curto, como C:\\Disgaea3, e tente de novo.",
                    "The folder path is too long for Windows. Move the port folder somewhere shorter, such as C:\\Disgaea3, and try again.",
                    "La ruta de la carpeta es demasiado larga para Windows. Mueve la carpeta port a un lugar más corto, como C:\\Disgaea3, e inténtalo de nuevo.",
                    "フォルダーのパスが長すぎます。port フォルダーを C:\\Disgaea3 などの短い場所に移して再試行してください。"),
    "dl_e_rede":   ("Não consegui baixar. Confira a internet e tente de novo.", "The download failed. Check your connection and try again.",
                    "No se pudo descargar. Revisa la conexión e inténtalo de nuevo.", "ダウンロードできませんでした。接続を確認して再試行してください。"),
    "dl_e_versao": ("O port completo desta versão ainda não está disponível para baixar. Extraia o ZIP inteiro (Disgaea3-Port-Windows) e abra o launcher de dentro da pasta port.",
                    "The full port for this version isn't available for download yet. Extract the whole ZIP (Disgaea3-Port-Windows) and open the launcher from inside the port folder.",
                    "El port completo de esta versión aún no está disponible para descargar. Extrae el ZIP entero (Disgaea3-Port-Windows) y abre el launcher desde la carpeta port.",
                    "このバージョンの完全版はまだダウンロードできません。ZIP (Disgaea3-Port-Windows) をすべて展開し、port フォルダー内のランチャーを開いてください。"),
    "antigo_q":    ("Este jogo foi montado por uma versão anterior do port e está sem as correções mais novas. Sem elas, a versão americana trava depois de uns 54 minutos.\n\n"
                    "Montar de novo agora? Pode demorar. Os saves ficam.\n\nNão: jogar assim mesmo.",
                    "This game was built by an older version of the port and is missing the latest fixes. Without them, the American version freezes after about 54 minutes.\n\n"
                    "Rebuild it now? This can take a while. Your saves are kept.\n\nNo: play it as it is.",
                    "Este juego se preparó con una versión anterior del port y le faltan las últimas correcciones. Sin ellas, la versión americana se congela tras unos 54 minutos.\n\n"
                    "¿Prepararlo de nuevo ahora? Puede tardar. Las partidas guardadas se conservan.\n\nNo: jugar así.",
                    "このゲームは古いバージョンの port で準備されたため、最新の修正が入っていません。そのままだと、北米版は約54分で止まります。\n\n"
                    "今すぐ準備し直しますか？時間がかかることがあります。セーブはそのまま残ります。\n\nいいえ: このままプレイします。"),
    "dl_e_recomplauncher": ("Falta uma parte do port. Reinstale o jogo no RecompLauncher.", "Part of the port is missing. Reinstall the game in RecompLauncher.",
                    "Falta una parte del port. Reinstala el juego en RecompLauncher.", "ポートの一部が見つかりません。RecompLauncher でゲームを再インストールしてください。"),
    "news_rl":     ("Versão {cur}. O RecompLauncher cuida das atualizações.", "Version {cur}. RecompLauncher keeps this up to date.",
                    "Versión {cur}. RecompLauncher se encarga de las actualizaciones.", "バージョン {cur}。更新は RecompLauncher が行います。"),
    "dl_e_cancelado": ("Download cancelado.", "Download canceled.", "Descarga cancelada.", "ダウンロードを中止しました。"),
    "qi_b_firmware_ps3": ("é o firmware do PS3; o port precisa do PSVUPDAT.PUP do PS Vita", "is the PS3 firmware; the port needs the PS Vita's PSVUPDAT.PUP",
                    "es el firmware de PS3; el port necesita el PSVUPDAT.PUP de PS Vita", "PS3 のファームウェアです。PS Vita の PSVUPDAT.PUP が必要です"),
    "qi_bad":      ("Estes arquivos não servem:", "These files can't be used:", "Estos archivos no sirven:", "使用できないファイル:"),
    "qi_b_desconhecido": ("não reconhecido ou danificado", "not recognized or damaged", "no reconocido o dañado", "認識できないか破損しています"),
    "qi_b_repetido": ("já há outro arquivo do mesmo tipo; escolha só um", "there is already a file of this type; pick only one",
                    "ya hay otro archivo del mismo tipo; elige solo uno", "同じ種類のファイルが重複しています。1つだけ選んでください"),
    "qi_b_compactado": ("extraia primeiro e escolha os arquivos de dentro", "extract it first and pick the files inside",
                    "extráelo primero y elige los archivos de dentro", "先に展開して中のファイルを選んでください"),
    "qi_b_texturas": ("é um pack de texturas: use Importar pack", "is a texture pack: use Import pack",
                    "es un pack de texturas: usa Importar pack", "テクスチャパックです。パックのインポートを使ってください"),
    "qi_b_licenca_outra": ("a licença é de outro jogo, não do PCSB00098 / PCSE00022", "the license is for another game, not PCSB00098 / PCSE00022",
                    "la licencia es de otro juego, no de PCSB00098 / PCSE00022", "PCSB00098 / PCSE00022 ではなく別のゲームのライセンスです"),
    "tr_mais":     ("Troféus que vieram no backup: {n}.", "Trophies added from the backup: {n}.", "Trofeos añadidos desde la copia: {n}.", "バックアップから追加されたトロフィー: {n} 個"),
    "tr_outra":    ("Os troféus deste backup são da outra versão do jogo (europeia ou americana) e não foram importados.",
                    "The trophies in this backup are from the other version of the game (European or American) and were not imported.",
                    "Los trofeos de esta copia son de la otra versión del juego (europea o americana) y no se importaron.",
                    "このバックアップのトロフィーは、もう一方の版（欧州版または北米版）のものなので、読み込まれませんでした。"),
    "tr_reset":    ("Redefinir troféus", "Reset trophies", "Restablecer trofeos", "トロフィーをリセット"),
    "tr_reset_d":  ("Volta todos para bloqueado, com backup", "Locks them all again, with a backup",
                    "Los bloquea todos de nuevo, con copia", "すべて未獲得に戻す（バックアップあり）"),
    "tr_reset_q":  ("Redefinir os {n} troféus conquistados neste PC?\n\nUma cópia é guardada antes. Os saves não mudam, então o jogo pode devolver alguns troféus "
                    "ao carregar um save avançado. As conquistas já registradas no RecompLauncher não são apagadas.",
                    "Reset the {n} trophies unlocked on this PC?\n\nA copy is kept first. Your saves don't change, so the game may give some trophies back "
                    "when you load an advanced save. Achievements already recorded in RecompLauncher are not removed.",
                    "¿Restablecer los {n} trofeos conseguidos en este PC?\n\nAntes se guarda una copia. Las partidas no cambian, así que el juego puede devolver algunos trofeos "
                    "al cargar una partida avanzada. Los logros ya registrados en RecompLauncher no se borran.",
                    "このPCで獲得した {n} 個のトロフィーをリセットしますか？\n\n先にコピーを保存します。セーブデータは変わらないため、進んだセーブを読み込むと一部のトロフィーが再び"
                    "獲得されることがあります。RecompLauncher に記録済みの実績は削除されません。"),
    "tr_reset_no": ("Nenhum troféu conquistado para redefinir.", "There are no unlocked trophies to reset.",
                    "No hay trofeos conseguidos para restablecer.", "リセットできる獲得済みトロフィーはありません。"),
    "tr_reset_ok": ("{n} troféus redefinidos. Cópia guardada em:\n{p}", "{n} trophies reset. Copy kept at:\n{p}",
                    "{n} trofeos restablecidos. Copia guardada en:\n{p}", "{n} 個のトロフィーをリセットしました。コピーの保存先:\n{p}"),
    "tr_reset_run": ("Feche o jogo antes de redefinir os troféus.", "Close the game before resetting the trophies.",
                    "Cierra el juego antes de restablecer los trofeos.", "トロフィーをリセットする前にゲームを終了してください。"),
    "ex_readme":   ("Leia-me", "Read me", "Léeme", "説明書"),
    "ex_readme_d": ("Novidades e instruções desta versão", "Guide and details for this release",
                    "Guía e instrucciones de esta versión", "このバージョンの説明"),
    "install":     ("Instalação", "Installation", "Instalación", "インストール状況"),
    "chk_game":    ("Jogo", "Game", "Juego", "ゲーム本体"),
    "chk_tr":      ("Tradução PT-BR", "PT-BR translation", "Traducción PT-BR", "PT-BR翻訳"),
    "chk_hd":      ("Texturas HD", "HD textures", "Texturas HD", "HDテクスチャ"),
    "chk_pp":      ("Pixel perfeito", "Pixel perfect", "Píxel perfecto", "ドット表示"),
    "chk_tro":     ("Troféus", "Trophies", "Trofeos", "トロフィー"),
    "wd_short":    ("Watchdog de travamento", "Freeze watchdog", "Watchdog", "フリーズ監視"),
    "wd_cancel":   ("Cancelar desligamento", "Cancel shutdown", "Cancelar apagado", "シャットダウン中止"),
    "check_upd":   ("Procurar atualizações", "Check for updates", "Buscar actualizaciones", "更新を確認"),
    "download":    ("Baixar", "Download", "Descargar", "ダウンロード"),
    "auto_upd":    ("Avisar ao abrir quando houver versão nova", "Notify on startup when a new version is out",
                    "Avisar al abrir si hay nueva versión", "起動時に更新を通知"),
    "slots_cur":   ("Slots atuais", "Current slots", "Ranuras actuales", "現在のスロット"),
    "no_backups":  ("Nenhum backup em ZIP ainda.", "No ZIP backups yet.", "Aún no hay copias ZIP.", "バックアップはまだありません。"),
    "slot_lbl":    ("Slot", "Slot", "Ranura", "スロット"),
    "restore_ok":  ("Backup restaurado.", "Backup restored.", "Copia restaurada.", "復元しました。"),
    "chars":       ("personagens", "characters", "personajes", "人"),
    "min":         ("min", "min", "min", "分"),
}

LANG_IDX = {"pt-BR": 0, "en": 1, "es": 2, "ja": 3}

# Padroes de teclado do Nativ (runtime/ui/window.c, kb_binds, e os atalhos F1, F2 e F10). Rotulo e tecla na ordem de LANG_IDX.
KEY_ROWS = [
    (("Andar / cursor", "Move / cursor", "Mover / cursor", "移動 / カーソル"), "W A S D"),
    (("Direcional", "D-Pad", "Cruceta", "方向キー"), "↑ ↓ ← →"),
    (("Confirmar", "Confirm", "Confirmar", "決定"), ("Espaço", "Space", "Espacio", "Space")),
    (("Voltar", "Back", "Volver", "戻る"), "C"),
    (("Quadrado", "Square", "Cuadrado", "□ボタン"), "F"),
    (("Menu (Triângulo)", "Menu (Triangle)", "Menú (Triángulo)", "メニュー (△)"), "E"),
    (("L / R", "L / R", "L / R", "L / R"), "Q / R"),
    (("Start", "Start", "Start", "START"), "Enter"),
    (("Select", "Select", "Select", "SELECT"), "Tab"),
    (("Menu do port", "Port menu", "Menú del port", "移植版メニュー"), "F10"),
    (("Contador de FPS", "FPS counter", "Contador de FPS", "FPS表示"), "F1"),
    (("Resolução interna", "Internal resolution", "Resolución interna", "内部解像度"), "F2"),
]

# ---------------------------------------------------------------------------
# Fontes e utilitarios de desenho (Pillow 2x supersampled)
# ---------------------------------------------------------------------------

_FONT_CACHE: dict[tuple[int, bool, bool], ImageFont.FreeTypeFont] = {}


def _font(px: int, bold: bool = False, ja: bool = False) -> ImageFont.FreeTypeFont:
    key = (px, bold, ja)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    windir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    if ja:
        cands = ("YuGothB.ttc", "YuGothM.ttc", "meiryob.ttc", "meiryo.ttc", "msgothic.ttc") if bold else ("YuGothM.ttc", "YuGothR.ttc", "meiryo.ttc", "msgothic.ttc")
    else:
        cands = ("segoeuib.ttf", "arialbd.ttf", "calibrib.ttf") if bold else ("segoeui.ttf", "arial.ttf", "calibri.ttf")
    for name in cands:
        p = windir / name
        if p.is_file():
            try:
                f = ImageFont.truetype(str(p), px)
                _FONT_CACHE[key] = f
                return f
            except OSError:
                pass
    f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _rgba(c: tuple) -> tuple[int, int, int, int]:
    return (c[0], c[1], c[2], c[3] if len(c) > 3 else 255)


def _vgrad(w: int, h: int, top: tuple, bot: tuple) -> Image.Image:
    top, bot = _rgba(top), _rgba(bot)
    col = Image.new("RGBA", (1, max(1, h)))
    px = []
    denom = max(1, h - 1)
    for y in range(h):
        t = y / denom
        px.append(tuple(int(round(top[i] + (bot[i] - top[i]) * t)) for i in range(4)))
    col.putdata(px)
    return col.resize((max(1, w), max(1, h)), Image.Resampling.NEAREST)


def _rounded_mask(w: int, h: int, r: int) -> Image.Image:
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=255)
    return m


def _draw_panel(base: Image.Image, box: tuple[int, int, int, int], r: int,
                top_rgba: tuple, bot_rgba: tuple,
                edge_top: tuple | None = None, edge_bot: tuple | None = None,
                edge_w: int = 1, diamonds: tuple | None = None) -> None:
    x0, y0, x1, y1 = [int(v) for v in box]
    w, h = x1 - x0, y1 - y0
    if w <= 2 or h <= 2:
        return
    S = 2
    sw, sh, sr = w * S, h * S, r * S
    grad = _vgrad(sw, sh, top_rgba, bot_rgba)
    mask = _rounded_mask(sw, sh, sr)
    layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    layer.paste(grad, (0, 0), mask)
    if edge_top and edge_bot and edge_w > 0:
        ew = max(1, int(round(edge_w * S)))
        outer = _rounded_mask(sw, sh, sr)
        inner_m = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(inner_m).rounded_rectangle(
            (ew, ew, sw - 1 - ew, sh - 1 - ew), radius=max(1, sr - ew), fill=255
        )
        ring = Image.new("L", (sw, sh), 0)
        # ring = outer - inner
        from PIL import ImageChops
        ring = ImageChops.subtract(outer, inner_m)
        egrad = _vgrad(sw, sh, edge_top, edge_bot)
        layer.paste(egrad, (0, 0), ring)
    if diamonds:
        d = ImageDraw.Draw(layer)
        ins = 9 * S
        rad = int(2.6 * S)
        for cx, cy in ((ins, ins), (sw - ins, ins), (ins, sh - ins), (sw - ins, sh - ins)):
            d.polygon([(cx, cy - rad), (cx + rad, cy), (cx, cy + rad), (cx - rad, cy)], fill=diamonds)
    out = layer.resize((w, h), Image.Resampling.LANCZOS)
    base.alpha_composite(out, (x0, y0))


def _draw_nav_icon(base: Image.Image, kind: str, cx: int, cy: int, color: tuple) -> None:
    S = 2
    sz = 24 * S
    im = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = (*color[:3], 255)
    lw = 3
    if kind == "home":
        d.polygon([(24, 9), (9, 23), (14, 23), (14, 38), (34, 38), (34, 23), (39, 23)], outline=c, width=lw)
        d.rectangle((20, 27, 28, 38), outline=c, width=lw)
    elif kind == "trophy":
        d.rounded_rectangle((15, 10, 33, 25), radius=6, outline=c, width=lw)
        d.arc((8, 12, 18, 22), 90, 270, fill=c, width=lw)
        d.arc((30, 12, 40, 22), 270, 90, fill=c, width=lw)
        d.line((24, 25, 24, 34), fill=c, width=lw)
        d.line((16, 36, 32, 36), fill=c, width=lw + 1)
    elif kind == "news":
        d.polygon([(11, 20), (20, 20), (32, 11), (32, 36), (20, 28), (11, 28)], outline=c, width=lw)
        d.line((15, 28, 17, 37), fill=c, width=lw)
        d.arc((31, 18, 39, 29), 290, 70, fill=c, width=lw)
    elif kind == "video":
        d.rounded_rectangle((8, 11, 40, 32), radius=4, outline=c, width=lw)
        d.line((24, 32, 24, 37), fill=c, width=lw)
        d.line((16, 37, 32, 37), fill=c, width=lw)
    elif kind == "ctrl":
        d.rounded_rectangle((7, 15, 41, 35), radius=9, outline=c, width=lw)
        d.line((15, 21, 15, 29), fill=c, width=lw)
        d.line((11, 25, 19, 25), fill=c, width=lw)
        d.ellipse((30, 20, 34, 24), fill=c)
        d.ellipse((34, 24, 38, 28), fill=c)
    elif kind == "saves":
        d.rounded_rectangle((11, 10, 37, 38), radius=3, outline=c, width=lw)
        d.rectangle((16, 10, 31, 20), outline=c, width=lw)
        d.rectangle((16, 26, 32, 38), outline=c, width=lw)
    elif kind == "extras":
        for rx, ry in ((11, 11), (26, 11), (11, 26), (26, 26)):
            d.rounded_rectangle((rx, ry, rx + 11, ry + 11), radius=3, outline=c, width=lw)
    out = im.resize((24, 24), Image.Resampling.LANCZOS)
    base.alpha_composite(out, (cx - 12, cy - 12))


def _fit_cover(im: Image.Image, w: int, h: int) -> Image.Image:
    iw, ih = im.size
    if iw <= 0 or ih <= 0:
        return Image.new("RGBA", (w, h), (10, 12, 18, 255))
    scale = max(w / iw, h / ih)
    nw, nh = max(w, int(round(iw * scale))), max(h, int(round(ih * scale)))
    r = im.convert("RGBA").resize((nw, nh), Image.Resampling.LANCZOS)
    ox = (nw - w) // 2
    oy = (nh - h) // 2
    return r.crop((ox, oy, ox + w, oy + h))


_CARRIERS_MAP = str.maketrans(
    "АБВГЕТФХЦЧЩЪЫЬЮЯавгдезиклмнопрсу",
    "ÀÁÂÃÇÉÊÍÓÔÕÚÜÑàáâãçéêíóôõúüñ¡¿ªº",
)


def _quebra_ja(d: ImageDraw.ImageDraw, s: str, f, max_w: int) -> list[str]:
    """Quebra pela largura em pixels: o japones nao separa palavras com espaco, e cada letra ocupa o dobro."""
    out, cur = [], ""
    for tok in re.findall(r"[!-~]+|.", s):
        if cur and d.textlength(cur + tok, font=f) > max_w and tok not in "、。，．）」』・ー":
            out.append(cur.rstrip())
            cur = ""
        cur += tok if cur or tok != " " else ""
    return out + [cur] if cur else out


def _nfkc(s: str) -> str:
    import re
    out = unicodedata.normalize("NFKC", s).replace("\u3000", " ").translate(_CARRIERS_MAP).strip()
    return re.sub(r"(Jogo|Time)(\d)", r"\1 \2", out)


def _parse_slot_param(path: Path) -> dict | None:
    try:
        b = path.read_bytes()
    except OSError:
        return None
    if len(b) < 0x320:
        return None
    title = _nfkc(b[0x04:0x44].split(b"\x00", 1)[0].decode("utf-8", "ignore"))
    sub = _nfkc(b[0x44:0xC4].split(b"\x00", 1)[0].decode("utf-8", "ignore"))
    det_raw = b[0xC4:0x2C4].split(b"\x00", 1)[0].decode("utf-8", "ignore")
    det_lines = [_nfkc(ln) for ln in det_raw.splitlines() if _nfkc(ln)]
    icon = b[0x2C4:0x304].split(b"\x00", 1)[0].decode("utf-8", "ignore")
    _st, size_kb = struct.unpack_from("<II", b, 0x304)
    yr, mo, dy, hr, mn, sc = struct.unpack_from("<6H", b, 0x30C)
    try:
        dt = datetime(yr, mo, dy, hr, mn, sc)
    except ValueError:
        dt = datetime.fromtimestamp(path.stat().st_mtime)
    slot_num = None
    if path.name.startswith(".slot"):
        try:
            slot_num = int(path.name[5:])
        except ValueError:
            pass
    return {
        "slot": slot_num,
        "file": path.name,
        "title": title,
        "sub": sub,
        "details": det_lines,
        "icon": Path(icon).name if icon else "ICON00.PNG",
        "size_kb": size_kb,
        "dt": dt,
    }


def _saves_fingerprint(save_dir: Path) -> str:
    if not save_dir.is_dir():
        return ""
    h = hashlib.sha256()
    for p in sorted(save_dir.iterdir()):
        if p.is_file():
            try:
                st = p.stat()
                h.update(f"{p.name}:{st.st_size}:{int(st.st_mtime)}".encode("utf-8"))
            except OSError:
                pass
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Classe principal do Launcher D2
# ---------------------------------------------------------------------------

class LauncherD2(tk.Tk):
    W, H = 1060, 670
    SB_X, SB_Y, SB_W, SB_H = 14, 14, 224, 642
    CT_X, CT_W = 256, 790

    NAV_ITEMS = [
        ("home",   "nav_home"),
        ("trophy", "nav_tr"),
        ("news",   "nav_news"),
        ("video",  "nav_video"),
        ("ctrl",   "nav_ctrl"),
        ("saves",  "nav_saves"),
        ("extras", "nav_extras"),
    ]

    def __init__(self, core):
        super().__init__()
        self.core = core  # modulo iniciar
        self.title("Disgaea 3: Absence of Detention — Netherworld Launcher")
        self.geometry(f"{self.W}x{self.H}")
        self.resizable(False, False)
        self.overrideredirect(True)
        self.configure(bg="#0a0c12")

        self.cfg = core.load_config()
        self.paths = core.resolve_paths()
        self.state = core.load_state(self.paths, self.cfg)
        self.page = "home"
        self.tr_filter = 0  # 0=all, 1=earned, 2=locked
        self.tr_list = None
        self.tr_icon_cache: dict[tuple[str, bool], Image.Image | None] = {}
        self.versao_nova = None
        self.nova_estado = ""
        self.msg_text = ""
        self.proc = self.logf = None
        self.task_proc = self.task_logf = self.andamento = None
        self.task_kind = None
        self.wd_fired = False
        self.avisou_antigo = False
        self.no_window_since = None
        self.hung_since = None
        self.shutdown_until = None
        self._drag_off = (0, 0)
        self._hover_id = None
        self._hits: list[tuple[int, int, int, int, str, callable]] = []
        self._tk_imgs: list[ImageTk.PhotoImage] = []
        self._scroll_y = {"trophy": 0, "saves": 0, "video": 0, "news": 0}
        self._max_scroll = {"trophy": 0, "saves": 0, "video": 0, "news": 0}
        self._bg_home_cache: dict[str, Image.Image] = {}
        self._bg_sub_cache: dict[str, Image.Image] = {}
        self._raw_bg: Image.Image | None = None
        self._raw_icon: Image.Image | None = None
        self._save_icons: dict[str, Image.Image] = {}

        self._load_assets()
        self._center()
        self._enable_taskbar()

        self.cv = tk.Canvas(self, width=self.W, height=self.H, bd=0, highlightthickness=0, bg=self._pal()["hex_bg"])
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Motion>", self._on_motion)
        self.cv.bind("<ButtonPress-1>", self._on_down)
        self.cv.bind("<B1-Motion>", self._on_drag)
        self.cv.bind("<ButtonRelease-1>", self._on_up)
        self.cv.bind("<Leave>", self._on_leave)
        self.cv.bind("<MouseWheel>", self._on_wheel)

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._render()
        self.after(1200, self._poll)
        if self.cfg.get("avisar_versao", True):
            self.after(1400, self._check_updates)

    # --- Helpers de janela / taskbar ---
    def _center(self):
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = max(0, (sw - self.W) // 2)
        y = max(0, (sh - self.H) // 2)
        self.geometry(f"{self.W}x{self.H}+{x}+{y}")

    def _enable_taskbar(self):
        if os.name != "nt":
            return
        try:
            self.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id()) or self.winfo_id()
            GWL_EXSTYLE = -20
            WS_EX_APPWINDOW = 0x00040000
            WS_EX_TOOLWINDOW = 0x00000080
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            style = (style & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
            self.wm_withdraw()
            self.after(10, self.wm_deiconify)
        except Exception:
            pass

    def _minimize(self):
        try:
            if os.name == "nt":
                hwnd = ctypes.windll.user32.GetParent(self.winfo_id()) or self.winfo_id()
                ctypes.windll.user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
            else:
                self.iconify()
        except Exception:
            pass

    # --- Tema & i18n ---
    def _pal(self) -> dict:
        return LIGHT if self.cfg.get("tema") == "claro" else DARK

    def _is_ja(self) -> bool:
        return self.state.get("ui_lang") == "ja"

    def _u(self, key: str) -> str:
        idx = LANG_IDX.get(self.state.get("ui_lang", "en"), 1)
        return UI[key][idx]

    def _t(self, key: str) -> str:
        lang = self.state.get("ui_lang", "en")
        if lang == "ja" and hasattr(self.core, "JA") and key in self.core.JA:
            return self.core.JA[key]
        val = self.core.T.get(key)
        if isinstance(val, tuple):
            idx = {"pt-BR": 0, "en": 1, "es": 2}.get(lang, 1)
            return val[min(idx, len(val) - 1)]
        if isinstance(val, dict):
            return val.get(lang, val.get("en", key))
        return str(val or key)

    # --- Assets ---
    def _asset_path(self, *parts: str) -> Path | None:
        roots = []
        if self.paths.get("app0"):
            roots.append(Path(self.paths["app0"]) / "sce_sys")
        roots.append(self.core.PORT_DIR.parent / self.core.TITLE_ID / "sce_sys")
        roots.append(self.core.PORT_DIR / "assets")
        if self.core.RESOURCE_DIR != self.core.PORT_DIR:
            roots.append(self.core.RESOURCE_DIR / "assets")
        for r in roots:
            c = r.joinpath(*parts)
            if c.is_file():
                return c
        return None

    def _load_assets(self):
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
                self._raw_icon = Image.open(ico).convert("RGBA")
                self._tk_icon = ImageTk.PhotoImage(self._raw_icon.resize((48, 48), Image.Resampling.LANCZOS))
                self.iconphoto(True, self._tk_icon)
            except Exception:
                self._raw_icon = None
        bg = self._asset_path("livearea", "contents", "background.png") or self._asset_path("pic0.png")
        if bg:
            try:
                self._raw_bg = Image.open(bg).convert("RGBA")
            except Exception:
                self._raw_bg = None
        self._bg_home_cache.clear()
        self._bg_sub_cache.clear()

    def _get_save_icon(self, icon_name: str) -> Image.Image | None:
        if icon_name in self._save_icons:
            return self._save_icons[icon_name]
        app0 = self.paths.get("app0")
        cands = []
        if app0:
            cands.append(Path(app0) / "Data" / "savedata" / icon_name)
            cands.append(Path(app0) / "Data" / "savedata" / "ICON00.PNG")
        for c in cands:
            if c.is_file():
                try:
                    im = Image.open(c).convert("RGBA")
                    self._save_icons[icon_name] = im
                    return im
                except Exception:
                    pass
        return self._raw_icon

    def _make_bg(self, blurred: bool) -> Image.Image:
        pal = self._pal()
        cache = self._bg_sub_cache if blurred else self._bg_home_cache
        k = pal["name"]
        if k in cache:
            return cache[k].copy()
        if self._raw_bg is not None:
            im = _fit_cover(self._raw_bg, self.W, self.H)
            if blurred:
                im = im.filter(ImageFilter.GaussianBlur(radius=18))
                im = ImageEnhance.Brightness(im).enhance(0.45 if k == "escuro" else 0.88)
            else:
                im = ImageEnhance.Brightness(im).enhance(0.88 if k == "escuro" else 0.96)
        else:
            im = Image.new("RGBA", (self.W, self.H), (*pal["base"], 255))
        shade = pal["shade_sub"] if blurred else pal["shade_home"]
        ov = _vgrad(self.W, self.H, (*pal["base"], max(20, shade - 45)), (*pal["base"], min(245, shade + 30)))
        im.alpha_composite(ov)
        cache[k] = im
        return im.copy()

    # --- Trofeus & saves helpers ---
    def _ensure_trophies(self):
        if self.tr_list is None:
            self.tr_list = self.core.le_trofeus(self.paths)
        feitos = self.core.le_conquistas(self.paths)
        for tr in self.tr_list:
            tr["quando"] = feitos.get(tr["id"])
        return self.tr_list

    def _get_tr_icon(self, tr: dict, ok: bool, size: int = 44) -> Image.Image | None:
        key = (f"{tr['id']}_{size}", ok)
        if key in self.tr_icon_cache:
            return self.tr_icon_cache[key]
        im = None
        if tr.get("png"):
            try:
                raw = Image.open(io.BytesIO(tr["png"])).convert("RGBA")
                raw = raw.resize((size, size), Image.Resampling.LANCZOS)
                if not ok:
                    g = raw.convert("L").convert("RGBA")
                    g.putalpha(raw.split()[3].point(lambda a: int(a * 0.55)))
                    im = g
                else:
                    im = raw
            except Exception:
                im = None
        self.tr_icon_cache[key] = im
        return im

    def _slot_list(self) -> list[dict]:
        sd = self.paths.get("saves")
        if not sd or not Path(sd).is_dir():
            return []
        out = []
        for p in sorted(Path(sd).glob(".slot*")):
            info = _parse_slot_param(p)
            if info:
                out.append(info)
        return out

    def _latest_slot(self) -> dict | None:
        slots = self._slot_list()
        if not slots:
            return None
        return max(slots, key=lambda s: s["dt"])

    def _backup_list(self) -> list[dict]:
        bdir = self.core.BACKUP_DIR
        if not bdir.is_dir():
            return []
        out = []
        for p in sorted(bdir.glob("*.zip"), key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                st = p.stat()
                dt = datetime.fromtimestamp(st.st_mtime)
                out.append({
                    "path": p,
                    "name": p.name,
                    "dt": dt,
                    "size_kb": max(1, st.st_size // 1024),
                    "auto": "_auto_" in p.name,
                })
            except OSError:
                pass
        return out[:25]

    def _auto_backup_before_play(self):
        sd = self.paths.get("saves")
        if not sd or not Path(sd).is_dir() or not any(Path(sd).iterdir()):
            return
        fp = _saves_fingerprint(Path(sd))
        if not fp or fp == self.cfg.get("last_save_fp"):
            return
        try:
            bdir = self.core.BACKUP_DIR
            bdir.mkdir(parents=True, exist_ok=True)
            dest = bdir / f"{self.core.TITLE_ID}_auto_{datetime.now():%Y%m%d-%H%M%S}.zip"
            self.core.zip_saves(Path(sd), dest)
            self.cfg["last_save_fp"] = fp
            self.core.save_config(self.cfg)
            autos = sorted(bdir.glob(f"{self.core.TITLE_ID}_auto_*.zip"), key=lambda x: x.stat().st_mtime, reverse=True)
            for old in autos[20:]:
                try:
                    old.unlink()
                except OSError:
                    pass
        except Exception as e:
            self.core.log(f"auto-backup falhou: {e}")

    # --- Renderizacao principal ---
    def _hit(self, x0, y0, x1, y1, hid, fn):
        self._hits.append((int(x0), int(y0), int(x1), int(y1), hid, fn))

    def _txt(self, d: ImageDraw.ImageDraw, xy: tuple, text: str, px: int, color: tuple,
             bold: bool = False, anchor: str = "la", max_w: int | None = None, shadow: bool = False, ja: bool | None = None):
        f = _font(px, bold=bold, ja=self._is_ja() if ja is None else ja)
        s = str(text)
        if max_w is not None and s:
            while len(s) > 1:
                bb = d.textbbox((0, 0), s, font=f)
                if bb[2] - bb[0] <= max_w:
                    break
                s = s[:-2] + "…"
        if shadow and self._pal()["name"] == "escuro":
            d.text((xy[0], xy[1] + 1), s, font=f, fill=(0, 0, 0, 140), anchor=anchor)
        d.text(xy, s, font=f, fill=(*color[:3], color[3] if len(color) > 3 else 255), anchor=anchor)

    def _render(self) -> Image.Image:
        self._hits.clear()
        pal = self._pal()
        img = self._make_bg(blurred=(self.page != "home"))
        d = ImageDraw.Draw(img)

        self._draw_sidebar(img, d, pal)
        self._draw_win_controls(img, d, pal)

        if self.page == "home":
            self._draw_home(img, d, pal)
        elif self.page == "trophy":
            self._draw_trophies(img, d, pal)
        elif self.page == "news":
            self._draw_news(img, d, pal)
        elif self.page == "video":
            self._draw_video(img, d, pal)
        elif self.page == "ctrl":
            self._draw_controls(img, d, pal)
        elif self.page == "saves":
            self._draw_saves(img, d, pal)
        elif self.page == "extras":
            self._draw_extras(img, d, pal)

        # Rodape de dica (em subpaginas, fora da home que ja tem dentro do card)
        if self.page != "home":
            hint = self.msg_text or self._u("hint_foot")
            self._rodape(img, d, self.CT_X + 6, self.H - 26, self.CT_W - 20, hint, pal)

        # Moldura fina externa da janela
        d.rectangle((0, 0, self.W - 1, self.H - 1), outline=(*pal["border_top"][:3], 130), width=1)

        tk_im = ImageTk.PhotoImage(img)
        self._tk_imgs = [tk_im]
        self.cv.delete("all")
        self.cv.create_image(0, 0, anchor="nw", image=tk_im)
        return img

    def _rodape(self, img, d, x: int, y: int, w: int, texto: str, pal: dict):
        """a linha de baixo; durante um download ou uma tarefa, com a barra de progresso ao lado do texto"""
        if self.dl:
            passo = self.dl["passo"] or (None, 0, 1)
            frac, lado = min(1.0, passo[1] / max(1, passo[2])), ""   # (o texto do download ja traz a %)
        elif self.task_proc and self.andamento:
            s = int(time.time() - self.task_t0)
            frac = min(1.0, self.andamento.n)
            lado = f"{round(frac * 100)}%  •  {s // 60}:{s % 60:02d}"  # o tempo anda mesmo quando a etapa demora
        else:
            self._txt(d, (x, y), texto, 13, pal["soft"], anchor="lm", max_w=w)
            return
        self._txt(d, (x, y), texto, 13, pal["fg"], anchor="lm", max_w=300)
        x0, x1 = x + 316, x + w - (104 if lado else 0)
        if lado:
            self._txt(d, (x + w, y), lado, 13, pal["fg"], anchor="rm")
        _draw_panel(img, (x0, y - 6, x1, y + 6), 6, pal["trough"], pal["trough"], pal["row_border"], pal["row_border"], 1)
        _draw_panel(img, (x0, y - 6, x0 + max(12, int((x1 - x0) * frac)), y + 6), 6, pal["gold_hi"], pal["gold"])

    def _draw_win_controls(self, img: Image.Image, d: ImageDraw.ImageDraw, pal: dict):
        # Pilula flutuante minimizar / fechar (canto superior direito)
        x0, y0, x1, y1 = self.W - 92, 16, self.W - 16, 48
        _draw_panel(img, (x0, y0, x1, y1), 16, pal["panel_solid"], pal["panel_solid"],
                    pal["border_top"], pal["border_bot"], 1)
        # Minimizar
        hm = (self._hover_id == "win_min")
        if hm:
            _draw_panel(img, (x0 + 4, y0 + 3, x0 + 36, y1 - 3), 13, pal["row_hover"], pal["row_hover"])
        d.line((x0 + 14, y0 + 17, x0 + 26, y0 + 17), fill=(*pal["fg"], 255), width=2)
        self._hit(x0, y0, x0 + 38, y1, "win_min", self._minimize)
        # Fechar
        hc = (self._hover_id == "win_close")
        if hc:
            _draw_panel(img, (x0 + 38, y0 + 3, x1 - 4, y1 - 3), 13, pal["crimson_top"], pal["crimson_bot"])
        cx, cy = x0 + 56, y0 + 16
        c_fg = pal["on_crimson"] if hc else pal["fg"]
        d.line((cx - 5, cy - 5, cx + 5, cy + 5), fill=(*c_fg, 255), width=2)
        d.line((cx - 5, cy + 5, cx + 5, cy - 5), fill=(*c_fg, 255), width=2)
        self._hit(x0 + 38, y0, x1, y1, "win_close", self._on_close)

    def _draw_sidebar(self, img: Image.Image, d: ImageDraw.ImageDraw, pal: dict):
        sx, sy, sw, sh = self.SB_X, self.SB_Y, self.SB_W, self.SB_H
        _draw_panel(img, (sx, sy, sx + sw, sy + sh), 18, pal["panel"], (*pal["base"], 238),
                    pal["border_top"], pal["border_bot"], 2, diamonds=pal["diamond"])

        # Icone + Titulo
        if self._raw_icon:
            ic = self._raw_icon.resize((42, 42), Image.Resampling.LANCZOS)
            mask = _rounded_mask(42, 42, 8)
            img.paste(ic, (sx + 16, sy + 20), mask)
            d.rounded_rectangle((sx + 15, sy + 19, sx + 58, sy + 62), radius=8, outline=(*pal["gold"], 230), width=1)
        self._txt(d, (sx + 68, sy + 23), "DISGAEA 3", 20, pal["fg"], bold=True, shadow=True)
        self._txt(d, (sx + 68, sy + 47), "Absence of Detention", 11, pal["gold"], bold=True)

        # Itens de navegacao
        ny = sy + 88
        for pid, label_key in self.NAV_ITEMS:
            is_act = (self.page == pid)
            hid = f"nav_{pid}"
            is_hov = (self._hover_id == hid)
            box = (sx + 14, ny, sx + sw - 14, ny + 44)
            if is_act:
                _draw_panel(img, box, 11, pal["crimson_top"], pal["crimson_bot"],
                            pal["crimson_edge_top"], pal["crimson_edge_bot"], 1)
                ic_col = pal["on_crimson"]
                tx_col = pal["on_crimson"]
            elif is_hov:
                _draw_panel(img, box, 11, pal["row_hover"], pal["row_hover"],
                            pal["row_border_hover"], pal["row_border"], 1)
                ic_col = pal["gold_hi"]
                tx_col = pal["fg"]
            else:
                ic_col = pal["soft"]
                tx_col = pal["fg"]
            _draw_nav_icon(img, pid, sx + 34, ny + 22, ic_col)
            self._txt(d, (sx + 56, ny + 22), self._u(label_key), 15, tx_col, bold=is_act, anchor="lm")
            if pid == "news" and self.versao_nova:
                d.ellipse((sx + sw - 34, ny + 17, sx + sw - 24, ny + 27), fill=(*pal["gold_hi"], 255))
            self._hit(*box, hid, lambda p=pid: self._goto(p))
            ny += 50

        # Idiomas 2x2
        ly = sy + sh - 134
        langs = [("pt-BR", "Português"), ("en", "English"), ("ja", "日本語"), ("es", "Español")]
        bw = (sw - 34) // 2
        for i, (code, label) in enumerate(langs):
            r, c = divmod(i, 2)
            bx = sx + 14 + c * (bw + 6)
            by = ly + r * 36
            box = (bx, by, bx + bw, by + 30)
            is_act = (self.state.get("ui_lang") == code)
            hid = f"lang_{code}"
            is_hov = (self._hover_id == hid)
            if is_act:
                _draw_panel(img, box, 9, pal["crimson_top"], pal["crimson_bot"],
                            pal["crimson_edge_top"], pal["crimson_edge_bot"], 1)
                col = pal["on_crimson"]
            elif is_hov:
                _draw_panel(img, box, 9, pal["row_hover"], pal["row_hover"], pal["row_border_hover"], pal["row_border"], 1)
                col = pal["fg"]
            else:
                _draw_panel(img, box, 9, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
                col = pal["soft"]
            self._txt(d, (bx + bw // 2, by + 15), label, 12, col, bold=is_act, anchor="mm", ja=(code == "ja"))
            self._hit(*box, hid, lambda cd=code: self._set_lang(cd))

        # Claro / Escuro
        ty = sy + sh - 58
        for i, (mode, key) in enumerate((("claro", "light"), ("escuro", "dark"))):
            bx = sx + 14 + i * (bw + 6)
            box = (bx, ty, bx + bw, ty + 29)
            is_act = (self.cfg.get("tema", "escuro") == mode)
            hid = f"theme_{mode}"
            is_hov = (self._hover_id == hid)
            if is_act:
                _draw_panel(img, box, 9, pal["btn_hover"], pal["row"], pal["gold_hi"], pal["gold"], 1)
                col = pal["gold_hi"]
            elif is_hov:
                _draw_panel(img, box, 9, pal["row_hover"], pal["row_hover"], pal["row_border"], pal["row_border"], 1)
                col = pal["fg"]
            else:
                _draw_panel(img, box, 9, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
                col = pal["soft"]
            self._txt(d, (bx + bw // 2, ty + 14), self._u(key), 12, col, bold=is_act, anchor="mm")
            self._hit(*box, hid, lambda m=mode: self._set_theme(m))

        ver = self.core.versao_instalada()
        self._txt(d, (sx + sw // 2, sy + sh - 16), f"PC • v{ver}", 11, pal["dim"], anchor="mm")

    def _draw_home(self, img: Image.Image, d: ImageDraw.ImageDraw, pal: dict):
        # Selo de edicao no topo
        bx0, by0, bx1, by1 = self.CT_X, 18, self.CT_X + 168, 46
        _draw_panel(img, (bx0, by0, bx1, by1), 14, pal["badge_bg"], pal["badge_bg"],
                    pal["gold"], pal["crimson_top"], 1)
        self._txt(d, ((bx0 + bx1) // 2, (by0 + by1) // 2), f"{self.core.TITULOS[self.core.TITLE_ID]} • {self.core.TITLE_ID} 1.01" + ("  ⇄" if len(self.core.titulos_instalados()) > 1 else ""), 12, pal["gold_hi"], bold=True, anchor="mm")
        if len(self.core.titulos_instalados()) > 1:   # as duas versoes montadas: clicar no selo troca
            self._hit(bx0, by0, bx1, by1, "home_titulo", self._troca_titulo)

        # Faixa de trofeus
        trs = self._ensure_trophies()
        got = sum(1 for t in trs if t["quando"] is not None)
        tot = len(trs)
        tx0, ty0, tx1, ty1 = self.CT_X, 428, self.CT_X + 372, 488
        _draw_panel(img, (tx0, ty0, tx1, ty1), 14, pal["panel"], (*pal["base"], 232),
                    pal["row_border"], pal["row_border"], 1)
        self._txt(d, (tx0 + 18, ty0 + 21), f"{got} / {tot}", 16, pal["gold_hi"], bold=True, anchor="lm")
        self._txt(d, (tx0 + 18, ty0 + 41), self._u("trophies"), 12, pal["soft"], anchor="lm")
        ix = tx0 + 96
        for tr in trs[:5]:
            icon = self._get_tr_icon(tr, tr["quando"] is not None, 40)
            box = (ix, ty0 + 10, ix + 40, ty0 + 50)
            _draw_panel(img, box, 7, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
            if icon:
                img.paste(icon, (ix, ty0 + 10), icon)
            ix += 52
        self._hit(tx0, ty0, tx1, ty1, "home_tr", lambda: self._goto("trophy"))

        # Botao carmesim de novidades
        ver = self.versao_nova["versao"] if self.versao_nova else self.core.versao_instalada()
        nx0, ny0, nx1, ny1 = self.CT_X + 388, 434, self.CT_X + self.CT_W, 482
        hov_n = (self._hover_id == "home_news")
        _draw_panel(img, (nx0, ny0, nx1, ny1), 14,
                    pal["crimson_h_top"] if hov_n else pal["crimson_top"],
                    pal["crimson_h_bot"] if hov_n else pal["crimson_bot"],
                    pal["crimson_edge_top"], pal["crimson_edge_bot"], 1)
        self._txt(d, ((nx0 + nx1) // 2, (ny0 + ny1) // 2), self._u("see_news").format(v=ver),
                  14, pal["on_crimson"], bold=True, anchor="mm", shadow=True)
        self._hit(nx0, ny0, nx1, ny1, "home_news", lambda: self._goto("news"))

        # Card inferior: Ultimo save + botao JOGAR
        cx0, cy0, cx1, cy1 = self.CT_X, 502, self.CT_X + self.CT_W, 656
        _draw_panel(img, (cx0, cy0, cx1, cy1), 16, pal["panel"], (*pal["base"], 242),
                    pal["border_top"], pal["border_bot"], 2, diamonds=pal["diamond"])
        self._txt(d, (cx0 + 22, cy0 + 22), self._u("latest_save"), 12, pal["gold_hi"], bold=True, anchor="lm")

        latest = self._latest_slot()
        if latest:
            s_ic = self._get_save_icon(latest["icon"])
            if s_ic:
                thumb = _fit_cover(s_ic, 128, 72)
                img.paste(thumb, (cx0 + 22, cy0 + 40), _rounded_mask(128, 72, 10))
                d.rounded_rectangle((cx0 + 21, cy0 + 39, cx0 + 150, cy0 + 112), radius=10, outline=(*pal["gold"], 190), width=1)
            self._txt(d, (cx0 + 166, cy0 + 52), latest["sub"] or f"{self._u('slot_lbl')} {latest['slot'] + 1}",
                      17, pal["fg"], bold=True, anchor="lm", max_w=360, shadow=True)
            l1 = " • ".join(latest["details"][:2]) if latest["details"] else latest["title"]
            l2 = latest["dt"].strftime("%d/%m/%Y %H:%M" if self.state.get("ui_lang") == "pt-BR" else "%Y-%m-%d %H:%M")
            self._txt(d, (cx0 + 166, cy0 + 76), l1, 13, pal["soft"], anchor="lm", max_w=360)
            self._txt(d, (cx0 + 166, cy0 + 98), f"{self._u('slot_lbl')} {(latest['slot'] or 0) + 1} • {l2}", 12, pal["dim"], anchor="lm", max_w=360)
        else:
            self._txt(d, (cx0 + 22, cy0 + 72), self._u("no_save"), 16, pal["soft"], bold=True, anchor="lm")

        # Botao JOGAR (ou PREPARAR se nao instalado)
        installed = self.core.is_installed(self.paths)
        running = self._game_running()
        if self.dl:
            p_lbl = self._u("dl_btn")
        elif self.task_proc:
            p_lbl = self._u("preparing")
        elif running:
            p_lbl = self._u("running")
        elif installed:
            p_lbl = self._u("play")
        else:
            p_lbl = self._u("prepare")
        px0, py0, px1, py1 = cx1 - 224, cy0 + 36, cx1 - 24, cy0 + 108
        hov_p = (self._hover_id == "home_play")
        _draw_panel(img, (px0, py0, px1, py1), 14,
                    pal["crimson_h_top"] if hov_p else pal["crimson_top"],
                    pal["crimson_h_bot"] if hov_p else pal["crimson_bot"],
                    pal["crimson_edge_top"], pal["crimson_edge_bot"], 2)
        self._txt(d, ((px0 + px1) // 2, (py0 + py1) // 2), p_lbl, 18 if self.dl else 22, pal["on_crimson"], bold=True, anchor="mm", shadow=True)
        self._hit(px0, py0, px1, py1, "home_play", self._play if installed else self._prepare)

        foot = self.msg_text or self._u("hint_foot")
        self._rodape(img, d, cx0 + 22, cy1 - 22, self.CT_W - 44, foot, pal)

    def _draw_trophies(self, img: Image.Image, d: ImageDraw.ImageDraw, pal: dict):
        self._txt(d, (self.CT_X + 2, 34), self._u("trophies"), 26, pal["fg"], bold=True, anchor="lm", shadow=True)
        trs = self._ensure_trophies()
        pts = {"P": 0, "G": 90, "S": 30, "B": 15}
        tem = [t for t in trs if t["quando"] is not None]
        pct = sum(pts[t["grau"]] for t in tem) / max(1, sum(pts[t["grau"]] for t in trs))

        # Painel principal
        px0, py0, px1, py1 = self.CT_X, 66, self.CT_X + self.CT_W, self.H - 46
        _draw_panel(img, (px0, py0, px1, py1), 16, pal["panel"], (*pal["base"], 240),
                    pal["border_top"], pal["border_bot"], 2, diamonds=pal["diamond"])

        # Resumo + barra dourada + P/G/S/B
        _draw_panel(img, (px0 + 18, py0 + 16, px1 - 18, py0 + 82), 12, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
        self._txt(d, (px0 + 36, py0 + 38), f"{len(tem)} / {len(trs)}", 20, pal["gold_hi"], bold=True, anchor="lm")
        self._txt(d, (px0 + 132, py0 + 38), f"{pct * 100:.0f}{self._u('to_plat')}", 13, pal["soft"], anchor="lm")
        grade_cols = {"P": pal["cyan"], "G": pal["gold_hi"], "S": pal["soft"], "B": pal["bronze"]}
        gx = px1 - 300
        for g in ("P", "G", "S", "B"):
            g_tot = sum(1 for t in trs if t["grau"] == g)
            g_got = sum(1 for t in tem if t["grau"] == g)
            d.ellipse((gx, py0 + 32, gx + 10, py0 + 42), fill=(*grade_cols[g], 255))
            self._txt(d, (gx + 16, py0 + 38), f"{g_got}/{g_tot}", 13, pal["fg"], bold=True, anchor="lm")
            gx += 68
        # Barra de progresso
        bar_x0, bar_y0, bar_x1, bar_y1 = px0 + 34, py0 + 60, px1 - 34, py0 + 70
        _draw_panel(img, (bar_x0, bar_y0, bar_x1, bar_y1), 5, pal["trough"], pal["trough"], pal["row_border"], pal["row_border"], 1)
        if pct > 0:
            fw = max(10, int((bar_x1 - bar_x0) * pct))
            _draw_panel(img, (bar_x0, bar_y0, bar_x0 + fw, bar_y1), 5, pal["gold_hi"], pal["gold"])

        # Filtros
        fy = py0 + 96
        fx = px0 + 18
        for idx, fkey in enumerate(("all", "got", "missing")):
            fw = 132
            box = (fx, fy, fx + fw, fy + 34)
            is_act = (self.tr_filter == idx)
            hid = f"trf_{idx}"
            if is_act:
                _draw_panel(img, box, 10, pal["crimson_top"], pal["crimson_bot"], pal["crimson_edge_top"], pal["crimson_edge_bot"], 1)
                tc = pal["on_crimson"]
            elif self._hover_id == hid:
                _draw_panel(img, box, 10, pal["row_hover"], pal["row_hover"], pal["row_border_hover"], pal["row_border"], 1)
                tc = pal["fg"]
            else:
                _draw_panel(img, box, 10, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
                tc = pal["soft"]
            self._txt(d, (fx + fw // 2, fy + 17), self._u(fkey), 13, tc, bold=is_act, anchor="mm")
            self._hit(*box, hid, lambda i=idx: self._set_tr_filter(i))
            fx += fw + 10
        self._btn(img, d, (px1 - 198, fy, px1 - 18, fy + 34), self._u("tr_reset"), "tr_reset", self._reset_trophies, pal, font_px=12)

        # Grade 2 colunas com scroll
        filtered = [t for t in trs if (self.tr_filter == 0) or (self.tr_filter == 1 and t["quando"]) or (self.tr_filter == 2 and not t["quando"])]
        gy_top = py0 + 144
        gy_bot = py1 - 14
        view_h = gy_bot - gy_top
        card_h, gap = 74, 10
        rows_cnt = (len(filtered) + 1) // 2
        total_h = rows_cnt * (card_h + gap)
        self._max_scroll["trophy"] = max(0, total_h - view_h)
        sy = min(self._scroll_y["trophy"], self._max_scroll["trophy"])
        self._scroll_y["trophy"] = sy

        if not filtered:
            self._txt(d, (px0 + 28, gy_top + 28), self._u("no_tr"), 14, pal["soft"], anchor="lm")
            return

        clip = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(clip)
        col_w = (self.CT_W - 48) // 2
        pt = self.state.get("ui_lang") == "pt-BR"
        for i, tr in enumerate(filtered):
            r, c = divmod(i, 2)
            cy = gy_top + r * (card_h + gap) - sy
            if cy + card_h < gy_top - 4 or cy > gy_bot + 4:
                continue
            cx = px0 + 18 + c * (col_w + 12)
            ok = tr["quando"] is not None
            _draw_panel(clip, (cx, cy, cx + col_w, cy + card_h), 10, pal["row"], pal["row"],
                        pal["gold"] if ok else pal["row_border"], pal["row_border"], 1)
            ic = self._get_tr_icon(tr, ok, 50)
            if ic:
                clip.paste(ic, (cx + 12, cy + 12), ic)
            cd.ellipse((cx + col_w - 22, cy + 12, cx + col_w - 12, cy + 22), fill=(*grade_cols[tr["grau"]], 255))
            self._txt(cd, (cx + 72, cy + 16), tr["nome"], 13, pal["fg"] if ok else pal["soft"], bold=True, anchor="lm", max_w=col_w - 104)
            desc = (pt and tr.get("pt")) or tr.get("texto", "")
            self._txt(cd, (cx + 72, cy + 38), desc[:62], 11, pal["soft"] if ok else pal["dim"], anchor="lm", max_w=col_w - 86)
            sub_txt = tr["quando"].strftime("%d/%m/%Y %H:%M" if pt else "%Y-%m-%d %H:%M") if ok else self._u("locked")
            self._txt(cd, (cx + 72, cy + 58), sub_txt, 11, pal["gold_hi"] if ok else pal["dim"], anchor="lm")
        # Recorte limpo na area visivel
        region = clip.crop((px0, gy_top, px1, gy_bot))
        img.alpha_composite(region, (px0, gy_top))
        self._draw_scrollbar(img, px1 - 10, gy_top, gy_bot, sy, self._max_scroll["trophy"], view_h, pal)

    def _draw_scrollbar(self, img: Image.Image, x: int, y0: int, y1: int, scroll: int, max_s: int, view_h: int, pal: dict):
        if max_s <= 0:
            return
        h = y1 - y0
        th = max(28, int(h * view_h / (view_h + max_s)))
        ty = y0 + int((h - th) * scroll / max_s)
        _draw_panel(img, (x, ty, x + 5, ty + th), 3, pal["gold"], pal["gold"])

    def _draw_news(self, img: Image.Image, d: ImageDraw.ImageDraw, pal: dict):
        self._txt(d, (self.CT_X + 2, 34), self._u("nav_news"), 26, pal["fg"], bold=True, anchor="lm", shadow=True)
        px0, py0, px1, py1 = self.CT_X, 66, self.CT_X + self.CT_W, self.H - 46
        _draw_panel(img, (px0, py0, px1, py1), 16, pal["panel"], (*pal["base"], 240),
                    pal["border_top"], pal["border_bot"], 2, diamonds=pal["diamond"])

        # Card de atualizacao
        _draw_panel(img, (px0 + 18, py0 + 16, px1 - 18, py0 + 102), 12, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
        cur = self.core.versao_instalada()
        if self.core.NO_RECOMPLAUNCHER:
            status_txt = self._u("news_rl").format(cur=cur)
        elif self.versao_nova:
            status_txt = self._t("news_new").format(new=self.versao_nova["versao"], cur=cur)
        else:
            status_txt = self._t({"procurando": "news_checking", "ok": "news_latest", "erro": "news_fail"}.get(self.nova_estado, "news_current")).format(cur=cur)
        self._txt(d, (px0 + 34, py0 + 38), status_txt, 14, pal["gold_hi"] if self.versao_nova else pal["fg"], bold=True, anchor="lm", max_w=self.CT_W - 100)
        if not self.core.NO_RECOMPLAUNCHER:
            self._btn(img, d, (px0 + 34, py0 + 58, px0 + 224, py0 + 90), self._u("check_upd"), "news_chk", lambda: self._check_updates(True), pal)
            if self.versao_nova:
                self._btn(img, d, (px0 + 236, py0 + 58, px0 + 358, py0 + 90), self._u("download"), "news_dl",
                          lambda: webbrowser.open(self.core.PAGINA_RELEASES), pal, primary=True)
            # Toggle auto-check
            tx_lbl = self._u("auto_upd")
            tx0 = px1 - 380
            self._txt(d, (tx0 + 260, py0 + 74), tx_lbl, 11, pal["soft"], anchor="rm", max_w=260)
            self._draw_toggle(img, d, px1 - 36, py0 + 74, bool(self.cfg.get("avisar_versao", True)), "news_auto", self._toggle_auto_upd, pal)

        # Lista de versoes com scroll e quebra de linha limpa
        import textwrap
        novs = self.core.le_novidades()
        lang_k = self.state.get("ui_lang", "en")
        gy_top, gy_bot = py0 + 118, py1 - 14
        view_h = gy_bot - gy_top
        cd = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        lines: list[tuple[str, str]] = []
        for n in novs:
            lines.append(("h", f"v{n.get('versao', '')}   •   {n.get('data', '')}"))
            items = n.get("notas") or n.get("itens") or {}
            seq = items.get(lang_k) or items.get("en") or items.get("pt-BR") or []
            if isinstance(seq, str):
                seq = [seq]
            for it in seq:
                wrapped = (_quebra_ja(cd, str(it), _font(12, ja=True), self.CT_W - 110) if lang_k == "ja" else textwrap.wrap(str(it), width=92)) or [""]
                for wi, wln in enumerate(wrapped):
                    lines.append(("i", f"•  {wln}" if wi == 0 else f"    {wln}"))
            lines.append(("gap", ""))
        line_h = 22
        total_h = sum(30 if k == "h" else 12 if k == "gap" else line_h for k, _ in lines)
        self._max_scroll["news"] = max(0, total_h - view_h)
        sy = min(self._scroll_y["news"], self._max_scroll["news"])
        self._scroll_y["news"] = sy

        clip = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(clip)
        y = gy_top - sy
        for k, txt in lines:
            h = 30 if k == "h" else 12 if k == "gap" else line_h
            if y + h >= gy_top - 4 and y <= gy_bot + 4:
                if k == "h":
                    self._txt(cd, (px0 + 28, y + 14), txt, 15, pal["gold_hi"], bold=True, anchor="lm")
                elif k == "i":
                    self._txt(cd, (px0 + 38, y + 11), txt, 12, pal["fg"], anchor="lm", max_w=self.CT_W - 84)
            y += h
        img.alpha_composite(clip.crop((px0, gy_top, px1, gy_bot)), (px0, gy_top))
        self._draw_scrollbar(img, px1 - 10, gy_top, gy_bot, sy, self._max_scroll["news"], view_h, pal)

    def _btn(self, img, d, box, label, hid, fn, pal, primary=False, font_px=13):
        hov = (self._hover_id == hid)
        if primary:
            top, bot = (pal["crimson_h_top"], pal["crimson_h_bot"]) if hov else (pal["crimson_top"], pal["crimson_bot"])
            et, eb = pal["crimson_edge_top"], pal["crimson_edge_bot"]
            tc = pal["on_crimson"]
        else:
            top, bot = (pal["row_hover"], pal["row_hover"]) if hov else (pal["btn"], pal["row"])
            et, eb = (pal["gold_hi"] if hov else pal["row_border"]), pal["row_border"]
            tc = pal["fg"]
        _draw_panel(img, box, 10, top, bot, et, eb, 1)
        self._txt(d, ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), label, font_px, tc, bold=True, anchor="mm", max_w=box[2] - box[0] - 16)
        self._hit(*box, hid, fn)

    def _draw_toggle(self, img, d, right_x: int, cy: int, on: bool, hid: str, fn, pal: dict):
        x0, y0, x1, y1 = right_x - 46, cy - 12, right_x, cy + 12
        if on:
            _draw_panel(img, (x0, y0, x1, y1), 12, pal["crimson_top"], pal["crimson_bot"], pal["gold"], pal["crimson_top"], 1)
            kx = x1 - 21
        else:
            _draw_panel(img, (x0, y0, x1, y1), 12, pal["trough"], pal["trough"], pal["row_border"], pal["row_border"], 1)
            kx = x0 + 3
        d.ellipse((kx, cy - 9, kx + 18, cy + 9), fill=(*pal["on_crimson"], 255))
        self._hit(x0 - 8, y0 - 4, x1 + 8, y1 + 4, hid, fn)

    def _get_tex_mode(self) -> str:
        s = self.state
        if s.get("hd_textures"):
            return "hd"
        if s.get("tex_nearest"):
            return "pp"
        return "orig"

    def _set_tex_mode(self, mode: str):
        self.state["hd_textures"] = (mode == "hd")
        self.state["tex_nearest"] = (mode == "pp")

    def _current_preset(self) -> str:
        s = self.state
        tm = self._get_tex_mode()
        if s.get("render_scale") == 2 and not s.get("fsr") and tm == "orig":
            return "light"
        if s.get("render_scale") == 3 and tm == "hd" and not s.get("frame_gen"):
            return "rec"
        if s.get("render_scale") == 6 and tm == "hd" and s.get("fsr") and s.get("full_res_world"):
            return "max"
        return "custom"

    def _apply_preset(self, delta: int):
        order = ["light", "rec", "max"]
        cur = self._current_preset()
        idx = (order.index(cur) + delta) % len(order) if cur in order else 1
        p = order[idx]
        if p == "light":
            self.state.update(render_scale=2, native_res=False, fsr=False, full_res_world=False, frame_gen=False)
            self._set_tex_mode("orig")
        elif p == "rec":
            self.state.update(render_scale=3, native_res=False, fsr=False, full_res_world=True, frame_gen=False)
            self._set_tex_mode("hd")
        else:
            self.state.update(render_scale=6, native_res=False, fsr=True, full_res_world=True, frame_gen=False)
            self._set_tex_mode("hd")
        self._persist_state()

    def _draw_video(self, img: Image.Image, d: ImageDraw.ImageDraw, pal: dict):
        self._txt(d, (self.CT_X + 2, 34), self._u("nav_video"), 26, pal["fg"], bold=True, anchor="lm", shadow=True)
        px0, py0, px1, py1 = self.CT_X, 66, self.CT_X + self.CT_W, self.H - 46
        _draw_panel(img, (px0, py0, px1, py1), 16, pal["panel"], (*pal["base"], 240),
                    pal["border_top"], pal["border_bot"], 2, diamonds=pal["diamond"])

        s = self.state
        preset_map = {"light": self._u("p_light"), "rec": self._u("p_rec"), "max": self._u("p_max"), "custom": self._u("p_custom")}
        ws_vals = ["native", "21:9", "32:9", "window"]
        ws_lbls = {"native": "16:9", "21:9": "21:9", "32:9": "32:9", "window": self._t("ws_window")}
        hud_vals = ["edges", "16:9", "stretch"]
        hud_lbls = {"edges": self._t("hud_edges"), "16:9": self._t("hud_center"), "stretch": self._t("hud_stretch")}
        fit_vals = ["fit", "stretch", "fill"]
        fit_lbls = {"fit": self._t("fit_fit"), "stretch": self._t("fit_stretch"), "fill": self._t("fit_fill")}
        tm_vals = ["hd", "pp", "orig"]
        tm_lbls = {"hd": self._u("tm_hd"), "pp": self._u("tm_pp"), "orig": self._u("tm_orig")}
        gt_vals = ["en", "pt-BR"]
        gt_lbls = {"en": "English (USA)", "pt-BR": "Português (Brasil)"}

        def step_choice(key, vals, delta):
            cur = s.get(key, vals[0])
            i = vals.index(cur) if cur in vals else 0
            s[key] = vals[(i + delta) % len(vals)]
            if key == "game_text":
                self.cfg["game_text"] = s[key]
                self.core.save_config(self.cfg)
            self._persist_state()

        def step_tm(delta):
            cur = self._get_tex_mode()
            i = tm_vals.index(cur) if cur in tm_vals else 0
            self._set_tex_mode(tm_vals[(i + delta) % len(tm_vals)])
            self._persist_state()

        def toggle_key(key):
            s[key] = not bool(s.get(key))
            if key == "native_res":
                self.cfg["native_res"] = s[key]
                self.core.save_config(self.cfg)
            self._persist_state()

        sh_pct = int(round(float(s.get("sharpen", 0.35)) * 100))
        rows = [
            (self._u("preset"),     preset_map[self._current_preset()], lambda: self._apply_preset(-1), lambda: self._apply_preset(1)),
            (self._u("game_lang"),  gt_lbls.get(s.get("game_text", "en"), "English (USA)"), lambda: step_choice("game_text", gt_vals, -1), lambda: step_choice("game_text", gt_vals, 1)),
            (self._u("display"),    self._u("on") if s.get("fullscreen") else self._u("off"), lambda: toggle_key("fullscreen"), lambda: toggle_key("fullscreen")),
            (self._u("native_res"), self._u("on") if s.get("native_res") else self._u("off"), lambda: toggle_key("native_res"), lambda: toggle_key("native_res")),
            (self._u("int_res"),    f"{s.get('render_scale', 3)}×  ({960*s.get('render_scale',3)}×{544*s.get('render_scale',3)})",
             lambda: (s.__setitem__("render_scale", max(1, s.get("render_scale", 3) - 1)), self._persist_state()),
             lambda: (s.__setitem__("render_scale", min(6, s.get("render_scale", 3) + 1)), self._persist_state())),
            (self._u("aspect"),     ws_lbls.get(s.get("aspect_ratio", "native"), "16:9"), lambda: step_choice("aspect_ratio", ws_vals, -1), lambda: step_choice("aspect_ratio", ws_vals, 1)),
            (self._u("hud"),        hud_lbls.get(s.get("hud_layout", "edges"), ""), lambda: step_choice("hud_layout", hud_vals, -1), lambda: step_choice("hud_layout", hud_vals, 1)),
            (self._u("fit"),        fit_lbls.get(s.get("aspect", "fit"), ""), lambda: step_choice("aspect", fit_vals, -1), lambda: step_choice("aspect", fit_vals, 1)),
            (self._u("fps"),        "60 FPS" if int(s.get("frame_rate", 60)) >= 60 else "30 FPS",
             lambda: (s.__setitem__("frame_rate", 30 if int(s.get("frame_rate", 60)) >= 60 else 60), self._persist_state()),
             lambda: (s.__setitem__("frame_rate", 30 if int(s.get("frame_rate", 60)) >= 60 else 60), self._persist_state())),
            (self._u("tex_mode"),   tm_lbls.get(self._get_tex_mode(), "HD"), lambda: step_tm(-1), lambda: step_tm(1)),
            (self._u("fsr"),        self._u("on") if s.get("fsr") else self._u("off"), lambda: toggle_key("fsr"), lambda: toggle_key("fsr")),
            (self._u("sharpen"),    f"{sh_pct}%",
             lambda: (s.__setitem__("sharpen", round(max(0.0, float(s.get("sharpen", 0.35)) - 0.10), 2)), self._persist_state()),
             lambda: (s.__setitem__("sharpen", round(min(1.0, float(s.get("sharpen", 0.35)) + 0.10), 2)), self._persist_state())),
            (self._u("fullres"),    self._u("on") if s.get("full_res_world") else self._u("off"), lambda: toggle_key("full_res_world"), lambda: toggle_key("full_res_world")),
            (self._u("framegen"),   self._u("on") if s.get("frame_gen") else self._u("off"), lambda: toggle_key("frame_gen"), lambda: toggle_key("frame_gen")),
            (self._u("dump"),       self._u("on") if s.get("texture_dump") else self._u("off"), lambda: toggle_key("texture_dump"), lambda: toggle_key("texture_dump")),
        ]

        gy_top, gy_bot = py0 + 16, py1 - 62
        view_h = gy_bot - gy_top
        rh, gap = 36, 4
        total_h = len(rows) * (rh + gap)
        self._max_scroll["video"] = max(0, total_h - view_h)
        sy = min(self._scroll_y["video"], self._max_scroll["video"])
        self._scroll_y["video"] = sy

        clip = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(clip)
        for i, (lbl, val, fn_prev, fn_next) in enumerate(rows):
            ry = gy_top + i * (rh + gap) - sy
            if ry + rh < gy_top - 4 or ry > gy_bot + 4:
                continue
            bx0, bx1 = px0 + 18, px1 - 18
            hid_l, hid_r = f"vid_l_{i}", f"vid_r_{i}"
            hov = self._hover_id in (hid_l, hid_r)
            _draw_panel(clip, (bx0, ry, bx1, ry + rh), 9, pal["row_hover"] if hov else pal["row"],
                        pal["row_hover"] if hov else pal["row"],
                        pal["row_border_hover"] if hov else pal["row_border"], pal["row_border"], 1)
            self._txt(cd, (bx0 + 18, ry + rh // 2), lbl, 13, pal["fg"], bold=True, anchor="lm")
            vx_mid = bx1 - 165
            self._txt(cd, (bx1 - 310, ry + rh // 2), "<", 15, pal["gold_hi"] if self._hover_id == hid_l else pal["soft"], bold=True, anchor="mm")
            self._txt(cd, (vx_mid, ry + rh // 2), val, 13, pal["gold_hi"], bold=True, anchor="mm", max_w=240)
            self._txt(cd, (bx1 - 24, ry + rh // 2), ">", 15, pal["gold_hi"] if self._hover_id == hid_r else pal["soft"], bold=True, anchor="mm")
            if ry >= gy_top and ry + rh <= gy_bot:
                self._hit(bx1 - 340, ry, vx_mid, ry + rh, hid_l, fn_prev)
                self._hit(vx_mid, ry, bx1, ry + rh, hid_r, fn_next)
        img.alpha_composite(clip.crop((px0, gy_top, px1, gy_bot)), (px0, gy_top))
        self._draw_scrollbar(img, px1 - 10, gy_top, gy_bot, sy, self._max_scroll["video"], view_h, pal)

        # Barra de acoes de video no rodape do card
        by = py1 - 48
        bw = (self.CT_W - 60) // 4
        btns = [
            (self._u("apply_res"), "v_res", self._use_monitor_res),
            (self._u("upscale"),   "v_up",  self._upscale),
            (self._u("pack_zip"),  "v_zip", self._import_tex_zip),
            (self._u("open_tex"),  "v_dir", self._open_textures),
        ]
        for i, (lbl, hid, fn) in enumerate(btns):
            bx = px0 + 18 + i * (bw + 8)
            self._btn(img, d, (bx, by, bx + bw, by + 34), lbl, hid, fn, pal, font_px=11)

    def _draw_controls(self, img: Image.Image, d: ImageDraw.ImageDraw, pal: dict):
        self._txt(d, (self.CT_X + 2, 34), self._u("nav_ctrl"), 26, pal["fg"], bold=True, anchor="lm", shadow=True)
        px0, py0, px1, py1 = self.CT_X, 66, self.CT_X + self.CT_W, self.H - 46
        _draw_panel(img, (px0, py0, px1, py1), 16, pal["panel"], (*pal["base"], 240),
                    pal["border_top"], pal["border_bot"], 2, diamonds=pal["diamond"])

        self._txt(d, (px0 + 22, py0 + 28), self._u("ctrl_head"), 13, pal["soft"], anchor="lm", max_w=self.CT_W - 44)

        col_w = (self.CT_W - 48) // 2
        y_base = py0 + 54
        li = LANG_IDX.get(self.state.get("ui_lang", "en"), 1)
        for i, (lbls, key_txt) in enumerate(KEY_ROWS):
            r, c = divmod(i, 2)
            bx = px0 + 18 + c * (col_w + 12)
            by = y_base + r * 54
            _draw_panel(img, (bx, by, bx + col_w, by + 44), 10, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
            if isinstance(key_txt, tuple):
                key_txt = key_txt[li]
            self._txt(d, (bx + 16, by + 22), lbls[li], 13, pal["fg"], bold=True, anchor="lm")
            self._txt(d, (bx + col_w - 16, by + 22), key_txt, 13, pal["gold_hi"], bold=True, anchor="rm")

        # Opcoes de jogo: Pular abertura & Idioma do texto
        oy = y_base + 6 * 54 + 16
        _draw_panel(img, (px0 + 18, oy, px0 + 18 + col_w, oy + 52), 10, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
        self._txt(d, (px0 + 34, oy + 26), self._u("skip_intro"), 14, pal["fg"], bold=True, anchor="lm")
        self._draw_toggle(img, d, px0 + col_w, oy + 26, bool(self.state.get("skip_movies")), "c_skip",
                          lambda: (self.state.__setitem__("skip_movies", not self.state.get("skip_movies")), self._persist_state()), pal)

        bx2 = px0 + 18 + col_w + 12
        _draw_panel(img, (bx2, oy, bx2 + col_w, oy + 52), 10, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
        self._txt(d, (bx2 + 16, oy + 26), self._u("game_lang"), 13, pal["fg"], bold=True, anchor="lm")
        gt = self.state.get("game_text", "en")
        self._btn(img, d, (bx2 + col_w - 148, oy + 10, bx2 + col_w - 12, oy + 42),
                  "Português" if gt == "pt-BR" else "English (USA)", "c_gt", self._toggle_game_text, pal, font_px=12)

    def _draw_saves(self, img: Image.Image, d: ImageDraw.ImageDraw, pal: dict):
        self._txt(d, (self.CT_X + 2, 34), self._u("nav_saves"), 26, pal["fg"], bold=True, anchor="lm", shadow=True)
        px0, py0, px1, py1 = self.CT_X, 66, self.CT_X + self.CT_W, self.H - 46
        _draw_panel(img, (px0, py0, px1, py1), 16, pal["panel"], (*pal["base"], 240),
                    pal["border_top"], pal["border_bot"], 2, diamonds=pal["diamond"])

        # Save atual + botoes
        self._txt(d, (px0 + 24, py0 + 22), self._u("cur_save"), 12, pal["gold_hi"], bold=True, anchor="lm")
        latest = self._latest_slot()
        if latest:
            s_ic = self._get_save_icon(latest["icon"])
            if s_ic:
                img.paste(_fit_cover(s_ic, 128, 72), (px0 + 24, py0 + 36), _rounded_mask(128, 72, 10))
                d.rounded_rectangle((px0 + 23, py0 + 35, px0 + 152, py0 + 108), radius=10, outline=(*pal["gold"], 190), width=1)
            self._txt(d, (px0 + 168, py0 + 50), latest["sub"], 16, pal["fg"], bold=True, anchor="lm", max_w=320)
            l1 = " • ".join(latest["details"][:2]) if latest["details"] else latest["title"]
            l2 = latest["dt"].strftime("%d/%m/%Y %H:%M" if self.state.get("ui_lang") == "pt-BR" else "%Y-%m-%d %H:%M")
            self._txt(d, (px0 + 168, py0 + 74), l1, 12, pal["soft"], anchor="lm", max_w=320)
            self._txt(d, (px0 + 168, py0 + 95), f"{self._u('slot_lbl')} {(latest['slot'] or 0) + 1} • {l2}", 12, pal["dim"], anchor="lm")
        else:
            self._txt(d, (px0 + 24, py0 + 68), self._u("no_save"), 14, pal["soft"], anchor="lm")

        # Botoes a direita
        bx0, bx1 = px1 - 266, px1 - 22
        self._btn(img, d, (bx0, py0 + 16, bx1, py0 + 48), self._u("backup_now"), "s_bak", self._save_backup, pal, primary=True)
        self._btn(img, d, (bx0, py0 + 54, bx1, py0 + 84), self._u("saves_dir"), "s_dir", self._open_saves, pal)
        mid = (bx0 + bx1) // 2
        self._btn(img, d, (bx0, py0 + 90, mid - 3, py0 + 120), self._u("import_zip"), "s_imp", self._save_import, pal, font_px=12)
        self._btn(img, d, (mid + 3, py0 + 90, bx1, py0 + 120), self._u("export_zip"), "s_exp", self._save_export, pal, font_px=12)

        # Slots atuais (compacto)
        slots = self._slot_list()
        sy_hdr = py0 + 138
        self._txt(d, (px0 + 24, sy_hdr), f"{self._u('slots_cur')} ({len(slots)})", 15, pal["fg"], bold=True, anchor="lm")
        chip_x = px0 + 24
        for sl in slots[:4]:
            cw = (self.CT_W - 66) // 4
            _draw_panel(img, (chip_x, sy_hdr + 14, chip_x + cw, sy_hdr + 54), 9, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
            self._txt(d, (chip_x + 12, sy_hdr + 28), f"{self._u('slot_lbl')} {(sl['slot'] or 0) + 1}", 12, pal["gold_hi"], bold=True, anchor="lm")
            self._txt(d, (chip_x + 12, sy_hdr + 44), sl["sub"], 10, pal["soft"], anchor="lm", max_w=cw - 20)
            chip_x += cw + 6

        # Lista de backups com scroll
        by_hdr = sy_hdr + 74
        self._txt(d, (px0 + 24, by_hdr), self._u("backups"), 16, pal["fg"], bold=True, anchor="lm")
        self._txt(d, (px0 + 24, by_hdr + 20), self._u("backup_info"), 11, pal["soft"], anchor="lm", max_w=self.CT_W - 50)
        bks = self._backup_list()
        gy_top, gy_bot = by_hdr + 34, py1 - 14
        view_h = gy_bot - gy_top
        rh, gap = 52, 8
        total_h = len(bks) * (rh + gap)
        self._max_scroll["saves"] = max(0, total_h - view_h)
        sy = min(self._scroll_y["saves"], self._max_scroll["saves"])
        self._scroll_y["saves"] = sy

        if not bks:
            self._txt(d, (px0 + 24, gy_top + 26), self._u("no_backups"), 13, pal["soft"], anchor="lm")
            return

        clip = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(clip)
        for i, bk in enumerate(bks):
            ry = gy_top + i * (rh + gap) - sy
            if ry + rh < gy_top - 4 or ry > gy_bot + 4:
                continue
            bx_l, bx_r = px0 + 20, px1 - 20
            _draw_panel(clip, (bx_l, ry, bx_r, ry + rh), 10, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
            self._txt(cd, (bx_l + 16, ry + 18), bk["dt"].strftime("%d/%m/%Y  %H:%M" if self.state.get("ui_lang") == "pt-BR" else "%Y-%m-%d  %H:%M"),
                      13, pal["fg"], bold=True, anchor="lm")
            kind = "AUTO" if bk["auto"] else "MANUAL"
            self._txt(cd, (bx_l + 16, ry + 36), f"{kind} • {bk['size_kb']} KB • {bk['name']}", 11, pal["soft"], anchor="lm", max_w=bx_r - bx_l - 150)
            rbtn = (bx_r - 122, ry + 10, bx_r - 12, ry + 42)
            hid = f"bk_res_{i}"
            hov = (self._hover_id == hid)
            _draw_panel(clip, rbtn, 8, pal["row_hover"] if hov else pal["btn"], pal["row"],
                        pal["gold_hi"] if hov else pal["row_border"], pal["row_border"], 1)
            self._txt(cd, ((rbtn[0] + rbtn[2]) // 2, (rbtn[1] + rbtn[3]) // 2), self._u("restore"), 12, pal["fg"], bold=True, anchor="mm")
            if ry >= gy_top and ry + rh <= gy_bot:
                self._hit(*rbtn, hid, lambda p=bk["path"]: self._restore_specific_backup(p))
        img.alpha_composite(clip.crop((px0, gy_top, px1, gy_bot)), (px0, gy_top))
        self._draw_scrollbar(img, px1 - 10, gy_top, gy_bot, sy, self._max_scroll["saves"], view_h, pal)

    def _draw_extras(self, img: Image.Image, d: ImageDraw.ImageDraw, pal: dict):
        self._txt(d, (self.CT_X + 2, 34), self._u("nav_extras"), 26, pal["fg"], bold=True, anchor="lm", shadow=True)
        px0, py0, px1, py1 = self.CT_X, 66, self.CT_X + self.CT_W, self.H - 46
        _draw_panel(img, (px0, py0, px1, py1), 16, pal["panel"], (*pal["base"], 240),
                    pal["border_top"], pal["border_bot"], 2, diamonds=pal["diamond"])

        cards = [
            (self._u("ex_quick"),  self._u("ex_quick_d"),  "ex_quick",  self._quick_install),
            (self._u("ex_prep"),   self._u("ex_prep_d"),   "ex_prep",   self._prepare),
            (self._u("ex_short"),  self._u("ex_short_d"),  "ex_short",  self._create_shortcut),
            (self._u("saves_dir"), self._u("ex_saves_d"),  "ex_saves",  self._open_saves),
            (self._u("open_tex"),  self._u("ex_tex_d"),    "ex_tex",    self._open_textures),
            (self._u("pack_zip"),  self._u("ex_pack_d"),   "ex_pack",   self._import_tex_zip),
            (self._u("ex_cache"),  self._u("ex_cache_d"),  "ex_cache",  self._clear_cache),
            (self._u("ex_logs"),   self._u("ex_logs_d"),   "ex_logs",   self._open_logs),
            (self._u("tr_reset"),  self._u("tr_reset_d"),  "ex_trres",  self._reset_trophies),
            (self._u("ex_readme"), self._u("ex_readme_d"), "ex_readme", self._open_readme),
        ]
        col_w = (self.CT_W - 48) // 2
        for i, (title, sub, hid, fn) in enumerate(cards):
            r, c = divmod(i, 2)
            bx = px0 + 18 + c * (col_w + 12)
            by = py0 + 18 + r * 66
            hov = (self._hover_id == hid)
            _draw_panel(img, (bx, by, bx + col_w, by + 56), 11,
                        pal["row_hover"] if hov else pal["row"],
                        pal["row_hover"] if hov else pal["row"],
                        pal["row_border_hover"] if hov else pal["row_border"], pal["row_border"], 1)
            self._txt(d, (bx + 18, by + 20), title, 14, pal["fg"], bold=True, anchor="lm")
            self._txt(d, (bx + 18, by + 39), sub, 11, pal["soft"], anchor="lm", max_w=col_w - 30)
            self._hit(bx, by, bx + col_w, by + 56, hid, fn)

        # Watchdog compacto
        wy = py0 + 18 + (len(cards) + 1) // 2 * 66 + 8
        _draw_panel(img, (px0 + 18, wy, px1 - 18, wy + 58), 11, pal["row"], pal["row"], pal["row_border"], pal["row_border"], 1)
        self._txt(d, (px0 + 36, wy + 20), self._u("wd_short"), 13, pal["gold_hi"], bold=True, anchor="lm")
        self._txt(d, (px0 + 36, wy + 39), f"{self.state.get('watchdog_minutes', 20)} {self._u('min')}", 12, pal["soft"], anchor="lm")
        self._btn(img, d, (px0 + 230, wy + 16, px0 + 262, wy + 42), "-", "wd_m", lambda: self._bump_wd(-5), pal, font_px=14)
        self._btn(img, d, (px0 + 268, wy + 16, px0 + 300, wy + 42), "+", "wd_p", lambda: self._bump_wd(5), pal, font_px=14)
        if self.shutdown_until or self.wd_fired:
            self._btn(img, d, (px1 - 280, wy + 13, px1 - 92, wy + 45), self._u("wd_cancel"), "wd_can", self._cancel_shutdown, pal, primary=True, font_px=12)
        self._draw_toggle(img, d, px1 - 34, wy + 29, bool(self.state.get("watchdog_enabled", True)), "wd_on", self._toggle_wd, pal)

        # Instalacao
        iy = wy + 78
        self._txt(d, (px0 + 22, iy), self._u("install"), 15, pal["fg"], bold=True, anchor="lm")
        installed = self.core.is_installed(self.paths)
        pt_p = self.paths.get("start_pt")
        pt_ok = bool(pt_p and Path(pt_p).is_file())
        hd_dir = self.paths.get("hd")
        v3k_dir = self.paths.get("vita3k")
        pp_dir = self.paths.get("pixel_perfeito")
        hd_n = sum(1 for _ in Path(hd_dir).rglob("*.png")) if hd_dir and Path(hd_dir).is_dir() else 0
        v3k_n = sum(1 for _ in Path(v3k_dir).rglob("*.png")) if v3k_dir and Path(v3k_dir).is_dir() else 0
        pp_n = sum(1 for _ in Path(pp_dir).rglob("*.png")) if pp_dir and Path(pp_dir).is_dir() else 0
        tr_n = len(self._ensure_trophies())
        checks = [
            (self._u("chk_game"), installed),
            (self._u("chk_tr"),   pt_ok),
            (f"HD/Vita3K ({v3k_n or hd_n})", (v3k_n + hd_n) > 0),
            (f"{self._u('chk_pp')} ({pp_n})", pp_n > 0),
            (f"{self._u('chk_tro')} ({tr_n})", tr_n > 0),
        ]
        cx = px0 + 24
        f_chk = _font(12, bold=True, ja=self._is_ja())
        for lbl, ok in checks:
            cy_c = iy + 30
            col = (*pal["green"], 255) if ok else (*pal["dim"], 255)
            if ok:
                d.line((cx, cy_c + 1, cx + 4, cy_c + 5), fill=col, width=3)
                d.line((cx + 4, cy_c + 5, cx + 11, cy_c - 4), fill=col, width=3)
            else:
                d.line((cx + 1, cy_c - 4, cx + 9, cy_c + 4), fill=col, width=2)
                d.line((cx + 1, cy_c + 4, cx + 9, cy_c - 4), fill=col, width=2)
            self._txt(d, (cx + 17, cy_c), lbl, 12, pal["fg"] if ok else pal["soft"], bold=ok, anchor="lm")
            bb = d.textbbox((0, 0), lbl, font=f_chk)
            cx += (bb[2] - bb[0]) + 42
        path_txt = str(self.paths.get("recomp") or self.core.PORT_DIR)
        self._txt(d, (px0 + 22, iy + 62), path_txt, 11, pal["dim"], anchor="lm", max_w=self.CT_W - 44)

    # --- Eventos mouse / scroll ---
    def _find_hit(self, x, y):
        for x0, y0, x1, y1, hid, fn in reversed(self._hits):
            if x0 <= x <= x1 and y0 <= y <= y1:
                return hid, fn
        return None, None

    def _on_motion(self, e):
        hid, _ = self._find_hit(e.x, e.y)
        if hid != self._hover_id:
            self._hover_id = hid
            self.cv.configure(cursor="hand2" if hid else "")
            self._render()

    def _on_leave(self, _e):
        if self._hover_id is not None:
            self._hover_id = None
            self.cv.configure(cursor="")
            self._render()

    def _on_down(self, e):
        hid, fn = self._find_hit(e.x, e.y)
        if hid:
            self._pressed_fn = fn
            self._dragging = False
        else:
            self._pressed_fn = None
            self._dragging = True
            self._drag_off = (e.x_root - self.winfo_x(), e.y_root - self.winfo_y())

    def _on_drag(self, e):
        if getattr(self, "_dragging", False):
            self.geometry(f"+{e.x_root - self._drag_off[0]}+{e.y_root - self._drag_off[1]}")

    def _on_up(self, e):
        fn = getattr(self, "_pressed_fn", None)
        self._pressed_fn = None
        self._dragging = False
        if fn:
            fn()

    def _on_wheel(self, e):
        if self.page in self._scroll_y:
            step = -int(e.delta / 120) * 44
            self._scroll_y[self.page] = max(0, min(self._max_scroll.get(self.page, 0), self._scroll_y[self.page] + step))
            self._render()

    # --- Acoes ---
    def _troca_titulo(self):
        if self._game_running() or self.task_proc or self.dl:
            return
        self._usa_titulo(next(t for t in self.core.TITULOS if t != self.core.TITLE_ID))

    def _usa_titulo(self, titulo: str):
        self.core.usa_titulo(titulo, self.cfg)
        self.paths = self.core.resolve_paths()
        self.state = self.core.load_state(self.paths, self.cfg)
        self.tr_list = None
        self.tr_icon_cache.clear()
        self._load_assets()
        self._render()

    def _goto(self, pid: str):
        self.page = pid
        if pid == "trophy":
            self.tr_list = None
        self._render()

    def _set_lang(self, code: str):
        self.state["ui_lang"] = code
        self.cfg["ui_lang"] = code
        self.core.save_config(self.cfg)
        self._render()

    def _set_theme(self, mode: str):
        self.cfg["tema"] = mode
        self.core.save_config(self.cfg)
        self._render()

    def _set_tr_filter(self, idx: int):
        self.tr_filter = idx
        self._scroll_y["trophy"] = 0
        self._render()

    def _toggle_game_text(self):
        nxt = "en" if self.state.get("game_text") == "pt-BR" else "pt-BR"
        self.state["game_text"] = nxt
        self.cfg["game_text"] = nxt
        self.core.save_config(self.cfg)
        self._persist_state()

    def _toggle_auto_upd(self):
        self.cfg["avisar_versao"] = not bool(self.cfg.get("avisar_versao", True))
        self.core.save_config(self.cfg)
        self._render()

    def _toggle_wd(self):
        self.state["watchdog_enabled"] = not bool(self.state.get("watchdog_enabled", True))
        self._persist_state()

    def _bump_wd(self, delta: int):
        self.state["watchdog_minutes"] = max(1, min(240, int(self.state.get("watchdog_minutes", 20)) + delta))
        self._persist_state()

    def _persist_state(self):
        try:
            self.core.apply_state(self.paths, self.state, self.cfg)
        except Exception as e:
            self.msg_text = str(e)
        self._render()

    def _use_monitor_res(self):
        sc, hpx = self.core.screen_scale()
        self.state["render_scale"] = sc
        self.state["native_res"] = True
        self.cfg["native_res"] = True
        self.core.save_config(self.cfg)
        self.msg_text = f"{hpx}p → {sc}× ({960*sc}×{544*sc})"
        self._persist_state()

    def _game_running(self) -> bool:
        return bool(self.proc and self.proc.poll() is None)

    def _play(self):
        if self.task_proc:
            self.msg_text = self._t("starting_msg")
            self._render()
            return
        if self._game_running():
            self.core.bring_to_front(self.proc.pid)
            self.msg_text = self._t("running_msg")
            self._render()
            return
        if not self.core.NO_RECOMPLAUNCHER and not self.avisou_antigo and self.core.jogo_antigo(self.paths):   # (la, o proprio RecompLauncher pede)
            self.avisou_antigo = True
            if messagebox.askyesno(self._u("ex_prep"), self._u("antigo_q")):
                self._prepare()
                return
        if self.state.get("native_res"):
            self.state["render_scale"], _ = self.core.screen_scale()
        self._auto_backup_before_play()
        try:
            self.core.apply_state(self.paths, self.state, self.cfg)
            self.proc, self.logf, _cmd = self.core.launch_game(self.paths, self.state, self.cfg)
        except Exception as e:
            self.proc = self.logf = None
            messagebox.showerror(self._t("error"), str(e))
            return
        self.wd_fired = False
        self.no_window_since = self.hung_since = self.shutdown_until = None
        self.msg_text = self._t("status_running").format(pid=self.proc.pid)
        self._render()

    def _run_task(self, kind: str, script: Path, args: list[str], log_name: str):
        if not self.paths.get("nativ"):
            messagebox.showerror(self._t("error"), self._t("status_no_nativ"))
            return
        if self.task_proc:
            return
        os.environ["DISGAEA3_TITULO"] = self.core.TITLE_ID   # (ampliar_texturas.py)
        cmd = self.core.python_command(self.paths.get("nativ"))
        if not cmd:
            messagebox.showerror(self._t("error"), self._t("status_no_python"))
            return
        logf = open(self.core.DADOS_DIR / log_name, "wb")
        try:
            self.task_proc = subprocess.Popen(cmd + [str(script)] + args, cwd=str(self.core.PORT_DIR), env=dict(os.environ, PYTHONUNBUFFERED="1"),
                                              stdout=logf, stderr=subprocess.STDOUT, creationflags=self.core.NO_WINDOW)
        except Exception as e:
            logf.close()
            messagebox.showerror(self._t("error"), str(e))
            return
        self.task_logf = logf
        self.task_kind = kind
        self.task_t0 = time.time()
        self.andamento = self.core.recomplauncher.Andamento() if kind == "prepare" else self.core.recomplauncher.Andamento(kind, 0.0, 1.0)
        self.task_log, self.task_pos = self.core.DADOS_DIR / log_name, 0
        self._mostra_progresso(self.task_proc)

    # --- Downloads do que falta (Project Nativ, resto do port) ---
    dl = None   # o download em andamento: {"passo", "fim", "erro", "res", "parar"}

    def _start_dl(self, fn, ao_fim):
        dl = self.dl = {"passo": None, "fim": False, "erro": None, "res": None, "parar": False}

        def trabalho():
            try:
                dl["res"] = fn(lambda *p: dl.__setitem__("passo", p), lambda: dl["parar"])
            except Exception as e:
                dl["erro"] = e
            dl["fim"] = True

        import threading
        threading.Thread(target=trabalho, daemon=True).start()
        self._poll_dl(ao_fim)

    def _poll_dl(self, ao_fim):
        dl = self.dl
        if dl["passo"]:
            etapa, a, b = dl["passo"]
            self.msg_text = self._u("dl_" + etapa).format(pct=a * 100 // max(1, b), a=a >> 20, b=b >> 20)
        if not dl["fim"]:
            self._render()
            self.after(400, lambda: self._poll_dl(ao_fim))
            return
        self.dl = None
        e = dl["erro"]
        if e is None:
            ao_fim(dl["res"])
            return
        self.msg_text = self._u("dl_e_" + str(e)) if isinstance(e, self.core.ErroBaixar) else str(e)
        self.core.log(f"download: {type(e).__name__}: {e}")
        self._render()
        if str(e) != "cancelado":
            messagebox.showerror(self._t("error"), self.msg_text)

    def _pode_instalar(self) -> bool:
        """nada em andamento e o port completo; senao cuida disso e devolve False"""
        if self._game_running():
            messagebox.showinfo(self._t("info"), self._t("saves_running"))
            return False
        if self.task_proc:
            return False
        if self.dl:
            if messagebox.askyesno(self._t("info"), self._u("dl_parar")) and self.dl:
                self.dl["parar"] = True
            return False
        if self.core.port_incompleto():
            if exe := self.core.port_ao_lado():
                self._abre_port(exe)
            elif self.core.zip_ao_lado() or messagebox.askyesno(self._u("ex_quick"), self._u("qi_port").format(v=self.core.versao_instalada(), p=self.core.PORT_DIR)):
                self._start_dl(self.core.instala_port, self._abre_port)
            return False
        self.paths = self.core.resolve_paths()   # a pessoa pode ter posto o Nativ ao lado com o launcher aberto
        return True

    def _abre_port(self, exe):
        self.core.abre_port(exe)
        self.destroy()

    def _txt_nativ(self) -> str:
        return self._u("qi_nativ").format(v=self.core.NATIV_VER, mb=self.core.NATIV_TAM >> 20, p=self.core.PORT_DIR.parent)

    def _pede_atualizacao(self):
        """a pessoa aponta a atualizacao 1.01 (pasta ou arquivo); None se desistir"""
        while True:
            r = messagebox.askyesnocancel(self._u("qi_atualizacao"), self._u("qi_up"))
            if r is None:
                return None
            if r:
                escolha = filedialog.askdirectory(title=self._u("qi_atualizacao"))
                achada = self.core.pasta_atualizacao(escolha) if escolha else None
            else:
                escolha = filedialog.askopenfilename(title=self._u("qi_atualizacao"), filetypes=[
                    (self._u("qi_atualizacao"), "*.pkg *.zip *.vpk"), (self._t("all_files"), "*.*")])
                achada = Path(escolha) if escolha and self.core.tipo_instalacao(escolha) == "atualizacao" else None
            if achada:
                return achada
            if escolha:
                messagebox.showerror(self._u("qi_atualizacao"), self._u("qi_up_bad").format(p=escolha))

    def _pede_licenca(self) -> list[str]:
        """o .pkg cifrado sem licenca: a licenca da pessoa, ou a atualizacao ja descriptografada; [] se desistir"""
        while True:
            r = messagebox.askyesnocancel(self._u("qi_licenca"), self._u("qi_lic"))
            if r is None:
                return []
            if r:
                f = filedialog.askopenfilename(title=self._u("qi_licenca"), filetypes=[(self._u("qi_licenca"), "*.bin *.rif"), (self._t("all_files"), "*.*")])
                if f and self.core.tipo_instalacao(f) == "licenca":
                    return ["--licenca", f]
                ruim, escolha = "qi_lic_bad", f
            else:
                escolha = filedialog.askdirectory(title=self._u("qi_atualizacao"))
                achada = self.core.pasta_atualizacao(escolha) if escolha else None
                if achada:
                    return ["--atualizacao", str(achada)]   # (o preparar.py fica com o ultimo --atualizacao)
                ruim = "qi_up_bad"
            if escolha:
                messagebox.showerror(self._u("ex_quick"), self._u(ruim).format(p=escolha))

    def _roda_preparo(self, args: list[str]):
        self._args_preparo = args
        def segue(_res=None):
            self.paths = self.core.resolve_paths()
            self._run_task("prepare", self.core.PORT_DIR / "preparar.py", ["--nativ", str(self.paths["nativ"])] + args, "preparar_launcher.log")
        if self.paths.get("nativ"):
            segue()
        else:
            self._start_dl(self.core.instala_nativ, segue)

    def _prepare(self):
        if not self._pode_instalar():
            return
        da_bib = [] if self.core.dump_ao_lado() else self.core.args_da_biblioteca(self.paths)
        if not da_bib and not self.core.dump_ao_lado():
            self._quick_install()   # nada para preparar sozinho: a pessoa escolhe os arquivos
            return
        if not self.paths.get("nativ") and not messagebox.askyesno(self._u("ex_prep"), self._txt_nativ() + "\n\n" + self._u("qi_nativ_q")):
            return
        if da_bib:
            self._roda_preparo(da_bib)
            return
        fw = None if self.core.tem_firmware(self.paths) else self.core.acha_firmware()
        self._roda_preparo(["--firmware", str(fw)] if fw else [])

    def _quick_install(self):
        """Escolhe os arquivos do jogo de uma vez; o tipo de cada um sai do conteudo, o que falta e baixado e o preparar.py faz o resto."""
        if not self._pode_instalar():
            return
        fs = filedialog.askopenfilenames(title=self._u("ex_quick"), filetypes=[
            (self._u("qi_types"), "*.iso *.zip *.vpk *.pkg *.bin *.rif *.pup"), (self._t("all_files"), "*.*")])
        if not fs:
            return
        plano, ruins = self.core.planeja_instalacao(fs)
        if ruins:
            messagebox.showerror(self._u("ex_quick"), self._u("qi_bad") + "\n\n" + "\n".join(f"• {n}: {self._u('qi_b_' + m)}" for m, n in ruins))
            return
        if "jogo" in plano and "atualizacao" not in plano and self.core.falta_atualizacao(plano["jogo"]):
            up = self.core.acha_atualizacao({p.parent for p in plano.values()}, self.core.titulo_do_jogo(plano["jogo"])) or self._pede_atualizacao()
            if up is None:
                return
            plano["atualizacao"] = up
        if "firmware" not in plano and not self.core.tem_firmware(self.paths):
            fw = self.core.acha_firmware({p.parent for p in plano.values()})
            if fw is None:
                if messagebox.askyesno(self._u("ex_quick"), self._u("qi_fw")):
                    webbrowser.open(self.core.PAGINA_FIRMWARE)
                return
            plano["firmware"] = fw
        txt = "\n".join(f"• {self._u('qi_' + t)}: {plano[t].name}" for t in ("jogo", "atualizacao", "licenca", "firmware") if t in plano)
        if "jogo" not in plano:
            txt += "\n\n" + self._u("qi_nogame")
        if not self.paths.get("nativ"):
            txt += "\n\n" + self._txt_nativ()
        if not messagebox.askyesno(self._u("ex_quick"), txt + "\n\n" + self._u("qi_go")):
            return
        self._roda_preparo(self.core.args_instalacao(plano))

    def _reset_trophies(self):
        if self._game_running():
            messagebox.showwarning(self._t("info"), self._u("tr_reset_run"))
            return
        n = len(self.core.le_conquistas(self.paths))
        if not n:
            messagebox.showinfo(self._t("info"), self._u("tr_reset_no"))
            return
        if not messagebox.askyesno(self._u("tr_reset"), self._u("tr_reset_q").format(n=n), icon="warning", default="no"):
            return
        try:
            n, copia = self.core.redefinir_trofeus(self.paths)
        except OSError as e:
            messagebox.showerror(self._t("error"), str(e))
            return
        self._render()
        messagebox.showinfo(self._t("ok"), self._u("tr_reset_ok").format(n=n, p=copia))

    def _upscale(self):
        self._run_task("textures", self.core.PORT_DIR / "ampliar_texturas.py", ["--nativ", str(self.paths["nativ"])], "ampliar_launcher.log")

    def _import_tex_zip(self):
        if self._game_running():
            messagebox.showwarning(self._t("info"), self._t("tex_running"))
            return
        f = filedialog.askopenfilename(title=self._t("g_import_zip"), filetypes=[("ZIP", "*.zip"), (self._t("all_files"), "*.*")])
        if not f or not messagebox.askyesno(self._t("g_import_zip"), self._t("g_import_confirm")):
            return
        args = ["--origem", f, "--pasta", str(self.paths["textures"])]
        vdata = Path(self.paths["app0"]) / "Data"
        if vdata.is_dir():
            args += ["--vita-data", str(vdata)]
        self._run_task("vita3k", self.core.PORT_DIR / "vita3k_pack.py", args, "vita3k_launcher.log")

    def _open_textures(self):
        try:
            self.paths["textures"].mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.paths["textures"]))
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))

    def _open_saves(self):
        try:
            self.paths["saves"].mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.paths["saves"]))
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))

    def _save_backup(self):
        try:
            if not self.paths["saves"].is_dir() or not any(self.paths["saves"].iterdir()):
                raise RuntimeError(self._t("saves_empty"))
            self.core.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            dest = self.core.BACKUP_DIR / f"{self.core.TITLE_ID}_saves_{datetime.now():%Y%m%d-%H%M%S}.zip"
            self.core.zip_saves(self.paths["saves"], dest)
            self.msg_text = str(dest.name)
            self._render()
            messagebox.showinfo(self._t("ok"), str(dest))
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))

    def _restore_specific_backup(self, path: Path):
        if self._game_running():
            messagebox.showwarning(self._t("info"), self._t("saves_running"))
            return
        tem_saves = self.paths["saves"].is_dir() and any(self.paths["saves"].iterdir())
        if tem_saves:
            r = messagebox.askyesnocancel(self._t("saves_restore"), self._t("saves_confirm_restore"))
            if r is None:
                return
            mesclar = bool(r)
        else:
            mesclar = False
        try:
            n, tr = self.core.restore_saves(self.paths["saves"], path, mesclar=mesclar)
            self.msg_text = self._t("files_count").format(n=n)
            self._render()
            extra = "\n\n" + (self._u("tr_outra") if tr is None else self._u("tr_mais").format(n=tr)) if tr != 0 else ""
            messagebox.showinfo(self._t("ok"), f"{self._u('restore_ok')} ({n}){extra}")
        except RuntimeError as e:
            msg = self._t("saves_encrypted") if str(e) == "save_criptografado" else str(e)
            messagebox.showerror(self._t("error"), msg)
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))

    def _save_import(self):
        if self._game_running():
            messagebox.showwarning(self._t("info"), self._t("saves_running"))
            return
        f = filedialog.askopenfilename(title=self._t("saves_import"), filetypes=[("ZIP", "*.zip"), (self._t("all_files"), "*.*")])
        if not f:
            return
        self._restore_specific_backup(Path(f))

    def _save_export(self):
        if not self.paths["saves"].is_dir() or not any(self.paths["saves"].iterdir()):
            messagebox.showwarning(self._t("info"), self._t("saves_empty"))
            return
        d = filedialog.askdirectory(title=self._u("export_zip"))
        if not d:
            return
        try:
            dest = self.core.zip_saves(self.paths["saves"], Path(d) / f"{self.core.TITLE_ID}_saves_{datetime.now():%Y%m%d-%H%M%S}.zip")
            self.msg_text = str(dest.name)
            self._render()
            messagebox.showinfo(self._t("ok"), str(dest))
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))

    def _create_shortcut(self):
        if os.name != "nt":
            return
        target = self.core.PORT_DIR / "Disgaea3Launcher.exe"
        if not target.is_file():
            target = self.core.PORT_DIR / "iniciar.py"
        ps = (
            "$ws = New-Object -ComObject WScript.Shell; "
            "$lnk = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\\Disgaea 3 - Absence of Detention.lnk'); "
            f"$lnk.TargetPath = '{target}'; $lnk.WorkingDirectory = '{self.core.PORT_DIR}'; "
            f"$lnk.IconLocation = '{self.core.PORT_DIR / 'assets' / 'disgaea3.ico'}'; $lnk.Save()"
        )
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, creationflags=self.core.NO_WINDOW)
            self.msg_text = self._u("ex_short_ok")
            self._render()
            messagebox.showinfo(self._t("ok"), self._u("ex_short_ok"))
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))

    def _clear_cache(self):
        removed = 0
        recomp = self.paths.get("recomp")
        roots = [self.core.PORT_DIR / "_cache"]
        if recomp:
            roots += [Path(recomp) / "shader_cache", Path(recomp) / "cache", Path(recomp) / "dx_cache"]
        for r in roots:
            if r.is_dir():
                for f in r.rglob("*"):
                    if f.is_file():
                        try:
                            f.unlink()
                            removed += 1
                        except OSError:
                            pass
        self.msg_text = f"{self._u('ex_cache_ok')} ({removed})"
        self._render()
        messagebox.showinfo(self._t("ok"), self.msg_text)

    def _open_logs(self):
        """Junta os logs, as opcoes e os dados do PC em um ZIP e mostra o arquivo no Explorador."""
        try:
            dest, incluidos, _ = self.core.criar_relatorio(self.paths, self.cfg, rodando=self._game_running())
        except Exception as e:
            messagebox.showerror(self._t("error"), str(e))
            return
        self.msg_text = dest.name
        self._render()
        try:
            subprocess.Popen(f'explorer /select,"{dest}"')
        except OSError:
            pass
        msg = self._u("ex_logs_ok").format(p=dest)
        if "session.log" in incluidos:
            messagebox.showinfo(self._t("ok"), msg)
        else:
            messagebox.showwarning(self._t("info"), msg + "\n\n" + self._u("ex_logs_no"))

    def _open_readme(self):
        p = self.core.PORT_DIR / "LEIA-ME.md"
        if not p.is_file():
            p = self.core.PORT_DIR / "README.md"
        if p.is_file():
            os.startfile(str(p))

    def _check_updates(self, force: bool = False):
        if not force and not self.cfg.get("avisar_versao", True):
            return
        self.nova_estado = "procurando"
        self._render()

        def worker():
            try:
                nova, ok = self.core.busca_novidades()
                self.after(0, lambda: self._on_update_result(nova, "ok" if ok else "erro"))
            except Exception:
                self.after(0, lambda: self._on_update_result(None, "erro"))

        import threading
        threading.Thread(target=worker, daemon=True).start()

    def _on_update_result(self, nova, estado: str):
        self.versao_nova = nova if isinstance(nova, dict) else None
        self.nova_estado = estado
        if self.winfo_exists():
            self._render()

    def _cancel_shutdown(self):
        if self.shutdown_until and not self.core.DRY_RUN:
            try:
                subprocess.run(["shutdown", "/a"], capture_output=True, text=True, creationflags=self.core.NO_WINDOW)
            except Exception:
                pass
        self.shutdown_until = None
        self.wd_fired = False
        self.no_window_since = self.hung_since = None
        self.msg_text = self._t("wd_off")
        self._render()

    def _mostra_progresso(self, proc):
        """a etapa e a barra no rodape enquanto a tarefa roda, pelo que ela ja escreveu no log"""
        if proc is not self.task_proc or not self.winfo_exists():
            return
        try:
            with open(self.task_log, "rb") as f:
                f.seek(self.task_pos)
                novo = f.read()
        except OSError:
            novo = b""
        novo = novo[:novo.rfind(b"\n") + 1]   # uma linha pela metade fica para a proxima
        self.task_pos += len(novo)
        for ln in novo.decode("utf-8", "replace").splitlines():
            self.andamento.linha(ln)
        self.msg_text = self._u("pr_" + self.andamento.etapa) if self.task_kind == "prepare" else \
            self._t("importing_tex") if self.task_kind == "vita3k" else self._t("upscaling")
        self._render()
        self.after(400, lambda: self._mostra_progresso(proc))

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
                    if rc == 0 and (titulo := self.core.titulo_preparado()):
                        self.core.usa_titulo(titulo, self.cfg)
                        self.tr_list = None
                        self.tr_icon_cache.clear()
                    self.paths = self.core.resolve_paths()
                    self._load_assets()
                self.msg_text = self._t("task_prepare_done") if rc == 0 and kind == "prepare" else \
                                self._t("task_vita3k_done") if rc == 0 and kind == "vita3k" else \
                                self._t("task_textures_done") if rc == 0 else \
                                self._t("task_failed").format(code=rc, log=str(self.core.DADOS_DIR))
                self._render()
                erro = self.core.erro_do_preparo(self.task_t0) if rc and kind == "prepare" else ""
                if erro and self.core.erro_sem_atualizacao(erro) and "--atualizacao" not in self._args_preparo:
                    if up := self._pede_atualizacao():
                        self._roda_preparo(self._args_preparo + ["--atualizacao", str(up)])
                elif erro and self.core.erro_sem_licenca(erro):
                    if mais := self._pede_licenca():
                        self._roda_preparo(self._args_preparo + mais)
                elif erro:
                    messagebox.showerror(self._t("error"), erro)
            if self.proc and self.proc.poll() is not None:
                rc = self.proc.returncode
                try:
                    self.logf.close()
                except Exception:
                    pass
                self.proc = self.logf = None
                self.no_window_since = self.hung_since = None
                self.core.log(f"game exited rc={rc}")
                self.msg_text = self._t("game_exited").format(code=rc)
                self.state = self.core.load_state(self.paths, self.cfg)
                self._render()
            elif self._game_running() and self.state.get("watchdog_enabled"):
                visible, hung = self.core.window_state(self.proc.pid)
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
                if (self.no_window_since and now - self.no_window_since >= limit) or (self.hung_since and now - self.hung_since >= limit):
                    self.wd_fired = True
                    if not self.core.DRY_RUN and os.environ.get("DISGAEA3_WATCHDOG_NOOP") != "1":
                        comment = f"Disgaea 3 sem resposta por {self.state['watchdog_minutes']} min. Desligamento em 60s."
                        r = subprocess.run(["shutdown", "/s", "/t", "60", "/c", comment], capture_output=True, text=True, creationflags=self.core.NO_WINDOW)
                        if r.returncode == 0:
                            self.shutdown_until = time.time() + 60
                            self._render()
        finally:
            if self.winfo_exists():
                self.after(1200, self._poll)

    def _on_close(self):
        if self.dl:
            if not messagebox.askyesno(self._t("info"), self._u("dl_parar")):
                return
            if self.dl:
                self.dl["parar"] = True
                fim = time.time() + 3
                while not self.dl["fim"] and time.time() < fim:   # a thread apaga o arquivo pela metade
                    time.sleep(0.05)
        if self.shutdown_until:
            if messagebox.askyesno(self._t("wd_cancel"), self._t("confirm_cancel")):
                self._cancel_shutdown()
            else:
                return
        if self.task_proc:
            if messagebox.askyesno(self._t("info"), self._t("task_running_close")):
                try:
                    self.task_proc.terminate()
                except Exception:
                    pass
            else:
                return
        if self._game_running() and self.state.get("watchdog_enabled"):
            if not messagebox.askyesno(self._t("info"), self._t("wd_close_launcher")):
                return
        self.destroy()
