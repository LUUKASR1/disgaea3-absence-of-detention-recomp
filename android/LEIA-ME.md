# Disgaea 3 no Android

Port nativo para ARM64, sem emulador: o mesmo código recompilado do port de Windows, compilado para o processador do aparelho e rodando em Vulkan. Requer Android 10 ou mais novo. Dá para jogar com controle ou com os botões na tela.

**O APK não leva nada do jogo.** Cada pessoa escolhe a própria cópia, e o app monta o programa do jogo no aparelho dela, uma vez só.

> O que é seu continua só seu: não distribua a ISO nem os arquivos que o app cria a partir dela.

## Como jogar

Você precisa de:

- O APK `Disgaea3-Android-arm64.apk` (82 MB): **[baixar a última versão](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/tag/android-v1.6.5)** (1.6.5).
- Uma cópia sua do **Disgaea 3: Absence of Detention de Vita, europeu (PCSB00098) ou americano (PCSE00022)**, com a **atualização 1.01**: a pasta `Data`, o `eboot.bin` e a pasta `sce_module`, numa ISO, ZIP, VPK ou pasta. A atualização pode vir separada, inclusive em `.pkg`.
- Se a cópia ainda estiver **criptografada** (com a pasta `sce_pfs`), a licença do seu jogo: o `work.bin` que o dump deixa em `sce_sys/package`, ou um `.rif`.
- O `PSVUPDAT.PUP`, a atualização oficial do console, 3.65 ou mais nova. O jogo usa quatro bibliotecas que só existem nela.
- Cerca de 6 GB livres (a cópia escolhida, mais o que o app instala e usa na montagem) e, na montagem, pelo menos 1 GB de memória livre.

No app, em **Dados do jogo**:

1. **Escolher arquivos** e marque de uma vez tudo o que tiver: jogo, atualização, licença, `PSVUPDAT.PUP` e packs de texturas. O app reconhece cada um pelo conteúdo, instala na ordem certa e já começa a montar. Também dá para escolher um por vez, ou uma pasta.
2. Se faltar algo, o app diz o quê. Depois, **MONTAR O JOGO**. No Odin 2 Portal levou 4 minutos; em aparelhos mais simples demora mais. Deixe o app aberto e o aparelho na tomada. Se parar no meio, monte de novo: continua de onde estava.

Depois é só **JOGAR**. A ISO e o PUP podem ser apagados do aparelho. Uma versão nova do app, quando precisa montar de novo, usa o que já ficou guardado.

### Com o port de Windows preparado no PC

- Os dois comandos abaixo usam a versão preparada no PC; se forem as duas, `--titulo PCSE00022` escolhe a americana.
- `python android/gerar_iso.py` cria `dist/Disgaea3-Android-dados.iso` com tudo: jogo, programa, `PSVUPDAT.PUP` (se estiver ao lado da pasta `port`) e texturas HD. São 2,9 GB, ou 2,2 GB com `--sem-texturas`.
- Com o aparelho no USB e a depuração ligada, `python android/instalar_android.py` instala o APK e envia os dados, sem ISO.

## O que o app instala

- **ISO, ZIP ou VPK**, reconhecido pelo conteúdo, ou uma **pasta**. A `Data` do jogo pode estar em qualquer lugar dentro dele, então o seu próprio dump compactado também serve.
- O jogo precisa ser o de **Vita, europeu (PCSB00098) ou americano (PCSE00022)**. O programa é conferido por SHA-256. Os dados do europeu são conferidos por tamanho e CRC; os do americano, por tamanho, e o CRC de cada um é anotado na instalação para o **Verificar arquivos**.
- As duas versões podem ficar instaladas. Cada uma tem os próprios saves, troféus, configurações e programa; a americana fica na pasta `PCSE00022` do app. As texturas são as mesmas. A troca é em **Dados do jogo > Versão do jogo**.
- Uma cópia **criptografada** é aberta com a licença dela enquanto é copiada, e cada setor é conferido (`Cofre.java`). Sem a licença certa, o app avisa e não instala nada.
- **Packs de texturas (HD e Pixel perfeito)**: o APK não traz texturas. Copie o `vita3k_pack.zip` (ou qualquer ZIP só de PNGs do Vita3K) e/ou o `pixel_perfeito_pack.zip` para o aparelho e escolha-o em **Dados do jogo**. No caso do Vita3K, ele ocupa o lugar das texturas de `texturas/hd` (as fontes ficam), e texturas antigas postas em `texturas/hd_antigas` são usadas só onde o pack não tem par.
- Na 1.4.3, a instalação de texturas também limpa arquivos antigos do pack anterior só no fim da cópia, então cancelar no meio ou escolher um ZIP inválido não apaga nada.
- A **ISO de PS3 não serve** para jogar: o port roda o programa da versão de Vita. O app reconhece e avisa. No PC, ela serve para gerar as texturas HD.
- O app monta o texto PT-BR em cima do seu `START.dat`. No APK, a tradução vai sem os textos originais em inglês (só um resumo criptográfico de cada um).
- Na montagem, o conversor do Project Nativ transforma o seu `eboot.bin` em C, e um clang incluído no app compila esse C para o processador. O resultado (`libjogo.so`) fica na pasta interna do app.
- Uma instalação interrompida continua de onde parou. **Verificar arquivos** relê tudo e remove o que estiver estragado, para a próxima instalação repor só isso.

## Launcher

Português, inglês, espanhol e japonês, por toque ou controle (L1/R1 troca de página, Start joga).

- **Configurações**: idioma, texto do jogo, resolução, texturas, 60/30 fps, proporção, encaixe e vídeo de abertura. O restante (filtros, FSR, HUD, volume, cheats) fica no menu do jogo, em **Select + Start**.
- **Novidades**: o que mudou em cada versão e o aviso de versão nova. O app lê só o `android/novidades.json` do repositório no GitHub, no máximo uma vez por dia ao abrir (dá para desligar), e não envia nada do aparelho. Ele não baixa o APK: a versão nova é instalada por cima, e dados e saves ficam.
- **Saves**: backup e restauração em ZIP, com os troféus, no mesmo formato do launcher do PC. Restaurar soma os troféus do ZIP aos do aparelho. Antes de restaurar, os saves atuais vão para `saves_backup`. **Redefinir troféus** guarda uma cópia em `saves_backup/trofeus`.
- **Criar relatório (logs)**, em Dados do jogo: um ZIP com os registros, as configurações e o modelo do aparelho, para mandar com um aviso de problema. Não leva nada do jogo, e o app não envia nada sozinho.
- Os dados ficam em `Android/data/br.disgaea3.port/files`. Desinstalar o app apaga tudo, inclusive os saves: faça um backup antes.

## Botões na tela

Direcional, ✕ ○ □ △, L, R, Select, Start, o analógico da câmera e o botão ≡, que abre e fecha o menu do port (Select + Start também abre). Em **Configurações > Botões na tela**:

- **Automático** (padrão): aparecem quando não há controle e somem quando um é conectado, mesmo no meio do jogo. No Odin, que tem controle embutido, ficam escondidos.
- **Sempre** ou **Nunca**, e três tamanhos.

O que é tocado fora deles continua sendo o toque da tela do Vita. Em telas 16:9 eles ficam por cima da imagem, bem transparentes; nas mais largas, parte deles cai nas faixas laterais. Não há analógico esquerdo: o direcional também anda pelo mapa.

## Estado testado (27/12/2026, Anbernic RG477M / AYN Odin 2 Portal)

Versão 1.5.0 (estável), validada sobre a 1.4.4/1.4.5 no Anbernic RG477M (`1280×960`, Android 14, Mali-G615) sem montar o jogo de novo: título, **base** e **batalha** em `4:3` a 60 fps (`frame 300` em `5.050 s`), menu overlay (F10) com fonte nítida, validação/log das fontes no `session.log` (`Roboto-Regular.ttf` e `NotoSansCJK-Regular.ttc`), e importação de saves pelo seletor **SAF** do Android validada de ponta a ponta (rejeição de ZIP criptografado PFS sem tocar nos saves atuais, **Mesclar** de ZIP com subpasta `savedata0/data0003_*.bin` gerando `.slot3` de `844` bytes automaticamente e ignorando `sce_sys/` e `__MACOSX/`, **Substituir**, backup automático em `saves_backup/` e restauração do `slot0` original com SHA-256 idêntico).

Versão 1.4.4, por cima da 1.4.3 no Anbernic RG477M (`1280×960`, Mali-G615) e sem montar o jogo de novo: modos `4:3` + `Ajustar` e `Da tela` detectando proporção `4:3` real (`544/960 -> 0.75`, `60 fps`, sem tarjas pretas) e aba Saves com os saves mantidos.

Versão 1.4.3, por cima da 1.4.2 no Anbernic RG477M (Mali-G615) e sem montar o jogo de novo: instalação pelo app de `pixel_perfeito_pack.zip` (638 arquivos), de ZIP do Vita3K só com PNGs (sem `index.bin`) e do `vita3k_pack.zip` completo (3.348 arquivos); abertura do jogo com os dois packs carregados (`638 pixel perfeito, 3523 Vita3K`) e vídeo de abertura rodando normalmente.

Versão 1.4.2, por cima da 1.4.1 e sem montar o jogo de novo: tela preta e cores do vídeo de abertura corrigidas nas GPUs Mali. No Anbernic RG477M (Mali-G615): abertura, título, base e entrada em batalha. No Odin 2 Portal: abertura e título.

Versão 1.4.1, por cima da 1.4.0 e sem montar o jogo de novo: ruído no áudio corrigido. Antes, 12% do som virava silêncio; agora, na abertura, no título, na base e em batalha, o aparelho recebe todos os blocos, e em 80 s gravados o que sai é igual ao que o jogo entregou. Só no alto-falante; Bluetooth não foi testado.

Versão 1.4.0, por cima da 1.3.1:

- Montagem do jogo de novo no aparelho, em 3 min 43 s. Saves idênticos byte a byte depois de tudo.
- Opções: as nove páginas, com o controle embutido, com os botões na tela e tocando no título. No controle, L e R são os gatilhos (L2 e R2).
- Pack de texturas do Vita3K no título, na base e em uma batalha do capítulo 1 (mover, atacar, contra-ataque e turno inimigo), a 60 fps.
- Cheat "Curar o time", lista de troféus, página Personagens (só leitura), contador de FPS e menu do port.
- Não testado: instalação do zero nesta versão, desbloqueio de troféu, mudar atributos em Personagens, golpes especiais e outros aparelhos.

Versão 1.3.1, por cima da 1.3.0 e sem montar o jogo de novo: instalação do `vita3k_pack.zip` pelo app, título e base com as texturas novas a 60 fps, e saves idênticos. Batalha com o pack não foi testada.

Versão 1.3.0, a que monta o jogo no aparelho:

- Instalação do zero, com ISO sem firmware e `PSVUPDAT.PUP` à parte, e por cima da 1.2.0, com a ISO completa. Montagem em 3 min 51 s, com cerca de 1,7 GB de memória em uso.
- O código gerado no Odin é igual ao gerado no PC, arquivo por arquivo, e o texto PT-BR também.
- Cancelar, deixar o app em segundo plano, fechá-lo à força no meio e montar de novo.
- Jogo montado no aparelho: abertura, título, Opções, carregar save, base, diálogos e batalha do Tutorial 3, 8 minutos a 60 fps (menor média: 58,2, ao carregar). Os saves ficaram idênticos.
- Avisos (no PC): sem `eboot.bin`, `eboot.bin` criptografado, `eboot.bin` alterado, PUP cortado e sem PUP.

Versões anteriores, com o mesmo launcher e o mesmo motor:

- Instalação pela ISO completa (2,7 GB), por um VPK feito do dump original e por pasta; os arquivos ficaram idênticos aos do PC.
- Recusa com aviso: arquivos de PS3, dados criptografados, versão incompleta, arquivo corrompido e arquivo que não é ISO/ZIP. Cancelar e continuar.
- Jogo: título, menus, diálogos, batalha do Tutorial 3, salvar em espaço novo e carregar, som, troca de opções pelo launcher.
- 60 fps a 2× com texturas HD, inclusive em batalha. Quedas curtas ao carregar cenas (57–59 fps) e uma travada isolada de ~1,6 s em uma das sessões, que não se repetiu.
- 3× com pixel perfeito a 60 fps na base.
- Botões na tela: título, carregar save, andar, câmera, menus do jogo e do port, três dedos ao mesmo tempo e 60 fps na base. O modo sem controle foi testado ignorando o controle do Odin e ligando e desligando um simulado; a tela 20:9 também foi simulada.
- Novidades: lista dentro do app, aviso de versão nova (com um servidor de teste), falta de internet e lista ainda não publicada.

Não testado: aparelhos com pouca memória (menos de 6 GB) ou processador mais lento na montagem, outras versões do firmware além da usada aqui, uma batalha inteira só com os botões na tela, outros aparelhos, FSR, 21:9 e proporção da tela, filtros, sessões longas, troféus e escala 4×. Parte dos diálogos ainda está em inglês, como no Windows.

## Para quem for mexer

- **Montar o APK**: `python android/baixar_ferramentas.py` (uma vez, 95 MB: clang, lld, Python e capstone para Android, conferidos por SHA-256) e `python android/construir_apk.py`. Precisa do kit em `C:\Android\disgaea3-kit` (outro lugar: `--kit`): NDK r28c, build-tools 35, platform 35, JDK 17 e SDL3 3.4.16.
- **Antes de publicar**: `python android/conferir_apk.py` procura no APK trechos do executável, dos módulos, dos dados e dos textos do jogo e reprova se achar algum.
- `aparelho/`: o que roda no Android. `montar.py` é a montagem; `enxuga.py` tira do C os destinos de salto impossíveis (sem isso, um arquivo só levava mais de 9 minutos e 1,4 GB); `traducao.json` e `dados.txt` são refeitos com `construir_apk.py --refaz-listas` quando a tradução muda.
- O aparelho só monta de novo quando muda algo que entra na `libjogo.so` (a chave na primeira linha de `assets/dados.txt`).
- Vão dois runtimes no APK, `libmain.so` (europeu) e `libmain_us.so` (americano): o pack lê o jogo por endereço, e o `regioes.py` troca os endereços. A chave também é uma para cada.
- `construir_apk.py`: compila uma **cópia** do runtime do Nativ com os ajustes da lista `AJUSTES`; o Nativ instalado não é alterado. Mudar uma flag comum recompila tudo.
- **Versão nova**: acrescente uma entrada no topo de `novidades.json` (`versao`, `codigo` maior que o anterior e as notas nos 4 idiomas). A versão do APK sai dali, e os aparelhos avisam quando esse arquivo chega à branch `main` do GitHub.
- Um gancho novo no `pack.toml` entra em `nativo/d3_exporta.h`, e uma função do jogo chamada pelo pack, em `nativo/d3_funcoes.c`.
- `nativo/`: entrada do programa, o MediaCodec no lugar do FFmpeg e os botões na tela (`d3_toque.c`, um controle virtual da SDL). `app/java/`: launcher, novidades, botões, instalador e leitor de ISO/ZIP.
- `disgaea3.keystore` assina o APK e fica fora do git. Guarde uma cópia: sem ela, uma versão nova só instala desinstalando a anterior.
- Diagnóstico: `files/recomp/session.log`; um `files/env.txt` com `VARIAVEL=valor` por linha define variáveis do Nativ. Na americana, os dois ficam em `files/PCSE00022/`. Apague o `env.txt` depois de medir: `RECOMP_GPU_FENCE_STATS` e `RECOMP_WAIT_STATS` pesam no jogo (no RG477M, 2,7 para 3,7 ms de desenho por quadro). Para comparar o redesenho da janela antes e depois da 1.7.1 na mesma cena, use `RECOMP_METRICS=1` e `D3_REPETE=2`, que alterna os dois a cada 10 s.
