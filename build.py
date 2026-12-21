import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from identidad import NOMBRE, VERSION

RAIZ = Path(__file__).resolve().parent
DIST = RAIZ / "dist"
TEMP = RAIZ / "build"
RECURSOS = RAIZ / "recursos"
ICONO = NOMBRE.lower()


def empaquetar():
    destino = TEMP / "paquete"
    comando = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed",
        "--name", NOMBRE, "--distpath", str(destino), "--workpath", str(TEMP / "pyinstaller"),
        "--specpath", str(TEMP), "--add-data", f"{RECURSOS / (ICONO + '.png')}{os.pathsep}recursos",
        "--add-data", f"{RAIZ / 'estilo.qss'}{os.pathsep}.",
    ]
    if sys.platform == "win32":
        comando += ["--icon", str(RECURSOS / (ICONO + ".ico"))]
    subprocess.run([*comando, str(RAIZ / "main.py")], cwd=RAIZ, check=True)
    return destino / NOMBRE


def appimage(programa, herramienta):
    appdir = TEMP / f"{NOMBRE}.AppDir"
    if appdir.exists():
        shutil.rmtree(appdir)
    carpeta = appdir / "usr" / "lib" / NOMBRE
    shutil.copytree(programa, carpeta, symlinks=True)
    internas = carpeta / "_internal"
    for patron in ("libpulse.so.*", "libpulsecommon-*.so", "libasound.so.*", "libGLdispatch.so.*",
                   "libGLX.so.*", "libGL.so.*", "libEGL.so.*"):
        for lib in internas.glob(patron):
            lib.unlink()
    arranque = appdir / "AppRun"
    arranque.write_text(
        '#!/bin/sh\nbase=$(dirname "$(readlink -f "$0")")\n'
        f'exec "$base/usr/lib/{NOMBRE}/{NOMBRE}" "$@"\n',
        encoding="utf-8",
    )
    arranque.chmod(0o755)
    shutil.copyfile(RECURSOS / f"{ICONO}.png", appdir / f"{ICONO}.png")
    (appdir / f"{ICONO}.desktop").write_text(
        f"[Desktop Entry]\nName={NOMBRE}\nComment=Reproductor de música local\n"
        f"Exec={NOMBRE} %F\nIcon={ICONO}\nType=Application\n"
        "Categories=AudioVideo;Audio;Player;\nTerminal=false\n",
        encoding="utf-8",
    )
    arq = platform.machine()
    salida = DIST / f"{NOMBRE}-Linux-{arq}.AppImage"
    subprocess.run(
        [str(herramienta), str(appdir), str(salida)], check=True,
        env=os.environ | {"ARCH": arq, "VERSION": VERSION, "APPIMAGE_EXTRACT_AND_RUN": "1"},
    )
    salida.chmod(0o755)
    return salida


def main():
    parser = argparse.ArgumentParser(description=f"Empaqueta {NOMBRE} para Linux o Windows")
    parser.add_argument("--appimagetool", type=Path, help="ruta a appimagetool en Linux")
    args = parser.parse_args()
    linux = sys.platform.startswith("linux")
    if linux and not args.appimagetool:
        parser.error("Indica la ruta a appimagetool para empaquetar en Linux.")
    if not linux and sys.platform != "win32":
        parser.error("El empaquetado está disponible en Linux y Windows.")
    DIST.mkdir(exist_ok=True)
    programa = empaquetar()
    if linux:
        salida = appimage(programa, args.appimagetool.resolve())
    else:
        arq = "x64" if platform.machine() == "AMD64" else platform.machine().lower()
        salida = shutil.make_archive(str(DIST / f"{NOMBRE}-Windows-{arq}"), "zip", programa.parent, programa.name)
    print(salida)


if __name__ == "__main__":
    main()
