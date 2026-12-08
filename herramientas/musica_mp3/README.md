# Música de un enlace → MP3 en el teléfono

Script que, a partir de un enlace (vídeo, lista de reproducción o canal de YouTube,
SoundCloud, Bandcamp, archive.org… cualquier sitio que soporte
[yt-dlp](https://github.com/yt-dlp/yt-dlp)):

1. Descarga **toda** la música del enlace (si es una lista, todos sus elementos).
2. **Separa las canciones**: si un vídeo largo (álbum, mix) tiene capítulos, lo corta en un MP3 por canción.
3. Lo convierte a **MP3** con título, artista, álbum, número de pista y carátula.
4. Lo guarda en una **carpeta del teléfono**: `Música/Descargas/<nombre de la lista o del álbum>/`.
5. Apunta lo descargado en `.descargados.txt` para no repetirlo si lo vuelves a lanzar.

> Descarga solo contenido que tengas derecho a guardar (tuyo, libre o con permiso).

## Instalación en Android (Termux)

1. Instala **Termux** desde F-Droid (la versión de Google Play está desactualizada).
2. En Termux:
   ```bash
   pkg install -y git
   git clone -b ccr-ea4d362e-wtkgyt https://github.com/taisom27/lsta.git   # quita "-b ..." cuando esté en main
   bash lsta/herramientas/musica_mp3/instalar_termux.sh
   ```
   Acepta el permiso de almacenamiento cuando lo pida.

## Uso

```bash
musica "https://www.youtube.com/playlist?list=..."     # lista completa
musica "https://www.youtube.com/watch?v=..."           # un vídeo (se corta si tiene capítulos)
musica ENLACE --carpeta ~/storage/shared/MiMusica      # otra carpeta
musica ENLACE --calidad 192K                           # tamaño más pequeño
musica ENLACE --conservar-completo                     # guarda también el MP3 entero
```

Los archivos aparecen en la app de música del móvil (carpeta `Music/Descargas`).
Si una web deja de funcionar, actualiza yt-dlp: `pip install -U yt-dlp`.

## Limitaciones

- Un vídeo **sin capítulos** se guarda como un único MP3 (no se adivinan los cortes).
- En **iPhone** no se ha probado: no hay Termux; no sé si funciona en apps como a-Shell.
- Webs con DRM (Spotify, Apple Music…) no se pueden descargar.
