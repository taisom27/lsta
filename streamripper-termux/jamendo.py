#!/usr/bin/env python3
"""Descarga la discografía de un artista de Jamendo (música con licencia libre).

Pensado para Termux (Android). Solo usa la biblioteca estándar; mutagen es opcional
(pone artista, álbum, título y número de pista dentro de cada mp3).

Uso:
    python jamendo.py "Nombre del artista"
    python jamendo.py "Nombre" --lista          # solo enseña los álbumes
    python jamendo.py "Nombre" -o ~/storage/shared/Music/Jamendo
    python jamendo.py "Nombre" --calidad flac

Necesita una clave gratuita (client_id) de https://developer.jamendo.com
La primera vez la pide y la guarda en ~/.config/jamendo_client_id
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.jamendo.com/v3.0"
AGENTE = "jamendo-termux/1.0"
ARCHIVO_CLAVE = os.path.expanduser("~/.config/jamendo_client_id")
CALIDADES = {"mp3": ("mp32", ".mp3"), "mp3-baja": ("mp31", ".mp3"),
             "ogg": ("ogg1", ".ogg"), "flac": ("flac", ".flac")}


def carpeta_por_defecto():
    compartida = os.path.expanduser("~/storage/shared/Music")
    if os.path.isdir(compartida):
        return os.path.join(compartida, "Jamendo")
    return os.path.expanduser("~/jamendo")


def limpiar_nombre(texto):
    texto = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", str(texto)).strip(" .")
    return texto[:120] or "Sin nombre"


def obtener_clave(argumento):
    clave = argumento or os.environ.get("JAMENDO_CLIENT_ID") or ""
    if not clave and os.path.isfile(ARCHIVO_CLAVE):
        with open(ARCHIVO_CLAVE) as f:
            clave = f.read().strip()
    if not clave:
        print("Hace falta tu clave de Jamendo (client_id).")
        print("Créala gratis en https://developer.jamendo.com (Sign up > My Applications).")
        clave = input("Pega aquí el client_id: ").strip()
        if not clave:
            sys.exit("Sin clave no se puede usar la API de Jamendo.")
        os.makedirs(os.path.dirname(ARCHIVO_CLAVE), exist_ok=True)
        with open(ARCHIVO_CLAVE, "w") as f:
            f.write(clave)
        print(f"Clave guardada en {ARCHIVO_CLAVE}\n")
    return clave


class Jamendo:
    def __init__(self, clave):
        self.clave = clave

    def pedir(self, ruta, **params):
        """Devuelve todos los resultados, pidiendo página a página."""
        resultados, offset = [], 0
        while True:
            q = {"client_id": self.clave, "format": "json", "limit": 200, "offset": offset}
            q.update(params)
            url = f"{API}/{ruta}/?{urllib.parse.urlencode(q)}"
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=30) as r:
                datos = json.load(r)
            cab = datos.get("headers", {})
            if cab.get("status") != "success":
                raise RuntimeError(f"Jamendo dio un error: {cab.get('error_message') or cab}")
            pagina = datos.get("results", [])
            resultados += pagina
            if len(pagina) < 200:
                return resultados
            offset += 200

    def buscar_artista(self, nombre):
        return self.pedir("artists", namesearch=nombre)

    def albumes(self, artista_id):
        return self.pedir("albums", artist_id=artista_id, order="releasedate")

    def pistas(self, album_id, formato):
        return self.pedir("tracks", album_id=album_id, audiodlformat=formato,
                          order="position", include="licenses")


def elegir_artista(encontrados, nombre):
    if not encontrados:
        sys.exit(f"No hay ningún artista en Jamendo que se llame «{nombre}».")
    exactos = [a for a in encontrados if a["name"].casefold() == nombre.casefold()]
    if len(exactos) == 1:
        return exactos[0]
    if len(encontrados) == 1:
        return encontrados[0]
    print(f"Hay varios artistas parecidos a «{nombre}»:")
    for i, a in enumerate(encontrados[:20], 1):
        print(f"  {i}. {a['name']}")
    while True:
        r = input("Escribe el número del que quieres (o Enter para salir): ").strip()
        if not r:
            sys.exit(0)
        if r.isdigit() and 1 <= int(r) <= min(20, len(encontrados)):
            return encontrados[int(r) - 1]


def descargar(url, destino):
    parcial = destino + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(req, timeout=60) as r, open(parcial, "wb") as f:
        while True:
            trozo = r.read(64 * 1024)
            if not trozo:
                break
            f.write(trozo)
    os.replace(parcial, destino)


def etiquetar(ruta, pista, album, anio):
    if not ruta.endswith(".mp3"):
        return
    try:
        from mutagen.easyid3 import EasyID3
        from mutagen.id3 import ID3NoHeaderError
    except ImportError:
        return
    try:
        try:
            tags = EasyID3(ruta)
        except ID3NoHeaderError:
            tags = EasyID3()
        tags["artist"] = pista.get("artist_name", "")
        tags["album"] = album
        tags["title"] = pista.get("name", "")
        tags["tracknumber"] = str(pista.get("position", ""))
        if anio:
            tags["date"] = anio
        tags.save(ruta)
    except Exception as e:
        print(f"    (no se pudo etiquetar: {e})")


def main():
    p = argparse.ArgumentParser(description="Descarga la discografía de un artista de Jamendo.")
    p.add_argument("artista", help="nombre del artista (entre comillas si lleva espacios)")
    p.add_argument("-o", "--output", default=carpeta_por_defecto(), help="carpeta de destino")
    p.add_argument("--calidad", choices=list(CALIDADES), default="mp3",
                   help="mp3 (buena, por defecto), mp3-baja, ogg o flac")
    p.add_argument("--lista", action="store_true", help="solo listar los álbumes, sin descargar")
    p.add_argument("--clave", help="client_id de Jamendo (si no, se usa el guardado)")
    args = p.parse_args()

    api = Jamendo(obtener_clave(args.clave))
    formato, extension = CALIDADES[args.calidad]
    try:
        artista = elegir_artista(api.buscar_artista(args.artista), args.artista)
        albumes = api.albumes(artista["id"])
        if not albumes:
            sys.exit(f"{artista['name']} no tiene álbumes en Jamendo.")
        print(f"\n{artista['name']}: {len(albumes)} álbum(es)")
        for a in albumes:
            print(f"  · {a.get('releasedate', '')[:4]}  {a['name']}")
        if args.lista:
            return

        base = os.path.join(os.path.abspath(os.path.expanduser(args.output)),
                            limpiar_nombre(artista["name"]))
        bajadas = saltadas = no_permitidas = 0
        for a in albumes:
            anio = (a.get("releasedate") or "")[:4]
            nombre_album = f"{anio} - {a['name']}" if anio else a["name"]
            carpeta = os.path.join(base, limpiar_nombre(nombre_album))
            print(f"\n▶ {nombre_album}")
            for t in api.pistas(a["id"], formato):
                n = int(t.get("position") or 0)
                archivo = f"{n:02d} - {limpiar_nombre(t['name'])}{extension}"
                destino = os.path.join(carpeta, archivo)
                if not t.get("audiodownload_allowed", True) or not t.get("audiodownload"):
                    print(f"  ✗ {archivo}  (el artista no permite descargarla)")
                    no_permitidas += 1
                    continue
                if os.path.exists(destino):
                    saltadas += 1
                    continue
                os.makedirs(carpeta, exist_ok=True)
                print(f"  ↓ {archivo}")
                descargar(t["audiodownload"], destino)
                etiquetar(destino, t, a["name"], anio)
                bajadas += 1
        print(f"\nHecho: {bajadas} descargadas, {saltadas} ya estaban, "
              f"{no_permitidas} sin permiso de descarga.\nCarpeta: {base}")
    except KeyboardInterrupt:
        print("\nParado. Vuelve a ejecutarlo y seguirá donde lo dejó.")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            sys.exit("Jamendo rechazó la clave. Revisa el client_id (o bórralo de "
                     f"{ARCHIVO_CLAVE} para que te lo vuelva a pedir).")
        sys.exit(f"Error de Jamendo: {e}")
    except (urllib.error.URLError, OSError) as e:
        sys.exit(f"Sin conexión con Jamendo: {e}")


if __name__ == "__main__":
    main()
