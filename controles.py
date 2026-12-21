from PySide6.QtCore import (
    QAbstractTableModel, QModelIndex, QRectF, QSortFilterProxyModel, Qt, QTimer,
)
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QLabel, QPushButton, QWidget

from metadata_utils import texto_busqueda, tiempo
from tema import mezclar


def boton(texto, estilo="", ayuda=""):
    control = QPushButton(texto)
    if estilo:
        control.setObjectName(estilo)
    if ayuda:
        control.setToolTip(ayuda)
        control.setAccessibleName(ayuda)
    control.setCursor(Qt.CursorShape.PointingHandCursor)
    return control


def etiqueta(texto, estilo="", ajuste=False):
    control = QLabel(texto)
    control.setTextFormat(Qt.TextFormat.PlainText)
    control.setObjectName(estilo)
    control.setWordWrap(ajuste)
    return control


class Vinilo(QWidget):
    def __init__(self, marca, padre=None):
        super().__init__(padre)
        self.setMinimumHeight(184)
        self.setMaximumHeight(286)
        self.setAccessibleName("Disco y portada de la canción")
        self.marca = marca
        self.portada = QPixmap()
        self.angulo = 0
        self.tema = {}
        self.reloj = QTimer(self, interval=30)
        self.reloj.timeout.connect(self.girar)

    def pintar_tema(self, tema):
        self.tema = tema
        self.update()

    def pintar_portada(self, portada):
        self.portada = portada
        self.update()

    def animar(self, girando):
        if girando:
            self.reloj.start()
        else:
            self.reloj.stop()

    def girar(self):
        if self.isVisible():
            self.angulo = (self.angulo + 1.2) % 360
            self.update()

    def paintEvent(self, evento):
        pintor = QPainter(self)
        pintor.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        pintor.translate(self.width() / 2, self.height() / 2)
        radio = min(self.width(), self.height()) * .44
        tema = self.tema
        brillo = QRadialGradient(0, 0, radio * 1.15)
        brillo.setColorAt(.6, QColor(tema["sobre"]))
        brillo.setColorAt(1, QColor(tema["capa"]))
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(brillo)
        pintor.drawEllipse(QRectF(-radio * 1.14, -radio * 1.14, radio * 2.28, radio * 2.28))
        pintor.rotate(self.angulo)
        disco = QLinearGradient(-radio, -radio, radio, radio)
        disco.setColorAt(0, QColor("#0c110f"))
        disco.setColorAt(.46, QColor(mezclar("#25232a", tema["acento"], .13)))
        disco.setColorAt(.65, QColor("#0d110f"))
        disco.setColorAt(1, QColor(mezclar("#221e26", tema["acento"], .16)))
        pintor.setBrush(disco)
        pintor.drawEllipse(QRectF(-radio, -radio, 2 * radio, 2 * radio))
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        for surco in range(11):
            distancia = radio * (.43 + surco * .05)
            color = QColor(tema["acento"])
            color.setAlpha(24 + surco % 3 * 9)
            pintor.setPen(QPen(color, .8))
            pintor.drawEllipse(QRectF(-distancia, -distancia, 2 * distancia, 2 * distancia))
        centro = radio * .39
        zona = QRectF(-centro, -centro, 2 * centro, 2 * centro)
        pintor.save()
        clip = QPainterPath()
        clip.addEllipse(zona)
        pintor.setClipPath(clip)
        pintor.fillRect(zona, QColor(tema["acento"]))
        if not self.portada.isNull():
            recorte = min(self.portada.width(), self.portada.height())
            origen = QRectF((self.portada.width() - recorte) / 2, (self.portada.height() - recorte) / 2, recorte, recorte)
            pintor.drawPixmap(zona, self.portada, origen)
        else:
            zona = zona.adjusted(centro * .32, centro * .32, -centro * .32, -centro * .32)
            pintor.drawPixmap(zona, self.marca, QRectF(self.marca.rect()))
        pintor.restore()
        pintor.setBrush(QColor("#15121b"))
        pintor.setPen(QPen(QColor(tema["acento"]), .7))
        pintor.drawEllipse(QRectF(-2.8, -2.8, 5.6, 5.6))
        pintor.end()


class TablaPistas(QAbstractTableModel):
    turnos = ("#", "Título", "Artista", "Álbum", "Duración", "Favorito")
    Ruta = Qt.ItemDataRole.UserRole + 1
    Orden = Qt.ItemDataRole.UserRole + 2
    Texto = Qt.ItemDataRole.UserRole + 3

    def __init__(self, padre=None):
        super().__init__(padre)
        self.filas = []
        self.busquedas = []
        self.favoritos = set()
        self.actual = ""
        self.tema = {}

    def pintar_tema(self, tema):
        self.tema = tema
        if self.filas:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.filas) - 1, len(self.turnos) - 1))

    def cargar(self, filas, favoritos):
        self.beginResetModel()
        self.filas = filas
        self.busquedas = [
            texto_busqueda(" ".join((pista.titulo, pista.artista, pista.album, pista.formato)))
            for pista in filas
        ]
        self.favoritos = set(favoritos)
        self.endResetModel()

    def marcar(self, ruta):
        previo = self.actual
        self.actual = ruta
        for indice, pista in enumerate(self.filas):
            if pista.ruta in (previo, ruta):
                self.dataChanged.emit(self.index(indice, 0), self.index(indice, len(self.turnos) - 1))

    def rowCount(self, padre=QModelIndex()):
        return 0 if padre.isValid() else len(self.filas)

    def columnCount(self, padre=QModelIndex()):
        return 0 if padre.isValid() else len(self.turnos)

    def headerData(self, seccion, orientacion, rol=Qt.ItemDataRole.DisplayRole):
        if orientacion == Qt.Orientation.Horizontal and rol == Qt.ItemDataRole.DisplayRole:
            return self.turnos[seccion]
        return None

    def data(self, indice, rol=Qt.ItemDataRole.DisplayRole):
        if not indice.isValid():
            return None
        fila, col = indice.row(), indice.column()
        pista = self.filas[fila]
        if rol == self.Ruta:
            return pista.ruta
        if rol == self.Texto:
            return self.busquedas[fila]
        if rol == self.Orden:
            return (fila, pista.titulo.casefold(), pista.artista.casefold(), pista.album.casefold(),
                    pista.ms, pista.ruta in self.favoritos)[col]
        if rol == Qt.ItemDataRole.DisplayRole:
            return (
                "▶" if pista.ruta == self.actual else str(fila + 1),
                pista.titulo, pista.artista or "—", pista.album or "—",
                tiempo(pista.ms) if pista.ms else "—", "♥" if pista.ruta in self.favoritos else "♡",
            )[col]
        if rol == Qt.ItemDataRole.ToolTipRole:
            return pista.ruta
        if rol == Qt.ItemDataRole.TextAlignmentRole and col in (0, 4, 5):
            return int(Qt.AlignmentFlag.AlignCenter)
        if rol == Qt.ItemDataRole.ForegroundRole and self.tema:
            if pista.ruta == self.actual or (col == 5 and pista.ruta in self.favoritos):
                return QColor(self.tema["marcado"])
            if col != 1:
                return QColor(self.tema["texto_atenuado"])
        return None


class FiltroPistas(QSortFilterProxyModel):
    def __init__(self, padre=None):
        super().__init__(padre)
        self.palabras = []
        self.setSortRole(TablaPistas.Orden)

    def buscar(self, texto):
        self.palabras = texto_busqueda(texto).split()
        self.invalidateFilter()

    def filterAcceptsRow(self, fila, padre):
        modelo = self.sourceModel()
        texto = modelo.index(fila, 0, padre).data(TablaPistas.Texto)
        return all(palabra in texto for palabra in self.palabras)
