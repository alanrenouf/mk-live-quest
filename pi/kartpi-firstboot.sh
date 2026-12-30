#!/bin/bash
# kartpi-firstboot.sh — runs once on the Pi's first boot, then removes itself.
# Safety net for the card preparation: if the "alan" user is somehow missing,
# create it (key-only, passwordless sudo); set the Wi-Fi regulatory domain
# live; make sure Muse's SSH key is in place. Logs everything.
exec >>/var/log/kartpi-firstboot.log 2>&1
set -x

iw reg set US 2>/dev/null || true

PI_USER="alan"
PUBKEY="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPtkIrHRJvzHqudRxyH3hETkzm4vrXqgS4EhAJsqt/3o hatch"

if ! id "$PI_USER" >/dev/null 2>&1; then
  useradd -m -s /bin/bash -G sudo,adm,dialout,cdrom,audio,video,plugdev,games,users,input,render,netdev "$PI_USER" || useradd -m -s /bin/bash "$PI_USER"
  passwd -l "$PI_USER" || true
fi
echo "$PI_USER ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/kartpi-alan
chmod 440 /etc/sudoers.d/kartpi-alan

HOME_DIR_PATH="/home/$PI_USER"
install -d -m 700 -o "$PI_USER" -g "$PI_USER" "$HOME_DIR_PATH/.ssh"
grep -qF "$PUBKEY" "$HOME_DIR_PATH/.ssh/authorized_keys" 2>/dev/null || echo "$PUBKEY" >> "$HOME_DIR_PATH/.ssh/authorized_keys"
chown "$PI_USER:$PI_USER" "$HOME_DIR_PATH/.ssh/authorized_keys"
chmod 600 "$HOME_DIR_PATH/.ssh/authorized_keys"

touch /var/log/kartpi-firstboot.done
systemctl disable kartpi-firstboot.service 2>/dev/null || true
rm -f /etc/systemd/system/kartpi-firstboot.service \
      /etc/systemd/system/multi-user.target.wants/kartpi-firstboot.service \
      /usr/local/bin/kartpi-firstboot.sh
set +x
echo "kartpi-firstboot finished"
