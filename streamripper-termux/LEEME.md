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

## Usar

```
cd ~/streamripper
python streamripper.py
```

- Parar: Ctrl+C (en el teclado de Termux: tecla CTRL y luego C). La canción a medias no se guarda.
- Otra carpeta: `python streamripper.py -o ~/storage/shared/Music/Radio`
- Ordenar por fecha: `python streamripper.py --by date`
- Otra emisora: `python streamripper.py http://direccion-de-la-emisora`

Por defecto guarda en `Música/streamripper` (si diste el permiso con `termux-setup-storage`); si no, en `~/streamripper` dentro de Termux.

Para que Android no corte la grabación con la pantalla apagada: `termux-wake-lock` antes de empezar (y `termux-wake-unlock` al terminar).
