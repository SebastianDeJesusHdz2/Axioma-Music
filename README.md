# Ondiva

Ondiva es un reproductor de música local para Linux y Windows. Organiza tus carpetas, arma playlists y cambia el aspecto del reproductor mientras escuchas música.

**[Descargar AppImage para Linux x86-64](https://github.com/SebastianDeJesusHdz2/Axioma-Music/releases/latest/download/Ondiva-Linux-x86_64.AppImage)** · **[Descargar ZIP portátil para Windows x64](https://github.com/SebastianDeJesusHdz2/Axioma-Music/releases/latest/download/Ondiva-Windows-x64.zip)**

![Biblioteca de Ondiva con el tema Violeta y una canción en reproducción](docs/capturas/biblioteca.png)

## Personaliza el reproductor

- Cambia entre 12 temas claros y oscuros o elige tus propios colores de fondo, acento y texto. Los cambios se ven en vivo y puedes cancelarlos o restaurar los valores iniciales.
- Ajusta la densidad de las filas y el tamaño del texto. También puedes ocultar el panel de reproducción o desactivar la animación del vinilo.
- Pon una portada distinta en cada playlist. La biblioteca permite buscar por título, artista, álbum o formato. Las carpetas se escanean en segundo plano.
- Gestiona la cola con reproducción aleatoria y repetición de una canción o de toda la lista. Los favoritos tienen una lista propia.

![Panel de apariencia con los doce temas y los controles de color](docs/capturas/apariencia.png)

![Playlist de Ondiva con portada y cola de reproducción en el tema claro Alba](docs/capturas/playlist.png)

Las capturas usan una biblioteca de demostración. Los archivos de música de la demostración quedan fuera de los paquetes.

## Primer inicio

En Linux, marca el AppImage como ejecutable y ábrelo.

```sh
chmod +x Ondiva-Linux-x86_64.AppImage
./Ondiva-Linux-x86_64.AppImage
```

En un sistema sin FUSE, usa `APPIMAGE_EXTRACT_AND_RUN=1 ./Ondiva-Linux-x86_64.AppImage`.

En Windows, extrae el ZIP entero y abre `Ondiva/Ondiva.exe` junto a su carpeta `_internal`.

Ondiva lee la biblioteca, las playlists, los favoritos y los ajustes de Axioma Music si todavía no hay una configuración de Ondiva. Para personalizar la interfaz, abre **Apariencia** en la barra lateral o usa `Ctrl+,`. Los otros atajos son `Ctrl+F` para buscar, `Ctrl+O` para añadir una carpeta y `Ctrl+R` para volver a escanear.

## Compilar y probar

Usa Python 3.10 a 3.13 desde un entorno virtual activo.

```sh
python -m pip install -r requirements-build.txt
python -m unittest -v
python main.py
```

En Linux, `python build.py --appimagetool /ruta/a/appimagetool` genera el AppImage en `dist/`. En Windows, `python build.py` genera el ZIP portátil en la misma carpeta. Ambos paquetes incluyen Qt Multimedia y su motor FFmpeg.
