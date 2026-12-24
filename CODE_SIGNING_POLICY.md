# Política de assinatura de código / Code signing policy

O `Disgaea3Launcher.exe` deste projeto é uma compilação direta do `iniciar.py` com PyInstaller (`build_launcher.py`), **sem certificado Authenticode**. Por isso, alguns antivírus e o SmartScreen do Windows podem exibir um aviso genérico de programa Python empacotado (falso positivo). O arquivo não contém código de jogo, dump, atualização ou chave.

## Como conferir o que você baixou

- Baixe sempre o ZIP e o `SHA256SUMS.txt` na página de [Releases](https://github.com/LUUKASR1/disgaea3-absence-of-detention-recomp/releases) deste repositório.
- Compare o SHA-256 do ZIP com o valor publicado em `SHA256SUMS.txt` e, se quiser, recalcule o hash do `Disgaea3Launcher.exe` extraído.

No Windows (PowerShell), dentro da pasta extraída:

```powershell
Get-FileHash .\Disgaea3Launcher.exe -Algorithm SHA256
```

No Linux/macOS:

```bash
sha256sum Disgaea3Launcher.exe
```

## Compilar você mesmo

O código-fonte do launcher é público (`iniciar.py`, `assets/`). Para gerar seu próprio executável:

```powershell
python -m pip install pyinstaller
python build_launcher.py
```

O script usa `iniciar.py`, `assets/disgaea3.ico`, `assets/launcher_icon.png` e `assets/launcher_version.txt`, e grava `Disgaea3Launcher.exe` na raiz do port.

## Reportar um falso positivo

Se o seu antivírus bloquear o executável, confira o hash contra a release, envie o arquivo para análise no serviço do fabricante do antivírus e abra uma issue com o nome do antivírus, a versão e o SHA-256. Não desative a proteção do sistema para executar arquivos de origem desconhecida.