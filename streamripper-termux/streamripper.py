#!/usr/bin/env python3
"""Graba una radio por internet y guarda cada canción en su propio archivo.

Pensado para Termux (Android), pero funciona en cualquier sistema con Python 3.
Solo usa la biblioteca estándar; mutagen es opcional (para etiquetar los mp3).

Uso:
    python streamripper.py                      # usa la URL de RADIO_URL
    python streamripper.py URL                  # otra emisora (vale la página web de la radio)
    python streamripper.py -o ~/storage/shared/Music/Radio
    python streamripper.py --by date            # carpetas por fecha
    python streamripper.py --buscar rnb         # buscar emisoras de un estilo y elegir
Para parar: escribe q y pulsa Enter (o Ctrl+C). La canción a medias no se guarda.
"""

import argparse
import datetime as dt
import json
import os
import re
import socket
import ssl
import sys
import threading
import urllib.request
from urllib.parse import urlencode, urljoin, urlsplit

# >>> Pon aquí la dirección de tu emisora (la misma que usa el programa del PC) <<<
RADIO_URL = ""

AGENTE = "streamripper-termux/1.0"
EXTENSIONES = {
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/aac": ".aac",
    "audio/aacp": ".aac",
    "audio/x-aac": ".aac",
    "audio/ogg": ".ogg",
    "application/ogg": ".ogg",
}


def carpeta_por_defecto():
    """Música del móvil si Termux tiene acceso; si no, la carpeta de Termux."""
    compartida = os.path.expanduser("~/storage/shared/Music")
    if os.path.isdir(compartida):
        return os.path.join(compartida, "streamripper")
    return os.path.expanduser("~/streamripper")


def limpiar_nombre(texto):
    texto = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", texto).strip(" .")
    return texto[:120] or "Desconocido"


def separar_titulo(titulo):
    """'Artista - Canción' -> ('Artista', 'Canción')."""
    if " - " in titulo:
        artista, cancion = titulo.split(" - ", 1)
        return artista.strip() or "Desconocido", cancion.strip() or "Sin título"
    return "Desconocido", titulo.strip() or "Sin título"


def leer_exacto(sock, n):
    datos = bytearray()
    while len(datos) < n:
        trozo = sock.recv(n - len(datos))
        if not trozo:
            raise ConnectionError("la emisora cortó la conexión")
        datos += trozo
    return bytes(datos)


def conectar(url, saltos=5):
    """Abre el stream pidiendo metadatos ICY. Acepta respuestas 'ICY 200 OK'."""
    for _ in range(saltos):
        partes = urlsplit(url)
        seguro = partes.scheme == "https"
        puerto = partes.port or (443 if seguro else 80)
        ruta = partes.path or "/"
        if partes.query:
            ruta += "?" + partes.query
        sock = socket.create_connection((partes.hostname, puerto), timeout=30)
        if seguro:
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=partes.hostname)
        peticion = (
            f"GET {ruta} HTTP/1.0\r\nHost: {partes.hostname}\r\n"
            f"User-Agent: {AGENTE}\r\nIcy-MetaData: 1\r\nAccept: */*\r\n\r\n"
        )
        sock.sendall(peticion.encode())

        cabecera = bytearray()
        while b"\r\n\r\n" not in cabecera and b"\n\n" not in cabecera:
            byte = sock.recv(1)
            if not byte:
                raise ConnectionError("respuesta vacía de la emisora")
            cabecera += byte
            if len(cabecera) > 65536:
                raise ConnectionError("cabecera demasiado larga")
        lineas = cabecera.decode("latin-1").splitlines()
        estado = lineas[0].split()
        codigo = int(estado[1]) if len(estado) > 1 and estado[1].isdigit() else 0
        cabeceras = {}
        for linea in lineas[1:]:
            if ":" in linea:
                k, v = linea.split(":", 1)
                cabeceras[k.strip().lower()] = v.strip()
        if codigo in (301, 302, 303, 307, 308) and "location" in cabeceras:
            sock.close()
            url = urljoin(url, cabeceras["location"])
            continue
        if codigo != 200:
            sock.close()
            raise ConnectionError(f"la emisora respondió: {lineas[0]}")
        return sock, cabeceras
    raise ConnectionError("demasiadas redirecciones")

TIPOS_LISTA = ("audio/x-scpls", "audio/scpls", "audio/x-mpegurl", "audio/mpegurl")
PISTAS_STREAM = re.compile(r"strm|stream|listen|icecast|shoutcast|\.pls|\.m3u|\.mp3|\.aac", re.I)
NO_STREAM = re.compile(r"\.(png|jpe?g|gif|svg|webp|ico|css|js|json|woff2?|ttf)(\?|$)", re.I)


def leer_cuerpo(sock, maximo=3_000_000):
    datos = bytearray()
    while len(datos) < maximo:
        trozo = sock.recv(65536)
        if not trozo:
            break
        datos += trozo
    sock.close()
    return bytes(datos).decode("utf-8", errors="replace")


def urls_de_lista(texto):
    """Direcciones dentro de un .pls o .m3u."""
    urls = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if re.match(r"(?i)file\d+=", linea):
            linea = linea.split("=", 1)[1].strip()
        if linea.lower().startswith(("http://", "https://")):
            urls.append(linea)
    return urls


def urls_de_pagina(texto, base):
    """Posibles emisiones de radio dentro de una página web."""
    texto = texto.replace("\\/", "/")
    encontradas = re.findall(r"""https?://[^\s"'<>()\\]+""", texto)
    encontradas += [urljoin(base, r) for r in re.findall(r"""(?:href|src)=["']([^"']+)""", texto)]
    vistas, urls = set(), []
    for u in encontradas:
        u = u.rstrip(".,;")
        partes = urlsplit(u)
        # un puerto raro en otro servidor (p. ej. :8000) suele ser un Shoutcast/Icecast
        puerto_radio = partes.port and partes.netloc != urlsplit(base).netloc
        if u in vistas or NO_STREAM.search(u) or not (PISTAS_STREAM.search(u) or puerto_radio):
            continue
        vistas.add(u)
        urls.append(u)
    return urls


def elegir(opciones):
    if len(opciones) == 1:
        return opciones[0]
    print("He encontrado varias emisiones:")
    for i, u in enumerate(opciones[:40], 1):
        print(f"  {i}. {u}")
    return opciones[pedir_numero(min(40, len(opciones))) - 1]


def pedir_numero(maximo):
    """Pide un número de la lista; Enter vacío sale del programa."""
    while True:
        r = input(f"Escribe el número (1-{maximo}) y pulsa Enter (Enter solo para salir): ").strip()
        if not r:
            raise SystemExit("Salgo sin grabar.")
        if r.isdigit() and 1 <= int(r) <= maximo:
            return int(r)
        print(f"  «{r}» no vale: escribe solo un número del 1 al {maximo}, "
              "o pulsa Enter sin escribir nada para salir.")


def resolver(url, profundidad=0):
    """Convierte una página web o una lista .pls/.m3u en la dirección del audio."""
    if profundidad > 3:
        return url
    if re.search(r"\.m3u8(\?|$)", url, re.I):
        raise SystemExit("Esa dirección es HLS (.m3u8): este programa no puede separar "
                         "canciones de ese tipo de emisión. Prueba otra de la lista.")
    sock, cab = conectar(url)
    tipo = cab.get("content-type", "").split(";")[0].strip().lower()
    es_lista = tipo in TIPOS_LISTA or re.search(r"\.(pls|m3u)(\?|$)", url, re.I)
    if es_lista:
        opciones = urls_de_lista(leer_cuerpo(sock))
        if not opciones:
            raise SystemExit(f"La lista {url} no contiene ninguna dirección.")
        siguiente = opciones[0]
        if re.search(r"\.(pls|m3u8?)(\?|$)", siguiente, re.I):
            return resolver(siguiente, profundidad + 1)
        return siguiente  # ya es el audio: no abrir una conexión de más
    if tipo.startswith("text/html"):
        print("Es una página web: busco las emisiones que contiene…")
        opciones = urls_de_pagina(leer_cuerpo(sock), url)
        if not opciones:
            raise SystemExit(
                "No he encontrado ninguna emisión en esa página (puede que la cargue con\n"
                "JavaScript). Abre la emisora en el navegador, busca un enlace tipo\n"
                "'Listen', '.pls' o '.m3u', mantenlo pulsado, copia la dirección y pásamela.")
        return resolver(elegir(opciones), profundidad + 1)
    sock.close()
    return url


DIRECTORIOS = ("all.api.radio-browser.info", "de1.api.radio-browser.info",
               "at1.api.radio-browser.info")


def consultar_directorio(campo, texto):
    """Busca en Radio Browser (directorio libre de radios, sin clave)."""
    q = urlencode({campo: texto, "hidebroken": "true", "order": "clickcount",
                   "reverse": "true", "limit": 100})
    ultimo_error = None
    for servidor in DIRECTORIOS:
        url = f"https://{servidor}/json/stations/search?{q}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except (OSError, ValueError) as e:
            ultimo_error = e
    raise ConnectionError(f"no responde el directorio de radios ({ultimo_error})")


def buscar_emisora(texto):
    """Lista emisoras por estilo (etiqueta) o por nombre y deja elegir una."""
    emisoras, vistas = [], set()
    for e in consultar_directorio("name", texto) + consultar_directorio("tag", texto):
        clave = e.get("stationuuid") or e.get("url_resolved") or e.get("url")
        if clave not in vistas:
            vistas.add(clave)
            emisoras.append(e)
    emisoras = [e for e in emisoras if (e.get("url_resolved") or e.get("url"))
                and not e.get("hls")
                and not re.search(r"\.m3u8(\?|$)", e.get("url_resolved") or e.get("url"), re.I)
                and (e.get("codec") or "").upper() in ("MP3", "AAC", "AAC+", "")]
    if not emisoras:
        raise SystemExit(f"No he encontrado emisoras de «{texto}». Prueba otra palabra "
                         "(por ejemplo: rnb, soul, hip hop, salsa, rock).")
    print(f"Emisoras de «{texto}» (las más escuchadas primero):")
    for i, e in enumerate(emisoras, 1):
        datos = " · ".join(x for x in [(e.get("codec") or ""),
                                       f"{e['bitrate']} kbps" if e.get("bitrate") else "",
                                       e.get("countrycode") or ""] if x)
        print(f"  {i}. {e.get('name', '').strip()}  ({datos})")
    e = emisoras[pedir_numero(len(emisoras)) - 1]
    print(f"\nElegida: {e.get('name', '').strip()}")
    return e.get("url_resolved") or e["url"]


def leer_titulo(meta):
    texto = meta.rstrip(b"\x00").decode("utf-8", errors="replace")
    m = re.search(r"StreamTitle='(.*?)';", texto)
    return m.group(1).strip() if m else None


def etiquetar(ruta, artista, cancion):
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
        tags["artist"] = artista
        tags["title"] = cancion
        tags.save(ruta)
    except Exception as e:  # una etiqueta fallida no debe parar la grabación
        print(f"  (no se pudo etiquetar: {e})")


class Grabador:
    def __init__(self, salida, por, extension):
        self.salida = salida
        self.por = por
        self.extension = extension
        self.titulo = None
        self.archivo = None
        self.ruta_parcial = None
        self.completa = False  # la primera canción empieza a medias: no se guarda

    def destino(self, titulo):
        artista, cancion = separar_titulo(titulo)
        if self.por == "date":
            carpeta = os.path.join(self.salida, dt.date.today().isoformat())
            nombre = f"{artista} - {cancion}"
        else:
            carpeta = os.path.join(self.salida, limpiar_nombre(artista))
            nombre = cancion
        os.makedirs(carpeta, exist_ok=True)
        base = os.path.join(carpeta, limpiar_nombre(nombre))
        ruta, n = base + self.extension, 2
        while os.path.exists(ruta):
            ruta, n = f"{base} ({n}){self.extension}", n + 1
        return ruta, artista, cancion

    def cambio(self, titulo):
        if titulo == self.titulo:
            return
        self.cerrar(guardar=self.completa)
        if self.titulo is not None:
            self.completa = True
        self.titulo = titulo
        os.makedirs(self.salida, exist_ok=True)
        self.ruta_parcial = os.path.join(self.salida, ".grabando" + self.extension + ".part")
        self.archivo = open(self.ruta_parcial, "wb")
        aviso = "" if self.completa else "  (empezada: no se guardará)"
        print(f"♪ {titulo}{aviso}")

    def escribir(self, datos):
        if self.archivo:
            self.archivo.write(datos)

    def cerrar(self, guardar):
        if not self.archivo:
            return
        self.archivo.close()
        self.archivo = None
        if guardar and self.titulo and os.path.getsize(self.ruta_parcial) > 0:
            ruta, artista, cancion = self.destino(self.titulo)
            os.replace(self.ruta_parcial, ruta)
            etiquetar(ruta, artista, cancion)
            print(f"  guardada: {ruta}")
        else:
            os.remove(self.ruta_parcial)

PARAR = threading.Event()


def escuchar_teclado():
    """Permite parar escribiendo q + Enter (en el móvil no siempre hay tecla Ctrl)."""
    for linea in sys.stdin:
        if linea.strip().lower() in ("q", "parar", "salir", "stop"):
            PARAR.set()
            return
        print("  (para parar, escribe solo la letra q y pulsa Enter)")


def grabar(url, salida, por):
    sock, cab = conectar(url)
    tipo = cab.get("content-type", "audio/mpeg").split(";")[0].strip().lower()
    extension = EXTENSIONES.get(tipo, ".mp3")
    metaint = int(cab.get("icy-metaint", "0") or 0)
    nombre = cab.get("icy-name", url)
    print(f"Conectado a: {nombre}  ({tipo})")
    print(f"Guardando en: {salida}\nPara parar: escribe q y pulsa Enter\n")
    if not metaint:
        sock.close()
        raise SystemExit("Esta emisora no envía títulos de canciones (sin icy-metaint); "
                         "no se puede separar por canciones.")
    grabador = Grabador(salida, por, extension)
    try:
        while not PARAR.is_set():
            grabador.escribir(leer_exacto(sock, metaint))
            largo = leer_exacto(sock, 1)[0] * 16
            if largo:
                titulo = leer_titulo(leer_exacto(sock, largo))
                if titulo:
                    grabador.cambio(titulo)
        raise KeyboardInterrupt  # se escribió q
    finally:
        # se cortó o se pulsó Ctrl+C: la canción en curso está incompleta
        grabador.cerrar(guardar=False)
        sock.close()


def main():
    p = argparse.ArgumentParser(description="Graba una radio por internet canción a canción.")
    p.add_argument("url", nargs="?", default=RADIO_URL, help="dirección de la emisión, de una lista .pls/.m3u o de la página de la radio")
    p.add_argument("-o", "--output", default=carpeta_por_defecto(), help="carpeta de destino")
    p.add_argument("--by", choices=["artist", "date"], default="artist",
                   help="ordenar en carpetas por artista (por defecto) o por fecha")
    p.add_argument("--buscar", metavar="ESTILO",
                   help="buscar emisoras por estilo o nombre (p. ej. rnb) y elegir una")
    args = p.parse_args()
    if args.buscar:
        try:
            args.url = buscar_emisora(args.buscar)
        except KeyboardInterrupt:
            return
        except ConnectionError as e:
            sys.exit(f"No puedo buscar emisoras: {e}")
    if not args.url:
        p.error("falta la emisora: usa --buscar ESTILO, pasa su dirección o rellena RADIO_URL")
    salida = os.path.abspath(os.path.expanduser(args.output))
    try:
        directa = args.buscar and not re.search(r"\.(pls|m3u8?)(\?|$)", args.url, re.I)
        url = args.url if directa else resolver(args.url)
    except KeyboardInterrupt:
        return
    except (OSError, ConnectionError) as e:
        sys.exit(f"No puedo abrir {args.url}: {e}")
    if url != args.url:
        print(f"Emisión: {url}\n(la próxima vez puedes usar esta dirección directamente)\n")
    threading.Thread(target=escuchar_teclado, daemon=True).start()
    while True:
        try:
            grabar(url, salida, args.by)
        except KeyboardInterrupt:
            print("\nParado. La canción que estaba a medias no se ha guardado.")
            return
        except (OSError, ConnectionError) as e:
            print(f"\nConexión perdida ({e}). Reintento en 10 s… (q + Enter para salir)")
            try:
                if PARAR.wait(10):
                    print("\nParado.")
                    return
            except KeyboardInterrupt:
                print("\nParado.")
                return


if __name__ == "__main__":
    sys.exit(main())
