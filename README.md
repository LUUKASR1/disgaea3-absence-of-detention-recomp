<p align="center"><img alt="Disgaea 3: Absence of Detention — Native Port" src="docs/images/banner.png" width="820"></p>

<h1 align="center">Disgaea 3: Absence of Detention — Recomp</h1>
<p align="center"><b>Windows x64 &amp; Android ARM64</b> · play your own PS Vita dump, recompiled natively with PS3 HD textures &amp; portraits.<br>
<a href="#-english">English</a> · <a href="#-português">Português</a></p>

<p align="center">
<a href="https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/LUUKASR1/disgaea3-absence-of-detention-recomp?style=for-the-badge&color=c83246&label=version"></a>
<img alt="Windows" src="https://img.shields.io/badge/Windows-x64%20%C2%B7%20DirectX%2012-0078D4?style=for-the-badge&logo=windows">
<img alt="Android" src="https://img.shields.io/badge/Android-ARM64%20%C2%B7%20Vulkan-3DDC84?style=for-the-badge&logo=android&logoColor=white">
<br>
<img alt="PS Vita" src="https://img.shields.io/badge/PS%20Vita-PCSB00098%201.01-2554C7?style=flat-square">
<img alt="60 fps" src="https://img.shields.io/badge/60%20fps-locked-2ea043?style=flat-square">
<img alt="Languages" src="https://img.shields.io/badge/UI-EN%20%C2%B7%20PT%20%C2%B7%20ES%20%C2%B7%20JA-6a3fd6?style=flat-square">
<img alt="Translation" src="https://img.shields.io/badge/game-EN%20%2B%20PT--BR%20(100%25)-d9a648?style=flat-square">
<img alt="License" src="https://img.shields.io/badge/license-GPL--2.0+-8957e5?style=flat-square">
</p>

<p align="center">
<a href="https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/latest"><b>⬇️ Download</b></a> ·
<a href="https://luukasr1.github.io/disgaea3-absence-of-detention-recomp/compare.html"><b>🔁 Before / After Slider</b></a> ·
<a href="#%EF%B8%8F-gallery--before--after">🖼️ Gallery</a> ·
<a href="#-compatibility">🎮 Compatibility</a> ·
<a href="https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/issues">🐞 Report issue</a>
</p>

<p align="center">
<a href="https://buymeacoffee.com/LUUKASR"><img alt="Buy Me a Coffee" src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black"></a>
</p>

---

## 🇺🇸 English

> **No game files, updates, firmware, keys, saves, or compiled game code are distributed.** You need your own European PS Vita copy (`PCSB00098 1.01`) + `PSVUPDAT.PUP`. Independent project, not affiliated with the rights holders.
>
> **Current release:** **Windows `1.1.5` + Android `1.6.2` (Stable)**. Texture packs are hosted permanently in [v1.1.1](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/tag/v1.1.1) (`vita3k_pack.zip` and `pixel_perfeito_pack.zip`).

### 🆕 New in 1.1.5 + Android 1.6.2

- 🎯 **Skip Story hand cursor fix (Windows &amp; Android):** `traduzir.py` now preserves original leading/trailing fullwidth spaces (`\u3000`), fixing the misaligned finger cursor on **`Yes` / `No`** plus **103 other aligned strings** in `INPROGRAMTXTDB.dat`.
- 🎞️ **Locked 60.000 FPS defaults on Android:** new installs default to `anisotropy = 0` and `d3_filter = 0` (validated on **AYN Odin 2 Portal** in the Raspberyl battle at `2x` / `2048×1088` — 9,000 consecutive frames at `60.000 FPS`, ±`0.001 s`).
- 🌍 **100% PT-BR `talk.dat` translation (1.1.4 / 1.6.1):** **+5,716 unique lines translated** (`15,164 / 16,010` groups — **0** remaining English lines!), covering Honor Quotient tutorials, Raspberyl Mode, extra chapters, DLCs and base NPC dialogues.
- 🎨 **Disgaea D2 gothic Android launcher (1.6.0):** obsidian, silver, gold and crimson palette, player's `icon0.png` / `pic0.png`, `PCSB00098 1.01` badge, and responsive **4:3** (`1280×960` RG477M) &amp; **16:9** (`1920×1080` Odin 2 Portal) layouts with zero mid-word wrapping.
- 🚀 **No duplicate ImGui overlay &amp; safe Vulkan pause/resume:** `Select + Start`, `≡`, and `Back` return straight to the launcher with **`RESUME`**, keeping the game process alive (`FLAG_ACTIVITY_REORDER_TO_FRONT` + clean `ANativeWindow` release/reclaim).

### 🖼️ Gallery &amp; Before / After

**Android Launcher (4:3 RG477M) — 1.5.0 vs Current**

<p align="center"><img alt="Android Launcher Before vs After" src="docs/images/android-1.6.0/compare-android-launcher.gif" width="720"><br><sub>Auto-playing wipe comparison · <a href="https://luukasr1.github.io/disgaea3-absence-of-detention-recomp/compare.html">Open interactive draggable slider (mouse &amp; touch) →</a></sub></p>

| Before (1.5.0) | After (Current) |
|:---:|:---:|
| <img src="docs/images/android-1.6.0/android-launcher-before.jpg" width="420"><br><sub>Legacy pink/purple layout with wrapped labels in 4:3</sub> | <img src="docs/images/android-1.6.0/android-launcher-after.jpg" width="420"><br><sub>D2 gothic theme + responsive 4:3 layout + `PCSB00098 1.01`</sub> |

**AYN Odin 2 Portal (16:9 · 1920×1080)**

<table>
<tr><td align="center"><img src="docs/images/android-1.6.0/odin-settings.jpg" width="420"><br><sub>Settings (PT-BR · 16:9)</sub></td><td align="center"><img src="docs/images/android-1.6.0/odin-data.jpg" width="420"><br><sub>Game data &amp; texture packs (16:9)</sub></td></tr>
</table>

**Anbernic RG477M (4:3 · 1280×960)**

<table>
<tr><td align="center"><img src="docs/images/android-1.6.0/android-settings-more.jpg" width="300"><br><sub>4:3 aspect, picture fit &amp; touch</sub></td><td align="center"><img src="docs/images/android-1.6.0/android-saves.jpg" width="300"><br><sub>Saves (SAF import/export + backup)</sub></td><td align="center"><img src="docs/images/android-1.6.0/android-data.jpg" width="300"><br><sub>Vita, firmware, HD &amp; Pixel-perfect</sub></td></tr>
<tr><td align="center"><img src="docs/images/android-1.6.0/android-resume.jpg" width="300"><br><sub>Instant RESUME (no duplicate overlay)</sub></td><td align="center"><img src="docs/images/android-1.6.0/android-game-43.jpg" width="300"><br><sub>4:3 title screen (same PID on resume)</sub></td><td align="center"><a href="https://luukasr1.github.io/disgaea3-absence-of-detention-recomp/compare.html"><b>Open interactive slider →</b></a><br><sub>Mouse &amp; touch comparison</sub></td></tr>
</table>

### ✨ Highlights

- 🖥️ **`Disgaea3Launcher.exe` (Windows)** &amp; native **Android launcher** in EN · PT · ES · JA.
- 🎞️ **Locked 60 FPS** with monitor refresh support, 1×–6× internal resolution (Windows) / 1×–4× (Android), FSR 3.1, VSync, and **Android-only 4:3 mode**.
- 🧵 **HD &amp; Pixel-perfect textures:** 730 HD textures, native **Vita3K texture pack** support (`vita3k_pack.zip`, 3,348+ textures), and 638 1:1 PS3 pixel-perfect textures.
- 🧭 **In-game native Settings:** video, filters, controls, keys, trophies (NPWR02979_00, 54 trophies), cheats, characters, and **battle camera** (`Game default` / `Keep zoom` / `Zoom and angle`).
- 💾 **Saves:** ZIP import/export supporting subfolders, any slot, automatic `.slot<N>`, PFS encryption warning, and **Merge / Replace** with auto backup.
- 🌍 **Complete PT-BR translation** (`talk.dat` 100% + aligned `INPROGRAMTXTDB.dat`), selectable with **English (USA)**.

### 🎮 Compatibility

| Platform / Version | Status |
|---|:---:|
| **Windows x64** · PCSB00098 1.01 (EU) | ✅ Tested |
| **Android ARM64** · AYN Odin 2 Portal (Adreno 740, 16:9) | ✅ Tested (60.000 FPS) |
| **Android ARM64** · Anbernic RG477M (Mali-G615, 4:3) | ✅ Tested |
| PS3 *Absence of Justice* dump (optional extras) | ✅ Supported |
| Other Vita regions (US/JP) | ⚪ Untested |

### 📥 Quick Start

- **Windows:** extract `Disgaea3-Port-Windows-v1.1.5.zip` next to [Project Nativ v0.1.6](https://github.com/TheLostPantheon/nativ), add `PSVUPDAT.PUP` inside Nativ once, place your Vita dump (folder, ISO, ZIP, or VPK) beside `port`, run `Preparar Disgaea 3.bat`, then open `Disgaea3Launcher.exe`.
- **Android:** install `Disgaea3-Android-arm64.apk`, choose your decrypted Vita EU 1.01 dump (ISO/ZIP/VPK/folder) and `PSVUPDAT.PUP`, tap **BUILD THE GAME**, and play. Guide: [android/LEIA-ME.md](android/LEIA-ME.md).

### 🤝 Support &amp; Credits

Open an [issue](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/issues) with logs (`port\preparar.log` / `session.log`).
☕ Optional support: [Buy Me a Coffee](https://buymeacoffee.com/LUUKASR).
Built on [Project Nativ](https://github.com/TheLostPantheon/nativ) v0.1.6 (GPL-2.0+); PT-BR base and PS3 textures come from [disgaea3-absence-of-justice-recomp](https://github.com/LUUKASR1/disgaea3-absence-of-justice-recomp). [Manual](LEIA-ME.md) · [Code signing policy](CODE_SIGNING_POLICY.md) · [License](LICENSE)

---

## 🇧🇷 Português

> **Nenhum arquivo do jogo, atualização, firmware, chave, save ou código compilado é distribuído.** Você precisa da sua própria cópia europeia de PS Vita (`PCSB00098 1.01`) + `PSVUPDAT.PUP`.
>
> **Versão atual:** **Windows `1.1.5` + Android `1.6.2` (Estável)**. Pacotes de textura permanentes na [release v1.1.1](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/tag/v1.1.1).

### 🆕 Novidades da 1.1.5 + Android 1.6.2

- 🎯 **Dedinho alinhado na janela de Pular Cena (Windows e Android):** `traduzir.py` agora preserva os espaços de largura total (`\u3000`) iniciais e finais de `INPROGRAMTXTDB.dat`, corrigindo **`Sim` / `Não`** (7 espaços iniciais) e outras **103 strings alinhadas**.
- 🎞️ **60.000 FPS cravados por padrão no Android:** instalações novas abrem com `anisotropy = 0` e `d3_filter = 0` (validado no **AYN Odin 2 Portal** na batalha contra a Raspberyl em `2x` / `2048×1088` — 9.000 quadros seguidos sem quedas).
- 🌍 **Tradução PT-BR 100% completa (`talk.dat` — 1.1.4 / 1.6.1):** **+5.716 falas únicas** (`15.164 / 16.010` grupos, **`0`** linhas em inglês restantes!), incluindo tutoriais do **Quociente de Honra**, **Raspberyl Mode**, capítulos extras, DLCs e diálogos da base.
- 🎨 **Tema gótico Disgaea D2 no Android (1.6.0):** obsidiana, prata, ouro e carmesim, layout responsivo em **`4:3`** (RG477M) e **`16:9`** (Odin 2 Portal), fim do overlay ImGui duplicado (`Select + Start`, `≡`, `Voltar` → launcher com `RESUME`/`VOLTAR`) e pausa/retomada segura no Vulkan.

Veja a galeria e o comparativo interativo acima ([compare.html](https://luukasr1.github.io/disgaea3-absence-of-detention-recomp/compare.html)) e o guia completo em [LEIA-ME.md](LEIA-ME.md) e [android/LEIA-ME.md](android/LEIA-ME.md).
