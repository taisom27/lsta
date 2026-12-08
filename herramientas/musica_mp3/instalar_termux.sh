#!/data/data/com.termux/files/usr/bin/bash
# Instala lo necesario en Termux (Android) y crea el comando "musica".
set -e
termux-setup-storage            # pide permiso para escribir en la memoria del teléfono
pkg update -y
pkg install -y python ffmpeg
pip install -U yt-dlp

DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$PREFIX/bin"
cat > "$PREFIX/bin/musica" <<EOF
#!/data/data/com.termux/files/usr/bin/bash
exec python "$DIR/descargar_musica.py" "\$@"
EOF
chmod +x "$PREFIX/bin/musica"
echo "Instalado. Uso:  musica ENLACE   (se guarda en Música/Descargas del teléfono)"
