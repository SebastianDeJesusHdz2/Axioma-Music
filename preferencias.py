from dataclasses import replace

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox,
    QFormLayout, QFrame, QGridLayout, QHBoxLayout, QVBoxLayout,
)

from controles import boton, etiqueta
from tema import AjustesVisuales, CAMPOS_COLOR, DENSIDADES, TAMANOS, TEMAS, colores


class Apariencia(QDialog):
    cambio = Signal(object)

    def __init__(self, ajustes, padre=None):
        super().__init__(padre)
        self.ajustes = ajustes
        self.setWindowTitle("Apariencia de Ondiva")
        self.setMinimumWidth(575)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(13)
        layout.addWidget(etiqueta("Apariencia", "vacioTitulo"))
        layout.addWidget(etiqueta("Elige un tema y personaliza sus colores.", "apagado"))
        layout.addLayout(self.crear_temas())
        divisor = QFrame()
        divisor.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(divisor)
        layout.addLayout(self.crear_colores())

        vista = QFormLayout()
        self.densidad = self.crear_selector(DENSIDADES, "densidad")
        self.tamano = self.crear_selector(TAMANOS, "tamano")
        vista.addRow("Densidad de la biblioteca", self.densidad)
        vista.addRow("Tamaño del texto", self.tamano)
        self.animacion = QCheckBox("Animar el vinilo durante la reproducción")
        self.panel = QCheckBox("Mostrar el panel de reproducción y cola")
        self.animacion.toggled.connect(lambda valor: self.editar("animacion", valor))
        self.panel.toggled.connect(lambda valor: self.editar("panel", valor))
        vista.addRow(self.animacion)
        vista.addRow(self.panel)
        layout.addLayout(vista)
        botones = QDialogButtonBox()
        restaurar = botones.addButton("Restaurar valores", QDialogButtonBox.ButtonRole.ResetRole)
        cancelar = botones.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        guardar = botones.addButton("Guardar apariencia", QDialogButtonBox.ButtonRole.AcceptRole)
        restaurar.setObjectName("secundario")
        cancelar.setObjectName("secundario")
        guardar.setObjectName("primario")
        guardar.setDefault(True)
        restaurar.clicked.connect(lambda: self.mostrar(AjustesVisuales()))
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)
        self.mostrar(ajustes, emitir=False)

    def crear_temas(self):
        cuadricula = QGridLayout()
        cuadricula.setSpacing(7)
        self.grupo = QButtonGroup(self)
        self.temas = {}
        for indice, (clave, (nombre, fondo, acento, texto)) in enumerate(TEMAS.items()):
            control = boton(nombre)
            control.setCheckable(True)
            control.setProperty("paleta", True)
            control.setStyleSheet(
                f"QPushButton {{ color:{colores(AjustesVisuales(tema=clave))['texto']}; "
                f"background:{fondo}; border:1px solid {acento}; }}"
                f"QPushButton:checked {{ border:2px solid {acento}; font-weight:700; }}"
                f"QPushButton:focus, QPushButton:hover {{ border:2px solid {acento}; }}"
            )
            self.grupo.addButton(control)
            control.clicked.connect(lambda activo=False, tema=clave: self.cambiar_tema(tema))
            self.temas[clave] = control
            cuadricula.addWidget(control, indice // 4, indice % 4)
        return cuadricula

    def crear_colores(self):
        fila = QHBoxLayout()
        self.colores = {}
        for campo, nombre in zip(CAMPOS_COLOR, ("Fondo", "Acento", "Texto")):
            control = boton(nombre, "secundario", f"Elegir color de {nombre.lower()}")
            control.clicked.connect(lambda activo=False, clave=campo: self.elegir_color(clave))
            fila.addWidget(control)
            self.colores[campo] = control
        return fila

    def crear_selector(self, opciones, campo):
        selector = QComboBox()
        for clave, (nombre, _) in opciones.items():
            selector.addItem(nombre, clave)
        selector.currentIndexChanged.connect(lambda indice: self.editar(campo, selector.itemData(indice)))
        return selector

    def cambiar_tema(self, clave):
        self.mostrar(replace(self.ajustes, tema=clave, fondo="", acento="", texto=""))

    def editar(self, campo, valor):
        self.mostrar(replace(self.ajustes, **{campo: valor}))

    def elegir_color(self, campo):
        color = self.ajustes.base()[CAMPOS_COLOR.index(campo)]
        elegido = QColorDialog.getColor(QColor(color), self, "Seleccionar color")
        if elegido.isValid():
            self.editar(campo, elegido.name())

    def mostrar(self, ajustes, emitir=True):
        self.ajustes = ajustes
        self.temas[ajustes.tema].setChecked(True)
        for control, valor in (
            (self.densidad, ajustes.densidad), (self.tamano, ajustes.tamano),
            (self.animacion, ajustes.animacion), (self.panel, ajustes.panel),
        ):
            previo = control.blockSignals(True)
            if isinstance(control, QComboBox):
                control.setCurrentIndex(control.findData(valor))
            else:
                control.setChecked(valor)
            control.blockSignals(previo)
        for campo, nombre, valor in zip(CAMPOS_COLOR, ("Fondo", "Acento", "Texto"), ajustes.base()):
            control = self.colores[campo]
            control.setText(f"{nombre}  {valor.upper()}")
            control.setStyleSheet(f"QPushButton {{ border-left: 6px solid {valor}; }}")
        if emitir:
            self.cambio.emit(ajustes)
