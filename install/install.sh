#!/usr/bin/env bash
# Instalador del apuntador. Ejecutar EN LA RASPBERRY, desde la carpeta apuntador:  sudo bash install/install.sh
# Es repetible: puedes lanzarlo otra vez sin romper nada. Antes de tocar un archivo del sistema hace copia (.bak-apuntador).
set -e
[ "$(id -u)" = 0 ] || { echo "Ejecútalo con sudo:  sudo bash install/install.sh"; exit 1; }
DIR="$(cd "$(dirname "$0")/.." && pwd)"
USR="${SUDO_USER:-pi}"
HOME_USR="$(getent passwd "$USR" | cut -d: -f6)"
BOOT=/boot/firmware; [ -d "$BOOT" ] || BOOT=/boot
echo "== Carpeta: $DIR · usuario: $USR · arranque: $BOOT"

echo "== 1/6 Paquetes"
apt-get update -y || echo "(sin internet: sigo con lo que haya instalado)"
for p in python3-pil python3-gpiozero python3-spidev python3-numpy python3-lgpio python3-rpi.gpio iw fonts-dejavu-core; do
  apt-get install -y "$p" || echo "  (no he podido instalar $p; si el programa funciona no importa)"
done

echo "== 2/6 SPI e I2C (pantalla y PiSugar)"
if command -v raspi-config >/dev/null; then raspi-config nonint do_spi 0; raspi-config nonint do_i2c 0; fi

echo "== 3/6 Zona horaria"
timedatectl set-timezone Europe/Madrid 2>/dev/null || true

echo "== 4/6 USB de reserva (el aparato aparece como puerto serie en el PC)"
cp -n "$BOOT/config.txt" "$BOOT/config.txt.bak-apuntador"
cp -n "$BOOT/cmdline.txt" "$BOOT/cmdline.txt.bak-apuntador"
grep -q '^dtoverlay=dwc2' "$BOOT/config.txt" || printf '\n# apuntador: puerto serie por USB\ndtoverlay=dwc2\n' >> "$BOOT/config.txt"
if ! grep -q 'g_serial' "$BOOT/cmdline.txt"; then
  # cmdline.txt es UNA sola línea: se añade al final de la misma línea
  sed -i 's/\s*$/ modules-load=dwc2,g_serial/' "$BOOT/cmdline.txt"
fi
# ahorrar batería: sin HDMI, sin Bluetooth, LED de actividad apagado
grep -q '^dtoverlay=disable-bt' "$BOOT/config.txt" || printf 'dtoverlay=disable-bt\ndtparam=act_led_trigger=none\ndtparam=act_led_activelow=off\n' >> "$BOOT/config.txt"
systemctl disable hciuart 2>/dev/null || true

echo "== 5/6 Configuración"
[ -f "$DIR/device/config.json" ] || { cp "$DIR/device/config.example.json" "$DIR/device/config.json"; echo "   → creado device/config.json (EDÍTALO: URL, clave y modelo de pantalla)"; }
sed -i "s#/home/pi/apuntador-datos#$HOME_USR/apuntador-datos#" "$DIR/device/config.json"
mkdir -p "$HOME_USR/apuntador-datos"; chown -R "$USR":"$USR" "$HOME_USR/apuntador-datos" "$DIR"

echo "== 6/6 Servicios"
sed "s#@DIR@#$DIR#g" "$DIR/install/apuntador.service" > /etc/systemd/system/apuntador.service
sed "s#@DIR@#$DIR#g" "$DIR/install/apuntador-splash.service" > /etc/systemd/system/apuntador-splash.service
cp "$DIR/install/wifi-powersave-off.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable apuntador.service apuntador-splash.service wifi-powersave-off.service
systemctl restart wifi-powersave-off.service || true

cat <<MSG

LISTO. Ahora:
  1) nano $DIR/device/config.json     (URL y clave del Apps Script, modelo de tu pantalla)
  2) sudo reboot
Después del reinicio la pantalla debe enseñar el menú APUNTADOR en ~40 s.
Ver el programa en vivo:  journalctl -u apuntador -f
MSG
