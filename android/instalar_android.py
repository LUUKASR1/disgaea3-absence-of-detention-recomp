#!/usr/bin/env python3
"""Instala o APK do Disgaea 3 e envia os dados do jogo (os que o Preparar Disgaea 3.bat montou neste PC) para o Android por USB.

E o caminho por cabo; sem PC, o launcher do app instala os mesmos dados de uma ISO, um ZIP/VPK ou uma pasta. Vai so o que o jogo le,
mais um programa.zip (eboot.bin, sce_module e PSVUPDAT.PUP) que o app usa para montar o jogo no aparelho; repetir o comando envia apenas o que mudou. O save do aparelho nunca e trocado: o save do PC so e copiado
quando o aparelho ainda nao tem nenhum (--sem-save: nem assim).

uso: python android/instalar_android.py [--so-apk | --so-dados] [--sem-texturas] [--sem-save] [--titulo PCSE00022] [--serie <adb>]
"""
import argparse, os, shutil, subprocess, sys, tempfile, zipfile

AQUI = os.path.dirname(os.path.abspath(__file__)); PORT = os.path.dirname(AQUI)
TITULOS, PACOTE = ("PCSB00098", "PCSE00022"), "br.disgaea3.port"   # a europeia e a americana: esta fica na pasta PCSE00022 do app
DEST = f"/sdcard/Android/data/{PACOTE}/files"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for o in ("--so-apk", "--so-dados", "--sem-texturas", "--sem-save"): p.add_argument(o, action="store_true")
    p.add_argument("--serie"); p.add_argument("--apk", default=os.path.join(PORT, "dist", "Disgaea3-Android-arm64.apk"))
    p.add_argument("--biblioteca", default=os.path.join(os.environ.get("ATIV_DUMP") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "ProjectNativ", "Nativ", "library"), "decrypted"), help="a pasta decrypted do Nativ, ou a do titulo dentro dela")
    p.add_argument("--titulo", choices=TITULOS, help="sem isto: a que estiver preparada neste PC (a europeia, se forem as duas)")
    x = p.parse_args(); adb = shutil.which("adb")
    if not adb: sys.exit("adb nao encontrado: winget install Google.PlatformTools")
    A = [adb] + (["-s", x.serie] if x.serie else [])
    def sh(cmd): return subprocess.run(A + ["shell", cmd], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
    if subprocess.run(A + ["get-state"], capture_output=True, text=True).stdout.strip() != "device":
        sys.exit("Nenhum aparelho no adb: ligue a depuracao USB, conecte o cabo e aceite a autorizacao na tela.")
    if "arm64-v8a" not in sh("getprop ro.product.cpu.abilist"): sys.exit("Este aparelho nao e ARM64.")
    if not x.so_dados:
        print("Instalando o APK...", flush=True); r = subprocess.run(A + ["install", "-r", x.apk], capture_output=True, text=True)
        if r.returncode: sys.exit("O Android recusou o APK: " + (r.stdout + r.stderr).strip())
    if x.so_apk: return print("Pronto.")
    B = x.biblioteca
    if os.path.isdir(os.path.join(B, "app0")): titulo = x.titulo or next((t for t in TITULOS if os.path.basename(os.path.normpath(B)) == t), TITULOS[0])
    else: titulo = x.titulo or next((t for t in TITULOS if os.path.isfile(os.path.join(B, t, "app0", "eboot.bin"))), TITULOS[0]); B = os.path.join(B, titulo)
    destino = DEST if titulo == TITULOS[0] else f"{DEST}/{titulo}"; envia = []; print("Versao do jogo:", titulo)
    def poe(local, rel, obrig=True):
        if os.path.exists(local): envia.append((local, rel))
        elif obrig: sys.exit(f"Falta {local}: rode Preparar Disgaea 3.bat")
    poe(os.path.join(B, "app0", "Data"), "app0/Data")
    for f in ("param.sfo", "icon0.png", "pic0.png", "trophy"): poe(os.path.join(B, "app0", "sce_sys", f), "app0/sce_sys/" + f, False)
    app0 = os.path.join(B, "app0"); fw = os.path.join(os.path.dirname(PORT), "PSVUPDAT.PUP"); tmp = tempfile.TemporaryDirectory(); prog = os.path.join(tmp.name, "programa.zip")
    if not os.path.isfile(os.path.join(app0, "eboot.bin")): sys.exit("Falta o eboot.bin na biblioteca: rode Preparar Disgaea 3.bat")
    with zipfile.ZipFile(prog, "w") as z:
        z.write(os.path.join(app0, "eboot.bin"), "app0/eboot.bin")
        if os.path.isfile(os.path.join(app0, "sce_sys", "param.sfo")): z.write(os.path.join(app0, "sce_sys", "param.sfo"), "app0/sce_sys/param.sfo")   # e por ele que o app sabe qual versao e
        for f in sorted(os.listdir(os.path.join(app0, "sce_module"))): z.write(os.path.join(app0, "sce_module", f), "app0/sce_module/" + f)
        if os.path.isfile(fw): z.write(fw, "PSVUPDAT.PUP")
        else: print("Sem PSVUPDAT.PUP ao lado da pasta port: escolha-o no app")
    poe(prog, "programa.zip")
    if not x.sem_texturas:
        for d in ("hd", "pixel_perfeito", "vita3k"): poe(os.path.join(B, "texturas", d), "texturas/" + d, False)
    save = os.path.join(B, "recomp", "fs", "savedata0")
    if not x.sem_save and os.path.isdir(save) and os.listdir(save):
        if sh(f"ls -A {destino}/recomp/fs/savedata0 2>/dev/null"): print("O aparelho ja tem save: o do PC nao foi copiado.")
        else: envia.append((save, "recomp/fs/savedata0"))
    for i, (local, rel) in enumerate(envia, 1):
        # as texturas servem para as duas versoes
        alvo = f"{DEST if rel.startswith('texturas/') else destino}/{rel}"; mae = alvo.rsplit("/", 1)[0]; pastas = [mae]
        # o adb nao consegue criar pastas em Android/data (Operation not permitted); o shell consegue: todas antes, vazias
        if os.path.isdir(local): pastas = [alvo + d[len(local):].replace(os.sep, "/") for d, _, _ in os.walk(local)]
        sh("mkdir -p " + " ".join(f"'{d}'" for d in pastas))
        print(f"[{i}/{len(envia)}] {rel}", flush=True)
        r = subprocess.run(A + ["push", "--sync", local, mae + "/"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode: sys.exit("Falha no envio: " + (r.stdout + r.stderr).strip()[-600:])
    print("Pronto. No aparelho, abra Disgaea 3 e, em Dados do jogo, toque em Instalar programa.zip e depois em MONTAR O JOGO (so na primeira vez).")


if __name__ == "__main__": main()
