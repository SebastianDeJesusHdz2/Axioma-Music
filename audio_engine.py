from enum import IntEnum
from random import shuffle

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer


class Repetir(IntEnum):
    NO = 0
    TODO = 1
    UNA = 2


class Motor(QObject):
    pista = Signal(str)
    cola_cambio = Signal()
    error = Signal(str)

    def __init__(self, padre=None):
        super().__init__(padre)
        self.audio = QAudioOutput(self)
        self.qt = QMediaPlayer(self)
        self.qt.setAudioOutput(self.audio)
        self.qt.mediaStatusChanged.connect(self._cambio_estado)
        self.qt.errorOccurred.connect(self._error)
        self.original = []
        self.cola = []
        self.idx = -1
        self.aleatorio = False
        self.repite = Repetir.NO

    @property
    def actual(self):
        return self.cola[self.idx] if 0 <= self.idx < len(self.cola) else ""

    def iniciar(self, pistas, actual=None):
        self.original = list(dict.fromkeys(pistas))
        self.cola = self.original.copy()
        if not self.cola:
            self.vaciar()
            return
        if actual not in self.cola:
            actual = None
        if self.aleatorio:
            shuffle(self.cola)
            if actual:
                self.cola.remove(actual)
                self.cola.insert(0, actual)
        self.abrir(self.cola.index(actual) if actual else 0)

    def abrir(self, indice):
        if not 0 <= indice < len(self.cola):
            return
        self.idx = indice
        fuente = QUrl.fromLocalFile(self.actual)
        if self.qt.source() == fuente:
            self.qt.setPosition(0)
        else:
            self.qt.setSource(fuente)
        self.pista.emit(self.actual)
        self.cola_cambio.emit()
        self.qt.play()

    def vaciar(self):
        self.qt.stop()
        self.qt.setSource(QUrl())
        self.original.clear()
        self.cola.clear()
        self.idx = -1
        self.pista.emit("")
        self.cola_cambio.emit()

    def alternar(self):
        if self.qt.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.qt.pause()
        elif self.actual:
            if self.qt.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
                self.qt.setPosition(0)
            self.qt.play()

    def siguiente(self, automatico=False):
        if not self.actual:
            if self.cola and not automatico:
                self.abrir(0)
            return
        if automatico and self.repite == Repetir.UNA:
            self.abrir(self.idx)
        elif self.idx + 1 < len(self.cola):
            self.abrir(self.idx + 1)
        elif self.repite == Repetir.TODO:
            self.abrir(0)

    def anterior(self):
        if self.actual:
            if self.qt.position() > 3000 or self.idx == 0:
                self.qt.setPosition(0)
            else:
                self.abrir(self.idx - 1)

    def mezclar(self, activo):
        self.aleatorio = activo
        actual = self.actual
        if activo and actual:
            resto = self.cola[self.idx + 1:]
            shuffle(resto)
            self.cola[self.idx + 1:] = resto
        elif not activo:
            self.cola = self.original.copy()
            self.idx = self.cola.index(actual) if actual in self.cola else -1
        self.cola_cambio.emit()

    def encolar(self, ruta, proxima=False):
        if ruta == self.actual:
            return
        if ruta in self.cola:
            self.quitar(ruta)
        posicion = self.idx + 1 if proxima else len(self.cola)
        self.cola.insert(posicion, ruta)
        actual = self.cola[self.idx] if self.idx >= 0 else None
        lugar = self.original.index(actual) + 1 if proxima and actual in self.original else len(self.original)
        self.original.insert(lugar, ruta)
        self.cola_cambio.emit()

    def quitar(self, ruta):
        if ruta not in self.cola:
            return
        previo = self.cola.index(ruta)
        sonando = ruta == self.actual
        if sonando:
            self.qt.stop()
            self.qt.setSource(QUrl())
        self.cola.pop(previo)
        self.original.remove(ruta)
        if sonando:
            self.idx = -1
            self.pista.emit("")
        elif previo < self.idx:
            self.idx -= 1
        self.cola_cambio.emit()

    def _cambio_estado(self, estado):
        if estado == QMediaPlayer.MediaStatus.EndOfMedia:
            self.siguiente(automatico=True)

    def _error(self, tipo, mensaje):
        if tipo != QMediaPlayer.Error.NoError:
            self.error.emit(mensaje or "No se pudo reproducir este archivo.")
