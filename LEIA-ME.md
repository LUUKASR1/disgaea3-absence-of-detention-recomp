# Disgaea 3: Absence of Detention — port nativo para Windows

Base: [Project Nativ](https://github.com/TheLostPantheon/nativ) v0.1.6 (GPL-2.0 ou posterior). Esta pasta tem só o que é específico do Disgaea 3. Nenhum arquivo do jogo, firmware ou chave faz parte dela.

## Como usar

Pelo [RecompLauncher](https://recomplauncher.com/game/disgaea3-absence-of-detention-recomp), basta instalar, apertar **Set Up** e escolher o dump e o `PSVUPDAT.PUP` (veja [docs/recomplauncher](docs/recomplauncher/LEIA-ME.md)). À mão:

1. Extraia o ZIP do Windows. O Project Nativ v0.1.6 já vem em `port\ProjectNativ`. Quem clonou o repositório baixa o `ProjectNativ-v0.1.6-windows.zip` nas releases do Nativ e extrai dentro da pasta `port` ou ao lado dela.
2. Ponha o `PSVUPDAT.PUP` ao lado da pasta `port`.
3. Deixe o dump do **PS Vita (PCSB00098 1.01, europeu, ou PCSE00022 1.01, americano)** ao lado da pasta `port`: as pastas `PCSB00098` e `PCSB00098_patch` (ou um dump 1.01 já mesclado em `PCSB00098`), ou um arquivo **ISO, ZIP ou VPK** do dump (arraste o arquivo sobre `Preparar Disgaea 3.bat` para escolher um caminho específico). O patch 1.01 pode estar dentro do arquivo, na pasta `PCSB00098_patch` ao lado, em um arquivo **`.pkg`**, `.zip`/`.vpk`, ou ser passado em `--atualizacao <pasta|arquivo>`. Se o `.pkg` estiver protegido por PFS, o `preparar.py` procura `work.bin`/`.rif` automaticamente (ou via `--licenca`). A ISO do **PS3** não instala no port do Windows — ela só serve aos extras opcionais do PS3 (`retratos_ps3.py`/`cenarios_ps3.py`).
4. Rode `Preparar Disgaea 3.bat`. Ele acha o Nativ sozinho, lê as pastas ou a ISO/ZIP/VPK, aplica as correções do port e grava tudo em `port\preparar.log`. Só é preciso rodar de novo quando o pack/port for atualizado.
5. Abra `Disgaea3Launcher.exe` (launcher com ícone do Mao) — ou `Iniciar Disgaea 3.bat`, que também abre o `.exe` — e clique em **Jogar**.

O jogo também inicia pelo próprio Project Nativ (o pack já fica instalado), mas o launcher aplica as opções do port e mantém o watchdog ligado.

Quando a fonte é ISO, ZIP, VPK ou atualização `.pkg`, o `preparar.py` extrai só o necessário (`Data/`, `sce_sys/` e os arquivos da atualização 1.01) na primeira vez para `%LOCALAPPDATA%\ProjectNativ\vita_iso_cache`; o arquivo original não é alterado e as execuções seguintes reaproveitam o cache (que pode ser apagado depois de preparar). Uso pela linha de comando: `python preparar.py --nativ <ProjectNativ> --dump <pasta|ISO|ZIP|VPK> [--atualizacao <pasta|ZIP|VPK|PKG>] [--licenca <work.bin|.rif>]`.

## Versões europeia e americana

O port monta as duas na 1.01 e descobre qual é pelo `param.sfo` do dump. Cada uma fica na própria pasta da biblioteca, com os próprios saves e troféus (NPWR02979_00 na europeia, NPWR02978_00 na americana). Com as duas montadas, clique no selo **EU/US** da tela inicial do launcher para trocar. O pack é um só (`packs/PCSB00098`): o da americana é gerado no preparo por `regioes.py`, que troca cada endereço pelo correspondente. Um endereço novo no pack precisa entrar na tabela `CODIGO_US`; sem isso, o preparo da americana para com um aviso.

Dumps ainda criptografados também servem se trouxerem a licença do próprio jogo (`sce_sys/package/work.bin`), com a atualização na pasta `patch` do mesmo arquivo. No Android só a europeia funciona.

## Launcher (`Disgaea3Launcher.exe` / `Iniciar Disgaea 3.bat` / `iniciar.py`)

O `Disgaea3Launcher.exe` na raiz do port é o `iniciar.py` compilado com PyInstaller em um único arquivo, com ícone do Mao e metadados de versão (10,3 MB). Basta clicar nele: ele descobre o port pela própria pasta e usa os assets embutidos quando necessário. Para **Preparar / Recompilar** e **Ampliar Texturas**, o launcher chama um Python externo — o do Project Nativ ao lado, o do PATH ou o `py` do Windows. `build_launcher.py` recompila o `.exe` (`python -m pip install pyinstaller` e `python build_launcher.py`); o `.bat` prefere o `.exe` e só cai para `pythonw` se ele não existir.

Interface em **inglês (padrão), PT-BR, espanhol e japonês** (o idioma escolhido também vale para a seção do port no F10; em japonês o launcher usa Yu Gothic UI/MS Gothic/Meiryo). No topo da janela há seletores diretos para alternar separadamente o idioma do **Launcher** e o **Texto do jogo** (também disponíveis na aba **Jogo e idiomas**).

- **Jogar**: inicia o `game_host.exe` direto, sem janela de console. Fechar o launcher não fecha o jogo.
- **Instalação rápida** (Extras): escolha de uma vez os arquivos do seu dump — jogo (ISO, ZIP ou VPK), atualização 1.01 (`.pkg` ou ZIP), licença (`work.bin` ou `.rif`) e `PSVUPDAT.PUP`. O launcher reconhece cada um pelo conteúdo e prepara o jogo. Se o Project Nativ 0.1.6 não estiver ao lado da `port`, ele baixa do GitHub oficial (245 MB), confere o SHA-256 e extrai no lugar certo. O firmware não é baixado: o launcher abre a página oficial da Sony e depois acha o `PSVUPDAT.PUP` na pasta Downloads. Se o jogo escolhido for a versão 1.00, ele procura a atualização 1.01 ao lado dos arquivos, do port e na pasta Downloads; se não achar, pede a pasta `PCSB00098_patch` ou o arquivo. O `.pkg` da atualização é criptografado: sem a licença do seu jogo, o launcher pede o `work.bin`/`.rif` ou a pasta já descriptografada. O `.pkg` do jogo base não é aceito: ele precisa estar como dump descriptografado.
- **Redefinir troféus** (Troféus e Extras): volta todos para bloqueado e guarda uma cópia em `port\saves_backup\trofeus`. Os saves não mudam, então o jogo pode devolver alguns ao carregar um save avançado. Para desfazer, copie o arquivo de volta como `recomp\fs\ux0\user\00\trophy\data\NPWR02979_00\nativ_trophies.txt`.
- **Preparar / Recompilar**: executa o `preparar.py` — usa o dump em pastas ou uma ISO/ZIP/VPK ao lado do port. Para escolher um arquivo específico, arraste-o sobre `Preparar Disgaea 3.bat` (ou use `--dump`).
- **Gráficos**: taxa de quadros (30 fps original do Vita ou **60 fps** recomendado) e leitura da taxa do monitor em Hz (ex.: 180 Hz; a apresentação acompanha o monitor), resolução interna (1× a 6×; padrão **6×**), opção **Resolução nativa automática** (calcula a escala pela altura da tela; em 1440p = 3×), widescreen (16:9, 21:9, 32:9 ou Janela), layout do HUD (Bordas, 16:9 central, Esticado), preencher a tela (Fit/Stretch/Fill), FSR 3.1, modo de texturas (HD / Pixel perfeito / Original), salvar texturas originais, mundo em resolução total, geração de quadros, tela cheia e nitidez.
- **Jogo e idiomas**: pular abertura e vídeos ao iniciar; idioma do launcher e do F10 (PT-BR, EN, ES, JA); texto do jogo (English (USA) ou Português (Brasil), aplicado na próxima inicialização).
- **Saves**: lista os saves do port, faz backup ZIP, restaura, exporta/importa em ZIP e abre a pasta. O ZIP leva os troféus em `trofeus/<NPWR>/`, e restaurar soma com os que já existem. É o mesmo formato do app do Android.
- **Troféus**: a lista com ícones, progresso e data, lida do seu jogo e do arquivo de conquistas do Nativ.
- **Novidades**: o que mudou em cada versão e o aviso de versão nova. O launcher só lê o `novidades.json` do repositório; nada é enviado, e dá para desligar a procura.
- **Tema** escuro ou claro, no alto da janela.
- **Segurança (watchdog)**: liga/desliga e define o tempo de espera (1 a 240 min; padrão 20). Veja abaixo.
- Linha de comando: `iniciar.py --selftest`, `--print-paths` e `--launch` (estes também funcionam no `Disgaea3Launcher.exe`; como o `.exe` não tem console, a saída vai para `port\launcher_cli.log`). O `--launch` só abre o jogo; o watchdog roda apenas com a janela do launcher aberta.

### Watchdog ("desligar o PC se ficar muito tempo em espera")

Só conta como travamento:

- o processo do jogo continuar rodando **sem janela visível** pelo tempo configurado; ou
- a janela ficar marcada pelo Windows como **"Não está respondendo"** (`IsHungAppWindow`) pelo tempo configurado.

Ficar parado no título, num menu, numa cutscene ou numa batalha não dispara nada. Ao disparar, o Windows agenda o desligamento com 60 s para cancelar; o launcher mostra um botão para cancelar (`shutdown /a`). Se o launcher for fechado com o jogo aberto, o jogo continua, mas o watchdog é desativado.

Para testar sem desligar o PC: variáveis `DISGAEA3_WATCHDOG_DRYRUN=1` (só registra em `port\launcher.log`) ou `DISGAEA3_WATCHDOG_NOOP=1`.

## Mouse e teclado

- **Menus**: apontar escolhe a linha, o botão esquerdo confirma, o direito volta (sem menu aberto, abre o menu), o do meio abre o menu (△) e a roda anda na lista. Clicar numa dica da tela (□ Padrão, ○ Sair) aperta aquele botão. Na tela Opções, clicar na metade direita do valor aumenta e na esquerda diminui.
- **Base**: clique no chão para andar até lá e num personagem para ir até ele e conversar. Segurar o botão anda na direção do ponteiro.
- **Batalha**: clique numa casa, num personagem ou num inimigo para levar o cursor até ele; clicar onde o cursor já está confirma.
- **Câmera**: arraste com o botão direito ou com o do meio; sem arrastar, eles valem como clique. No mapa, a roda aproxima e afasta. Para cada batalha começar com o zoom que você deixou, mude **Câmera na batalha** em Opções > Controles.
- **Teclado**: WASD anda (e move o cursor na batalha), Espaço = ×, C = ○, F = □, E = △, Q = L, R = R, Enter = Start, Tab = Select, setas = direcional. Para trocar, veja a página **Teclas** abaixo.
- **Mãozinha**: some enquanto o mouse está em uso e volta com teclado, controle ou roda.
- **Botões na tela**: o jogo mostra os botões do aparelho em uso (PlayStation, Xbox, Switch ou as teclas). Em **Controles > Botões na tela** dá para fixar um deles. Os desenhos são feitos na hora por `d3_botoes.c`; nenhuma imagem acompanha o port.

Código: `packs/PCSB00098/d3_mouse.c` (menus) e `d3_mapa.c` (base e batalha). Com "Mouse no jogo" desligado, o mouse volta a ser o do Nativ.

## Opções dentro do jogo

A tela **Opções** do próprio jogo (no título, na base e na batalha) ganhou páginas, com as janelas e a letra dele. **L** e **R** trocam de página, ou clique no título da página:

1. **Opções do jogo**: a tela original.
2. **Jogo**: texto do jogo, 30/60 quadros, volume geral, pular a abertura, contador de FPS (simples, detalhado ou texto completo) e o canto dele, idioma do F10. Com Opções aberta, o contador vai para a área livre à direita, para não cobrir o texto; na lista de troféus ele some. **Sair do jogo**, na última linha, fecha o jogo depois de confirmar duas vezes: no Windows volta à área de trabalho, no Android ao launcher.
3. **Vídeo**: tela cheia, resolução interna, proporção, menus em tela larga, preenchimento, suavização, anisotrópico.
4. **Filtros**: texturas (HD, Pixel, Original), filtro de imagem, força, nitidez.
5. **Controles**: mouse no jogo, câmera com o mouse, velocidade, câmera na batalha (do jogo, manter zoom, ou zoom e giro), esconder a mãozinha, botões na tela.
6. **Teclas**: confirme numa linha e aperte a tecla nova (Esc cancela). A primeira linha volta tudo para WASD + Espaço de uma vez.
7. **Troféus**: os 54, com ícone, nome, como ganhar, data e progresso; □ mostra todos, só os conquistados ou só os que faltam. Quem já tinha todos os outros recebe a platina ao abrir o jogo.
8. **Cheats**: os do F10, mais "Derrotar com 1 golpe", "HL nunca diminui" e o multiplicador de EXP. Só funcionam com um save carregado.
9. **Personagens**: escolha o personagem e mude nível, mana e atributos base. O valor só entra ao confirmar; o nível só pode subir.

São as mesmas configurações do launcher e do F10 (`settings.ini`). Os cheats que ligam e desligam valem até fechar o jogo. Código: `packs/PCSB00098/d3_ui.c` (janelas e letra do jogo), `d3_opcoes.c` (páginas) e `d3_personagens.c`.

## Menu F10 (dentro do jogo)

O Nativ já traz as abas Display, Game, Controls, Performance e Help. O pack deste port liga (`RECOMP_D3_PAGE=1`) a seção **Disgaea 3** em F10 > Game, em **PT-BR, EN, ES ou JA** (em japonês o ImGui usa a fonte do sistema com fallback Yu Gothic / MS Gothic e glifos japoneses). A seção é dividida em três blocos:

**Idioma e exibição**
- **Idioma do menu do port**: Português (BR), English, Español ou 日本語 (troca os textos da seção na hora).
- **Pular abertura e vídeos**: inicia direto no título (~15-20 s em vez de ~156 s neste PC); vale no próximo início.
- **Taxa de quadros**: 30 fps (ritmo original do Vita) ou **60 fps** (padrão; aplica na hora via `set_frame_rate`). A linha duplicada de Frame rate do Nativ fica oculta neste pack (`RECOMP_GAME_OPTIONS=frame_rate`).
- **Monitor e FPS**: mostra a taxa de atualização detectada e o FPS atual (ex.: `180 Hz - 60 fps`); a apresentação acompanha o monitor automaticamente.
- **Resolução nativa (escala da tela)**: botão **Usar agora** (3× em 1440p, 4× em 4K) com a escala atual ao lado; usa a menor escala que cobre a janela (`gfx_gpu_render_scale_request`).
- **Resolução interna**: seletor 1× a 6×, aplica na hora e fica salvo em `render_scale` (padrão 6×).
- **Widescreen**: 16:9, 21:9, 32:9 ou Janela.
- **Layout do HUD**: Bordas (padrão), 16:9 central ou Esticado.
- **Encaixe da imagem**: Fit, Stretch ou Fill.

**Texturas e filtros**
- **Modo de texturas**: seletor de 3 modos (`HD`, `Pixel perfeito`, `Original`) — liga/desliga na hora (`hd_textures` + `tex_nearest`; o filtro nearest aplica na próxima cena):
  - **HD**: usa as texturas ampliadas de `texturas/hd`.
  - **Pixel perfeito**: usa os retratos, mapas, objetos 3D, fundos e UI em 1:1 originais do PS3 (RGBA 32-bit sem IA) de `texturas/pixel_perfeito`, com fallback para as texturas 1:1 do Vita e amostragem `nearest` (sem bilinear, smooth mips nem anisotropia).
  - **Original**: texturas e filtragem originais do Vita.
- **FSR 3.1 (experimental)**: também alterna com F4.
- **Filtro de imagem**: Desligado, CRT, Scanlines, Grade LCD, Vivido, Quente, Frio, Sépia, Preto e branco ou Vinheta (10 modos, `d3_filter` 0-9), em lista suspensa. Roda depois do render e antes do F10 (o menu não é filtrado).
- **Intensidade do filtro**: 0-100% (`filter_strength`), desabilitado com o filtro desligado.
- **Salvar texturas originais**: para ampliar depois.

**Jogo e cheats**
- **Texto do jogo**: English (USA) ou Português (Brasil) — via `ui::segmented`, grava `game_text` em `settings` e aplica na próxima inicialização; veja Idiomas.
- **Cheats (Disgaea 3)**: HL (máximo 9.999.999 ou +1.000.000), status máximo do time, HP/SP sempre cheios, curar e restaurar originais; veja Troféus e cheats.

O restante do F10 é o menu base do Nativ (em inglês).

## Desempenho, widescreen e imagem

- **60 fps**: correção do vblank no `display.c` (um vblank por quadro). Medido: 300 quadros em 5,00 s; título, base 3D, menu principal e Item Bag a 60 fps. O título do jogo mostra `60.0 fps` sem geração de quadros.
- **Widescreen 21:9**: hook `d3_aspect` alarga a cena 3D (Hor+); HUD 2D em `Edges` nas bordas, sem esticar. Cada painel vai inteiro para a borda em que encosta ou para o centro; as cenas de conversa ficam no centro. HUD `Stretched` ainda não foi testado.
- **Resolução interna**: padrão **6×** (alvo 6144×3264 na janela 2560×1440), sem depender de variável de ambiente. Também dá para escolher 1×–6× no launcher ou no F10. A opção antiga "resolução nativa" continua disponível como caixa opcional no launcher (volta a 3× em 1440p), mas vem desligada por padrão.
- **FSR 3.1**: validado no título e na base 3D, 300/300 quadros sem reiniciar e sem artefatos visíveis (o runtime trata os três alvos de exibição como um só).
- **Geração de quadros**: existe no F10/launcher, mas fica desligada por padrão. Com 60 fps reais ela só adiciona atraso e infla o contador exibido.

## Idiomas (PT-BR / EN / ES / JA)

- A interface do launcher e da seção do port no F10 está em **EN (padrão), PT-BR, ES e JA** (103 chaves no launcher, com fallback EN).
- O dump europeu (PCSB00098 1.01) só traz texto de jogo em inglês (`LANGUAGES = "english_us"`); o dump original não é alterado.
- **Tradução PT-BR do texto do jogo**: gerada a partir do port de PS3 (`disgaea3-absence-of-justice-recomp`). `traduzir.py` compila os mapas (`traducao/mapas.json`), aplica nos arquivos `talk.dat`/`script.dat` e nas tabelas/fonte e grava `START_pt.dat` (~53,7 MB) em `<biblioteca>\traducao\START_pt.dat`, fora do dump. `preparar.py` gera/atualiza e instala automaticamente quando os fontes do port PS3 estão presentes.
- Escolha no topo do launcher, em **launcher > Jogo e idiomas > Texto do jogo** ou **F10 > Game > Texto do jogo**: **English (USA)** (padrão) ou **Português (Brasil)**. Aplicado na próxima inicialização; o launcher grava em `settings.ini` e usa `RECOMP_D3_START`, e sem essa variável o runtime do Nativ também resolve `Data/START.dat` para o override quando `game_text` está em `pt-BR`. Se o arquivo PT-BR faltar, cai para inglês.
- A fonte/atlas PT-BR fica em `traducao/fontes/`; os mapas de tradução ficam em `traducao/mapas.json`.

### Acentos do texto em português

As letras acentuadas usam códigos que o jogo não desenha como ícone (antes, o "í" saía como "®") e a largura delas é corrigida por `d3_acentos()` em `packs/PCSB00098/hooks.c`. A tabela `CARRIERS` de `traduzir.py` e as larguras do `hooks.c` precisam mudar juntas. Quem já tinha o port preparado precisa rodar `Preparar Disgaea 3.bat` de novo. Conferido em jogo no Android e no Windows (título, Opções, menu da base e Ajuda).

## Texturas HD

1. No jogo: F10 > Display > **Save original textures** (ou o interruptor da seção do port) e jogue; cada textura exibida é salva uma vez em `texturas/originais`.
2. Feche o jogo e rode `Ampliar Texturas HD.bat` (ou o botão do launcher). Para as texturas de arte, usa o Real-ESRGAN de `port\ferramentas\realesrgan` se estiver instalado; senão, Lanczos. O modelo é escolhido pelo ruído da textura: `realesrgan-x4plus-anime` para arte 2D (personagens, ícones, logo) e `realesrgan-x4plus` para fundos/fotos (preserva a textura em vez de alisar). São duas passadas de IA (4× + 4×, reduzidas em Lanczos para o tamanho final) onde cabe na memória e um unsharp leve no fim. Escala: **8×** nas pequenas (até 128×128, incluindo os retratos 80×80 do menu), **4×** nas médias (até 512×512) e **2×** nas grandes (até 1024×1800). **A fonte/atlas de glifos `84a15e50ea76d480` não passa por IA** (`FONTES`/`ESCALA_FONTE=8`): a IA deforma as letras, então ela é ampliada em Lanczos 8× com contraste suave no alfa (limiares 0,10/0,90), gerando 2048×2048 com traços fiéis e legíveis. Rodar de novo só amplia o que falta, refaz automaticamente os que estavam no tamanho antigo e não refaz o que já está em HD no tamanho novo; `--refazer` força tudo, e `--modelo auto|x4plus-anime|x4plus` escolhe o modelo. O logo do título (`6f86b5f374c25e38`, 640×360 → 2560×1440) foi remasterizado à parte a partir da arte oficial enviada como base (fundo branco removido com matte + remoção do halo neutro, encaixe exato no bbox original), com o subtítulo original apagado e refeito como **Absence of Detention** em Segoe UI Bold (preenchimento azul-marinho, contorno dourado e sombra, 805×60 px no HD) e as duas linhas de copyright refeitas em Arial Bold nítido no lugar das letras borradas; ele fica em `MANUAIS` e o script nunca o sobrescreve, mesmo com `--refazer`.
3. Abra o jogo: **Texturas HD** liga/desliga na hora.

Estado atual: 59 originais e 730 texturas em HD (591 MB) em `texturas/hd`: 352 retratos do PS3 em 768×768 (`_ps3`), 284 cenários/objetos 3D/fundos/UI do PS3 ampliados (`_ps3`), 94 do pipeline do Vita (`_ia`/`_lz`) e o logo do título remasterizado em 2560×1440. O pipeline de arte usa Real-ESRGAN `x4plus`/`x4plus-anime` escolhido pelo ruído, 8×/4×/2× em duas passadas + unsharp para arte 2D; a fonte/atlas de glifos `84a15e50ea76d480` usa Lanczos 8× com contraste no alfa (2048×2048) para as letras ficarem legíveis; o logo `6f86b5f374c25e38` é remasterizado à parte a partir da arte oficial, com o subtítulo **Absence of Detention** e o copyright refeitos em HD, e nunca é sobrescrito. Nas texturas de arte, a cor e o alfa vêm da IA; nas 2 com alfa em gradiente suave (sombra/brilho), a cor vem da IA e o alfa em Lanczos para não endurecer a borda. Tamanhos: retratos 80×80 → 640×640 (Vita) ou 768×768 (PS3); 128×128 → 1024×1024; 256×256 → 1024×1024 (fonte: 2048×2048); 512×512 → 2048×2048; logo 640×360 → 2560×1440; fundo 1024×1720 → 2048×3440. Para substituir à mão, salve em `texturas/hd` um PNG cujo nome comece com os mesmos 16 caracteres da original. Pasta: `%LOCALAPPDATA%\ProjectNativ\Nativ\library\decrypted\PCSB00098\texturas`.

Cobertura: as 730 texturas em HD atuais cobrem retratos do menu (PS3/Vita), cenários, objetos 3D, fundos, UI, logo e fonte. Para outras texturas exibidas em jogo, ative "Salvar texturas originais", jogue mais e rode o `Ampliar Texturas HD.bat` (ou o botão do launcher) de novo. O modo **Pixel perfeito** usa as 638 texturas 1:1 do PS3 em `texturas/pixel_perfeito` (30 MB).

### Retratos do menu em HD (arte do PS3)

O `retratos_ps3.py` usa o dump do PS3 para gerar os retratos do menu em resolução maior: o `WF.lzs` do Vita traz 145 entradas / 460 paletas 80×80 e o `WF.LZS` do PS3 traz as mesmas artes em 96×96. O mapa de cada paleta do Vita para a imagem do PS3 (398 chaves únicas) foi conferido visualmente: 352 retratos saem em **768×768** (96×96 × 8, Real-ESRGAN) e são gravados como `texturas/hd/<chave>_80x80_f95_cc_ps3.png` — o sufixo `_ps3` fica protegido e o `ampliar_texturas.py` nunca sobrescreve; os 46 retratos que só existem no Vita (80×80) saem em **640×640** (`_ia`). Seis entradas do WF.lzs (135–137, 140–142) usam um layout que não é P8 e ficam sem HD.

Uso: `python retratos_ps3.py --nativ <ProjectNativ> --ps3 "<Data do PS3, pasta do jogo (PS3_GAME) ou ISO do disco>"` (`--motor lanczos|realesrgan|auto`, `--limite N`, `--refazer`, `--pixel-perfeito`).

O `--ps3` aceita a pasta `Data`, a pasta do jogo (com `PS3_GAME\USRDIR\Data`), o `START.dat` ou a **ISO do disco** (`*.iso`, ISO9660 sem cifra). Com a ISO, só os arquivos usados são extraídos na primeira vez para `%LOCALAPPDATA%\ProjectNativ\ps3_iso_cache` (os mapas só entram quando o `cenarios_ps3.py` precisa deles); a ISO não é alterada e as execuções seguintes reaproveitam o cache.

### Cenários, objetos 3D, fundos e UI do PS3 (`cenarios_ps3.py`)

O `cenarios_ps3.py` casa as texturas de UI/wbg (`START.dat > texture.lzs`, 12 texturas), fundos `illustbg00..07` (`BG.dat`, 8 texturas), objetos 3D (`obj3d.lzs`/`shipobj.lzs`, 130 texturas) e mapas (`MAP.dat` vs `MAP\mpXXX`, 134 texturas) entre Vita (P8 swizzled) e PS3 (RGBA 32-bit, invertido verticalmente em mapas/objetos 3D) — **284 texturas** únicas ao todo — evitando as chaves protegidas (`MANUAIS` e `FONTES`):

- Sem `--pixel-perfeito`: gera as versões ampliadas (`Real-ESRGAN` / `Lanczos`) com sufixo `_ps3` em `texturas/hd`.
- Com `--pixel-perfeito`: exporta as 284 texturas 1:1 RGBA do PS3 sem IA nem suavização em `texturas/pixel_perfeito` (somando **636** texturas 1:1 do PS3 junto com os 352 retratos de `retratos_ps3.py --pixel-perfeito`).

Uso: `python cenarios_ps3.py --nativ <ProjectNativ> --ps3 "<Data do PS3, pasta do jogo (PS3_GAME) ou ISO do disco>"` (`--motor lanczos|realesrgan|auto`, `--limite N`, `--refazer`, `--dry-run`, `--pixel-perfeito`).

### Pack de texturas do Vita3K (`vita3k_pack.py` / `vita3k_pack.zip`)

O port também carrega packs de texturas do **Vita3K** (`texturas/vita3k/`), preservando a fonte PT-BR em `texturas/hd/`:

- **Pelo launcher**: em **Gráficos > Importar pack (.zip)**, selecione [`vita3k_pack.zip`](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/download/v1.0.4/vita3k_pack.zip) (publicado na versão 1.0.4, serve em todas), um `.zip` bruto do Vita3K, ou o `pixel_perfeito_pack.zip` (este instala em `texturas/pixel_perfeito/` sem mexer nas texturas HD).
- **Automático ao preparar**: se `vita3k_pack.zip` (ou a pasta `texturas_vita3k`) e/ou `pixel_perfeito_pack.zip` estiverem dentro ou ao lado da pasta `port`, `preparar.py` instala os packs automaticamente.
- **Pela linha de comando**: `python vita3k_pack.py --origem <pasta_PCSB00098 | arquivo.zip> --nativ <ProjectNativ>` (copia as texturas e gera o `index.bin`).

Cada textura é achada pela **assinatura exata** que o próprio Vita3K usa no nome do arquivo (XXH3 dos pontos da textura, combinado com paleta e formato), e não mais por semelhança: o que não tem par no pack fica com a textura do port. O `vita3k_pack.zip` guarda uma vez só as imagens idênticas usadas por mais de uma textura; `packs/PCSB00098/v3k_iguais.h` diz quais são, e o resultado é o do pack inteiro.

## Saves

- O save do port fica em `recomp\fs\savedata0` (`data0000_*.bin`, `.slot0`) — é o formato `savedata0` do Nativ.
- O launcher faz backup/restauração/importação ZIP **desse formato**; não converte memory card do Vita.
- Backups em ZIP ficam em `port\saves_backup`; ao restaurar/importar, o estado atual é copiado antes para um ZIP de segurança.

## Troféus e cheats

- **Troféus**: o registro NPWR02979_00 (54 troféus) carrega no Nativ. O `runtime/core/trophy.c` já implementa a leitura de `TROPHY.TRP`, `TROP.SFM`/`TROP_<lang>.SFM`, `sceNpTrophyUnlockTrophy`, salvamento local em `ux0:user/00/trophy/data/<NPWR...>/nativ_trophies.txt`, toast e desbloqueio automático da platina. No código gerado, `fn_8103ce8a` e `fn_8103cf74` chamam `sceNpTrophyUnlockTrophy` (`0x8124b80c`). Desbloqueio confirmado em jogo: ao começar um jogo novo, o jogo libera "A Single Step", o aviso aparece e a data fica gravada. Não há patch artificial de troféu; os endereços candidatos estão anotados no `pack.toml` (`0x8103ce8a`, `0x8103cf74`).
- **RecompLauncher**: aberto por ele, o port avisa cada troféu como um evento (`trophy_001` a `trophy_053`; `packs/PCSB00098/d3_conquistas.c`). A lista para cadastrar lá e o jeito de testar estão em [docs/recomplauncher](docs/recomplauncher/LEIA-ME.md).
- **Cheats (F10 > Game > Cheats)**: implementados para a versão 1.01 e testados na tela Status:
  - **Dinheiro (HL)**: lê o HL em `0x83c97cd0`; botões **Máximo (9.999.999)** e **+1.000.000** (teto de 9.999.999).
  - **Status máximo do time**: HP/SP atuais e máximos e ATK, DEF, INT, RES, SPD e HIT em 9999 nos 6 personagens do time atual (`0x83c98898`, passo `0x2c40`).
  - **HP/SP sempre cheios**: reaplica HP/SP atuais aos máximos a cada quadro pelo callback de exibição (`0x8101fe3c`).
  - **Curar o time agora**: enche HP/SP atuais até os máximos atuais, sem alterar atributos.
  - **Restaurar originais**: volta HL e atributos ao estado capturado na primeira cheat usada na sessão e desliga o lock. O botão fica desabilitado quando não há o que restaurar.
- Os cheats **só alteram a memória**: nada é gravado em disco por eles. Se você salvar o jogo com uma cheat ativa, o save guardará os valores modificados — use um slot separado. Reiniciar o jogo ou carregar um save restaura os valores do save.

## Depuração

- `session.log` e `gaps.json` em `%LOCALAPPDATA%\ProjectNativ\Nativ\library\decrypted\PCSB00098\recomp`.
- Logs do port: `port\preparar.log`, `port\launcher.log`.
- **Extras > Criar relatório (logs)** junta tudo isso, as opções e os dados da placa de vídeo em `port\relatorios\disgaea3-relatorio-*.zip`. O nome de usuário do Windows é ocultado nos caminhos e nada é enviado.
- Não adicione as pastas do dump pelo launcher do Nativ: ele exige licença para a atualização e o `eboot.bin` dela foi alterado pelo dumper. O `preparar.py` usa o original e não mexe no dump.

## Estado validado (26/12/2026)

PC de teste: Windows, RTX 5070, tela 2560×1440; 6× em 6144×3264 e 21:9.

- 60 fps real (sem geração de quadros): 300 quadros em 5,00 s; título, base 3D, menu principal e Item Bag.
- Resolução interna 6× validada no título e no mapa (save slot 0, cap. 1, com movimento), iniciada pelo launcher sem variável de ambiente: 40 amostras, fps mínimo/mediana/máximo 60,0/60,0/60,0, pior frame 17,1 ms, 0 hitches. Em outra sessão de 40 s: 65 amostras, pior frame 16,9 ms. 3× também validado a 60 fps.
- 21:9 com HUD Edges: cena mais larga, menu, Item Bag e painel de personagem sem esticar. 32:9, 21:9 e modo janela (16:9, mais larga e mais estreita) conferidos com o mouse no título, na base e numa batalha do cap. 1. Stretched não testado.
- FSR 3.1: título e base 3D, 300/300 quadros sem reiniciar.
- Texturas HD: 730 arquivos (591 MB), 638 em `pixel_perfeito` (30 MB) e 59 originais — 352 retratos do PS3 em 768×768, 284 cenários/objetos 3D/fundos/UI do PS3, 94 do pipeline do Vita, fonte em Lanczos 8× (2048×2048) e logo remasterizado em 2560×1440; o título, o logo HD, os retratos do menu, a base 3D e o modo pixel perfeito (nearest) foram conferidos em captura.
- Filtros de imagem (F10 > Game): CRT e Sépia conferidos em jogo (scanlines/máscara RGB/vinheta e tonalização); shader do port em SPIR-V (Vulkan) e MSL, sem o erro `post: FXAA/CAS unavailable`. O slider de intensidade grava `filter_strength` (ex.: 0,29 em ~30%). Os outros 7 modos (Scanlines, Grade LCD, Vivido, Quente, Frio, Preto e branco, Vinheta) usam o mesmo shader, mas não foram testados um a um.
- Pixels perfeitos (originais): `tex_nearest = 1` desliga as HD e usa as originais com nearest; comparado em captura, sem bilinear/borrão.
- Pular abertura/vídeos: título em ~15-20 s (antes ~156 s).
- Tradução PT-BR: `START_pt.dat` (~53,7 MB) em `<biblioteca>\traducao\START_pt.dat`; `traducao/mapas.json` e `traducao/fontes/` gerados; `preparar.py`, `traduzir.py` e `iniciar.py` compilam (`py_compile`); runtime do Nativ recompilado com sucesso (`game_host.exe`) e binário contém `RECOMP_D3_START`, `%s/traducao/START_pt.dat` e `game_text`. Vista em jogo no título, menus, base e batalha.
- F10 > Game > Texto do jogo: seletor English (USA) / Português (Brasil) via `ui::segmented`, grava `game_text`; aplica na próxima inicialização.
- F10 > Game: seção do port reorganizada em "Idioma e exibição", "Texturas e filtros" e "Jogo e cheats", disponível em PT-BR/EN/ES (layouts dos três idiomas conferidos visualmente) e JA (glifos japoneses renderizados corretamente com a fonte do sistema; seção "言語と表示" com 4 idiomas, 30/60 fps, `180 Hz`, resolução nativa 3× (atual 6×) e dropdown de filtros em japonês conferidos). "Resolução interna" 1×–6× e cheats. Cheats validados na tela Status e no menu: HL 9.999.999, 6 personagens com HP/SP e atributos em 9999, lock de HP/SP, cura e restauração para os valores originais (o botão Restaurar fica desabilitado sem uso e após restaurar). Nada foi persistido em disco.
- Launcher: `Disgaea3Launcher.exe` (PyInstaller onefile, 10,3 MB, ícone do Mao e metadados) compilado e validado — `--selftest` (101 chaves em PT-BR/EN/ES/JA, INI, saves, janela, descoberta do Nativ, taxa do monitor 180 Hz) e `--print-paths` saem com código 0, a janela gráfica abre e responde; quatro abas conferidas visualmente, acentos em PT/ES, `.bat` prefere o `.exe`, JSON válido, `native_res` desligado por padrão.
- Watchdog: dry-run confirmado (dispara após o limite sem janela visível, registra log e cancela; janela visível não conta); desligamento real não foi testado.
- Save do port: carregar/salvar no jogo e backup/restauração/importação no autoteste. Restaurar um save pelo launcher e carregá-lo no jogo ainda não foi testado.
- Mouse, opções dentro do jogo e troféus: conferidos na tela em cópia de desenvolvimento, no título, na base e numa batalha (cap. 1), em tela cheia 2560×1440; a tela Opções também em 21:9 e 32:9.
- Importar o pack HD pelo launcher: zip pronto e zip só com PNGs, em uma cópia. Um zip errado ou cortado não apaga as texturas que já estavam lá.
- Falta testar: controle físico nesta versão, HUD Stretched, escalas 1×–5× pela UI do F10, os outros 7 filtros de imagem, troca de 30 fps pela UI do F10, MSL/Metal (este PC é Vulkan/Windows), GUI do launcher em japonês.

## Android

Veja [android/LEIA-ME.md](android/LEIA-ME.md).

## Licenças

- Este port segue a GPL-2.0 ou posterior, como o Project Nativ. A conversão de SELF em `preparar.py` vem do `decrypt/fself2elf.py` dele.
- O código do Disgaea D2 Recomp é MIT e pode ser portado, com o aviso de copyright.
- O Real-ESRGAN (ncnn Vulkan 0.2.5.0 e modelos `x4plus`/`x4plus-anime`) em `port\ferramentas\realesrgan` é BSD-3-Clause (Real-ESRGAN, ncnn e nihui); licença em `LICENCA.txt`.
- `packs/PCSB00098/xxhash.h` é o xxHash de Yann Collet, BSD-2-Clause (aviso no próprio arquivo).
- O `vita-recomp-kit` não é usado: a licença dele (MITNC-1.0) reserva os direitos contra ferramentas da Anthropic.