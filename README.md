# CachePi 🛰️

**CachePi** is a native, standalone **Garmin eTrex 32x & Geocaching Command Center OS** for the **Raspberry Pi 3**, built on top of **BasePi** (Debian 13 Trixie ARM64).

Designed specifically for geocachers who don't want to rely on Windows/macOS desktop software, CachePi skips heavy desktop environments and web browsers—booting straight into a snappy, dark-mode native Python GUI on your Pi's HDMI screen. Plug in your eTrex 32x over USB to load Pocket Queries, decode ROT13 hints, build Mystery cache waypoints, convert 240×320 spoiler photos, and back up your `geocache_visits.txt` field notes.

---

## ✨ Features
* **Auto-Detect Garmin USB:** Automatically mounts your **eTrex 32x** when plugged in via mini-USB, displays live free storage, and provides one-click safe ejection.
* **GPX Pocket Query Viewer & Hint Decoder:** Browse `.gpx` cache files, inspect coordinates and descriptions, decode encrypted **ROT13 hints** with a single click, and push caches straight to `/Garmin/GPX/`.
* **Mystery & Multi-Cache Waypoint Builder:** Enter solved coordinates on-screen to generate and write `.gpx` waypoints directly to your GPS.
* **Field Notes Backup & Find Counter:** Automatically reads and backs up `/Garmin/geocache_visits.txt` with timestamps while tracking your progress toward your next milestone.
* **Spoiler Photo Resizer:** Automatically scales spoiler images to the eTrex 32x's native **240×320** resolution and saves them into `/Garmin/JPEG/`.
* **Ultra-Lightweight Native UI:** Built with Python + CustomTkinter over bare Xorg/Openbox—zero browser RAM overhead so it stays fast on the Raspberry Pi 3.

---

## 🛠️ System Specs & Defaults
* **Base OS:** BasePi (Debian 13 Trixie ARM64)
* **Target Hardware:** Raspberry Pi 3 + Garmin eTrex 32x (and other USB Mass Storage Garmin handhelds)
* **Hostname:** `cachepi`
* **Default Username:** `pi`
* **Default Password:** `raspberry` *(Change with `passwd` after first boot)*

---

## 💾 Download & Flash

1. Download **`CachePi-Chromebook.zip`** from the **Releases** page (or from the **Artifacts** section of your latest GitHub Actions build).
2. Extract the archive to get **`CachePi.bin`**.

### On ChromeOS (No Linux Required)
1. Install and open the **Chromebook Recovery Utility** from the Chrome Web Store.
2. Click the **Gear icon** (top-right) and select **Use local image**.
3. Select `CachePi.bin`, choose your microSD card, and click **Create now**.

### On Windows, macOS, or Linux
1. Rename `CachePi.bin` to `CachePi.img` (if required by your flashing software).
2. Flash to your microSD card using **Raspberry Pi Imager**, **balenaEtcher**, or `dd`.

---

## 🚀 Using CachePi
1. Connect an HDMI monitor, keyboard/mouse, and power to your Raspberry Pi 3.
2. CachePi boots straight into the full-screen **CachePi Command Center**.
3. Plug your **Garmin eTrex 32x** into any USB port on the Pi using a mini-USB data cable—the top status bar will turn green (`eTrex 32x Connected`) automatically.
4. Copy `.gpx` Pocket Queries onto a USB flash drive or drop them into `/opt/cachepi/gpx_inbox` via SCP (`scp mycaches.gpx pi@cachepi.local:/opt/cachepi/gpx_inbox/`).
5. Always click **Safely Eject** in the top-right corner before unplugging your eTrex 32x!

---

## 📄 License
Open-source and free to fork, modify, and build upon. Built on **BasePi** using Raspberry Pi [pi-gen](https://github.com).

