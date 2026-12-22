# Disgaea 3: Absence of Detention — port nativo para Windows

Port sobre o [Project Nativ](https://github.com/TheLostPantheon/nativ) v0.1.6 para o dump europeu **PCSB00098 1.01**.
Repositório **privado por enquanto**.

A documentação completa (instalação, launcher em PT-BR/EN/ES/JA, F10 em 4 idiomas, 60 fps e taxa do monitor, widescreen, 21:9, FSR 3.1, texturas HD com Real-ESRGAN e fonte em Lanczos 8×, filtros de imagem, pixels perfeitos, resolução nativa/interna 6×, saves, watchdog, cheats em memória, estado validado e licenças) está em [LEIA-ME.md](LEIA-ME.md).

## O que tem aqui

- `preparar.py` / `Preparar Disgaea 3.bat`: aplica os patches do port no Project Nativ e instala o pack do jogo.
- `packs/PCSB00098/`: pack do jogo (`pack.toml`, `hooks.c` com widescreen, vídeos e cheats, `texpack.c/.h` das texturas HD, `d3_fx.c` + `shaders/` dos filtros de imagem pós-render (MSL e SPIR-V) e `f10_d3.inc` com a seção do port em **PT-BR/EN/ES/JA**: idioma, 30/60 fps, monitor e FPS, resolução nativa, widescreen/HUD, texturas HD, pixels perfeitos, filtros e cheats).
- `iniciar.py` / `Iniciar Disgaea 3.bat`: launcher e watchdog.
- `ampliar_texturas.py` / `Ampliar Texturas HD.bat`: amplia as texturas originais salvas pelo jogo (Real-ESRGAN `x4plus`/`x4plus-anime` escolhido pelo ruído, 8×/4×/2×, duas passadas + unsharp; a fonte/atlas de glifos `84a15e50` usa Lanczos 8× + contraste no alfa para as letras ficarem legíveis; o logo `6f86b5f3` é preservado como remaster manual a partir da arte oficial, com o subtítulo Absence of Detention refeito no mesmo estilo e copyright refeito em HD).
- `ferramentas/realesrgan/`: Real-ESRGAN ncnn Vulkan 0.2.5.0 e modelos `x4plus`/`x4plus-anime` (BSD-3-Clause, veja `LICENCA.txt`).
- `LEIA-ME.md`: manual e estado validado.

## O que NÃO está no repositório (e não deve ir)

- Dump do jogo, `eboot.bin`/`eboot_origin.bin`, `PSVUPDAT.PUP`, firmware ou chaves.
- Saves (`saves_backup/`), `_diag/` (capturas de teste), logs e `launcher_config.json`.
- `ferramentas/python/` (Pillow): o `Ampliar Texturas HD.bat` baixa do PyPI quando falta.

## Em outro PC

1. Clone este repositório em uma pasta.
2. Extraia o `ProjectNativ-v0.1.6-windows.zip` ao lado da pasta clonada.
3. Coloque também ao lado o seu dump (pastas `PCSB00098` e `PCSB00098_patch`, ou passe os caminhos para o `preparar.py`).
4. Rode `Preparar Disgaea 3.bat`, depois `Iniciar Disgaea 3.bat`.

## Licença

GPL-2.0 ou posterior (`LICENSE`), como o Project Nativ. O Real-ESRGAN em `ferramentas/realesrgan` é BSD-3-Clause. O `vita-recomp-kit` não é usado.
