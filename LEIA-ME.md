# Disgaea 3: Absence of Detention — port nativo para Windows

Base: [Project Nativ](https://github.com/TheLostPantheon/nativ) v0.1.6 (GPL-2.0 ou posterior). Esta pasta tem só o que é específico do Disgaea 3. Nenhum arquivo do jogo, firmware ou chave faz parte dela.

## Como usar

1. Baixe `ProjectNativ-v0.1.6-windows.zip` nas releases do Nativ e extraia ao lado da pasta `port`.
2. Abra o Project Nativ e adicione o `PSVUPDAT.PUP`. Feche o programa.
3. Rode `Preparar Disgaea 3.bat`. Ele acha o Nativ sozinho, aplica as correções do port e grava tudo em `port\preparar.log`. Só é preciso rodar de novo quando o pack/port for atualizado.
4. Abra `Iniciar Disgaea 3.bat` (launcher do port) e clique em **Jogar**.

O jogo também inicia pelo próprio Project Nativ (o pack já fica instalado), mas o launcher aplica as opções do port e mantém o watchdog ligado.

## Launcher (`Iniciar Disgaea 3.bat` / `iniciar.py`)

Interface em PT-BR, inglês e espanhol (o idioma escolhido também vale para a seção do port no F10).

- **Jogar**: inicia o `game_host.exe` direto, sem janela de console. Fechar o launcher não fecha o jogo.
- **Preparar / Recompilar**: executa o `preparar.py`.
- **Gráficos**: resolução interna (1× a 6×; padrão **6×**), opção **Resolução nativa automática** (calcula a escala pela altura da tela; em 1440p = 3×), widescreen (16:9, 21:9, 32:9 ou Janela), layout do HUD (Bordas, 16:9 central, Esticado), preencher a tela (Fit/Stretch/Fill), FSR 3.1, texturas HD, salvar texturas originais, mundo em resolução total, geração de quadros, tela cheia e nitidez.
- **Jogo e idiomas**: pular abertura e vídeos ao iniciar; idioma do launcher e do F10.
- **Saves**: lista os saves do port, faz backup ZIP, restaura, exporta/importa a pasta e abre a pasta.
- **Segurança (watchdog)**: liga/desliga e define o tempo de espera (1 a 240 min; padrão 20). Veja abaixo.
- Linha de comando: `iniciar.py --selftest`, `--print-paths` e `--launch` (este último só abre o jogo; o watchdog roda apenas com a janela do launcher aberta).

### Watchdog ("desligar o PC se ficar muito tempo em espera")

Só conta como travamento:

- o processo do jogo continuar rodando **sem janela visível** pelo tempo configurado; ou
- a janela ficar marcada pelo Windows como **"Não está respondendo"** (`IsHungAppWindow`) pelo tempo configurado.

Ficar parado no título, num menu, numa cutscene ou numa batalha não dispara nada. Ao disparar, o Windows agenda o desligamento com 60 s para cancelar; o launcher mostra um botão para cancelar (`shutdown /a`). Se o launcher for fechado com o jogo aberto, o jogo continua, mas o watchdog é desativado.

Para testar sem desligar o PC: variáveis `DISGAEA3_WATCHDOG_DRYRUN=1` (só registra em `port\launcher.log`) ou `DISGAEA3_WATCHDOG_NOOP=1`.

## Menu F10 (dentro do jogo)

O Nativ já traz as abas Display, Game, Controls, Performance e Help. O pack deste port liga (`RECOMP_D3_PAGE=1`) a seção **Disgaea 3** em F10 > Game:

- **Idioma do menu do port**: Português (BR), English ou Español.
- **Pular abertura e vídeos**: inicia direto no título (~15-20 s em vez de ~156 s neste PC). Vale no próximo início. Pula todos os vídeos do jogo.
- **Resolução interna**: seletor 1× a 6×, aplica na hora (`gfx_gpu_render_scale_request`) e fica salvo em `render_scale`. Quando a escala da tela difere da escolhida, aparece o atalho **Escala da tela (3×)** para voltar à escala que cobre a tela.
- **Texturas HD**: liga/desliga na hora.
- **Pixels perfeitos (originais)**: usa as texturas originais com amostragem nearest (sem bilinear), pixels nítidos e sem borrão; com isso ligado as HD ficam desligadas. Vale na hora (`tex_nearest`).
- **Filtro de imagem**: Desligado, CRT, Scanlines, Grade LCD, Vivido, Quente, Frio, Sépia, Preto e branco ou Vinheta (10 modos, `d3_filter` 0-9). Roda depois do render e antes do F10 (o menu não é filtrado).
- **Intensidade do filtro**: 0-100% (`filter_strength`), desabilitado com o filtro desligado.
- **FSR 3.1 (experimental)**: também alterna com F4.
- **Salvar texturas originais**: para ampliar depois.
- **Texto do jogo**: English (USA) — veja Idiomas.
- **Cheats (Disgaea 3)**: HL (máximo 9.999.999 ou +1.000.000), status máximo do time, HP/SP sempre cheios, curar e restaurar originais; veja Troféus e cheats.

O restante do F10 é o menu base do Nativ (em inglês).

## Desempenho, widescreen e imagem

- **60 fps**: correção do vblank no `display.c` (um vblank por quadro). Medido: 300 quadros em 5,00 s; título, base 3D, menu principal e Item Bag a 60 fps. O título do jogo mostra `60.0 fps` sem geração de quadros.
- **Widescreen 21:9**: hook `d3_aspect` alarga a cena 3D (Hor+); HUD 2D em `Edges` nas bordas, sem esticar. 32:9 e HUD `Stretched` ainda não foram testados.
- **Resolução interna**: padrão **6×** (alvo 6144×3264 na janela 2560×1440), sem depender de variável de ambiente. Também dá para escolher 1×–6× no launcher ou no F10. A opção antiga "resolução nativa" continua disponível como caixa opcional no launcher (volta a 3× em 1440p), mas vem desligada por padrão.
- **FSR 3.1**: validado no título e na base 3D, 300/300 quadros sem reiniciar e sem artefatos visíveis (o runtime trata os três alvos de exibição como um só).
- **Geração de quadros**: existe no F10/launcher, mas fica desligada por padrão. Com 60 fps reais ela só adiciona atraso e infla o contador exibido.

## Idiomas (PT-BR / EN / ES)

- O dump europeu (PCSB00098 1.01) só traz texto de jogo em inglês (`LANGUAGES = "english_us"`). `Data\START.dat` é `NISPACK`; `talk.dat` e `script.dat` são binários, não têm strings PT/ES legíveis e não há `soundPackMsgPT`/`soundPackMsgES`.
- **PT-BR, EN e ES foram implementados no launcher e na seção do port no F10** (interface). A história, os menus e os diálogos do jogo continuam em inglês. Tradução do texto do jogo não foi feita.

## Texturas HD

1. No jogo: F10 > Display > **Save original textures** (ou o interruptor da seção do port) e jogue; cada textura exibida é salva uma vez em `texturas/originais`.
2. Feche o jogo e rode `Ampliar Texturas HD.bat` (ou o botão do launcher). Usa o Real-ESRGAN de `port\ferramentas\realesrgan` se estiver instalado; senão, Lanczos. O modelo é escolhido pelo ruído da textura: `realesrgan-x4plus-anime` para arte 2D (personagens, ícones, logo, fontes) e `realesrgan-x4plus` para fundos/fotos (preserva a textura em vez de alisar). São duas passadas de IA (4× + 4×, reduzidas em Lanczos para o tamanho final) onde cabe na memória e um unsharp leve no fim. Escala: **8×** nas pequenas (até 128×128, incluindo os retratos 80×80 do menu), **4×** nas médias (até 512×512) e **2×** nas grandes (até 1024×1800). Rodar de novo só amplia o que falta, refaz automaticamente os que estavam no tamanho antigo e não refaz o que já está em IA no tamanho novo (`_ia`); `--refazer` força tudo, e `--modelo auto|x4plus-anime|x4plus` escolhe o modelo.
3. Abra o jogo: **Texturas HD** liga/desliga na hora.

Estado: 58 originais e 57 HD em IA (Real-ESRGAN, 77,5 MB). Tamanhos finais: retratos 80×80 → 640×640; 128×128 → 1024×1024; 256×256 → 1024×1024; 512×512 → 2048×2048; logo 640×360 → 2560×1440; fundo 1024×1720 → 2048×3440. A 16×16 uniforme foi pulada. Em 55 texturas a cor e o alfa vêm da IA; nas 2 com alfa em gradiente suave (sombra/brilho) a cor vem da IA e o alfa fica em Lanczos para não endurecer a borda. Carrega sem corrupção (`texturas: 57 em HD, 58 originais salvas`); título, logo, base 3D e os retratos do menu foram conferidos com as texturas novas. Comparados com o original ampliado em Lanczos, os retratos ficam com traços e olhos bem mais definidos e os fundos (x4plus) mantêm pedras/madeira com mais detalhe. Para substituir à mão, salve em `texturas/hd` um PNG cujo nome comece com os mesmos 16 caracteres da original. Pasta: `%LOCALAPPDATA%\ProjectNativ\Nativ\library\decrypted\PCSB00098\texturas`.

Cobertura: só as 58 texturas já exibidas no jogo. Para HD completo, ative "Salvar texturas originais", jogue mais e rode o `Ampliar Texturas HD.bat` de novo.

## Saves

- O save do port fica em `recomp\fs\savedata0` (`data0000_*.bin`, `.slot0`) — é o formato `savedata0` do Nativ.
- O launcher faz backup/restauração/importação ZIP **desse formato**; não converte memory card do Vita.
- Backups em ZIP ficam em `port\saves_backup`; ao restaurar/importar, o estado atual é copiado antes para um ZIP de segurança.

## Troféus e cheats

- **Troféus**: o registro NPWR02979_00 (54 troféus) carrega no Nativ. Um desbloqueio durante o jogo ainda não foi observado/validado; os endereços candidatos estão anotados no `pack.toml` (`0x8103ce8a`, `0x8103cf74`).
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
- Não adicione as pastas do dump pelo launcher do Nativ: ele exige licença para a atualização e o `eboot.bin` dela foi alterado pelo dumper. O `preparar.py` usa o original e não mexe no dump.

## Estado validado (22/12/2026)

PC de teste: Windows, RTX 5070, tela 2560×1440; 6× em 6144×3264 e 21:9.

- 60 fps real (sem geração de quadros): 300 quadros em 5,00 s; título, base 3D, menu principal e Item Bag.
- Resolução interna 6× validada no título e no mapa (save slot 0, cap. 1, com movimento), iniciada pelo launcher sem variável de ambiente: 40 amostras, fps mínimo/mediana/máximo 60,0/60,0/60,0, pior frame 17,1 ms, 0 hitches. Em outra sessão de 40 s: 65 amostras, pior frame 16,9 ms. 3× também validado a 60 fps.
- 21:9 com HUD Edges: cena mais larga, menu, Item Bag e painel de personagem sem esticar. 32:9 e Stretched não testados.
- FSR 3.1: título e base 3D, 300/300 quadros sem reiniciar.
- Texturas HD: 57 em IA (Real-ESRGAN, `x4plus-anime`/`x4plus` por ruído, 8×/4×/2×, duas passadas + unsharp, 77,5 MB) carregando sem corrupção; retratos 80×80 do menu em 640×640, logo em 2560×1440 e cena 3D conferidos; alfa corrigido nas 2 texturas de alfa suave.
- Filtros de imagem (F10 > Game): CRT e Sépia conferidos em jogo (scanlines/máscara RGB/vinheta e tonalização); shader do port em SPIR-V (Vulkan) e MSL, sem o erro `post: FXAA/CAS unavailable`. O slider de intensidade grava `filter_strength` (ex.: 0,29 em ~30%). Os outros 7 modos (Scanlines, Grade LCD, Vivido, Quente, Frio, Preto e branco, Vinheta) usam o mesmo shader, mas não foram testados um a um.
- Pixels perfeitos (originais): `tex_nearest = 1` desliga as HD e usa as originais com nearest; comparado em captura, sem bilinear/borrão.
- Pular abertura/vídeos: título em ~15-20 s (antes ~156 s).
- F10 > Game: seção do port em PT-BR, EN e ES (layouts dos três idiomas conferidos visualmente), com "Resolução interna" 1×–6× e cheats. Cheats validados na tela Status e no menu: HL 9.999.999, 6 personagens com HP/SP e atributos em 9999, lock de HP/SP, cura e restauração para os valores originais (o botão Restaurar fica desabilitado sem uso e após restaurar). Nada foi persistido em disco.
- Launcher: quatro abas conferidas visualmente, acentos em PT/ES, autoteste OK (INI, saves, janela, descoberta do Nativ), `.bat` OK, JSON válido, `native_res` desligado por padrão.
- Watchdog: dry-run confirmado (dispara após o limite sem janela visível, registra log e cancela; janela visível não conta); desligamento real não foi testado.
- Save do port: carregar/salvar no jogo e backup/restauração/importação no autoteste. Restaurar um save pelo launcher e carregá-lo no jogo ainda não foi testado.
- Falta testar: batalha, desbloqueio de troféus, 32:9 / HUD Stretched, escalas 1×–5× pela UI do F10, os outros 7 filtros de imagem, MSL/Metal (este PC é Vulkan/Windows), tradução do texto do jogo.

## Licenças

- Este port segue a GPL-2.0 ou posterior, como o Project Nativ. A conversão de SELF em `preparar.py` vem do `decrypt/fself2elf.py` dele.
- O código do Disgaea D2 Recomp é MIT e pode ser portado, com o aviso de copyright.
- O Real-ESRGAN (ncnn Vulkan 0.2.5.0 e modelos `x4plus`/`x4plus-anime`) em `port\ferramentas\realesrgan` é BSD-3-Clause (Real-ESRGAN, ncnn e nihui); licença em `LICENCA.txt`.
- O `vita-recomp-kit` não é usado: a licença dele (MITNC-1.0) reserva os direitos contra ferramentas da Anthropic.