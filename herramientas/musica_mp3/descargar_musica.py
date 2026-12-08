"""Descarga toda la música de un enlace, la separa en canciones y la guarda en MP3.

Funciona con un vídeo, una lista de reproducción o un canal (YouTube, SoundCloud,
Bandcamp, archive.org... cualquier sitio que soporte yt-dlp).

- Si el enlace es una lista, descarga cada elemento como un MP3.
- Si un vídeo largo tiene capítulos (p. ej. un álbum o mix completo), lo corta en
  una canción por capítulo y borra el archivo completo (salvo --conservar-completo).
- Añade título, artista y carátula al MP3.
- Recuerda lo ya descargado (.descargados.txt) para no repetir.

Uso:
    python descargar_musica.py ENLACE [ENLACE ...] [--carpeta RUTA] [--calidad 0-9]

Descarga solo contenido que tengas derecho a guardar.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

try:
    import yt_dlp
    from yt_dlp.postprocessor import FFmpegPostProcessor
    from yt_dlp.utils import prepend_extension
except ImportError:  # pragma: no cover - mensaje para el usuario
    sys.exit("Falta yt-dlp. Instálalo con:  pip install -U yt-dlp")


def carpeta_por_defecto() -> Path:
    """Carpeta Música del teléfono en Termux (Android); si no, ~/Música."""
    termux_musica = Path.home() / "storage" / "music"
    if termux_musica.is_dir():
        return termux_musica / "Descargas"
    if Path("/storage/emulated/0/Music").is_dir():
        return Path("/storage/emulated/0/Music/Descargas")
    return Path.home() / "Música"


def opciones_yt_dlp(carpeta: Path, calidad: str) -> dict:
    """Construye las opciones de yt-dlp igual que lo haría su línea de comandos."""
    argumentos = [
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", calidad,
        "--embed-metadata",
        "--embed-thumbnail",
        "--convert-thumbnails", "jpg",
        "--split-chapters",
        "--ignore-errors",
        "--no-overwrites",
        "--windows-filenames",  # evita caracteres que no admite la memoria del móvil
        "--download-archive", str(carpeta / ".descargados.txt"),
        "--paths", str(carpeta),
        # Cada lista en su subcarpeta; las canciones sueltas en "Sueltas".
        "--output", "%(playlist_title|Sueltas)s/%(title).150B.%(ext)s",
        # Canciones cortadas de un vídeo con capítulos: subcarpeta con el título del vídeo.
        "--output", "chapter:%(title).100B/%(section_number)02d - %(section_title).120B.%(ext)s",
    ]
    return yt_dlp.parse_options(argumentos).ydl_opts


class EtiquetarCancionesPP(FFmpegPostProcessor):
    """Tras cortar por capítulos: pone a cada canción su título, número de pista y álbum,
    y (salvo que se pida conservarlo) borra el MP3 completo."""

    def __init__(self, downloader=None, conservar_completo: bool = False):
        super().__init__(downloader)
        self.conservar_completo = conservar_completo

    def run(self, info):
        capitulos = [c for c in info.get("chapters") or [] if c.get("filepath") and os.path.exists(c["filepath"])]
        if not capitulos:
            return [], info
        album = info.get("title") or ""
        for numero, capitulo in enumerate(capitulos, start=1):
            ruta = capitulo["filepath"]
            temporal = prepend_extension(ruta, "temp")
            self.run_ffmpeg(ruta, temporal, [
                "-map", "0", "-c", "copy", "-id3v2_version", "3",
                "-metadata", f"title={capitulo.get('title') or numero}",
                "-metadata", f"track={numero}/{len(capitulos)}",
                "-metadata", f"album={album}",
            ])
            os.replace(temporal, ruta)
        self.to_screen(f"{len(capitulos)} canciones etiquetadas")
        return ([] if self.conservar_completo else [info["filepath"]]), info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extrae la música de un enlace y la guarda en MP3, una canción por archivo.")
    parser.add_argument("enlaces", nargs="+", help="Enlace(s) de vídeo, lista de reproducción o canal")
    parser.add_argument("--carpeta", type=Path, default=None, help="Carpeta de destino (por defecto, Música/Descargas del teléfono)")
    parser.add_argument("--calidad", default="0", help="Calidad MP3 VBR: 0 = mejor (~245 kbps) ... 9 = peor. También vale p. ej. 192K")
    parser.add_argument("--conservar-completo", action="store_true", help="No borrar el MP3 completo tras cortarlo en canciones")
    args = parser.parse_args(argv)

    carpeta = (args.carpeta or carpeta_por_defecto()).expanduser()
    carpeta.mkdir(parents=True, exist_ok=True)
    print(f"Guardando en: {carpeta}")

    with yt_dlp.YoutubeDL(opciones_yt_dlp(carpeta, args.calidad)) as ydl:
        ydl.add_post_processor(EtiquetarCancionesPP(ydl, args.conservar_completo), when="post_process")
        errores = ydl.download(args.enlaces)

    print("Listo." if not errores else "Terminado con algunos errores (mira los mensajes de arriba).")
    return 0 if not errores else 1


if __name__ == "__main__":
    sys.exit(main())
