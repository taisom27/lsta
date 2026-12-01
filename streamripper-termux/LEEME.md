# streamripper para Termux

Graba una radio por internet y guarda cada canción en su propio archivo.

## Instalar (una sola vez)

```
pkg update
pkg install python
termux-setup-storage        # acepta el permiso: así los mp3 van a la carpeta Música del móvil
pip install mutagen         # opcional: pone el artista y el título dentro de cada mp3
mkdir -p ~/streamripper
```

Copia `streamripper.py` en `~/streamripper`. Si lo has descargado en el móvil:

```
cp ~/storage/downloads/streamripper.py ~/streamripper/
```

Abre `streamripper.py` y pon la dirección de tu emisora en `RADIO_URL = ""` (la misma que usa el programa del PC). También puedes pasarla al ejecutarlo.

## Buscar una emisora por estilo (lo más fácil)

```
cd ~/streamripper
python streamripper.py --buscar rnb
```

Sale una lista de emisoras de ese estilo (las más escuchadas primero). Escribe el número y empieza a grabar. Vale cualquier estilo o nombre: `soul`, `"hip hop"`, `salsa`, `rock`...

## Usar

```
cd ~/streamripper
python streamripper.py
```

- Parar: escribe `q` y pulsa Enter (también vale Ctrl+C: en Termux, bajar volumen + c). La canción a medias no se guarda.
- Otra carpeta: `python streamripper.py -o ~/storage/shared/Music/Radio`
- Ordenar por fecha: `python streamripper.py --by date`
- Otra emisora: `python streamripper.py http://direccion-de-la-emisora`

Por defecto guarda en `Música/streamripper` (si diste el permiso con `termux-setup-storage`); si no, en `~/streamripper` dentro de Termux.

Para que Android no corte la grabación con la pantalla apagada: `termux-wake-lock` antes de empezar (y `termux-wake-unlock` al terminar).

# Discografías de Jamendo (`jamendo.py`)

Descarga todos los álbumes de un artista de [Jamendo](https://www.jamendo.com) (música con licencia libre), cada uno en su carpeta: `Música/Jamendo/Artista/Año - Álbum/01 - Canción.mp3`.

Antes de usarlo, crea gratis una clave en https://developer.jamendo.com (regístrate y crea una aplicación: te da un *client_id*). La primera vez el programa te la pide y la guarda.

```
cd ~/streamripper
curl -LO https://raw.githubusercontent.com/taisom27/lsta/ccr-0441f677-wz1hyv/streamripper-termux/jamendo.py
python jamendo.py "Nombre del artista"
```

- Solo ver los álbumes: `python jamendo.py "Nombre" --lista`
- Más calidad: `--calidad flac` (también `ogg` o `mp3-baja`)
- Otra carpeta: `-o ~/storage/shared/Music/Otra`
- Si lo paras con Ctrl+C, al volver a ejecutarlo sigue donde lo dejó.
- Las canciones cuyo artista no permite descargarlas se saltan y se avisa.
