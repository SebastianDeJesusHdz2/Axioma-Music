from dataclasses import replace
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from audio_engine import Repetir
from biblioteca import Biblioteca, FAVORITOS
from interfaz import Ventana
from main import preparar_app
from metadata_utils import escanear, normalizar
from preferencias import Apariencia
from tema import AjustesVisuales, DENSIDADES, TEMAS, colores, contraste


def wav(ruta, ms=900):
    with wave.open(str(ruta), "wb") as salida:
        salida.setnchannels(1)
        salida.setsampwidth(2)
        salida.setframerate(16000)
        salida.writeframes(b"\x00\x00" * (16 * ms))


class BibliotecaPruebas(unittest.TestCase):
    def test_migracion_preserva_listas_y_tolera_rutas_duplicadas(self):
        with TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            ruta = str(tmp / "Árbol.wav")
            anterior = tmp / "anterior.json"
            anterior.write_text(json.dumps({
                "folders": [str(tmp), str(tmp), None],
                "playlists": {"Favoritos": [ruta], "Ruta": {"songs": [ruta], "banner": "arte.png"}},
                "volume": 600, "repeat": 2,
            }), encoding="utf-8")
            destino = tmp / "actual" / "config.json"
            bib = Biblioteca(destino, anterior)
            self.assertEqual(bib.carpetas, [normalizar(tmp)])
            self.assertEqual(bib.listas[FAVORITOS].canciones, [normalizar(ruta)])
            self.assertEqual(bib.guardar_lista("Nuevo", "Ruta"), "Nuevo")
            with self.assertRaises(ValueError):
                bib.guardar_lista("favoritos")
            bib.guardar()
            nueva = Biblioteca(destino)
            self.assertEqual(nueva.listas["Nuevo"].portada, "arte.png")
            self.assertEqual(nueva.volumen, 100)
            self.assertEqual(nueva.repeticion, Repetir.UNA)
            self.assertTrue(anterior.is_file())

    def test_escaneo_recursivo_clasifica_y_no_duplica(self):
        with TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            interior = raiz / "carpeta"
            interior.mkdir()
            pista = interior / "Árbol.WAV"
            wav(pista)
            (interior / "nota.txt").write_text("texto", encoding="utf-8")
            pistas, faltan = escanear([raiz, interior, raiz / "faltante"])
            self.assertEqual(list(pistas), [normalizar(pista)])
            self.assertEqual(pistas[normalizar(pista)].ms, 900)
            self.assertEqual(faltan, [raiz / "faltante"])
            self.assertEqual(escanear([raiz], lambda: True)[0], {})


class TemaPruebas(unittest.TestCase):
    def test_temas_legibles_y_identificadores_invalidos(self):
        self.assertEqual(len(TEMAS), 12)
        for tema in TEMAS:
            tonos = colores(AjustesVisuales(tema=tema))
            self.assertGreaterEqual(contraste(tonos["texto"], tonos["fondo"]), 4.5)
            self.assertGreaterEqual(contraste(tonos["boton"], tonos["acento"]), 4.5)
        invalidos = AjustesVisuales.desde_dict({
            "tema": [], "fondo": "url(externo)", "animacion": "no", "acento": "#ABCDEF",
        })
        self.assertEqual(invalidos, AjustesVisuales(acento="#abcdef"))

    def test_guardar_apariencia_preserva_favoritos(self):
        with TemporaryDirectory() as tmp:
            archivo = Path(tmp) / "config.json"
            bib = Biblioteca(archivo)
            bib.apariencia = AjustesVisuales(tema="alba", acento="#992255", panel=False)
            bib.alternar_favorito(str(Path(tmp) / "pista.mp3"))
            bib.guardar()
            nueva = Biblioteca(archivo)
            self.assertEqual(nueva.apariencia, bib.apariencia)
            self.assertEqual(nueva.listas[FAVORITOS].canciones, bib.listas[FAVORITOS].canciones)


class ReproduccionPruebas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app, cls.marca = preparar_app()

    def setUp(self):
        self.temporal = TemporaryDirectory()
        self.raiz = Path(self.temporal.name)
        self.bib = Biblioteca(self.raiz / "config.json")
        self.ventana = Ventana(self.bib, self.marca)
        self.ventana.show()
        self.ventana.motor.audio.setMuted(True)

    def tearDown(self):
        self.ventana.close()
        self.app.processEvents()
        self.temporal.cleanup()

    def esperar(self, condicion, ms=4500):
        for _ in range(ms // 25):
            if condicion():
                return
            QTest.qWait(25)
        self.assertTrue(condicion())

    def test_busqueda_sin_tildes_y_favoritos_no_cuentan_como_playlist(self):
        pista = self.raiz / "Árbol nocturno.wav"
        wav(pista)
        ruta = normalizar(pista)
        self.bib.carpetas.append(normalizar(self.raiz))
        self.ventana.escanear()
        self.esperar(lambda: self.ventana.filtro.rowCount() == 1)
        self.ventana.buscar.setText("arbol")
        self.assertEqual(self.ventana.rutas_visibles(), [ruta])
        self.ventana.favorito(ruta)
        self.assertIn("0 playlists", self.ventana.resumen.text())
        self.ventana.mostrar(FAVORITOS)
        self.assertEqual(self.ventana.rutas_visibles(), [ruta])
        self.ventana.favorito(ruta)
        self.assertEqual(self.ventana.rutas_visibles(), [])

    def test_repetir_una_no_bloquea_siguiente_manual_y_repetir_cola_envuelve(self):
        pistas = [str(self.raiz / nombre) for nombre in ("uno.wav", "dos.wav")]
        for ruta in pistas:
            wav(ruta)
        motor = self.ventana.motor
        motor.repite = Repetir.UNA
        avances = []
        motor.pista.connect(avances.append)
        motor.iniciar(pistas, pistas[0])
        self.esperar(lambda: len(avances) >= 2)
        self.assertEqual(avances[:2], [pistas[0], pistas[0]])
        motor.siguiente()
        self.assertEqual(motor.actual, pistas[1])
        motor.repite = Repetir.TODO
        self.esperar(lambda: motor.actual == pistas[0])
        self.esperar(lambda: motor.qt.playbackState() == QMediaPlayer.PlaybackState.PlayingState)
        motor.qt.pause()
        self.assertEqual(motor.qt.playbackState(), QMediaPlayer.PlaybackState.PausedState)

    def test_vista_previa_cancela_o_confirma_la_apariencia(self):
        previo = self.bib.apariencia
        candidato = replace(previo, tema="alba", densidad="compacta", panel=False)

        def editar(guardar):
            dialogo = QApplication.activeModalWidget()
            self.assertIsInstance(dialogo, Apariencia)
            dialogo.mostrar(candidato)
            self.assertEqual(self.ventana.apariencia, candidato)
            self.assertTrue(self.ventana.panel_derecho.isHidden())
            if guardar:
                dialogo.accept()
            else:
                dialogo.reject()

        QTimer.singleShot(0, lambda: editar(False))
        self.ventana.editar_apariencia()
        self.assertEqual(self.ventana.apariencia, previo)
        self.assertFalse(self.ventana.panel_derecho.isHidden())
        self.assertFalse(self.bib.archivo.exists())

        QTimer.singleShot(0, lambda: editar(True))
        self.ventana.editar_apariencia()
        self.assertEqual(Biblioteca(self.bib.archivo).apariencia, candidato)
        self.assertEqual(self.ventana.tabla.verticalHeader().defaultSectionSize(), DENSIDADES["compacta"][1])

    def test_aleatorio_preserva_pista_y_restablece_orden(self):
        pistas = [str(self.raiz / f"{n}.wav") for n in range(5)]
        for ruta in pistas:
            wav(ruta)
        motor = self.ventana.motor
        motor.iniciar(pistas, pistas[2])
        motor.mezclar(True)
        self.assertEqual(motor.actual, pistas[2])
        self.assertEqual(set(motor.cola), set(pistas))
        motor.mezclar(False)
        self.assertEqual(motor.cola, pistas)
        self.assertEqual(motor.actual, pistas[2])
        motor.encolar(pistas[0], proxima=True)
        self.assertEqual(motor.cola[motor.idx + 1], pistas[0])
        self.assertEqual(motor.actual, pistas[2])
        motor.vaciar()
        motor.encolar(pistas[0])
        motor.siguiente()
        self.assertEqual(motor.actual, pistas[0])


if __name__ == "__main__":
    unittest.main()
