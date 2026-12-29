#!/bin/bash -e

install -m 755 -d "${ROOTFS_DIR}/opt/cachepi"
install -m 755 -d "${ROOTFS_DIR}/opt/cachepi/gpx_inbox"
install -m 755 -d "${ROOTFS_DIR}/opt/cachepi/field_notes_backup"
install -m 755 -d "${ROOTFS_DIR}/media/garmin"
install -m 755 files/cachepi_gui.py "${ROOTFS_DIR}/opt/cachepi/cachepi_gui.py"

on_chroot << 'EOF'
pip3 install --break-system-packages --ignore-installed customtkinter gpxpy tkintermapview

echo '{"total_finds": 44, "milestone_goal": 50}' > /opt/cachepi/stats.json
chown -R pi:pi /opt/cachepi

cat > /etc/sudoers.d/cachepi-mount << 'EOL'
pi ALL=(ALL) NOPASSWD: /bin/mount, /bin/umount, /bin/mkdir, /usr/bin/sync
EOL
chmod 0440 /etc/sudoers.d/cachepi-mount

mkdir -p /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/autologin.conf << 'EOL'
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin pi --noclear %I $TERM
EOL

cat > /home/pi/start-cachepi.sh << 'EOL'
#!/bin/bash
xset -dpms
xset s off
xset s noblank
openbox-session &
python3 /opt/cachepi/cachepi_gui.py
EOL
chmod +x /home/pi/start-cachepi.sh
chown pi:pi /home/pi/start-cachepi.sh

cat >> /home/pi/.bash_profile << 'EOL'
if [ -z "$DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ]; then
    startx /home/pi/start-cachepi.sh
fi
EOL
chown pi:pi /home/pi/.bash_profile
EOF


