# Disgaea 3 no Android

Port nativo para ARM64, sem emulador: o mesmo código recompilado do port de Windows, compilado para o processador do aparelho e rodando em Vulkan. Requer Android 10 ou mais novo. Dá para jogar com controle ou com os botões na tela.

> O APK contém o código compilado do **seu** jogo, e a ISO contém os dados dele. São para uso pessoal: não distribua nenhum dos dois.

## Do PC para o aparelho

Antes, o port de Windows precisa estar preparado (`Preparar Disgaea 3.bat`). No PC, na pasta `port`:

1. `python android/construir_apk.py` cria `dist/Disgaea3-Android-arm64.apk`. A primeira compilação leva uns 10 minutos.
2. `python android/gerar_iso.py` cria `dist/Disgaea3-Android-dados.iso` com o jogo e as texturas HD (2,7 GB). Com `--sem-texturas`, só o jogo (2,1 GB).
3. Copie os dois para o aparelho, instale o APK e abra o app.
4. **Dados do jogo > Escolher ISO, ZIP ou VPK** e escolha a ISO. Depois, **JOGAR**. A ISO pode ser apagada do aparelho no fim.

Com o aparelho no USB e a depuração ligada, `python android/instalar_android.py` faz tudo de uma vez, sem ISO.

O passo 1 usa o kit do Android em `C:\Android\disgaea3-kit` (outro lugar: `--kit`): NDK r28c, build-tools 35, platform 35, JDK 17 e SDL3 3.4.16.

## O que o app instala

- **ISO, ZIP ou VPK**, reconhecido pelo conteúdo, ou uma **pasta**. A `Data` do jogo pode estar em qualquer lugar dentro dele, então o seu próprio dump compactado também serve.
- O jogo precisa ser o **Vita europeu PCSB00098**, descriptografado. Cada arquivo é conferido por tamanho e CRC.
- A **ISO de PS3 não serve** para jogar: o port roda o programa da versão de Vita. O app reconhece e avisa. No PC, ela serve para gerar as texturas HD.
- A tradução PT-BR e o programa já vêm no APK; o app monta o texto traduzido em cima do seu `START.dat`.
- Uma instalação interrompida continua de onde parou. **Verificar arquivos** relê tudo e remove o que estiver estragado, para a próxima instalação repor só isso.

## Launcher

Português, inglês, espanhol e japonês, por toque ou controle (L1/R1 troca de página, Start joga).

- **Configurações**: idioma, texto do jogo, resolução, texturas, 60/30 fps, proporção, encaixe e vídeo de abertura. O restante (filtros, FSR, HUD, volume, cheats) fica no menu do jogo, em **Select + Start**.
- **Novidades**: o que mudou em cada versão e o aviso de versão nova. O app lê só o `android/novidades.json` do repositório no GitHub, no máximo uma vez por dia ao abrir (dá para desligar), e não envia nada do aparelho. Ele não baixa o APK, que leva o código do seu jogo: a versão nova é montada no PC e instalada por cima.
- **Saves**: backup e restauração em ZIP, no mesmo formato do launcher do PC. Antes de restaurar, os saves atuais vão para `saves_backup`.
- Os dados ficam em `Android/data/br.disgaea3.port/files`. Desinstalar o app apaga tudo, inclusive os saves: faça um backup antes.

## Botões na tela

Direcional, ✕ ○ □ △, L, R, Select, Start, o analógico da câmera e o botão ≡, que abre e fecha o menu do port (Select + Start também abre). Em **Configurações > Botões na tela**:

- **Automático** (padrão): aparecem quando não há controle e somem quando um é conectado, mesmo no meio do jogo. No Odin, que tem controle embutido, ficam escondidos.
- **Sempre** ou **Nunca**, e três tamanhos.

O que é tocado fora deles continua sendo o toque da tela do Vita. Em telas 16:9 eles ficam por cima da imagem, bem transparentes; nas mais largas, parte deles cai nas faixas laterais. Não há analógico esquerdo: o direcional também anda pelo mapa.

## Estado testado (24/12/2026, AYN Odin 2 Portal)

Conferido no aparelho:

- Instalação pela ISO completa (2,7 GB), por um VPK feito do dump original e por pasta; os arquivos ficaram idênticos aos do PC.
- Recusa com aviso: arquivos de PS3, dados criptografados, versão incompleta, arquivo corrompido e arquivo que não é ISO/ZIP. Cancelar e continuar.
- Jogo: título, menus, diálogos, batalha do Tutorial 3, salvar em espaço novo e carregar, som, troca de opções pelo launcher.
- 60 fps a 2× com texturas HD, inclusive em batalha. Quedas curtas ao carregar cenas (57–59 fps) e uma travada isolada de ~1,6 s em uma das sessões, que não se repetiu.
- 3× com pixel perfeito a 60 fps na base.
- Botões na tela: título, carregar save, andar, câmera, menus do jogo e do port, três dedos ao mesmo tempo e 60 fps na base. O modo sem controle foi testado ignorando o controle do Odin e ligando e desligando um simulado; a tela 20:9 também foi simulada.
- Novidades: lista dentro do app, aviso de versão nova (com um servidor de teste), falta de internet e lista ainda não publicada.

Não testado: uma batalha inteira só com os botões na tela, outros aparelhos, FSR, 21:9 e proporção da tela, filtros, sessões longas, troféus e escala 4×. Parte dos diálogos ainda está em inglês, como no Windows.

## Para quem for mexer

- `construir_apk.py`: compila uma **cópia** do runtime do Nativ com os ajustes da lista `AJUSTES`; o Nativ instalado não é alterado. Mudar uma flag comum recompila tudo.
- **Versão nova**: acrescente uma entrada no topo de `novidades.json` (`versao`, `codigo` maior que o anterior e as notas nos 4 idiomas). A versão do APK sai dali, e os aparelhos avisam quando esse arquivo chega à branch `main` do GitHub.
- `nativo/`: entrada do programa, o MediaCodec no lugar do FFmpeg e os botões na tela (`d3_toque.c`, um controle virtual da SDL). `app/java/`: launcher, novidades, botões, instalador e leitor de ISO/ZIP.
- `disgaea3.keystore` assina o APK e fica fora do git. Guarde uma cópia: sem ela, uma versão nova só instala desinstalando a anterior.
- Diagnóstico: `files/recomp/session.log`; um `files/env.txt` com `VARIAVEL=valor` por linha define variáveis do Nativ.
