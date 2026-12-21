from dataclasses import asdict, dataclass
from pathlib import Path
import re

from PySide6.QtGui import QColor, QPalette

TEMAS = {
    "violeta": ("Violeta", "#151121", "#c5a6ff", "#f8f1ff"),
    "oceano": ("Océano", "#101c2c", "#7acbfa", "#eef9ff"),
    "bosque": ("Bosque", "#101d17", "#a0e4ba", "#eefcf2"),
    "ambar": ("Ámbar", "#201812", "#ffc076", "#fff4e4"),
    "cereza": ("Cereza", "#23111c", "#ff9cbc", "#fff0f6"),
    "grafito": ("Grafito", "#15181d", "#d9dfea", "#f6f7fb"),
    "aurora": ("Aurora", "#0a2021", "#6ceacf", "#e7fff7"),
    "indigo": ("Índigo", "#13132d", "#acb7ff", "#f0f2ff"),
    "alba": ("Alba", "#faf6f0", "#a33955", "#312027"),
    "lavanda": ("Lavanda", "#f4effb", "#6635ac", "#2c2040"),
    "arena": ("Arena", "#faf2df", "#8f4d18", "#342716"),
    "bruma": ("Bruma", "#edf5fa", "#205d9c", "#172b41"),
}
DENSIDADES = {"compacta": ("Compacta", 31), "normal": ("Cómoda", 40), "amplia": ("Amplia", 50)}
TAMANOS = {"pequeno": ("Pequeño", 12), "normal": ("Normal", 13), "grande": ("Grande", 15)}
CAMPOS_COLOR = ("fondo", "acento", "texto")


def hex_color(color):
    return color.lower() if isinstance(color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", color) else ""


@dataclass(frozen=True, slots=True)
class AjustesVisuales:
    tema: str = "violeta"
    fondo: str = ""
    acento: str = ""
    texto: str = ""
    densidad: str = "normal"
    tamano: str = "normal"
    animacion: bool = True
    panel: bool = True

    @classmethod
    def desde_dict(cls, datos):
        if not isinstance(datos, dict):
            return cls()
        defecto = cls()
        valores = {}
        for campo, opciones in (("tema", TEMAS), ("densidad", DENSIDADES), ("tamano", TAMANOS)):
            valor = datos.get(campo)
            valores[campo] = valor if isinstance(valor, str) and valor in opciones else getattr(defecto, campo)
        valores.update({campo: hex_color(datos.get(campo)) for campo in CAMPOS_COLOR})
        for campo in ("animacion", "panel"):
            valor = datos.get(campo)
            valores[campo] = valor if type(valor) is bool else getattr(defecto, campo)
        return cls(**valores)

    def a_dict(self):
        return asdict(self)

    def base(self):
        _, fondo, acento, texto = TEMAS[self.tema]
        return self.fondo or fondo, self.acento or acento, self.texto or texto


def mezclar(uno, dos, parte):
    a, b = QColor(uno), QColor(dos)
    return QColor(*(
        round(x + (y - x) * parte)
        for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])
    )).name()


def luminancia(color):
    rojo, verde, azul = QColor(color).getRgbF()[:3]

    def canal(numero):
        return numero / 12.92 if numero <= .04045 else ((numero + .055) / 1.055) ** 2.4

    return .2126 * canal(rojo) + .7152 * canal(verde) + .0722 * canal(azul)


def contraste(uno, dos):
    claro, oscuro = sorted((luminancia(uno), luminancia(dos)), reverse=True)
    return (claro + .05) / (oscuro + .05)


def legible(color, fondo, minimo=4.5):
    extremo = max(("#0a080d", "#fffaff", "#000000", "#ffffff"), key=lambda tono: contraste(tono, fondo))
    if contraste(color, fondo) >= minimo:
        return color
    for parte in (.15, .30, .45, .60, .75, .90):
        candidato = mezclar(color, extremo, parte)
        if contraste(candidato, fondo) >= minimo:
            return candidato
    return extremo


def colores(ajustes):
    fondo, acento, texto = ajustes.base()
    neutro = "#ffffff" if luminancia(fondo) < .18 else "#150c24"
    capa = mezclar(fondo, neutro, .055)
    linea = mezclar(fondo, neutro, .22)
    sobre = mezclar(fondo, acento, .12)
    seleccionado = mezclar(fondo, acento, .23)
    cabecera = mezclar(fondo, acento, .20)
    principal = legible(texto, fondo)
    atenuado = legible(mezclar(principal, fondo, .27), fondo)
    marcado = legible(acento, seleccionado)
    boton = legible("#130b21", acento, 5.0)
    return {
        "fondo": fondo, "capa": capa, "detalle": mezclar(fondo, neutro, .035),
        "alterno": mezclar(fondo, neutro, .028), "linea": linea, "sobre": sobre,
        "seleccion": seleccionado, "cabecera": cabecera, "acento": acento,
        "acento_hover": mezclar(acento, fondo, .12), "boton": boton, "texto": principal,
        "texto_panel": legible(texto, capa), "texto_atenuado": atenuado,
        "texto_apagado": mezclar(principal, fondo, .50), "marcado": marcado,
        "texto_seleccion": legible(texto, seleccionado),
        "guia": mezclar(fondo, acento, .32),
        "control": legible(acento, fondo, 3.0),
        "rotulo": legible(texto, cabecera),
    }


VALORES_HOJA = {
    "#e8eee9": "texto", "#315344": "seleccion", "#effff4": "texto_seleccion",
    "#101613": "fondo", "#121b17": "detalle", "#27352d": "linea",
    "#131c17": "detalle", "#254638": "cabecera", "#192d24": "sobre",
    "#19241e": "capa", "#345247": "linea", "#17201c": "capa",
    "#2a3931": "linea", "#18231d": "capa", "#314237": "linea",
    "#a8dfbf": "acento", "#f0fbf3": "texto_panel", "#f5fff7": "rotulo",
    "#f1fff5": "texto_panel", "#c3dfcc": "texto_atenuado",
    "#a5b7ac": "texto_atenuado", "#aabdb0": "texto_atenuado",
    "#a6dfbd": "marcado", "#ecf6ef": "texto", "#253c30": "sobre",
    "#a3e6bc": "control", "#e8f1eb": "texto_panel", "#263a30": "sobre",
    "#9addb7": "control", "#75847c": "texto_apagado", "#a0e4ba": "acento",
    "#13271c": "boton", "#b5f1cc": "acento_hover", "#87cfa4": "acento_hover",
    "#293b31": "sobre", "#95a89c": "texto_atenuado", "#1b2a22": "capa",
    "#394e42": "linea", "#2d4337": "sobre", "#b9cbbf": "texto_atenuado",
    "#315044": "seleccion", "#b7f6d1": "marcado", "#1c2a22": "capa",
    "#b6e9ca": "control", "#7a8b81": "texto_apagado", "#1a271f": "capa",
    "#3a5044": "linea", "#ecf5ef": "texto_panel", "#a2b6aa": "texto_atenuado",
    "#151f19": "alterno", "#293a31": "linea", "#253a2f": "sobre",
    "#c8f6d9": "texto_seleccion", "#284639": "seleccion", "#1b2922": "capa",
    "#33483c": "linea", "#b2cabc": "texto_atenuado", "#34483c": "linea",
    "#99d7b0": "control", "#c1f2d4": "control", "#e0ffeb": "acento_hover",
    "#809588": "texto_apagado", "#17231c": "capa", "#3e5e4c": "guia",
    "#1c2b23": "capa", "#455f51": "linea", "#263d31": "capa",
    "#f0fff4": "texto_panel", "#526e5d": "linea",
}
ORIGEN_HOJA = Path(__file__).resolve().with_name("estilo.qss")


def aplicar_estilo(app, ajustes, tonos):
    hoja = ORIGEN_HOJA.read_text(encoding="utf-8")
    hoja = re.sub(r"#[0-9a-f]{6}\b", lambda m: tonos[VALORES_HOJA[m[0]]], hoja)
    hoja = hoja.replace("font-size: 13px;", f"font-size: {TAMANOS[ajustes.tamano][1]}px;", 1)
    paleta = app.palette()
    for rol, nombre in (
        (QPalette.ColorRole.Window, "fondo"), (QPalette.ColorRole.WindowText, "texto"),
        (QPalette.ColorRole.Base, "capa"), (QPalette.ColorRole.AlternateBase, "alterno"),
        (QPalette.ColorRole.Text, "texto"), (QPalette.ColorRole.Button, "capa"),
        (QPalette.ColorRole.ButtonText, "texto_panel"), (QPalette.ColorRole.Highlight, "seleccion"),
        (QPalette.ColorRole.HighlightedText, "texto_seleccion"), (QPalette.ColorRole.Link, "control"),
    ):
        paleta.setColor(rol, QColor(tonos[nombre]))
    app.setPalette(paleta)
    app.setStyleSheet(hoja)
