from dataclasses import dataclass
from pathlib import Path
import base64
import os
import unicodedata

import mutagen
from mutagen.flac import Picture

FORMATOS = frozenset({
    ".mp3", ".flac", ".wav", ".ogg", ".oga", ".m4a", ".aac", ".wma",
    ".opus", ".aif", ".aiff", ".alac", ".m4b", ".ape",
})


@dataclass(frozen=True, slots=True)
class Pista:
    ruta: str
    titulo: str
    artista: str = ""
    album: str = ""
    ms: int = 0
    tam: int = 0
    formato: str = ""

    @classmethod
    def basica(cls, ruta):
        archivo = Path(ruta)
        return cls(str(archivo), archivo.stem, formato=archivo.suffix[1:].upper())


def normalizar(ruta):
    return os.path.normcase(os.path.realpath(os.path.expanduser(ruta)))


def texto_busqueda(valor):
    return "".join(
        letra for letra in unicodedata.normalize("NFKD", valor.casefold())
        if not unicodedata.combining(letra)
    )


def etiqueta(tags, *claves):
    for clave in claves:
        try:
            valor = tags.get(clave)
        except ValueError:
            continue
        if isinstance(valor, (list, tuple)):
            valor = valor[0] if valor else None
        if valor is not None:
            texto = str(valor).replace("\ufeff", "").replace("\x00", "").strip()
            if texto:
                return texto
    return ""


def leer_pista(ruta):
    base = Pista.basica(ruta)
    try:
        tam = Path(ruta).stat().st_size
    except OSError:
        return base
    try:
        audio = mutagen.File(ruta)
        if audio is not None:
            ms = int(max(0, getattr(audio.info, "length", 0)) * 1000)
            tags = audio.tags or {}
            return Pista(
                base.ruta, etiqueta(tags, "title", "TIT2", "©nam", "Title") or base.titulo,
                etiqueta(tags, "artist", "TPE1", "©ART", "Author"),
                etiqueta(tags, "album", "TALB", "©alb", "WM/AlbumTitle"),
                ms, tam, base.formato,
            )
    except (mutagen.MutagenError, OSError, ValueError, OverflowError):
        pass
    return Pista(base.ruta, base.titulo, tam=tam, formato=base.formato)


def leer_portada(ruta):
    try:
        audio = mutagen.File(ruta)
        if audio is None:
            return b""
        fotos = getattr(audio, "pictures", [])
        tags = audio.tags or {}
        if fotos:
            return next((foto for foto in fotos if foto.type == 3), fotos[0]).data
        if hasattr(tags, "getall"):
            fotos = tags.getall("APIC")
            if fotos:
                return next((foto for foto in fotos if foto.type == 3), fotos[0]).data
        if tags.get("covr"):
            return bytes(tags["covr"][0])
        if tags.get("metadata_block_picture"):
            return Picture(base64.b64decode(tags["metadata_block_picture"][0])).data
    except (mutagen.MutagenError, OSError, ValueError, OverflowError):
        pass
    return b""


def escanear(carpetas, cancelar=lambda: False):
    pistas = {}
    faltantes = []
    for carpeta in carpetas:
        if not Path(carpeta).is_dir():
            faltantes.append(carpeta)
            continue
        for raiz, _, archivos in os.walk(carpeta):
            if cancelar():
                return {}, faltantes
            for nombre in archivos:
                if cancelar():
                    return {}, faltantes
                if Path(nombre).suffix.lower() in FORMATOS:
                    ruta = normalizar(os.path.join(raiz, nombre))
                    if ruta not in pistas and Path(ruta).is_file():
                        pistas[ruta] = leer_pista(ruta)
    return dict(sorted(pistas.items(), key=lambda par: (
        texto_busqueda(par[1].titulo), texto_busqueda(par[1].artista), par[0],
    ))), faltantes


def tiempo(ms):
    minutos, segundos = divmod(max(0, ms) // 1000, 60)
    horas, minutos = divmod(minutos, 60)
    return f"{horas}:{minutos:02}:{segundos:02}" if horas else f"{minutos}:{segundos:02}"
