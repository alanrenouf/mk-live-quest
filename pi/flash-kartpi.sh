#!/bin/bash
# flash-kartpi.sh — write Raspberry Pi OS to Alan's card and pre-configure it.
# Run on the Alienware:  sudo ~/kartpi/flash-kartpi.sh
#
# No other inputs needed:
#  - The Pi user "alan" is created directly on the card: SSH key login only
#    (Muse's key), password locked, passwordless sudo. Alan can set a
#    password later with `sudo passwd alan` once the Pi is up.
#  - Home Wi-Fi details are read from THIS machine's active Wi-Fi
#    connection (NetworkManager, read as root) and written to the card as a
#    NetworkManager connection. The password is never printed.
# Safety: refuses internal disks, refuses anything under 7 GB, requires a
# removable USB target, and asks for an explicit YES before erasing.
set -euo pipefail

OWNER="${SUDO_USER:-$USER}"
HOME_DIR="$(getent passwd "$OWNER" | cut -d: -f6)"
DIR="$HOME_DIR/kartpi"
IMG="$DIR/2026-12-24-raspios-trixie-arm64-lite.img.xz"
PUBKEY_FILE="$DIR/muse.pub"
FIRSTBOOT_SH="$DIR/kartpi-firstboot.sh"
FIRSTBOOT_UNIT="$DIR/kartpi-firstboot.service"
PI_USER="alan"

[ "$(id -u)" = "0" ] || { echo "Run with sudo:  sudo $0"; exit 1; }
for f in "$IMG" "$PUBKEY_FILE" "$FIRSTBOOT_SH" "$FIRSTBOOT_UNIT"; do
  [ -f "$f" ] || { echo "MISSING: $f"; exit 1; }
done

# --- Read home Wi-Fi from this machine's active connection -----------------
CON="$(nmcli -t -f NAME,TYPE con show --active | awk -F: '$2=="802-11-wireless"{print $1; exit}')"
[ -n "$CON" ] || { echo "No active Wi-Fi connection found on this machine."; exit 1; }
SSID="$(nmcli -t -f 802-11-wireless.ssid con show "$CON")"
PSK="$(nmcli -s -t -f 802-11-wireless-security.psk con show "$CON")"
[ -n "$SSID" ] && [ -n "$PSK" ] || { echo "Could not read SSID/password from connection '$CON'."; exit 1; }
echo "Home Wi-Fi SSID read from this machine: $SSID  (password read, not shown)"

echo "== Removable USB disks currently attached =="
lsblk -dpno NAME,SIZE,TRAN,RM,MODEL | awk '$3=="usb" && $4==1' || true
echo
read -rp "Device to ERASE and flash (e.g. sdc — name only, no /dev/): " DEV
DEV="${DEV#/dev/}"
[ -b "/dev/$DEV" ] || { echo "/dev/$DEV is not a block device"; exit 1; }
case "$DEV" in
  sda|nvme0n1|nvme0n1p*) echo "REFUSED: $DEV is an internal disk."; exit 1 ;;
esac
TRAN="$(lsblk -dpno TRAN "/dev/$DEV")"
RM="$(lsblk -dpno RM "/dev/$DEV")"
SIZE_BYTES="$(lsblk -dpno SIZE -b "/dev/$DEV")"
[ "$TRAN" = "usb" ] && [ "$RM" = "1" ] || { echo "REFUSED: /dev/$DEV is not removable USB (tran=$TRAN rm=$RM)"; exit 1; }
[ "$SIZE_BYTES" -ge 7000000000 ] || { echo "REFUSED: /dev/$DEV is under 7 GB ($SIZE_BYTES bytes)"; exit 1; }
echo
lsblk "/dev/$DEV"
echo "About to ERASE /dev/$DEV completely and write Raspberry Pi OS (hostname kartpi, user $PI_USER, Wi-Fi '$SSID')."
read -rp "Type YES to proceed: " OK
[ "$OK" = "YES" ] || { echo "Aborted."; exit 1; }

for p in $(lsblk -lno NAME "/dev/$DEV" | tail -n +2); do
  umount "/dev/$p" 2>/dev/null || true
done
echo "== Writing image (a few minutes) =="
xz -dc "$IMG" | dd of="/dev/$DEV" bs=4M status=progress conv=fsync
sync
partprobe "/dev/$DEV" || true
udevadm settle || sleep 3

if [ -b "/dev/${DEV}1" ]; then P1="/dev/${DEV}1"; P2="/dev/${DEV}2";
elif [ -b "/dev/${DEV}p1" ]; then P1="/dev/${DEV}p1"; P2="/dev/${DEV}p2";
else echo "Partitions not found after write — re-insert the card and re-run."; exit 1; fi

KB=/mnt/kartpi-boot; KR=/mnt/kartpi-root
mkdir -p "$KB" "$KR"
mount "$P1" "$KB"
mount "$P2" "$KR"

echo "== Applying configuration =="
touch "$KB/ssh"
echo "kartpi" > "$KR/etc/hostname"
sed -i 's/^127\.0\.1\.1.*/127.0.1.1\tkartpi/' "$KR/etc/hosts" || echo -e "127.0.1.1\tkartpi" >> "$KR/etc/hosts"

# --- Create the Pi user directly (key-only, passwordless sudo) -------------
if ! grep -q "^$PI_USER:" "$KR/etc/passwd"; then
  echo "$PI_USER:x:1000:1000:Alan:/home/$PI_USER:/bin/bash" >> "$KR/etc/passwd"
  echo "$PI_USER:x:1000:" >> "$KR/etc/group"
  echo "$PI_USER:!:19800:0:99999:7:::" >> "$KR/etc/shadow"
fi
# Add the user to the standard groups (only those that exist on the image).
for g in sudo adm dialout cdrom audio video plugdev games users input render netdev gpio i2c spi; do
  if grep -q "^$g:" "$KR/etc/group"; then
    sed -i "/^$g:/ { /:$PI_USER$/! { /,$PI_USER$/! s/$/,$PI_USER/; s/:,/:/ } }" "$KR/etc/group"
  fi
done
echo "$PI_USER ALL=(ALL) NOPASSWD:ALL" > "$KR/etc/sudoers.d/kartpi-alan"
chmod 440 "$KR/etc/sudoers.d/kartpi-alan"
install -d -m 755 -o 1000 -g 1000 "$KR/home/$PI_USER"
install -d -m 700 -o 1000 -g 1000 "$KR/home/$PI_USER/.ssh"
cp "$PUBKEY_FILE" "$KR/home/$PI_USER/.ssh/authorized_keys"
chown 1000:1000 "$KR/home/$PI_USER/.ssh/authorized_keys"
chmod 600 "$KR/home/$PI_USER/.ssh/authorized_keys"

# --- Home Wi-Fi on the Pi ---------------------------------------------------
UUID="$(cat /proc/sys/kernel/random/uuid)"
NM_DIR="$KR/etc/NetworkManager/system-connections"
mkdir -p "$NM_DIR"
cat > "$NM_DIR/kartpi-home.nmconnection" <<EOF
[connection]
id=kartpi-home
uuid=$UUID
type=wifi
interface-name=wlan0
autoconnect=true

[wifi]
mode=infrastructure
ssid=$SSID

[wifi-security]
key-mgmt=wpa-psk
psk=$PSK

[ipv4]
method=auto

[ipv6]
addr-gen-mode=default
method=auto
EOF
chmod 600 "$NM_DIR/kartpi-home.nmconnection"
mkdir -p "$KR/etc/modprobe.d"
echo "options cfg80211 ieee80211_regdom=US" > "$KR/etc/modprobe.d/cfg80211-regdom.conf"

# --- First-boot helper -------------------------------------------------------
install -m 755 "$FIRSTBOOT_SH" "$KR/usr/local/bin/kartpi-firstboot.sh"
install -m 644 "$FIRSTBOOT_UNIT" "$KR/etc/systemd/system/kartpi-firstboot.service"
ln -sf /etc/systemd/system/kartpi-firstboot.service "$KR/etc/systemd/system/multi-user.target.wants/kartpi-firstboot.service"

sync
umount "$KB" "$KR"
echo
echo "DONE. Card is ready: remove it, put it in the Pi 5, connect power."
echo "It will join Wi-Fi '$SSID' as 'kartpi'. Tell Muse it is booting."
