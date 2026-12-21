from dataclasses import dataclass, field
import json
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from metadata_utils import normalizar
from tema import AjustesVisuales

FAVORITOS = "Favoritos"


@dataclass(slots=True)
class Lista:
    canciones: list[str] = field(default_factory=list)
    portada: str = ""


class Biblioteca:
    def __init__(self, archivo, anterior=None):
        self.archivo = Path(archivo)
        self.carpetas = []
        self.listas = {FAVORITOS: Lista()}
        self.volumen = 70
        self.silencio = False
        self.aleatorio = False
        self.repeticion = 0
        self.apariencia = AjustesVisuales()
        self.nueva = not self.archivo.exists() and not (anterior and Path(anterior).exists())
        origen = self.archivo if self.archivo.exists() else anterior
        if origen:
            self.cargar(Path(origen))

    @staticmethod
    def rutas(datos):
        if not isinstance(datos, list):
            return []
        return list(dict.fromkeys(
            normalizar(ruta) for ruta in datos if isinstance(ruta, str) and ruta.strip()
        ))

    def cargar(self, origen):
        try:
            datos = json.loads(origen.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, ValueError) as error:
            logging.warning("No se pudo leer %s: %s", origen, error)
            return
        if not isinstance(datos, dict):
            return
        self.carpetas = self.rutas(datos.get("folders"))
        listas = datos.get("playlists", {})
        if isinstance(listas, dict):
            for nombre, lista in listas.items():
                if isinstance(lista, list):
                    lista = {"songs": lista}
                if isinstance(nombre, str) and nombre.strip() and isinstance(lista, dict):
                    portada = lista.get("banner")
                    self.listas[nombre] = Lista(
                        self.rutas(lista.get("songs")), portada if isinstance(portada, str) else "",
                    )
        volumen = datos.get("volume")
        repeticion = datos.get("repeat")
        if type(volumen) is int:
            self.volumen = min(100, max(0, volumen))
        if type(repeticion) is int and repeticion in (0, 1, 2):
            self.repeticion = repeticion
        self.aleatorio = datos.get("shuffle") is True
        self.silencio = datos.get("muted") is True
        self.apariencia = AjustesVisuales.desde_dict(datos.get("appearance"))

    def guardar(self):
        self.archivo.parent.mkdir(parents=True, exist_ok=True)
        datos = {
            "folders": self.carpetas,
            "playlists": {
                nombre: {"songs": lista.canciones, "banner": lista.portada}
                for nombre, lista in self.listas.items()
            },
            "volume": self.volumen, "muted": self.silencio,
            "shuffle": self.aleatorio, "repeat": int(self.repeticion),
            "appearance": self.apariencia.a_dict(),
        }
        temporal = None
        try:
            with NamedTemporaryFile(
                dir=self.archivo.parent, prefix=".axioma-", delete=False,
                mode="w", encoding="utf-8",
            ) as salida:
                temporal = Path(salida.name)
                json.dump(datos, salida, indent=2, ensure_ascii=False)
                salida.write("\n")
                salida.flush()
                os.fsync(salida.fileno())
            temporal.replace(self.archivo)
        finally:
            if temporal is not None:
                temporal.unlink(missing_ok=True)

    def guardar_lista(self, nombre, anterior=None):
        nombre = nombre.strip()
        if anterior == nombre and anterior in self.listas:
            return nombre
        if not nombre or any(nombre.casefold() == otro.casefold() for otro in self.listas if otro != anterior):
            raise ValueError("Escribe un nombre distinto al de las listas existentes.")
        if anterior == FAVORITOS:
            raise ValueError("Favoritos es una lista del sistema.")
        if anterior is None:
            self.listas[nombre] = Lista()
        else:
            self.listas = {
                (nombre if clave == anterior else clave): lista for clave, lista in self.listas.items()
            }
        return nombre

    def alternar_favorito(self, ruta):
        canciones = self.listas[FAVORITOS].canciones
        if ruta in canciones:
            canciones.remove(ruta)
            return False
        canciones.append(ruta)
        return True

    def quitar_de_listas(self, ruta):
        for lista in self.listas.values():
            if ruta in lista.canciones:
                lista.canciones.remove(ruta)
