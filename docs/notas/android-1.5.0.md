## 🇧🇷 Android 1.5.0 (estável)

Primeira versão **estável** do port nativo ARM64 para Android, reunindo todas as melhorias validadas até a `1.4.5`:

- 📐 **Modo `4:3` real** (exclusivo no Android): validado no título, na **base** e em **batalha** a `60 fps`, com opção `4:3` e detecção automática em `Da tela`.
- 💾 **Importação de saves via seletor SAF**: aceita ZIPs com subpastas e qualquer slot, gera `.slot<N>` (`844` bytes) automaticamente para saves descriptografados, detecta e avisa sobre saves criptografados (PFS) sem apagar os atuais, oferece **Mesclar** ou **Substituir** e cria backup automático em `saves_backup/`.
- 🔤 **Proteção contra fontes incompatíveis do sistema**: valida fontes antes de carregar (rejeita `CFF2`, truncadas ou sem Unicode), respeita `ImFontFlags_NoLoadError` no Dear ImGui, tenta fallbacks automáticos e registra no `session.log` qual fonte foi carregada ou ignorada.
- 🎨 **Pacotes de textura**: aceita `vita3k_pack.zip`, ZIP só de PNGs do Vita3K e `pixel_perfeito_pack.zip`, limpando arquivos antigos só depois de copiar tudo.
- ✅ Inclui também correção de tela preta/cores em GPUs **Mali**, áudio sem chiado, opções nativas dentro do jogo, controles na tela e câmera na batalha (`1.1.2`).

**Como atualizar:** instale por cima da `1.4.0`–`1.4.5`. **Não** precisa montar nem recompilar o jogo de novo (`chave a22e2ec78d50e4aa`). Os saves são mantidos.

**Testado no Anbernic RG477M (`1280×960`, Android 14, Mali-G615)** e no **AYN Odin 2 Portal**: montagem no aparelho, título/base/batalha em `4:3` a `60 fps`, importação de saves SAF (PFS, Mesclar, Substituir e restauração com SHA-256 idêntico), pacotes de textura Vita3K e Pixel perfeito, áudio, vídeo de abertura e menu overlay.

Achou um problema? Conte em uma [issue](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/issues).

---

## 🇺🇸 Android 1.5.0 (stable)

First **stable** release of the native ARM64 Android port, consolidating every fix and feature validated through `1.4.5`:

- 📐 **True `4:3` mode** (Android only): validated on title screen, **base** and **battle** at `60 fps`, with an explicit `4:3` option and auto-detection under `Screen`.
- 💾 **SAF save import**: accepts ZIPs with subfolders and any slot, auto-generates `.slot<N>` (`844`-byte) metadata for decrypted saves, detects and warns on encrypted (PFS) saves without overwriting existing ones, offers **Merge** or **Replace**, and creates an automatic backup under `saves_backup/`.
- 🔤 **Safe system font handling**: validates font files before loading (rejects `CFF2`, truncated or non-Unicode fonts), honors `ImFontFlags_NoLoadError` in Dear ImGui, tries automatic fallbacks, and logs the chosen or skipped font to `session.log`.
- 🎨 **Texture packs**: supports `vita3k_pack.zip`, PNG-only Vita3K ZIPs, and `pixel_perfeito_pack.zip`, cleaning previous pack files only after copying succeeds.
- ✅ Also includes **Mali** GPU black-screen/color fixes, crackle-free audio, in-game native Settings pages, on-screen touch controls, and the battle camera option (`1.1.2`).

**How to update:** install over `1.4.0`–`1.4.5`. **No** rebuild required (`key a22e2ec78d50e4aa`). Saves are kept.

**Tested on an Anbernic RG477M (`1280×960`, Android 14, Mali-G615)** and an **AYN Odin 2 Portal**: on-device build, title/base/battle in `4:3` at `60 fps`, end-to-end SAF save import (PFS, Merge, Replace, and SHA-256-verified restore), Vita3K and Pixel-perfect texture packs, audio, opening video, and overlay menu.

Found a problem? Tell us in an [issue](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/issues).
