#!/bin/bash -e

on_chroot << 'EOF'
# Install modern native UI toolkit & GPX parser
pip3 install --break-system-packages --ignore-installed customtkinter gpxpy

# Create CachePi data, backup, and staging folders
mkdir -p /opt/cachepi/gpx_inbox /opt/cachepi/field_notes_backup /opt/cachepi/spoiler_inbox /media/garmin
chown -R pi:pi /opt/cachepi

# Create initial stats file starting at your 44 finds
cat > /opt/cachepi/stats.json << 'EOL'
{
  "total_finds": 44,
  "milestone_goal": 50
}
EOL
chown pi:pi /opt/cachepi/stats.json

# Allow 'pi' user to mount/unmount USB drives passwordlessly
cat > /etc/sudoers.d/cachepi-mount << 'EOL'
pi ALL=(ALL) NOPASSWD: /bin/mount, /bin/umount, /bin/mkdir, /usr/bin/sync
EOL
chmod 0440 /etc/sudoers.d/cachepi-mount

# Create the Native CachePi GUI Application (/opt/cachepi/cachepi_gui.py)
cat > /opt/cachepi/cachepi_gui.py << 'EOL'
import os, glob, shutil, codecs, json, subprocess, threading, time
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
import gpxpy, gpxpy.gpx
from PIL import Image

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

GARMIN_MNT = "/media/garmin"
STATS_FILE = "/opt/cachepi/stats.json"
BACKUP_DIR = "/opt/cachepi/field_notes_backup"
GPX_INBOX = "/opt/cachepi/gpx_inbox"

class CachePiApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("CachePi — Garmin eTrex 32x Command Center")
        self.attributes("-fullscreen", True)
        self.bind("<Escape>", lambda e: self.attributes("-fullscreen", False))

        self.garmin_dev = None
        self.garmin_mounted = False
        self.loaded_caches = []
        self.stats = self.load_stats()

        self.build_top_bar()
        self.build_tabs()
        self.start_usb_watcher()

    def load_stats(self):
        try:
            with open(STATS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {"total_finds": 44, "milestone_goal": 50}

    def save_stats(self):
        with open(STATS_FILE, "w") as f:
            json.dump(self.stats, f, indent=2)

    # ---------------- TOP HARDWARE STATUS BAR ----------------
    def build_top_bar(self):
        top = ctk.CTkFrame(self, height=64, corner_radius=0, fg_color="#111827")
        top.pack(fill="x", side="top")

        title = ctk.CTkLabel(top, text="🛰️ CACHEPI // eTrex 32x SUITE", font=("Segoe UI", 20, "bold"), text_color="#34d399")
        title.pack(side="left", padx=20, pady=14)

        self.status_badge = ctk.CTkLabel(top, text="⚪ Waiting for Garmin USB...", font=("Segoe UI", 14, "bold"),
                                         fg_color="#1f2937", corner_radius=8, padx=14, pady=6)
        self.status_badge.pack(side="left", padx=12)

        self.storage_label = ctk.CTkLabel(top, text="Storage: --", font=("Segoe UI", 13), text_color="#9ca3af")
        self.storage_label.pack(side="left", padx=12)

        self.eject_btn = ctk.CTkButton(top, text="⏏ Safely Eject", width=130, fg_color="#dc2626", hover_color="#b91c1c",
                                       state="disabled", command=self.eject_garmin)
        self.eject_btn.pack(side="right", padx=16)

        self.finds_label = ctk.CTkLabel(top, text=f"🏆 Finds: {self.stats['total_finds']} / {self.stats['milestone_goal']}",
                                        font=("Segoe UI", 15, "bold"), text_color="#fbbf24")
        self.finds_label.pack(side="right", padx=16)

    # ---------------- MAIN TABBED WORKSPACE ----------------
    def build_tabs(self):
        self.tabs = ctk.CTkTabview(self, segmented_button_fg_color="#1f2937", segmented_button_selected_color="#059669")
        self.tabs.pack(fill="both", expand=True, padx=16, pady=12)

        self.tab_gpx = self.tabs.add("📍 GPX Caches & Hints")
        self.tab_wp = self.tabs.add("🧭 Mystery Waypoint Builder")
        self.tab_notes = self.tabs.add("📝 Field Notes & Finds")
        self.tab_tools = self.tabs.add("🗺️ Maps & Spoiler Photos")

        self.build_gpx_tab()
        self.build_waypoint_tab()
        self.build_notes_tab()
        self.build_tools_tab()

    # ---------------- TAB 1: GPX MANAGER & ROT13 HINT DECODER ----------------
    def build_gpx_tab(self):
        ctrl = ctk.CTkFrame(self.tab_gpx, fg_color="transparent")
        ctrl.pack(fill="x", pady=6)

        ctk.CTkButton(ctrl, text="📂 Load .GPX File", command=self.open_gpx_dialog).pack(side="left", padx=6)
        ctk.CTkButton(ctrl, text="📥 Scan /opt/cachepi/gpx_inbox", fg_color="#2563eb", command=self.scan_inbox).pack(side="left", padx=6)
        self.send_gpx_btn = ctk.CTkButton(ctrl, text="➡️ Send Loaded GPX to eTrex 32x", fg_color="#059669",
                                          state="disabled", command=self.send_gpx_to_garmin)
        self.send_gpx_btn.pack(side="right", padx=6)

        body = ctk.CTkFrame(self.tab_gpx, fg_color="transparent")
        body.pack(fill="both", expand=True, pady=6)

        self.cache_listbox = tk.Listbox(body, bg="#1f2937", fg="#f3f4f6", selectbackground="#059669",
                                        font=("Segoe UI", 13), borderwidth=0, highlightthickness=0, width=38)
        self.cache_listbox.pack(side="left", fill="y", padx=(0, 10))
        self.cache_listbox.bind("<<ListboxSelect>>", self.on_cache_select)

        detail_frame = ctk.CTkFrame(body, fg_color="#111827")
        detail_frame.pack(side="right", fill="both", expand=True)

        self.cache_details = ctk.CTkTextbox(detail_frame, font=("Segoe UI", 14), wrap="word", fg_color="#111827")
        self.cache_details.pack(fill="both", expand=True, padx=12, pady=12)

        self.hint_decoded = False
        self.decode_btn = ctk.CTkButton(detail_frame, text="🔓 Decode ROT13 Hint", fg_color="#d97706", hover_color="#b45309",
                                        command=self.toggle_hint)
        self.decode_btn.pack(pady=(0, 12))

    def open_gpx_dialog(self):
        path = filedialog.askopenfilename(filetypes=[("GPX Files", "*.gpx")])
        if path:
            self.load_gpx_file(path)

    def scan_inbox(self):
        files = glob.glob(os.path.join(GPX_INBOX, "*.gpx"))
        if not files:
            messagebox.showinfo("GPX Inbox", f"No .gpx files found in {GPX_INBOX}.\nCopy Pocket Queries there via USB or SCP!")
            return
        self.load_gpx_file(files[0])

    def load_gpx_file(self, path):
        self.current_gpx_path = path
        self.loaded_caches = []
        self.cache_listbox.delete(0, tk.END)
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                gpx = gpxpy.parse(f)
            for wp in gpx.waypoints:
                hint = ""
                for ext in wp.extensions:
                    for child in ext.iter():
                        if child.tag.endswith("encoded_hints") and child.text:
                            hint = child.text.strip()
                self.loaded_caches.append({
                    "code": wp.name or "WAYPOINT",
                    "title": wp.description or wp.name or "Unnamed Cache",
                    "lat": wp.latitude,
                    "lon": wp.longitude,
                    "sym": wp.symbol or "Geocache",
                    "comment": wp.comment or "",
                    "hint": hint
                })
                self.cache_listbox.insert(tk.END, f"{wp.name} — {wp.description or ''}")
            if self.garmin_mounted:
                self.send_gpx_btn.configure(state="normal")
        except Exception as e:
            messagebox.showerror("GPX Error", str(e))

    def on_cache_select(self, event):
        sel = self.cache_listbox.curselection()
        if not sel:
            return
        self.hint_decoded = False
        self.render_cache_detail(self.loaded_caches[sel[0]])

    def render_cache_detail(self, c):
        self.cache_details.delete("1.0", tk.END)
        hint_text = codecs.decode(c["hint"], "rot_13") if (self.hint_decoded and c["hint"]) else (c["hint"] or "No hint included")
        text = (
            f"GC CODE: {c['code']}\n"
            f"NAME: {c['title']}\n"
            f"TYPE: {c['sym']}\n"
            f"COORDINATES: {c['lat']:.6f}, {c['lon']:.6f}\n"
            f"{'-'*45}\n"
            f"HINT ({'DECODED' if self.hint_decoded else 'ENCRYPTED'}):\n{hint_text}\n"
            f"{'-'*45}\n"
            f"NOTES / SUMMARY:\n{c['comment']}\n"
        )
        self.cache_details.insert("1.0", text)

    def toggle_hint(self):
        sel = self.cache_listbox.curselection()
        if sel:
            self.hint_decoded = not self.hint_decoded
            self.render_cache_detail(self.loaded_caches[sel[0]])

    def send_gpx_to_garmin(self):
        if not self.garmin_mounted or not hasattr(self, "current_gpx_path"):
            return
        dest_dir = os.path.join(GARMIN_MNT, "Garmin", "GPX")
        os.makedirs(dest_dir, exist_ok=True)
        dest_file = os.path.join(dest_dir, os.path.basename(self.current_gpx_path))
        shutil.copy2(self.current_gpx_path, dest_file)
        subprocess.run(["sudo", "sync"])
        messagebox.showinfo("Synced!", f"Copied {os.path.basename(self.current_gpx_path)} to eTrex 32x!")

    # ---------------- TAB 2: MYSTERY WAYPOINT BUILDER ----------------
    def build_waypoint_tab(self):
        box = ctk.CTkFrame(self.tab_wp, fg_color="#111827")
        box.pack(fill="both", expand=True, padx=40, pady=20)

        ctk.CTkLabel(box, text="Create Solved Mystery / Multi-Cache Waypoint", font=("Segoe UI", 18, "bold")).pack(pady=14)

        self.wp_name = ctk.CTkEntry(box, placeholder_text="Waypoint Name (e.g. GC9XYZ_FINAL)", width=420, height=38)
        self.wp_name.pack(pady=8)

        self.wp_lat = ctk.CTkEntry(box, placeholder_text="Latitude in Decimal Degrees (e.g. 53.349805)", width=420, height=38)
        self.wp_lat.pack(pady=8)

        self.wp_lon = ctk.CTkEntry(box, placeholder_text="Longitude in Decimal Degrees (e.g. -6.260310)", width=420, height=38)
        self.wp_lon.pack(pady=8)

        self.wp_note = ctk.CTkEntry(box, placeholder_text="Hint / Stage Note (e.g. Base of hollow oak tree)", width=420, height=38)
        self.wp_note.pack(pady=8)

        self.wp_push_btn = ctk.CTkButton(box, text="📡 Write Waypoint GPX to eTrex 32x", height=44, width=300,
                                         fg_color="#059669", state="disabled", command=self.create_waypoint_gpx)
        self.wp_push_btn.pack(pady=20)

    def create_waypoint_gpx(self):
        try:
            name = self.wp_name.get().strip() or "MYSTERY_WP"
            lat = float(self.wp_lat.get().strip())
            lon = float(self.wp_lon.get().strip())
            note = self.wp_note.get().strip()

            gpx = gpxpy.gpx.GPX()
            wp = gpxpy.gpx.GPXWaypoint(latitude=lat, longitude=lon, name=name, description=note, comment=note, symbol="Flag, Green")
            gpx.waypoints.append(wp)

            dest_dir = os.path.join(GARMIN_MNT, "Garmin", "GPX") if self.garmin_mounted else GPX_INBOX
            os.makedirs(dest_dir, exist_ok=True)
            out_path = os.path.join(dest_dir, f"{name}.gpx")
            with open(out_path, "w") as f:
                f.write(gpx.to_xml())
            subprocess.run(["sudo", "sync"])
            messagebox.showinfo("Waypoint Saved", f"Saved {name}.gpx to {dest_dir}!")
        except Exception as e:
            messagebox.showerror("Invalid Input", f"Check coordinates format:\n{e}")

    # ---------------- TAB 3: FIELD NOTES & FIND COUNTER ----------------
    def build_notes_tab(self):
        top = ctk.CTkFrame(self.tab_notes, fg_color="transparent")
        top.pack(fill="x", pady=8)

        self.pull_notes_btn = ctk.CTkButton(top, text="📥 Pull & Backup geocache_visits.txt from eTrex",
                                            fg_color="#059669", state="disabled", command=self.pull_field_notes)
        self.pull_notes_btn.pack(side="left", padx=8)

        ctk.CTkButton(top, text="➕ Log +1 Find Manually", fg_color="#d97706", command=self.increment_finds).pack(side="right", padx=8)

        self.notes_box = ctk.CTkTextbox(self.tab_notes, font=("Consolas", 13), fg_color="#111827")
        self.notes_box.pack(fill="both", expand=True, padx=8, pady=8)
        self.notes_box.insert("1.0", "Plug in your eTrex 32x via USB to read /Garmin/geocache_visits.txt...\n")

    def increment_finds(self):
        self.stats["total_finds"] += 1
        self.save_stats()
        self.finds_label.configure(text=f"🏆 Finds: {self.stats['total_finds']} / {self.stats['milestone_goal']}")

    def pull_field_notes(self):
        visits_file = os.path.join(GARMIN_MNT, "Garmin", "geocache_visits.txt")
        if not os.path.exists(visits_file):
            messagebox.showinfo("No Field Notes", "No geocache_visits.txt found on the eTrex 32x yet.")
            return
        with open(visits_file, "r", encoding="utf-8-sig", errors="ignore") as f:
            content = f.read()

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(BACKUP_DIR, f"geocache_visits_{stamp}.txt")
        shutil.copy2(visits_file, backup_path)

        found_count = content.count("Found it")
        self.notes_box.delete("1.0", tk.END)
        self.notes_box.insert("1.0", f"Backed up to: {backup_path}\nFound logs in file: {found_count}\n{'='*50}\n{content}")

    # ---------------- TAB 4: MAPS & SPOILER PHOTOS ----------------
    def build_tools_tab(self):
        frame = ctk.CTkFrame(self.tab_tools, fg_color="#111827")
        frame.pack(fill="both", expand=True, padx=20, pady=16)

        ctk.CTkLabel(frame, text="🖼️ eTrex 32x Spoiler Photo Converter (240×320 JPEG)", font=("Segoe UI", 16, "bold")).pack(pady=(16, 6))
        ctk.CTkLabel(frame, text="Automatically resizes photos for the eTrex 32x display and copies them to /Garmin/JPEG/",
                     text_color="#9ca3af").pack(pady=(0, 12))

        self.photo_btn = ctk.CTkButton(frame, text="📸 Convert & Send Spoiler Photo to eTrex", fg_color="#2563eb",
                                       state="disabled", command=self.convert_spoiler_photo)
        self.photo_btn.pack(pady=8)

        ctk.CTkLabel(frame, text="🗺️ Installed Garmin .IMG Map Files", font=("Segoe UI", 16, "bold")).pack(pady=(24, 6))
        self.maps_box = ctk.CTkTextbox(frame, height=150, font=("Consolas", 13), fg_color="#1f2937")
        self.maps_box.pack(fill="x", padx=30, pady=8)

    def convert_spoiler_photo(self):
        src = filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.jpeg *.png *.webp")])
        if not src or not self.garmin_mounted:
            return
        dest_dir = os.path.join(GARMIN_MNT, "Garmin", "JPEG")
        os.makedirs(dest_dir, exist_ok=True)
        img = Image.open(src).convert("RGB")
        img.thumbnail((240, 320))
        out_name = os.path.splitext(os.path.basename(src))[0] + "_etrex.jpg"
        img.save(os.path.join(dest_dir, out_name), "JPEG", quality=85)
        subprocess.run(["sudo", "sync"])
        messagebox.showinfo("Spoiler Ready", f"Resized to 240x320 and saved to /Garmin/JPEG/{out_name}")

    def refresh_garmin_info(self):
        st = os.statvfs(GARMIN_MNT)
        free_mb = round((st.f_bavail * st.f_frsize) / (1024 * 1024))
        total_mb = round((st.f_blocks * st.f_frsize) / (1024 * 1024))
        self.storage_label.configure(text=f"eTrex Storage: {free_mb} MB free / {total_mb} MB")

        imgs = glob.glob(os.path.join(GARMIN_MNT, "Garmin", "*.img"))
        self.maps_box.delete("1.0", tk.END)
        if imgs:
            for p in imgs:
                sz = round(os.path.getsize(p) / (1024 * 1024), 1)
                self.maps_box.insert(tk.END, f"• {os.path.basename(p)} ({sz} MB)\n")
        else:
            self.maps_box.insert(tk.END, "No .img map files found in /Garmin/\n")

    # ---------------- USB AUTO-DETECT & MOUNT WATCHER ----------------
    def start_usb_watcher(self):
        t = threading.Thread(target=self.watch_usb_loop, daemon=True)
        t.start()

    def watch_usb_loop(self):
        while True:
            garmin_links = glob.glob("/dev/disk/by-id/*Garmin*")
            # Prefer partition (e.g. -part1) if present, else raw disk device
            parts = [p for p in garmin_links if "part" in p]
            target = parts[0] if parts else (garmin_links[0] if garmin_links else None)

            if target and not self.garmin_mounted:
                real_dev = os.path.realpath(target)
                res = subprocess.run(["sudo", "mount", "-o", "uid=pi,gid=pi", real_dev, GARMIN_MNT])
                if res.returncode == 0:
                    self.garmin_dev = real_dev
                    self.garmin_mounted = True
                    self.after(0, self.on_garmin_connected)
            elif not target and self.garmin_mounted:
                subprocess.run(["sudo", "umount", "-l", GARMIN_MNT])
                self.garmin_mounted = False
                self.garmin_dev = None
                self.after(0, self.on_garmin_disconnected)
            time.sleep(2)

    def on_garmin_connected(self):
        self.status_badge.configure(text="🟢 eTrex 32x Connected", fg_color="#065f46")
        self.eject_btn.configure(state="normal")
        self.wp_push_btn.configure(state="normal")
        self.pull_notes_btn.configure(state="normal")
        self.photo_btn.configure(state="normal")
        if self.loaded_caches:
            self.send_gpx_btn.configure(state="normal")
        self.refresh_garmin_info()

    def on_garmin_disconnected(self):
        self.status_badge.configure(text="⚪ Waiting for Garmin USB...", fg_color="#1f2937")
        self.storage_label.configure(text="Storage: --")
        self.eject_btn.configure(state="disabled")
        self.wp_push_btn.configure(state="disabled")
        self.pull_notes_btn.configure(state="disabled")
        self.photo_btn.configure(state="disabled")
        self.send_gpx_btn.configure(state="disabled")

    def eject_garmin(self):
        if self.garmin_mounted:
            subprocess.run(["sudo", "sync"])
            subprocess.run(["sudo", "umount", GARMIN_MNT])
            self.garmin_mounted = False
            self.on_garmin_disconnected()
            messagebox.showinfo("Safe to Unplug", "Garmin eTrex 32x safely unmounted! You can unplug the USB cable now.")

if __name__ == "__main__":
    app = CachePiApp()
    app.mainloop()
EOL
chown pi:pi /opt/cachepi/cachepi_gui.py

# Enable autologin on tty1 for pi
mkdir -p /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/autologin.conf << 'EOL'
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin pi --noclear %I $TERM
EOL

# Create X11 native app launcher (no browser overhead!)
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
