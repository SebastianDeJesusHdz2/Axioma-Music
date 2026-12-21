from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QFile, QThread, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QHeaderView,
    QInputDialog, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
    QMessageBox, QSizePolicy, QSlider, QSplitter, QStackedWidget, QTableView,
    QVBoxLayout, QWidget,
)

from audio_engine import Motor, Repetir
from biblioteca import FAVORITOS
from controles import FiltroPistas, TablaPistas, Vinilo, boton, etiqueta
from identidad import NOMBRE
from metadata_utils import escanear, leer_portada, leer_pista, normalizar, tiempo
from preferencias import Apariencia
from tema import DENSIDADES, aplicar_estilo, colores


class Escaneo(QThread):
    listo = Signal(object, object)

    def __init__(self, carpetas, padre):
        super().__init__(padre)
        self.carpetas = carpetas

    def run(self):
        pistas, faltantes = escanear(self.carpetas, self.isInterruptionRequested)
        if not self.isInterruptionRequested():
            self.listo.emit(pistas, faltantes)


class Ventana(QMainWindow):
    def __init__(self, biblioteca, marca):
        super().__init__()
        self.bib = biblioteca
        self.apariencia = biblioteca.apariencia
        self.marca = QPixmap(str(marca))
        self.motor = Motor(self)
        self.motor.audio.setVolume(self.bib.volumen / 100)
        self.motor.audio.setMuted(self.bib.silencio)
        self.motor.aleatorio = self.bib.aleatorio
        self.motor.repite = Repetir(self.bib.repeticion)
        self.pistas = {}
        self.actividad = None
        self.reescanear = False
        self.vista = None
        self.setWindowTitle(NOMBRE)
        self.setWindowIcon(QIcon(str(marca)))
        self.resize(1280, 800)
        self.setMinimumSize(1000, 640)
        self.armar()
        self.conectar()
        self.cargar_lateral()
        self.mostrar(None)
        self.aplicar_apariencia(self.apariencia)
        self.actualizar_modos()
        self.escanear()

    def armar(self):
        raiz = QWidget()
        raiz.setObjectName("raiz")
        self.setCentralWidget(raiz)
        layout = QVBoxLayout(raiz)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        centro = QSplitter(Qt.Orientation.Horizontal)
        centro.setChildrenCollapsible(False)
        centro.setHandleWidth(1)
        centro.addWidget(self.lateral())
        centro.addWidget(self.contenido())
        self.panel_derecho = self.detalle()
        centro.addWidget(self.panel_derecho)
        centro.setStretchFactor(1, 1)
        centro.setSizes([222, 750, 308])
        layout.addWidget(centro, 1)
        layout.addWidget(self.controles())

    def lateral(self):
        panel = QFrame()
        panel.setObjectName("lateral")
        panel.setMinimumWidth(185)
        panel.setMaximumWidth(250)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(17, 19, 17, 16)
        layout.setSpacing(10)
        marca = QHBoxLayout()
        logo = etiqueta("", "logo")
        logo.setPixmap(self.marca.scaled(43, 43, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(42, 42)
        marca.addWidget(logo)
        marca.addWidget(etiqueta(NOMBRE, "marca"), 1)
        layout.addLayout(marca)
        layout.addSpacing(15)
        self.nav_bib = boton("Biblioteca", "navegacion")
        self.nav_fav = boton("Favoritos", "navegacion")
        for nav in (self.nav_bib, self.nav_fav):
            nav.setCheckable(True)
            layout.addWidget(nav)
        layout.addSpacing(19)
        fila = QHBoxLayout()
        fila.addWidget(etiqueta("Tus playlists", "seccion"), 1)
        self.nueva = boton("+", "pequeno", "Crear playlist")
        fila.addWidget(self.nueva)
        layout.addLayout(fila)
        self.listas = QListWidget()
        self.listas.setObjectName("listas")
        self.listas.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        layout.addWidget(self.listas, 1)
        self.carpetas = boton("Gestionar carpetas", "secundario")
        self.config_apariencia = boton("Apariencia", "secundario", "Personalizar Ondiva")
        layout.addWidget(self.carpetas)
        layout.addWidget(self.config_apariencia)
        return panel

    def contenido(self):
        panel = QFrame()
        panel.setObjectName("contenido")
        panel.setMinimumWidth(510)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(24, 19, 24, 13)
        layout.setSpacing(14)
        cabecera = QHBoxLayout()
        cabecera.setSpacing(9)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar canciones, artistas o álbumes")
        self.buscar.setAccessibleName("Buscar música")
        self.buscar.setClearButtonEnabled(True)
        self.agregar = boton("+ Añadir carpeta", "primario")
        cabecera.addWidget(self.buscar, 1)
        cabecera.addWidget(self.agregar)
        layout.addLayout(cabecera)

        portada = QFrame()
        portada.setObjectName("cabecera")
        cabecera_lista = QHBoxLayout(portada)
        cabecera_lista.setContentsMargins(21, 16, 15, 16)
        cabecera_lista.setSpacing(16)
        textos = QVBoxLayout()
        textos.setSpacing(5)
        self.titulo = etiqueta("Biblioteca", "titulo")
        self.resumen = etiqueta("", "apagado")
        self.escuchar = boton("▶  Reproducir", "primario")
        self.mezcla_lista = boton("Aleatorio", "secundario")
        self.opciones = boton("⋯", "pequeno", "Opciones de playlist")
        botones = QHBoxLayout()
        botones.addWidget(self.escuchar)
        botones.addWidget(self.mezcla_lista)
        botones.addWidget(self.opciones)
        botones.addStretch()
        textos.addWidget(self.titulo)
        textos.addWidget(self.resumen)
        textos.addSpacing(5)
        textos.addLayout(botones)
        cabecera_lista.addLayout(textos, 1)
        self.banner = etiqueta("", "banner")
        self.banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.banner.setFixedSize(145, 95)
        self.banner.hide()
        cabecera_lista.addWidget(self.banner)
        layout.addWidget(portada)

        self.tabla = QTableView()
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabla.setShowGrid(False)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.verticalHeader().hide()
        self.tabla.verticalHeader().setDefaultSectionSize(39)
        self.modelo = TablaPistas(self)
        self.filtro = FiltroPistas(self)
        self.filtro.setSourceModel(self.modelo)
        self.tabla.setModel(self.filtro)
        self.tabla.setSortingEnabled(True)
        self.tabla.sortByColumn(-1, Qt.SortOrder.AscendingOrder)
        cab = self.tabla.horizontalHeader()
        for col in (0, 4, 5):
            cab.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
        for col in (1, 2, 3):
            cab.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        for col, ancho in ((0, 35), (4, 68), (5, 62)):
            self.tabla.setColumnWidth(col, ancho)
        self.estado_centro = QStackedWidget()
        self.estado_centro.addWidget(self.tabla)
        vacio = QFrame()
        panel_vacio = QVBoxLayout(vacio)
        panel_vacio.addStretch()
        self.vacio_titulo = etiqueta("", "vacioTitulo", True)
        self.vacio_nota = etiqueta("", "apagado", True)
        self.vacio_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vacio_nota.setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel_vacio.addWidget(self.vacio_titulo)
        panel_vacio.addWidget(self.vacio_nota)
        panel_vacio.addStretch()
        self.estado_centro.addWidget(vacio)
        layout.addWidget(self.estado_centro, 1)
        self.estado = etiqueta("", "estado", True)
        self.estado.setMinimumHeight(22)
        layout.addWidget(self.estado)
        return panel

    def detalle(self):
        panel = QFrame()
        panel.setObjectName("detalle")
        panel.setMinimumWidth(270)
        panel.setMaximumWidth(355)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 19, 14, 14)
        layout.setSpacing(14)
        pestañas = QHBoxLayout()
        self.ver_pista = boton("Reproducción", "pestana")
        self.ver_cola = boton("Cola", "pestana")
        for pestaña in (self.ver_pista, self.ver_cola):
            pestaña.setCheckable(True)
            pestañas.addWidget(pestaña)
        self.ver_pista.setChecked(True)
        layout.addLayout(pestañas)
        self.panel_detalle = QStackedWidget()
        layout.addWidget(self.panel_detalle, 1)

        actual = QFrame()
        actual.setObjectName("tarjetaPista")
        tarjeta = QVBoxLayout(actual)
        tarjeta.setContentsMargins(14, 14, 14, 16)
        tarjeta.setSpacing(8)
        self.estado_pista = etiqueta("Sin reproducción", "estadoPista")
        tarjeta.addWidget(self.estado_pista)
        self.disco = Vinilo(self.marca)
        tarjeta.addWidget(self.disco, 1)
        self.det_titulo = etiqueta("Elige una canción", "tituloPista", True)
        self.det_artista = etiqueta("", "artistaPista", True)
        self.det_album = etiqueta("", "apagado", True)
        tarjeta.addWidget(self.det_titulo)
        tarjeta.addWidget(self.det_artista)
        tarjeta.addWidget(self.det_album)
        tarjeta.addStretch()
        self.panel_detalle.addWidget(actual)

        fila_cola = QWidget()
        marco = QVBoxLayout(fila_cola)
        marco.setContentsMargins(0, 0, 0, 0)
        self.cola = QListWidget()
        self.cola.setObjectName("cola")
        self.cola.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.vaciar = boton("Vaciar cola", "secundario")
        marco.addWidget(self.cola, 1)
        marco.addWidget(self.vaciar)
        self.panel_detalle.addWidget(fila_cola)
        return panel

    def controles(self):
        marco = QFrame()
        marco.setObjectName("controles")
        layout = QHBoxLayout(marco)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.setSpacing(17)
        zona_pista = QHBoxLayout()
        zona_pista.setSpacing(10)
        self.miniatura = etiqueta("♪", "miniatura")
        self.miniatura.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.miniatura.setFixedSize(45, 45)
        zona_pista.addWidget(self.miniatura)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        self.titulo_pie = etiqueta("Ninguna canción", "tituloPie")
        self.artista_pie = etiqueta("", "apagado")
        for texto in (self.titulo_pie, self.artista_pie):
            texto.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            textos.addWidget(texto)
        zona_pista.addLayout(textos, 1)
        self.favorito_pie = boton("♡", "icono", "Alternar favorito")
        zona_pista.addWidget(self.favorito_pie)
        izquierda = QWidget()
        izquierda.setMinimumWidth(210)
        izquierda.setMaximumWidth(300)
        izquierda.setLayout(zona_pista)
        layout.addWidget(izquierda, 2)

        medio = QVBoxLayout()
        medio.setSpacing(2)
        botones = QHBoxLayout()
        botones.setSpacing(8)
        botones.addStretch()
        self.aleatorio = boton("Aleatorio", "modo", "Activar o desactivar aleatorio")
        self.aleatorio.setCheckable(True)
        self.anterior = boton("⏮", "icono", "Canción anterior")
        self.tocar = boton("▶", "tocar", "Reproducir o pausar")
        self.siguiente = boton("⏭", "icono", "Canción siguiente")
        self.repetir = boton("Sin repetir", "modo", "Cambiar entre sin repetir, repetir cola y repetir una")
        self.repetir.setCheckable(True)
        for control in (self.aleatorio, self.anterior, self.tocar, self.siguiente, self.repetir):
            botones.addWidget(control)
        botones.addStretch()
        medio.addLayout(botones)
        tiempo_fila = QHBoxLayout()
        self.transcurrido = etiqueta("0:00", "tiempo")
        self.duracion = etiqueta("0:00", "tiempo")
        self.posicion = QSlider(Qt.Orientation.Horizontal)
        self.posicion.setRange(0, 0)
        self.posicion.setAccessibleName("Posición de reproducción")
        tiempo_fila.addWidget(self.transcurrido)
        tiempo_fila.addWidget(self.posicion, 1)
        tiempo_fila.addWidget(self.duracion)
        medio.addLayout(tiempo_fila)
        layout.addLayout(medio, 5)

        volumen = QHBoxLayout()
        volumen.addStretch()
        self.silencio = boton("Vol.", "modo", "Silenciar o activar audio")
        self.silencio.setCheckable(True)
        self.volumen = QSlider(Qt.Orientation.Horizontal)
        self.volumen.setRange(0, 100)
        self.volumen.setValue(self.bib.volumen)
        self.volumen.setAccessibleName("Volumen")
        self.volumen.setFixedWidth(92)
        self.vol_texto = etiqueta(f"{self.bib.volumen}%", "tiempo")
        self.vol_texto.setFixedWidth(33)
        volumen.addWidget(self.silencio)
        volumen.addWidget(self.volumen)
        volumen.addWidget(self.vol_texto)
        layout.addLayout(volumen, 2)
        return marco

    def conectar(self):
        self.nav_bib.clicked.connect(lambda: self.mostrar(None))
        self.nav_fav.clicked.connect(lambda: self.mostrar(FAVORITOS))
        self.listas.itemClicked.connect(lambda item: self.mostrar(item.text()))
        self.listas.customContextMenuRequested.connect(self.menu_lateral)
        self.nueva.clicked.connect(lambda: self.editar_lista())
        self.carpetas.clicked.connect(self.gestionar_carpetas)
        self.config_apariencia.clicked.connect(self.editar_apariencia)
        self.agregar.clicked.connect(self.agregar_carpeta)
        self.buscar.textChanged.connect(self.filtrar)
        self.escuchar.clicked.connect(lambda: self.reproducir_vista())
        self.mezcla_lista.clicked.connect(self.reproducir_aleatorio)
        self.opciones.clicked.connect(lambda: self.menu_lista(self.vista).exec(
            self.opciones.mapToGlobal(self.opciones.rect().bottomLeft()),
        ))
        self.tabla.doubleClicked.connect(lambda indice: self.reproducir_vista(indice.data(TablaPistas.Ruta)))
        self.tabla.clicked.connect(self.clic_tabla)
        self.tabla.customContextMenuRequested.connect(self.menu_tabla)
        self.ver_pista.clicked.connect(lambda: self.mostrar_detalle(0))
        self.ver_cola.clicked.connect(lambda: self.mostrar_detalle(1))
        self.cola.itemDoubleClicked.connect(lambda item: self.motor.abrir(self.cola.row(item)))
        self.cola.customContextMenuRequested.connect(self.menu_cola)
        self.vaciar.clicked.connect(self.motor.vaciar)
        self.tocar.clicked.connect(self.alternar)
        self.anterior.clicked.connect(self.motor.anterior)
        self.siguiente.clicked.connect(lambda: self.motor.siguiente())
        self.aleatorio.clicked.connect(self.cambiar_aleatorio)
        self.repetir.clicked.connect(self.cambiar_repetir)
        self.favorito_pie.clicked.connect(lambda: self.favorito(self.motor.actual))
        self.posicion.sliderMoved.connect(lambda ms: self.transcurrido.setText(tiempo(ms)))
        self.posicion.sliderReleased.connect(lambda: self.motor.qt.setPosition(self.posicion.value()))
        self.posicion.actionTriggered.connect(self.accion_posicion)
        self.silencio.clicked.connect(self.cambiar_silencio)
        self.volumen.valueChanged.connect(self.cambiar_volumen)
        qt = self.motor.qt
        qt.durationChanged.connect(self.cambiar_duracion)
        qt.positionChanged.connect(self.cambiar_posicion)
        qt.playbackStateChanged.connect(self.estado_audio)
        qt.seekableChanged.connect(self.posicion.setEnabled)
        self.motor.pista.connect(self.actualizar_pista)
        self.motor.cola_cambio.connect(self.actualizar_cola)
        self.motor.error.connect(lambda mensaje: self.avisar(f"Audio: {mensaje}"))
        for tecla, accion in (
            (QKeySequence.StandardKey.Find, self.buscar.setFocus),
            ("Ctrl+O", self.agregar_carpeta),
            ("Ctrl+R", self.escanear),
            ("Ctrl+,", self.editar_apariencia),
            ("Media Play", self.alternar),
            ("Media Next", lambda: self.motor.siguiente()),
            ("Media Previous", self.motor.anterior),
        ):
            acceso = QShortcut(QKeySequence(tecla), self)
            acceso.activated.connect(accion)
        acceso = QShortcut(QKeySequence("Space"), self.tabla)
        acceso.activated.connect(self.alternar)

    def aplicar_apariencia(self, ajustes):
        self.apariencia = ajustes
        tonos = colores(ajustes)
        aplicar_estilo(QApplication.instance(), ajustes, tonos)
        self.tabla.verticalHeader().setDefaultSectionSize(DENSIDADES[ajustes.densidad][1])
        self.modelo.pintar_tema(tonos)
        self.disco.pintar_tema(tonos)
        self.panel_derecho.setVisible(ajustes.panel)
        self.estado_audio(self.motor.qt.playbackState())

    def editar_apariencia(self):
        anterior = self.bib.apariencia
        dialogo = Apariencia(anterior, self)
        dialogo.cambio.connect(self.aplicar_apariencia)
        if dialogo.exec() == QDialog.DialogCode.Accepted:
            self.bib.apariencia = dialogo.ajustes
            if not self.guardar():
                self.bib.apariencia = anterior
        self.aplicar_apariencia(self.bib.apariencia)
        dialogo.deleteLater()

    def avisar(self, texto):
        self.estado.setText(texto)

    def guardar(self):
        try:
            self.bib.guardar()
            return True
        except OSError as error:
            self.avisar(f"No se pudieron guardar los cambios: {error}")
            return False

    def escanear(self):
        if self.actividad is not None:
            self.reescanear = True
            self.actividad.requestInterruption()
            return
        if not self.bib.carpetas:
            self.pistas.clear()
            self.avisar("")
            self.actualizar_tabla()
            return
        self.avisar("Escaneando carpetas de música…")
        self.actividad = Escaneo(tuple(self.bib.carpetas), self)
        self.actividad.listo.connect(self.resultado_escaneo)
        self.actividad.finished.connect(self.fin_escaneo)
        self.actividad.start()

    def resultado_escaneo(self, pistas, faltantes):
        if self.reescanear:
            return
        self.pistas = pistas
        self.avisar(
            f"{len(faltantes)} carpeta(s) no disponible(s). Revisa Gestionar carpetas."
            if faltantes else ""
        )
        self.actualizar_tabla()

    def fin_escaneo(self):
        self.actividad.deleteLater()
        self.actividad = None
        if self.reescanear:
            self.reescanear = False
            self.escanear()

    def cargar_lateral(self):
        self.listas.clear()
        for nombre in self.bib.listas:
            if nombre != FAVORITOS:
                item = QListWidgetItem(nombre, self.listas)
                item.setToolTip(nombre)
        self.marcar_lateral()

    def marcar_lateral(self):
        self.nav_bib.setChecked(self.vista is None)
        self.nav_fav.setChecked(self.vista == FAVORITOS)
        for fila in range(self.listas.count()):
            item = self.listas.item(fila)
            item.setSelected(item.text() == self.vista)

    def mostrar(self, vista):
        self.vista = vista
        self.buscar.clear()
        self.tabla.sortByColumn(-1, Qt.SortOrder.AscendingOrder)
        self.marcar_lateral()
        self.actualizar_tabla()

    def actualizar_tabla(self):
        lista = self.bib.listas.get(self.vista)
        if lista is None:
            filas = list(self.pistas.values())
        else:
            filas = [self.obtener(ruta) for ruta in lista.canciones if Path(ruta).is_file()]
        self.modelo.cargar(filas, self.bib.listas[FAVORITOS].canciones)
        self.modelo.marcar(self.motor.actual)
        self.titulo.setText(self.vista or "Biblioteca")
        if lista is None:
            cuentas = ((len(filas), "canción", "canciones"),
                       (len(self.bib.listas) - 1, "playlist", "playlists"),
                       (len(self.bib.carpetas), "carpeta", "carpetas"))
            resumen = "  ·  ".join(f"{n} {una if n == 1 else varias}" for n, una, varias in cuentas)
        else:
            minutos = sum(pista.ms for pista in filas) // 60000
            texto = "canción" if len(filas) == 1 else "canciones"
            resumen = f"{len(filas)} {texto}  ·  {minutos} min"
            if len(lista.canciones) > len(filas):
                resumen += f"  ·  {len(lista.canciones) - len(filas)} no disponibles"
        self.resumen.setText(resumen)
        self.opciones.setVisible(self.vista is not None)
        arte = QPixmap(lista.portada) if lista and lista.portada else QPixmap()
        if not arte.isNull():
            arte = arte.scaled(self.banner.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)
            arte = arte.copy((arte.width() - self.banner.width()) // 2,
                             (arte.height() - self.banner.height()) // 2,
                             self.banner.width(), self.banner.height())
            self.banner.setPixmap(arte)
        self.banner.setVisible(not arte.isNull())
        self.actualizar_favorito()
        self.filtrar(self.buscar.text())

    def filtrar(self, texto):
        self.filtro.buscar(texto)
        hay = self.filtro.rowCount() > 0
        self.estado_centro.setCurrentIndex(0 if hay else 1)
        self.escuchar.setEnabled(hay)
        self.mezcla_lista.setEnabled(hay)
        if texto:
            titulo, nota = "Sin coincidencias", "Prueba con otro título, artista o álbum."
        elif self.vista is None:
            titulo, nota = "Tu biblioteca está vacía", "Añade una carpeta con música para empezar."
        else:
            titulo, nota = "Esta lista está vacía", "Agrega canciones desde el menú de la biblioteca."
        self.vacio_titulo.setText(titulo)
        self.vacio_nota.setText(nota)

    def obtener(self, ruta):
        return self.pistas.get(ruta) or leer_pista(ruta)

    def rutas_visibles(self):
        return [self.filtro.index(fila, 0).data(TablaPistas.Ruta) for fila in range(self.filtro.rowCount())]

    def reproducir_vista(self, ruta=None):
        pistas = self.rutas_visibles()
        if pistas:
            self.motor.iniciar(pistas, ruta)

    def reproducir_aleatorio(self):
        self.cambiar_aleatorio(True)
        self.reproducir_vista()

    def alternar(self):
        if self.motor.actual:
            self.motor.alternar()
        elif self.motor.cola:
            self.motor.abrir(0)
        else:
            self.reproducir_vista()

    def actualizar_pista(self, ruta):
        pista = self.obtener(ruta) if ruta else None
        arte = QPixmap()
        if ruta:
            arte.loadFromData(leer_portada(ruta))
        self.disco.pintar_portada(arte)
        if arte.isNull():
            self.miniatura.setText("♪")
        else:
            self.miniatura.setPixmap(arte.scaled(45, 45, Qt.AspectRatioMode.KeepAspectRatio,
                                                 Qt.TransformationMode.SmoothTransformation))
        self.det_titulo.setText(pista.titulo if pista else "Elige una canción")
        self.det_artista.setText(pista.artista if pista else "")
        self.det_album.setText(pista.album if pista else "")
        self.titulo_pie.setText(pista.titulo if pista else "Ninguna canción")
        self.artista_pie.setText(pista.artista if pista else "")
        self.titulo_pie.setToolTip(pista.titulo if pista else "")
        self.modelo.marcar(ruta)
        self.actualizar_favorito()
        self.estado_audio(self.motor.qt.playbackState())

    def actualizar_cola(self):
        self.cola.clear()
        for indice, ruta in enumerate(self.motor.cola):
            pista = self.obtener(ruta)
            marca = "▶  " if indice == self.motor.idx else f"{indice + 1:02}  "
            item = QListWidgetItem(marca + pista.titulo, self.cola)
            item.setToolTip(ruta)
            if indice == self.motor.idx:
                self.cola.setCurrentItem(item)
        self.ver_cola.setText(f"Cola ({len(self.motor.cola)})" if self.motor.cola else "Cola")
        self.vaciar.setEnabled(bool(self.motor.cola))
        self.siguiente.setEnabled(bool(self.motor.cola) and (
            self.motor.idx < len(self.motor.cola) - 1 or self.motor.repite == Repetir.TODO
        ))
        self.anterior.setEnabled(bool(self.motor.actual))

    def estado_audio(self, estado):
        suena = estado == QMediaPlayer.PlaybackState.PlayingState
        pausa = estado == QMediaPlayer.PlaybackState.PausedState
        self.tocar.setText("Ⅱ" if suena else "▶")
        self.estado_pista.setText(
            "Reproduciendo" if suena else "En pausa" if pausa else
            "Reproducción detenida" if self.motor.actual else "Sin reproducción"
        )
        self.disco.animar(suena and self.apariencia.animacion and self.apariencia.panel)

    def cambiar_duracion(self, ms):
        self.posicion.setRange(0, min(ms, 2_147_483_647))
        self.duracion.setText(tiempo(ms))

    def cambiar_posicion(self, ms):
        if not self.posicion.isSliderDown():
            self.posicion.setValue(ms)
            self.transcurrido.setText(tiempo(ms))

    def accion_posicion(self, accion):
        if not self.posicion.isSliderDown():
            self.motor.qt.setPosition(self.posicion.sliderPosition())

    def mostrar_detalle(self, pagina):
        self.panel_detalle.setCurrentIndex(pagina)
        self.ver_pista.setChecked(pagina == 0)
        self.ver_cola.setChecked(pagina == 1)

    def actualizar_modos(self):
        self.aleatorio.setChecked(self.motor.aleatorio)
        self.repetir.setChecked(self.motor.repite != Repetir.NO)
        self.repetir.setText(("Sin repetir", "Repetir cola", "Repetir una")[self.motor.repite])
        self.silencio.setChecked(self.bib.silencio)
        self.silencio.setText("Mudo" if self.bib.silencio else "Vol.")
        self.actualizar_cola()
        self.actualizar_favorito()
        self.posicion.setEnabled(self.motor.qt.isSeekable())

    def cambiar_aleatorio(self, activo):
        self.motor.mezclar(activo)
        self.bib.aleatorio = activo
        self.actualizar_modos()
        self.guardar()

    def cambiar_repetir(self):
        self.motor.repite = Repetir((self.motor.repite + 1) % len(Repetir))
        self.bib.repeticion = self.motor.repite
        self.actualizar_modos()
        self.guardar()

    def cambiar_volumen(self, valor):
        self.motor.audio.setVolume(valor / 100)
        self.bib.volumen = valor
        self.vol_texto.setText(f"{valor}%")
        self.guardar()

    def cambiar_silencio(self, activo):
        self.bib.silencio = activo
        self.motor.audio.setMuted(activo)
        self.actualizar_modos()
        self.guardar()

    def clic_tabla(self, indice):
        if indice.column() == 5:
            self.favorito(indice.data(TablaPistas.Ruta))

    def actualizar_favorito(self):
        ruta = self.motor.actual
        self.favorito_pie.setEnabled(bool(ruta))
        self.favorito_pie.setText("♥" if ruta in self.bib.listas[FAVORITOS].canciones else "♡")

    def favorito(self, ruta):
        if ruta:
            self.bib.alternar_favorito(ruta)
            self.guardar()
            self.actualizar_tabla()

    def menu_tabla(self, punto):
        indice = self.tabla.indexAt(punto)
        if not indice.isValid():
            return
        ruta = indice.data(TablaPistas.Ruta)
        menu = QMenu(self)
        menu.addAction("Reproducir", lambda: self.reproducir_vista(ruta))
        menu.addAction("Reproducir después", lambda: self.motor.encolar(ruta, proxima=True))
        menu.addAction("Añadir al final de la cola", lambda: self.motor.encolar(ruta))
        en_fav = ruta in self.bib.listas[FAVORITOS].canciones
        menu.addAction("Quitar de favoritos" if en_fav else "Añadir a favoritos", lambda: self.favorito(ruta))
        listas = menu.addMenu("Añadir a playlist")
        listas.addAction("Nueva playlist…", lambda: self.editar_lista(ruta=ruta))
        for nombre in self.bib.listas:
            if nombre != FAVORITOS:
                listas.addAction(nombre, lambda checked=False, nombre=nombre: self.agregar_a_lista(nombre, ruta))
        if self.vista and self.vista != FAVORITOS:
            menu.addAction("Quitar de esta playlist", lambda: self.quitar_de_lista(ruta))
            menu.addAction("Subir en playlist", lambda: self.mover_en_lista(ruta, -1))
            menu.addAction("Bajar en playlist", lambda: self.mover_en_lista(ruta, 1))
        menu.addSeparator()
        menu.addAction("Abrir carpeta del archivo", lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(Path(ruta).parent)),
        ))
        menu.addAction("Enviar archivo a la papelera…", lambda: self.enviar_papelera(ruta))
        menu.exec(self.tabla.viewport().mapToGlobal(punto))
        menu.deleteLater()

    def menu_cola(self, punto):
        item = self.cola.itemAt(punto)
        if item:
            indice = self.cola.row(item)
            ruta = self.motor.cola[indice]
            menu = QMenu(self)
            menu.addAction("Reproducir", lambda: self.motor.abrir(indice))
            menu.addAction("Quitar de la cola", lambda: self.motor.quitar(ruta))
            menu.exec(self.cola.viewport().mapToGlobal(punto))
            menu.deleteLater()

    def enviar_papelera(self, ruta):
        titulo = Path(ruta).name
        if QMessageBox.question(self, "Enviar a la papelera", f"¿Enviar «{titulo}» a la papelera?",
                                defaultButton=QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if ruta == self.motor.actual:
            self.motor.quitar(ruta)
        if not QFile.moveToTrash(ruta):
            self.avisar("El sistema no pudo enviar este archivo a la papelera.")
            return
        self.motor.quitar(ruta)
        self.bib.quitar_de_listas(ruta)
        self.pistas.pop(ruta, None)
        self.guardar()
        self.actualizar_tabla()
        self.avisar(f"Archivo enviado a la papelera: {titulo}")

    def editar_lista(self, anterior=None, ruta=None):
        nombre, acepta = QInputDialog.getText(
            self, "Renombrar playlist" if anterior else "Nueva playlist",
            "Nombre de la playlist", text=anterior or "",
        )
        if not acepta:
            return
        try:
            nombre = self.bib.guardar_lista(nombre, anterior)
        except ValueError as error:
            self.avisar(str(error))
            return
        if ruta:
            self.bib.listas[nombre].canciones.append(ruta)
        self.guardar()
        self.cargar_lateral()
        self.mostrar(nombre)

    def menu_lateral(self, punto):
        item = self.listas.itemAt(punto)
        if item:
            self.menu_lista(item.text()).exec(self.listas.viewport().mapToGlobal(punto))

    def menu_lista(self, nombre):
        menu = QMenu(self)
        if nombre not in self.bib.listas:
            return menu
        menu.addAction("Elegir imagen de portada…", lambda: self.editar_banner(nombre))
        if self.bib.listas[nombre].portada:
            menu.addAction("Quitar imagen de portada", lambda: self.cambiar_banner(nombre))
        menu.addAction("Vaciar lista…", lambda: self.borrar_lista(nombre, vaciar=True))
        if nombre != FAVORITOS:
            menu.addAction("Renombrar…", lambda: self.editar_lista(nombre))
            menu.addAction("Eliminar playlist…", lambda: self.borrar_lista(nombre))
        menu.aboutToHide.connect(menu.deleteLater)
        return menu

    def editar_banner(self, nombre):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Elegir portada", "", "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp *.gif)",
        )
        if not ruta:
            return
        arte = QPixmap(ruta)
        if arte.isNull():
            self.avisar("No se pudo abrir la imagen.")
            return
        destino = self.bib.archivo.parent / "portadas" / f"{uuid4().hex}.png"
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            arte = arte.scaled(1000, 650, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
            if not arte.save(str(destino), "PNG"):
                raise OSError("No se pudo escribir la imagen")
        except OSError as error:
            self.avisar(str(error))
            return
        self.cambiar_banner(nombre, str(destino))

    def cambiar_banner(self, nombre, portada=""):
        lista = self.bib.listas[nombre]
        anterior = lista.portada
        lista.portada = portada
        if self.guardar():
            self.limpiar_banner(anterior)
        self.actualizar_tabla()

    def limpiar_banner(self, ruta):
        if not ruta:
            return
        archivo = Path(ruta)
        if archivo.parent == self.bib.archivo.parent / "portadas":
            try:
                archivo.unlink(missing_ok=True)
            except OSError:
                pass

    def borrar_lista(self, nombre, vaciar=False):
        verbo = "Vaciar" if vaciar else "Eliminar"
        if QMessageBox.question(self, f"{verbo} playlist", f"¿{verbo} «{nombre}»?",
                                defaultButton=QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if vaciar:
            self.bib.listas[nombre].canciones.clear()
            self.guardar()
        elif nombre != FAVORITOS:
            lista = self.bib.listas.pop(nombre)
            if self.guardar():
                self.limpiar_banner(lista.portada)
            if self.vista == nombre:
                self.mostrar(None)
        self.cargar_lateral()
        self.actualizar_tabla()

    def agregar_a_lista(self, nombre, ruta):
        lista = self.bib.listas[nombre]
        if ruta not in lista.canciones:
            lista.canciones.append(ruta)
            self.guardar()
            self.actualizar_tabla()
            self.avisar(f"Canción añadida a «{nombre}».")

    def quitar_de_lista(self, ruta):
        canciones = self.bib.listas[self.vista].canciones
        canciones.remove(ruta)
        self.guardar()
        self.actualizar_tabla()

    def mover_en_lista(self, ruta, delta):
        canciones = self.bib.listas[self.vista].canciones
        idx = canciones.index(ruta)
        otro = idx + delta
        if 0 <= otro < len(canciones):
            canciones[idx], canciones[otro] = canciones[otro], canciones[idx]
            self.guardar()
            self.tabla.sortByColumn(-1, Qt.SortOrder.AscendingOrder)
            self.actualizar_tabla()

    def agregar_carpeta(self):
        inicio = self.bib.carpetas[-1] if self.bib.carpetas else str(Path.home())
        ruta = QFileDialog.getExistingDirectory(self, "Añadir carpeta de música", inicio)
        if ruta:
            ruta = normalizar(ruta)
            if ruta not in self.bib.carpetas:
                self.bib.carpetas.append(ruta)
                self.guardar()
                self.escanear()

    def gestionar_carpetas(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Carpetas de música")
        dlg.resize(580, 300)
        layout = QVBoxLayout(dlg)
        lista = QListWidget()
        layout.addWidget(lista)
        fila = QHBoxLayout()
        agregar = boton("+ Añadir", "primario")
        quitar = boton("Quitar", "secundario")
        actualizar = boton("Volver a escanear", "secundario")
        cerrar = boton("Cerrar", "secundario")
        for control in (agregar, quitar, actualizar, cerrar):
            fila.addWidget(control)
        layout.addLayout(fila)

        def cargar():
            lista.clear()
            for ruta in self.bib.carpetas:
                texto = ruta if Path(ruta).is_dir() else f"No disponible · {ruta}"
                item = QListWidgetItem(texto, lista)
                item.setData(Qt.ItemDataRole.UserRole, ruta)
            quitar.setEnabled(lista.currentItem() is not None)

        def quitar_actual():
            item = lista.currentItem()
            if item:
                self.bib.carpetas.remove(item.data(Qt.ItemDataRole.UserRole))
                self.guardar()
                cargar()
                self.escanear()

        def agregar_y_cargar():
            self.agregar_carpeta()
            cargar()

        lista.currentItemChanged.connect(lambda actual, previo: quitar.setEnabled(actual is not None))
        quitar.clicked.connect(quitar_actual)
        agregar.clicked.connect(agregar_y_cargar)
        actualizar.clicked.connect(self.escanear)
        cerrar.clicked.connect(dlg.accept)
        cargar()
        dlg.exec()
        dlg.deleteLater()

    def closeEvent(self, evento):
        if self.actividad is not None:
            self.actividad.requestInterruption()
            self.actividad.wait()
        self.motor.qt.stop()
        evento.accept()
