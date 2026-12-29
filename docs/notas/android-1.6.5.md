## 🇺🇸 Android 1.6.5 (+ Windows 1.1.8)

- 🔓 **`eboot.bin` modified by the dumper:** the app now accepts the one changed by the mai_moe dumper (1.01 dump), even without `eboot_origin.bin`. It is restored to the original and only used if the SHA-256 matches.
- 📂 **Executables already converted to `.elf`** are accepted too: `eboot.bin.elf`, `libc.suprx.elf` and `libfios2.suprx.elf`.
- 💬 **Clearer warning:** the app only says `eboot.bin` is encrypted when that is really the cause. `montagem.log` now shows the SHA-256 of each executable it read.
- 🖥️ **Windows:** the files are the same 1.1.8 from the [previous release](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/tag/v1.1.8). If you already have it, there is nothing to update.
- 🎨 **Texture packs:** unchanged from [1.1.1](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/tag/v1.1.1) (`vita3k_pack.zip` and `pixel_perfeito_pack.zip`).

**How to update (Android):** install `Disgaea3-Android-arm64.apk` over your current version, without uninstalling. **The app builds the game once more**; your data and saves are kept.

The game must still be the European Vita version, 1.01. `libc.suprx` and `libfios2.suprx` must also be decrypted.

**Testing:** on a POCO X6 Pro, test builds built the game from the modified `eboot.bin` and from `eboot.bin.elf`, up to the opening video. The same code, still numbered 1.6.4, was then installed and the game ran normally from an `eboot.bin`. This final APK, with only the version and notes changed, was checked on a PC only. Please report any problem along with your `montagem.log`.

---

## 🇧🇷 Android 1.6.5 (+ Windows 1.1.8)

- 🔓 **`eboot.bin` alterado pelo dumper:** o app agora aceita o que foi mudado pelo dumper mai_moe (dump da 1.01), mesmo sem o `eboot_origin.bin`. Ele volta ao original e só vale se o SHA-256 bater.
- 📂 **Executáveis já convertidos em `.elf`** também são aceitos: `eboot.bin.elf`, `libc.suprx.elf` e `libfios2.suprx.elf`.
- 💬 **Aviso mais claro:** o app só diz que o `eboot.bin` está criptografado quando é ele mesmo. O `montagem.log` agora mostra o SHA-256 de cada executável lido.
- 🖥️ **Windows:** os arquivos são os mesmos da 1.1.8, da [release anterior](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/tag/v1.1.8). Quem já tem não precisa atualizar.
- 🎨 **Packs de textura:** os mesmos da [1.1.1](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases/tag/v1.1.1) (`vita3k_pack.zip` e `pixel_perfeito_pack.zip`).

**Como atualizar (Android):** instale `Disgaea3-Android-arm64.apk` por cima da versão atual, sem desinstalar. **O app monta o jogo mais uma vez**; os dados e os saves ficam.

O jogo continua precisando ser o de Vita europeu, na 1.01. O `libc.suprx` e o `libfios2.suprx` também precisam estar descriptografados.

**Testes:** em um POCO X6 Pro, versões de teste montaram o jogo com o `eboot.bin` alterado e com o `eboot.bin.elf`, até o vídeo de abertura. Depois, o mesmo código, ainda com o número 1.6.4, foi instalado e o jogo rodou normalmente a partir de um `eboot.bin`. Este APK final, que só muda a versão e as notas, foi conferido apenas no PC. Se tiver algum problema, avise e mande o `montagem.log`.
