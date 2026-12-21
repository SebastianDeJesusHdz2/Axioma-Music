import argparse
from pathlib import Path
import sys

from PySide6.QtCore import QStandardPaths, QTimer
from PySide6.QtGui import QFont, QIcon
from PySide6.QtMultimedia import QAudioBufferOutput
from PySide6.QtWidgets import QApplication

from biblioteca import Biblioteca
from identidad import NOMBRE, VERSION
from interfaz import Ventana
from metadata_utils import FORMATOS, normalizar


def preparar_app():
    app = QApplication([sys.argv[0]])
    app.setApplicationName(NOMBRE)
    app.setApplicationDisplayName(NOMBRE)
    app.setApplicationVersion(VERSION)
    app.setDesktopFileName(NOMBRE.lower())
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI" if sys.platform == "win32" else "DejaVu Sans", 10))
    recursos = Path(__file__).resolve().parent
    marca = recursos / "recursos" / "ondiva.png"
    app.setWindowIcon(QIcon(str(marca)))
    return app, marca


def verificar(app, ventana, ruta):
    salida = QAudioBufferOutput(ventana)
    ventana.motor.qt.setAudioBufferOutput(salida)
    ventana.motor.audio.setMuted(True)
    control = {"decodificado": False, "posicion": 0}

    def comprobar():
        if control["decodificado"] and control["posicion"] > 0:
            app.exit(0)

    def buffer(datos):
        if datos.isValid() and datos.byteCount():
            control["decodificado"] = True
            comprobar()

    def posicion(ms):
        control["posicion"] = ms
        comprobar()

    salida.audioBufferReceived.connect(buffer)
    ventana.motor.qt.positionChanged.connect(posicion)
    ventana.motor.error.connect(lambda _: app.exit(2))
    QTimer.singleShot(15000, lambda: app.exit(3))
    ventana.motor.iniciar([ruta], ruta)
    return app.exec()


def ruta_config():
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation))


def config_anterior(app):
    app.setApplicationName("AxiomaMusic")
    anterior = ruta_config() / "config.json"
    app.setApplicationName(NOMBRE)
    return anterior if anterior.is_file() else Path.home() / ".axioma_music" / "config.json"


def main():
    parser = argparse.ArgumentParser(description=f"Reproductor local {NOMBRE}")
    parser.add_argument("--version", action="version", version=f"{NOMBRE} {VERSION}")
    parser.add_argument("archivos", nargs="*", help="archivos de audio para abrir")
    parser.add_argument("--config-dir", type=Path, help="directorio alternativo para la configuración")
    parser.add_argument("--verificar", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    app, marca = preparar_app()
    local = args.config_dir or ruta_config()
    anterior = None if args.config_dir else config_anterior(app)
    biblioteca = Biblioteca(local / "config.json", anterior)
    if biblioteca.nueva and not args.config_dir:
        musica = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MusicLocation)
        if musica and Path(musica).is_dir():
            biblioteca.carpetas.append(normalizar(musica))
    ventana = Ventana(biblioteca, marca)
    ventana.show()
    if args.verificar:
        return verificar(app, ventana, normalizar(args.verificar))
    archivos = [
        normalizar(ruta) for ruta in args.archivos
        if Path(ruta).suffix.lower() in FORMATOS and Path(ruta).is_file()
    ]
    if archivos:
        ventana.motor.iniciar(archivos, archivos[0])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
