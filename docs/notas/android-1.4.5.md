## 🇧🇷 Android 1.4.5 (experimental)

- 🔤 **Corrigido o fechamento ao abrir o jogo** em aparelhos cujas fontes do sistema (como `NotoSansCJK-Regular.ttc` em `CFF2` ou `Roboto-Regular.ttf` incompatível) falhavam no `stbtt_InitFont()` do Dear ImGui:
  - Validação segura das fontes antes de carregar (cabeçalho, tabelas, `glyf`/`loca` ou `CFF `, rejeitando `CFF2`, e `cmap` Unicode).
  - `ImGui_ImplStbTrueType_FontSrcInit` agora respeita `ImFontFlags_NoLoadError`, evitando o `abort()` se uma fonte falhar no parser.
  - Fallbacks automáticos (`/system/fonts/RobotoStatic-Regular.ttf`, `/system/fonts/DroidSans.ttf`, `/system/fonts/DroidSansFallback.ttf` e fonte vetorial embutida do ImGui), com registro no `session.log` da fonte carregada ou ignorada.

**Como atualizar:** instale por cima da `1.4.0`–`1.4.4`. O jogo não precisa ser montado de novo. Os saves são mantidos.

**Testado em um Anbernic RG477M** (`1280×960`, Android 14, Mali-G615): atualização por cima sem recompilar `libjogo.so`, abertura em `4:3`, menu overlay (F10) e registro das fontes no `session.log`.

Achou um problema? Conte em uma [issue](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/issues).

## 🇺🇸 Android 1.4.5 (experimental)

- 🔤 **Fixed a startup crash** on devices whose system fonts (such as `CFF2` `NotoSansCJK-Regular.ttc` or an incompatible `Roboto-Regular.ttf`) failed Dear ImGui's `stbtt_InitFont()`:
  - Safe font validation before loading (header, table bounds, `glyf`/`loca` or `CFF ` — rejecting `CFF2` — and Unicode `cmap`).
  - `ImGui_ImplStbTrueType_FontSrcInit` now honors `ImFontFlags_NoLoadError`, avoiding an `abort()` when a font fails to parse.
  - Automatic fallbacks (`/system/fonts/RobotoStatic-Regular.ttf`, `/system/fonts/DroidSans.ttf`, `/system/fonts/DroidSansFallback.ttf`, and ImGui's built-in vector font), logging which font was loaded or skipped to `session.log`.

**How to update:** install over `1.4.0`–`1.4.4`. No rebuild required. Saves are kept.

**Tested on an Anbernic RG477M** (`1280×960`, Android 14, Mali-G615): updated in place without rebuilding `libjogo.so`, title screen in `4:3`, overlay menu (F10), and font logging in `session.log`.

Found a problem? Tell us in an [issue](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/issues).
