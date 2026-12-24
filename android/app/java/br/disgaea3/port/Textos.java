package br.disgaea3.port;

import java.util.HashMap;
import java.util.Map;

/** Textos do launcher: portugues, ingles, espanhol e japones (os idiomas do launcher do PC). */
final class Textos {
    static final String[] IDS = { "pt-BR", "en", "es", "ja" }, NOMES = { "Português", "English", "Español", "日本語" };
    private static final Map<String, String[]> T = new HashMap<>();
    static int idioma;

    static String t(String k, Object... a) { String[] v = T.get(k); String s = v == null ? k : v[idioma]; for (int i = 0; i < a.length; i++) s = s.replace("{" + i + "}", String.valueOf(a[i])); return s; }
    private static void p(String k, String... v) { T.put(k, v); }

    static {
        p("jogar", "JOGAR", "PLAY", "JUGAR", "プレイ");
        p("instalar", "INSTALAR JOGO", "INSTALL GAME", "INSTALAR JUEGO", "インストール");
        p("m_opcoes", "Configurações", "Settings", "Ajustes", "設定");
        p("m_saves", "Saves", "Saves", "Partidas", "セーブ");
        p("m_dados", "Dados do jogo", "Game data", "Datos del juego", "ゲームデータ");
        p("m_sobre", "Sobre", "About", "Acerca de", "情報");
        p("m_novidades", "Novidades", "What's new", "Novedades", "新着情報");
        p("v_instalada", "Versão instalada", "Installed version", "Versión instalada", "インストール済みのバージョン"); p("v_situacao", "Atualização", "Update", "Actualización", "アップデート");
        p("v_procurando", "procurando…", "checking…", "buscando…", "確認中…"); p("v_nova", "Saiu a versão {0}", "Version {0} is out", "Salió la versión {0}", "バージョン {0} があります"); p("v_emdia", "em dia ({0})", "up to date ({0})", "al día ({0})", "最新です ({0})"); p("v_nunca", "ainda não verificada", "not checked yet", "aún no comprobada", "未確認");
        p("v_procurar", "Procurar atualização", "Check for updates", "Buscar actualización", "アップデートを確認"); p("v_pagina", "Ver no GitHub", "Open on GitHub", "Ver en GitHub", "GitHubで見る"); p("v_abrir", "Procurar ao abrir o app", "Check when the app opens", "Buscar al abrir la app", "起動時に確認"); p("nao", "Não", "No", "No", "いいえ"); p("v_selo", "NOVA", "NEW", "NUEVA", "NEW");
        p("v_ultima", "Você já tem a versão mais nova.", "You already have the latest version.", "Ya tienes la versión más nueva.", "最新バージョンです。");
        p("v_falhou", "Não consegui verificar. Confira a internet e tente de novo.", "Could not check. Check your connection and try again.", "No se pudo comprobar. Revisa la conexión e inténtalo de nuevo.", "確認できませんでした。接続を確かめて、もう一度お試しください。");
        p("v_semlista", "O repositório do port ainda não publicou a lista de versões do Android.", "The port's repository has not published the Android version list yet.", "El repositorio del port aún no publicó la lista de versiones de Android.", "Android版のバージョン一覧はまだ公開されていません。");
        p("v_como", "O APK leva o código do seu jogo, então não há download: no PC, atualize a pasta do port, rode android/construir_apk.py e instale o APK novo por cima. Os dados e os saves ficam.", "The APK carries your game's code, so there is no download: on the PC, update the port folder, run android/construir_apk.py and install the new APK over this one. Data and saves are kept.", "El APK lleva el código de tu juego, así que no hay descarga: en el PC, actualiza la carpeta del port, ejecuta android/construir_apk.py e instala el APK nuevo encima. Los datos y las partidas se conservan.", "APKにはお持ちのゲームのコードが含まれるため、ダウンロードはありません。PCで移植版フォルダーを更新し、android/construir_apk.py を実行して、新しいAPKを上書きインストールしてください。データとセーブは残ります。");
        p("pronto", "Pronto para jogar", "Ready to play", "Listo para jugar", "プレイできます");
        p("faltam", "Faltam os dados do jogo", "Game data missing", "Faltan los datos del juego", "ゲームデータがありません");
        p("verificando", "Verificando…", "Checking…", "Comprobando…", "確認中…");
        p("g_idioma", "Idioma do launcher", "Launcher language", "Idioma del lanzador", "ランチャーの言語");
        p("g_texto", "Texto do jogo", "Game text", "Texto del juego", "ゲームのテキスト");
        p("g_res", "Resolução interna", "Internal resolution", "Resolución interna", "内部解像度");
        p("g_tex", "Texturas", "Textures", "Texturas", "テクスチャ");
        p("tm_pp", "Pixel perfeito", "Pixel-perfect", "Pixel perfecto", "ピクセルパーフェクト");
        p("g_fps", "Quadros por segundo", "Frames per second", "Cuadros por segundo", "フレームレート");
        p("g_ws", "Proporção do jogo", "Game aspect", "Proporción del juego", "画面比率");
        p("ws_tela", "Da tela", "Screen", "De la pantalla", "画面に合わせる");
        p("g_fit", "Encaixe na tela", "Picture fit", "Ajuste de imagen", "画面フィット");
        p("fit_fit", "Ajustar", "Fit", "Ajustar", "フィット"); p("fit_stretch", "Esticar", "Stretch", "Estirar", "引き伸ばし"); p("fit_fill", "Preencher", "Fill", "Rellenar", "拡大");
        p("g_abertura", "Vídeo de abertura", "Opening video", "Vídeo de apertura", "オープニング動画");
        p("ver", "Mostrar", "Show", "Mostrar", "表示"); p("pular", "Pular", "Skip", "Saltar", "スキップ");
        p("g_toque", "Botões na tela", "On-screen buttons", "Botones en pantalla", "画面上のボタン");
        p("t_auto", "Automático", "Automatic", "Automático", "自動"); p("t_sempre", "Sempre", "Always", "Siempre", "常に表示"); p("t_nunca", "Nunca", "Never", "Nunca", "表示しない");
        p("g_toque_tam", "Tamanho dos botões", "Button size", "Tamaño de los botones", "ボタンの大きさ"); p("t_p", "Pequeno", "Small", "Pequeño", "小"); p("t_m", "Médio", "Medium", "Mediano", "中"); p("t_g", "Grande", "Large", "Grande", "大");
        p("t_nota", "No Automático, os botões na tela somem quando há um controle conectado. O botão ≡, no alto da tela, também abre e fecha o menu.", "In Automatic, the on-screen buttons hide while a controller is connected. The ≡ button at the top of the screen also opens and closes the menu.", "En Automático, los botones en pantalla se ocultan si hay un mando conectado. El botón ≡, arriba, también abre y cierra el menú.", "「自動」では、コントローラー接続中は画面上のボタンが消えます。画面上部の ≡ ボタンでもメニューを開閉できます。");
        p("g_nota", "Dentro do jogo, Select + Start abre o menu com o restante: filtros de imagem, FSR, HUD, controles e volume.", "In the game, Select + Start opens the menu with everything else: image filters, FSR, HUD, controls and volume.", "Dentro del juego, Select + Start abre el menú con lo demás: filtros de imagen, FSR, HUD, controles y volumen.", "ゲーム中に Select + Start で、画像フィルター、FSR、HUD、操作、音量などのメニューを開けます。");
        p("s_lista", "Saves neste aparelho", "Saves on this device", "Partidas en este dispositivo", "この端末のセーブ");
        p("s_vazio", "Nenhum save ainda.", "No saves yet.", "Aún no hay partidas.", "セーブはまだありません。");
        p("s_espaco", "Espaço {0}", "Slot {0}", "Espacio {0}", "スロット {0}");
        p("s_backup", "Fazer backup (.zip)", "Back up (.zip)", "Copiar (.zip)", "バックアップ (.zip)");
        p("s_restaura", "Restaurar backup (.zip)", "Restore backup (.zip)", "Restaurar copia (.zip)", "バックアップを復元 (.zip)");
        p("s_nota", "O mesmo formato do launcher do PC: dá para levar o save de um para o outro. Antes de restaurar, os saves atuais são guardados em saves_backup, na pasta do app.", "Same format as the PC launcher, so saves can move both ways. Before restoring, the current saves are kept in saves_backup, in the app folder.", "El mismo formato del lanzador de PC: las partidas pueden ir y venir. Antes de restaurar, las actuales se guardan en saves_backup, en la carpeta de la app.", "PC版ランチャーと同じ形式です。復元前に、現在のセーブはアプリフォルダーの saves_backup に保存されます。");
        p("s_confirma", "Substituir os saves atuais por este backup?", "Replace the current saves with this backup?", "¿Reemplazar las partidas actuales por esta copia?", "現在のセーブをこのバックアップで置き換えますか？");
        p("s_ruim", "Este ZIP não é um backup de saves do port.", "This ZIP is not a save backup from the port.", "Este ZIP no es una copia de partidas del port.", "このZIPは本移植版のセーブバックアップではありません。");
        p("d_jogo", "Jogo (Vita PCSB00098)", "Game (Vita PCSB00098)", "Juego (Vita PCSB00098)", "ゲーム (Vita PCSB00098)");
        p("d_hd", "Texturas HD", "HD textures", "Texturas HD", "HDテクスチャ");
        p("d_trad", "Tradução PT-BR", "PT-BR translation", "Traducción PT-BR", "PT-BR翻訳");
        p("instalado", "instalado", "installed", "instalado", "インストール済み"); p("ausente", "ausente", "missing", "falta", "なし"); p("noapp", "incluída no app", "included in the app", "incluida en la app", "アプリに同梱");
        p("n_arq", "{0} arquivos", "{0} files", "{0} archivos", "{0} ファイル"); p("opcional", "opcional, não instaladas", "optional, not installed", "opcional, no instaladas", "任意・未インストール");
        p("d_arquivo", "Escolher ISO, ZIP ou VPK", "Choose ISO, ZIP or VPK", "Elegir ISO, ZIP o VPK", "ISO・ZIP・VPKを選択");
        p("d_pasta", "Escolher pasta", "Choose folder", "Elegir carpeta", "フォルダーを選択");
        p("d_achado", "Instalar {0}", "Install {0}", "Instalar {0}", "{0} をインストール");
        p("d_verifica", "Verificar arquivos", "Verify files", "Verificar archivos", "ファイルを検証");
        p("d_nota", "Use o seu Disgaea 3: Absence of Detention de Vita, europeu (PCSB00098), já descriptografado. A pasta Data pode estar em qualquer lugar do arquivo. No PC, android/gerar_iso.py faz uma ISO com o jogo e as texturas HD. São cerca de 2,1 GB, ou 2,7 GB com as texturas.", "Use your own European Vita copy of Disgaea 3: Absence of Detention (PCSB00098), already decrypted. The Data folder can be anywhere in the file. On the PC, android/gerar_iso.py makes one ISO with the game and the HD textures. About 2.1 GB, or 2.7 GB with textures.", "Usa tu Disgaea 3: Absence of Detention de Vita, europeo (PCSB00098), ya descifrado. La carpeta Data puede estar en cualquier lugar del archivo. En el PC, android/gerar_iso.py crea una ISO con el juego y las texturas HD. Unos 2,1 GB, o 2,7 GB con texturas.", "お持ちのVita欧州版 Disgaea 3: Absence of Detention (PCSB00098、復号済み) を使います。Dataフォルダーの位置は問いません。PCの android/gerar_iso.py でゲームとHDテクスチャ入りのISOを作れます。約2.1 GB、テクスチャ込みで約2.7 GBです。");
        p("lendo", "Lendo o arquivo…", "Reading the file…", "Leyendo el archivo…", "ファイルを読み込み中…"); p("instalando", "Instalando", "Installing", "Instalando", "インストール中");
        p("preparando", "Preparando o programa e a tradução…", "Preparing the program and the translation…", "Preparando el programa y la traducción…", "プログラムと翻訳を準備中…");
        p("cancelar", "Cancelar", "Cancel", "Cancelar", "キャンセル"); p("sim", "Sim", "Yes", "Sí", "はい"); p("ok", "OK", "OK", "OK", "OK");
        p("f_instala", "Instalação concluída. Bom jogo!", "Installation finished. Enjoy!", "Instalación terminada. ¡A jugar!", "インストールが完了しました。");
        p("f_tex", "Texturas instaladas. Falta o jogo.", "Textures installed. The game is still missing.", "Texturas instaladas. Falta el juego.", "テクスチャをインストールしました。ゲーム本体が必要です。");
        p("f_verifica", "Todos os arquivos estão íntegros.", "All files are intact.", "Todos los archivos están íntegros.", "すべてのファイルは正常です。");
        p("f_ruins", "{0} arquivo(s) com problema, removido(s). Instale de novo para repor só eles.", "{0} bad file(s) removed. Install again to restore only those.", "{0} archivo(s) con problemas, eliminado(s). Instala de nuevo para reponer solo esos.", "問題のある {0} ファイルを削除しました。再インストールで補充できます。");
        p("f_backup", "Backup salvo.", "Backup saved.", "Copia guardada.", "バックアップを保存しました。"); p("f_restaura", "Saves restaurados.", "Saves restored.", "Partidas restauradas.", "セーブを復元しました。");
        p("e_formato", "Este arquivo não é uma ISO nem um ZIP/VPK.", "This file is not an ISO or a ZIP/VPK.", "Este archivo no es una ISO ni un ZIP/VPK.", "ISOでもZIP/VPKでもないファイルです。");
        p("e_ps3", "Esta é a versão de PS3 (Absence of Justice). O port roda o programa da versão de Vita, então precisa do jogo de Vita (PCSB00098).", "This is the PS3 version (Absence of Justice). The port runs the Vita version's program, so it needs the Vita game (PCSB00098).", "Esta es la versión de PS3 (Absence of Justice). El port ejecuta el programa de la versión de Vita, así que necesita el juego de Vita (PCSB00098).", "これはPS3版 (Absence of Justice) です。本移植版にはVita版 (PCSB00098) が必要です。");
        p("e_versao", "O jogo foi encontrado, mas não é a versão europeia completa (PCSB00098). Diferente ou ausente: {0}", "The game was found, but it is not the complete European version (PCSB00098). Different or missing: {0}", "Se encontró el juego, pero no es la versión europea completa (PCSB00098). Diferente o ausente: {0}", "ゲームは見つかりましたが、完全な欧州版 (PCSB00098) ではありません。相違・欠落: {0}");
        p("e_cripto", "Os dados ainda estão criptografados. Use uma cópia descriptografada do seu jogo.", "The data is still encrypted. Use a decrypted copy of your game.", "Los datos siguen cifrados. Usa una copia descifrada de tu juego.", "データが暗号化されたままです。復号済みのコピーを使ってください。");
        p("e_nada", "Não achei o Disgaea 3 aqui (procurei Data/START.dat).", "Disgaea 3 was not found here (looked for Data/START.dat).", "No encontré Disgaea 3 aquí (busqué Data/START.dat).", "Disgaea 3 が見つかりません (Data/START.dat)。");
        p("e_espaco", "Falta espaço no aparelho: são necessários {0} livres.", "Not enough space: {0} free are needed.", "Falta espacio: se necesitan {0} libres.", "空き容量が足りません。{0} 必要です。");
        p("e_corrompido", "Arquivo corrompido na origem: {0}. Copie o arquivo do jogo para o aparelho de novo.", "Corrupted in the source: {0}. Copy the game file to the device again.", "Dañado en el origen: {0}. Copia de nuevo el archivo del juego al dispositivo.", "元のファイルが破損しています: {0}。ゲームファイルをもう一度端末にコピーしてください。");
        p("e_cancelado", "Cancelado. O que já foi copiado fica guardado para continuar depois.", "Cancelled. What was already copied is kept, so you can continue later.", "Cancelado. Lo ya copiado se conserva para continuar después.", "キャンセルしました。コピー済みの分は次回に引き継がれます。");
        p("e_armazenamento", "O armazenamento do aparelho não está disponível.", "The device storage is not available.", "El almacenamiento no está disponible.", "ストレージを利用できません。");
        p("e_geral", "Não deu certo: {0}", "It did not work: {0}", "No funcionó: {0}", "失敗しました: {0}");
        p("sobre", "Disgaea 3: Absence of Detention, port nativo ARM64 para Android, versão {0}.\n\nNão é um emulador: o programa do jogo foi recompilado para este processador com o Project Nativ e roda com Vulkan.\n\nLicença GPL-2.0 ou posterior. O app foi montado a partir da sua cópia do jogo, para uso pessoal; não o distribua. Disgaea é marca da Nippon Ichi Software; este projeto não tem ligação com ela.", "Disgaea 3: Absence of Detention, native ARM64 port for Android, version {0}.\n\nNot an emulator: the game's program was recompiled for this processor with Project Nativ and runs on Vulkan.\n\nGPL-2.0 or later. The app was built from your own copy of the game, for personal use; do not distribute it. Disgaea is a trademark of Nippon Ichi Software; this project is not affiliated with it.", "Disgaea 3: Absence of Detention, port nativo ARM64 para Android, versión {0}.\n\nNo es un emulador: el programa del juego se recompiló para este procesador con Project Nativ y usa Vulkan.\n\nLicencia GPL-2.0 o posterior. La app se creó con tu copia del juego, para uso personal; no la distribuyas. Disgaea es marca de Nippon Ichi Software; este proyecto no está afiliado.", "Disgaea 3: Absence of Detention、Android向けARM64ネイティブ移植版 バージョン {0}。\n\nエミュレーターではなく、Project Nativ でこのプロセッサ向けに再コンパイルされ、Vulkanで動作します。\n\nGPL-2.0以降。お持ちのゲームから作成された個人用アプリです。配布しないでください。Disgaeaは日本一ソフトウェアの商標で、本プロジェクトとは無関係です。");
    }
    private Textos() {}
}
