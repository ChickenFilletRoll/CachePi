import os, glob, shutil, codecs, json, subprocess, threading, time
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
import gpxpy, gpxpy.gpx
from PIL import Image, ImageDraw, ImageFont, ImageTk
import tkintermapview

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

GARMIN_MNT = "/media/garmin"
STATS_FILE = "/opt/cachepi/stats.json"
BACKUP_DIR = "/opt/cachepi/field_notes_backup"
GPX_INBOX = "/opt/cachepi/gpx_inbox"
CUSTOM_TYPES_FILE = "/opt/cachepi/custom_types.json"
TBS_FILE = "/opt/cachepi/trackables.json"

OSM_TILES = "https://a.tile.openstreetmap.org" + "/{z}/{x}/{y}.png"
TOPO_TILES = "https://a.tile.opentopomap.org" + "/{z}/{x}/{y}.png"

DEFAULT_CACHE_TYPES = [
    "Traditional Cache",
    "Mystery / Unknown Cache",
    "Multi-cache",
    "TB Hotel",
    "Earthcache",
    "Letterbox Hybrid",
    "Wherigo Cache",
    "Virtual Cache",
    "Webcam Cache",
    "Event Cache",
    "Cache In Trash Out Event",
    "Mega-Event Cache",
    "Giga-Event Cache",
    "Project APE Cache",
    "Groundspeak HQ",
    "Gadget / Field Puzzle Cache"
]

TYPE_DESCRIPTIONS = {
    "traditional": "Search for the hidden container at the posted coordinates. Read the cache description, hint, or past activity logs for clues about where it is hidden.",
    "mystery": "The posted coordinates are a reference point—not the actual cache location. Solve a riddle, cipher, or field puzzle to uncover the final coordinates.",
    "unknown": "The posted coordinates are a reference point—not the actual cache location. Solve a riddle, cipher, or field puzzle to uncover the final coordinates.",
    "multi": "Involves two or more locations. Visit Stage 1 to gather clues or coordinates leading to the next stage and finally the physical container.",
    "tb hotel": "A larger container placed near transport hubs, parks, or travel routes specifically designed to hold and exchange Trackables (Travel Bugs & Geocoins).",
    "earth": "A special geological location you can visit to learn about a unique feature of the Earth. Answer questions from the cache page instead of signing a paper log.",
    "letterbox": "Uses clues instead of coordinates (or alongside coordinates) and contains a stamp that stays inside the cache for letterboxers to stamp their personal logbooks.",
    "wherigo": "Uses a GPS-enabled cartridge to trigger interactive story events, characters, and puzzles in the real world as you walk between zones.",
    "virtual": "Discover a unique location, landmark, or view without a physical container. Log a find by answering the owner's verification question or taking a photo.",
    "webcam": "Uses an existing public web camera to capture yourself at the posted coordinates and save the frame as proof of your visit.",
    "event": "A gathering of local geocachers at a posted time and place to swap stories, trade Trackables, and meet fellow cachers.",
    "cito": "Cache In Trash Out — an environmental stewardship event where cachers clean up litter, remove invasive species, or restore trails.",
    "mega": "A massive community event attended by 500+ geocachers, often featuring workshops, gadget caches, and full-weekend activities.",
    "giga": "One of the largest geocaching events in the world with 5,000+ attendees from across the globe.",
    "gadget": "A custom-built field puzzle box or mechanical/electronic container requiring dexterity, tools, or logic to open and reach the logbook."
}

DIFF_DESCRIPTIONS = {
    1.0: "Great for new cachers. Easy to find or solve for an experienced geocacher. Could be hiding in plain sight or obvious hiding places.",
    1.5: "Usually takes less than 30 minutes to find. Requires a quick look around typical hiding spots.",
    2.0: "Average cache difficulty. May be camouflaged or tucked away, taking an experienced cacher a little searching.",
    2.5: "Requires some patience, keen observation, or a multi-step mental or physical search.",
    3.0: "Challenging hide or puzzle. May require specialized knowledge, clever camouflage, or careful searching.",
    3.5: "Noticeably tricky. Expect sneaky micro camouflage, complex field puzzles, or tough cipher work.",
    4.0: "Very demanding mental challenge or extremely well-concealed hide that can stump experienced cachers.",
    4.5: "Requires specialized skills, deep puzzle-solving experience, or persistent searching across multiple visits.",
    5.0: "The most extreme mental challenge possible. Requires serious expertise, specialized tools, or advanced problem solving."
}

TERR_DESCRIPTIONS = {
    1.0: "The cache should be in a flat, paved area and accessible for someone in a wheelchair to retrieve, log, and replace the container without outside help.",
    1.5: "A short walk (under 0.8 km) along mostly flat, well-maintained paths or grassy areas.",
    2.0: "A moderate walk along established trails with mild elevation changes or light brush.",
    2.5: "Uneven ground, steeper inclines, or overgrown paths; sturdy footwear recommended.",
    3.0: "Hilly or rugged terrain, longer hikes (over 3 km), or light scrambling off-trail.",
    3.5: "Steep slopes, dense vegetation, minor climbing, or wading through shallow water.",
    4.0: "Strenuous terrain requiring significant climbing, steep elevation gain, or long backcountry hikes.",
    4.5: "Very steep cliffs, deep water, or hazardous terrain requiring special gear like a kayak or climbing harness.",
    5.0: "Requires specialized equipment and training (scuba gear, boat, technical rock climbing, or mountaineering)."
}

SIZE_INFO = {
    "Micro": (1, "Micro geocaches fit in the palm of your hand and only have space for a log sheet, so bring your own pen (e.g., film canister or nano)."),
    "Small": (2, "Small containers hold a small logbook and tiny trade items or small Travel Bugs (e.g., sandwich-sized lock-and-lock box)."),
    "Regular": (3, "Standard geocache size—such as a classic ammo can or medium plastic container—with plenty of room for a logbook, swag, and Trackables."),
    "Large": (4, "A large container (20+ liters, like a 5-gallon bucket) capable of holding large Trackables and bigger trade items."),
    "Other": (5, "Non-standard container size—such as a magnetic sign, hollowed bolt, or virtual/earthcache with no physical box.")
}

ICON_STYLES = {
    "traditional": ("#02874d", "BOX"),
    "multi":       ("#e98300", "MBOX"),
    "mystery":     ("#12508c", "?"),
    "unknown":     ("#12508c", "?"),
    "tb hotel":    ("#7c3aed", "TB"),
    "letterbox":   ("#12508c", "MAIL"),
    "event":       ("#9e1b32", "CHAT"),
    "mega":        ("#9e1b32", "MEGA"),
    "giga":        ("#9e1b32", "GIGA"),
    "cito":        ("#02874d", "CITO"),
    "trash":       ("#02874d", "CITO"),
    "webcam":      ("#0099cc", "CAM"),
    "virtual":     ("#0099cc", "GHOST"),
    "earth":       ("#2b7a78", "EARTH"),
    "wherigo":     ("#12508c", "WIG"),
    "ape":         ("#02874d", "APE"),
    "hq":          ("#02874d", "HQ"),
    "gadget":      ("#d97706", "GEAR"),
}

def make_app_pin_icon(cache_type_str, size=38):
    key = cache_type_str.lower()
    bg_color, glyph = ("#4b5563", "GC")
    for k, v in ICON_STYLES.items():
        if k in key:
            bg_color, glyph = v
            break

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((1, 1, size - 2, size - 2), fill=bg_color, outline="#ffffff", width=2)

    cx, cy = size // 2, size // 2
    if glyph == "BOX":
        draw.rectangle((cx - 8, cy - 5, cx + 8, cy + 6), outline="white", width=2)
        draw.line((cx - 8, cy - 2, cx + 8, cy - 2), fill="white", width=2)
    elif glyph == "MBOX":
        draw.rectangle((cx - 9, cy - 2, cx + 3, cy + 7), outline="white", width=2)
        draw.rectangle((cx - 3, cy - 7, cx + 9, cy + 2), outline="white", width=2)
    elif glyph == "MAIL":
        draw.rectangle((cx - 9, cy - 6, cx + 9, cy + 6), fill="white")
        draw.line((cx - 9, cy - 6, cx, cy + 1, cx + 9, cy - 6), fill=bg_color, width=2)
    elif glyph == "CHAT":
        draw.rounded_rectangle((cx - 8, cy - 7, cx + 8, cy + 4), radius=3, fill="white")
        draw.polygon([(cx - 3, cy + 4), (cx + 2, cy + 4), (cx - 4, cy + 9)], fill="white")
    elif glyph == "CAM":
        draw.ellipse((cx - 7, cy - 8, cx + 7, cy + 6), fill="white")
        draw.ellipse((cx - 3, cy - 4, cx + 3, cy + 2), fill=bg_color)
        draw.rectangle((cx - 6, cy + 6, cx + 6, cy + 9), fill="white")
    elif glyph == "GHOST":
        draw.ellipse((cx - 7, cy - 8, cx + 7, cy + 4), fill="white")
        draw.rectangle((cx - 7, cy - 2, cx + 7, cy + 7), fill="white")
        draw.ellipse((cx - 4, cy - 4, cx - 1, cy - 1), fill=bg_color)
        draw.ellipse((cx + 1, cy - 4, cx + 4, cy - 1), fill=bg_color)
    elif glyph == "EARTH":
        draw.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), fill="#93c5fd", outline="white", width=1)
        draw.pieslice((cx - 8, cy - 8, cx + 8, cy + 8), 270, 90, fill="#f59e0b")
    elif glyph == "WIG":
        draw.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), outline="white", width=2)
        draw.polygon([(cx - 4, cy + 1), (cx + 5, cy - 4), (cx + 1, cy + 5)], fill="white")
    else:
        font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), glyph, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((cx - tw // 2, cy - th // 2 - 1), glyph, fill="white", font=font)

    return ImageTk.PhotoImage(img)

class CacheDetailsModal(ctk.CTkToplevel):
    """App-style Details & Difficulty/Terrain/Size Guide modal"""
    def __init__(self, parent, ctype="Traditional Cache", diff=1.0, terr=1.0, size="Micro"):
        super().__init__(parent)
        self.title("Details")
        self.geometry("560x640")
        self.configure(fg_color="#18181b")
        self.transient(parent)
        self.grab_set()

        nav = ctk.CTkFrame(self, height=52, corner_radius=0, fg_color="#27272a")
        nav.pack(fill="x", side="top")
        ctk.CTkButton(nav, text="← Details", font=("Segoe UI", 17, "bold"), fg_color="transparent",
                      hover_color="#3f3f46", text_color="#f4f4f5", width=110,
                      command=self.destroy).pack(side="left", padx=10, pady=8)

        scroll = ctk.CTkScrollableFrame(self, fg_color="#18181b")
        scroll.pack(fill="both", expand=True, padx=20, pady=12)

        ctk.CTkLabel(scroll, text=f"Type: {ctype}", font=("Segoe UI", 16, "bold"), text_color="#f4f4f5", anchor="w").pack(fill="x", pady=(6, 4))
        type_desc = "Custom geocache type created in CachePi."
        for k, v in TYPE_DESCRIPTIONS.items():
            if k in ctype.lower():
                type_desc = v
                break
        ctk.CTkLabel(scroll, text=type_desc, font=("Segoe UI", 13), text_color="#a1a1aa",
                     wraplength=490, justify="left", anchor="w").pack(fill="x", pady=(0, 18))

        self.add_rating_section(scroll, f"Difficulty: {diff:.1f}", diff, DIFF_DESCRIPTIONS.get(diff, DIFF_DESCRIPTIONS[2.0]))
        self.add_rating_section(scroll, f"Terrain: {terr:.1f}", terr, TERR_DESCRIPTIONS.get(terr, TERR_DESCRIPTIONS[2.0]))

        blocks, size_desc = SIZE_INFO.get(size, SIZE_INFO["Small"])
        self.add_size_section(scroll, f"Size: {size}", blocks, size_desc)

    def add_rating_section(self, parent, heading, val, desc):
        ctk.CTkLabel(parent, text=heading, font=("Segoe UI", 16, "bold"), text_color="#f4f4f5", anchor="w").pack(fill="x", pady=(10, 6))
        meter = ctk.CTkFrame(parent, fg_color="transparent")
        meter.pack(fill="x", pady=(0, 8))
        for i in range(1, 6):
            if val >= i:
                color = "#02874d"
            elif val >= i - 0.5:
                color = "#10b981"
            else:
                color = "#52525b"
            block = ctk.CTkFrame(meter, width=18, height=18, corner_radius=3, fg_color=color)
            block.pack(side="left", padx=(0, 5))
        ctk.CTkLabel(parent, text=desc, font=("Segoe UI", 13), text_color="#a1a1aa",
                     wraplength=490, justify="left", anchor="w").pack(fill="x", pady=(0, 16))

    def add_size_section(self, parent, heading, filled_blocks, desc):
        ctk.CTkLabel(parent, text=heading, font=("Segoe UI", 16, "bold"), text_color="#f4f4f5", anchor="w").pack(fill="x", pady=(10, 6))
        meter = ctk.CTkFrame(parent, fg_color="transparent")
        meter.pack(fill="x", pady=(0, 8))
        for i in range(1, 6):
            color = "#02874d" if i <= filled_blocks else "#52525b"
            h = 6 + (i * 2)
            block = ctk.CTkFrame(meter, width=18, height=h, corner_radius=2, fg_color=color)
            block.pack(side="left", padx=(0, 5), anchor="s")
        ctk.CTkLabel(parent, text=desc, font=("Segoe UI", 13), text_color="#a1a1aa",
                     wraplength=490, justify="left", anchor="w").pack(fill="x", pady=(0, 16))

class CachePiApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("CachePi — Garmin eTrex 32x Command Center")
        self.attributes("-fullscreen", True)
        self.bind("<Escape>", lambda e: self.attributes("-fullscreen", False))

        self.garmin_dev = None
        self.garmin_mounted = False
        self.loaded_caches = []
        self.gps_waypoints = []
        self.map_markers = []
        self.icon_cache = {}
        self.stats = self.load_stats()
        self.cache_types = self.load_cache_types()
        self.trackables = self.load_trackables()

        self.build_top_bar()
        self.build_tabs()
        self.start_usb_watcher()

    def get_pin_icon(self, ctype):
        if ctype not in self.icon_cache:
            self.icon_cache[ctype] = make_app_pin_icon(ctype)
        return self.icon_cache[ctype]

    def load_stats(self):
        try:
            with open(STATS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {"total_finds": 44, "milestone_goal": 50}

    def save_stats(self):
        with open(STATS_FILE, "w") as f:
            json.dump(self.stats, f, indent=2)

    def load_cache_types(self):
        try:
            with open(CUSTOM_TYPES_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return list(DEFAULT_CACHE_TYPES)

    def save_cache_types(self):
        with open(CUSTOM_TYPES_FILE, "w") as f:
            json.dump(self.cache_types, f, indent=2)

    def load_trackables(self):
        try:
            with open(TBS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return []

    def save_trackables(self):
        with open(TBS_FILE, "w") as f:
            json.dump(self.trackables, f, indent=2)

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
        self.tab_map = self.tabs.add("🗺️ Live Cache Map")
        self.tab_creator = self.tabs.add("➕ Custom Cache & GPS Importer")
        self.tab_tbs = self.tabs.add("🪲 Trackables (TBs)")
        self.tab_notes = self.tabs.add("📝 Field Notes & Finds")
        self.tab_tools = self.tabs.add("📸 Spoiler Photos & IMG Maps")

        self.build_gpx_tab()
        self.build_map_tab()
        self.build_creator_tab()
        self.build_tbs_tab()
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

        self.rating_bar_btn = ctk.CTkButton(
            detail_frame,
            text="📊 Difficulty: 1.0  |  Terrain: 1.0  |  Size: Small   (Tap for Details →)",
            font=("Segoe UI", 14, "bold"),
            fg_color="#1f2937",
            hover_color="#374151",
            text_color="#34d399",
            height=40,
            command=self.open_selected_cache_details
        )
        self.rating_bar_btn.pack(fill="x", padx=12, pady=(12, 4))

        self.cache_details = ctk.CTkTextbox(detail_frame, font=("Segoe UI", 14), wrap="word", fg_color="#111827")
        self.cache_details.pack(fill="both", expand=True, padx=12, pady=8)

        self.hint_decoded = False
        self.decode_btn = ctk.CTkButton(detail_frame, text="🔓 Decode ROT13 Hint", fg_color="#d97706", hover_color="#b45309",
                                        command=self.toggle_hint)
        self.decode_btn.pack(pady=(0, 12))

    def open_selected_cache_details(self):
        sel = self.cache_listbox.curselection()
        if sel:
            c = self.loaded_caches[sel[0]]
            CacheDetailsModal(self, ctype=c["sym"], diff=c["diff"], terr=c["terr"], size=c["size"])
        else:
            CacheDetailsModal(self)

    # ---------------- TAB 2: INTERACTIVE CACHE MAP ----------------
    def build_map_tab(self):
        bar = ctk.CTkFrame(self.tab_map, fg_color="transparent")
        bar.pack(fill="x", pady=4)

        ctk.CTkButton(bar, text="🗺️ OpenStreetMap", width=130,
                      command=lambda: self.map_widget.set_tile_server(OSM_TILES)).pack(side="left", padx=4)
        ctk.CTkButton(bar, text="⛰️ OpenTopoMap", width=130, fg_color="#059669",
                      command=lambda: self.map_widget.set_tile_server(TOPO_TILES)).pack(side="left", padx=4)
        ctk.CTkButton(bar, text="🎯 Center on Caches", width=140, fg_color="#2563eb",
                      command=self.center_map_on_caches).pack(side="right", padx=4)

        self.map_widget = tkintermapview.TkinterMapView(self.tab_map, corner_radius=12)
        self.map_widget.pack(fill="both", expand=True, pady=4)
        self.map_widget.set_tile_server(OSM_TILES)
        self.map_widget.set_position(53.3498, -6.2603)
        self.map_widget.set_zoom(12)

    def refresh_map_markers(self):
        for m in self.map_markers:
            m.delete()
        self.map_markers.clear()

        for c in self.loaded_caches:
            if c["lat"] is not None and c["lon"] is not None:
                icon = self.get_pin_icon(c["sym"])
                label = f"{c['code']} ({c['sym']})"
                marker = self.map_widget.set_marker(
                    c["lat"], c["lon"],
                    text=label,
                    icon=icon,
                    command=lambda m, cache=c: self.on_marker_click(cache)
                )
                self.map_markers.append(marker)
        self.center_map_on_caches()

    def center_map_on_caches(self):
        coords = [(c["lat"], c["lon"]) for c in self.loaded_caches if c["lat"] is not None and c["lon"] is not None]
        if coords:
            avg_lat = sum(p[0] for p in coords) / len(coords)
            avg_lon = sum(p[1] for p in coords) / len(coords)
            self.map_widget.set_position(avg_lat, avg_lon)
            self.map_widget.set_zoom(13)

    def on_marker_click(self, c):
        CacheDetailsModal(self, ctype=c["sym"], diff=c["diff"], terr=c["terr"], size=c["size"])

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
                ctype = wp.symbol or "Traditional Cache"
                diff, terr, size = 1.5, 1.5, "Small"
                for ext in wp.extensions:
                    for child in ext.iter():
                        if child.tag.endswith("encoded_hints") and child.text:
                            hint = child.text.strip()
                        elif child.tag.endswith("type") and child.text:
                            ctype = child.text.strip()
                        elif child.tag.endswith("difficulty") and child.text:
                            try: diff = float(child.text.strip())
                            except Exception: pass
                        elif child.tag.endswith("terrain") and child.text:
                            try: terr = float(child.text.strip())
                            except Exception: pass
                        elif child.tag.endswith("container") and child.text:
                            size = child.text.strip()
                self.loaded_caches.append({
                    "code": wp.name or "WAYPOINT",
                    "title": wp.description or wp.name or "Unnamed Cache",
                    "lat": wp.latitude,
                    "lon": wp.longitude,
                    "sym": ctype,
                    "diff": diff,
                    "terr": terr,
                    "size": size,
                    "comment": wp.comment or "",
                    "hint": hint
                })
                self.cache_listbox.insert(tk.END, f"[{ctype[:10]}] {wp.name} — {wp.description or ''}")
            self.refresh_map_markers()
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
        self.rating_bar_btn.configure(
            text=f"📊 Difficulty: {c['diff']:.1f}  |  Terrain: {c['terr']:.1f}  |  Size: {c['size']}   (Tap for Details →)"
        )
        self.cache_details.delete("1.0", tk.END)
        hint_text = codecs.decode(c["hint"], "rot_13") if (self.hint_decoded and c["hint"]) else (c["hint"] or "No hint included")
        text = (
            f"GC CODE: {c['code']}\n"
            f"NAME: {c['title']}\n"
            f"CACHE TYPE: {c['sym']}\n"
            f"COORDINATES: {c['lat']:.6f}, {c['lon']:.6f}\n"
            f"{'-'*45}\n"
            f"HINT ({'DECODED' if self.hint_decoded else 'ENCRYPTED'}):\n{hint_text}\n"
            f"{'-'*45}\n"
            f"NOTES / DESCRIPTION:\n{c['comment']}\n"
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

    # ---------------- TAB 3: CUSTOM CACHE & GPS WAYPOINT IMPORTER ----------------
    def build_creator_tab(self):
        container = ctk.CTkFrame(self.tab_creator, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=6)

        left = ctk.CTkFrame(container, fg_color="#111827", width=320)
        left.pack(side="left", fill="y", padx=(0, 12))

        ctk.CTkLabel(left, text="📡 Saved GPS Waypoints", font=("Segoe UI", 16, "bold"), text_color="#34d399").pack(pady=(12, 4))
        ctk.CTkLabel(left, text="Import waypoints marked on your eTrex\nto turn them into full caches:",
                     font=("Segoe UI", 12), text_color="#9ca3af").pack(pady=(0, 8))

        self.pull_wp_btn = ctk.CTkButton(left, text="🔄 Pull Waypoints from eTrex", fg_color="#2563eb",
                                         state="disabled", command=self.pull_garmin_waypoints)
        self.pull_wp_btn.pack(pady=6, padx=12, fill="x")

        self.wp_listbox = tk.Listbox(left, bg="#1f2937", fg="#f3f4f6", selectbackground="#059669",
                                     font=("Segoe UI", 12), borderwidth=0, highlightthickness=0)
        self.wp_listbox.pack(fill="both", expand=True, padx=12, pady=10)
        self.wp_listbox.bind("<<ListboxSelect>>", self.on_gps_wp_select)

        right = ctk.CTkFrame(container, fg_color="#111827")
        right.pack(side="right", fill="both", expand=True)

        ctk.CTkLabel(right, text="🛠️ Build Custom Cache (Hides, TB Hotels, Mysteries & Custom Types)",
                     font=("Segoe UI", 17, "bold")).pack(pady=(12, 8))

        row1 = ctk.CTkFrame(right, fg_color="transparent")
        row1.pack(fill="x", padx=20, pady=4)
        self.cc_code = ctk.CTkEntry(row1, placeholder_text="Cache Code (e.g. MYHIDE01)", width=200, height=36)
        self.cc_code.pack(side="left", padx=(0, 10))
        self.cc_name = ctk.CTkEntry(row1, placeholder_text="Cache Name (e.g. Dublin Airport TB Hotel)", height=36)
        self.cc_name.pack(side="left", fill="x", expand=True)

        row2 = ctk.CTkFrame(right, fg_color="transparent")
        row2.pack(fill="x", padx=20, pady=4)
        self.cc_lat = ctk.CTkEntry(row2, placeholder_text="Latitude (e.g. 53.355890)", height=36)
        self.cc_lat.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.cc_lon = ctk.CTkEntry(row2, placeholder_text="Longitude (e.g. -6.329810)", height=36)
        self.cc_lon.pack(side="left", fill="x", expand=True)

        row3 = ctk.CTkFrame(right, fg_color="transparent")
        row3.pack(fill="x", padx=20, pady=4)
        self.cc_type = ctk.CTkOptionMenu(row3, values=self.cache_types, width=230, height=36)
        self.cc_type.pack(side="left", padx=(0, 8))

        self.new_type_entry = ctk.CTkEntry(row3, placeholder_text="Or type custom cache type...", height=36)
        self.new_type_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(row3, text="+ Add Type", width=95, height=36, fg_color="#d97706",
                      command=self.add_custom_cache_type).pack(side="right")

        row4 = ctk.CTkFrame(right, fg_color="transparent")
        row4.pack(fill="x", padx=20, pady=4)
        ratings = ["1.0", "1.5", "2.0", "2.5", "3.0", "3.5", "4.0", "4.5", "5.0"]
        ctk.CTkLabel(row4, text="Diff:").pack(side="left", padx=(0, 4))
        self.cc_diff = ctk.CTkOptionMenu(row4, values=ratings, width=75, height=34)
        self.cc_diff.set("1.0")
        self.cc_diff.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(row4, text="Terr:").pack(side="left", padx=(0, 4))
        self.cc_terr = ctk.CTkOptionMenu(row4, values=ratings, width=75, height=34)
        self.cc_terr.set("1.0")
        self.cc_terr.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(row4, text="Size:").pack(side="left", padx=(0, 4))
        self.cc_size = ctk.CTkOptionMenu(row4, values=["Micro", "Small", "Regular", "Large", "Other"], width=100, height=34)
        self.cc_size.set("Micro")
        self.cc_size.pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            row4, text="📊 Preview Details Guide", width=165, height=34, fg_color="#374151",
            command=lambda: CacheDetailsModal(
                self, ctype=self.cc_type.get(), diff=float(self.cc_diff.get()),
                terr=float(self.cc_terr.get()), size=self.cc_size.get()
            )
        ).pack(side="right")

        self.cc_hint = ctk.CTkEntry(right, placeholder_text="Hint (auto-encoded to ROT13 in GPX)", height=36)
        self.cc_hint.pack(fill="x", padx=20, pady=4)

        self.cc_desc = ctk.CTkEntry(right, placeholder_text="Cache Description / Placement Notes", height=36)
        self.cc_desc.pack(fill="x", padx=20, pady=4)

        btn_row = ctk.CTkFrame(right, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=12)

        ctk.CTkButton(btn_row, text="💾 Save & Plot on Map", height=42, fg_color="#2563eb",
                      command=lambda: self.export_custom_cache(to_garmin=False)).pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.cc_push_btn = ctk.CTkButton(btn_row, text="📡 Write Directly to eTrex 32x", height=42, fg_color="#059669",
                                         state="disabled", command=lambda: self.export_custom_cache(to_garmin=True))
        self.cc_push_btn.pack(side="right", fill="x", expand=True, padx=(8, 0))

    def pull_garmin_waypoints(self):
        if not self.garmin_mounted:
            return
        gpx_files = glob.glob(os.path.join(GARMIN_MNT, "Garmin", "GPX", "*.gpx"))
        self.gps_waypoints = []
        self.wp_listbox.delete(0, tk.END)
        for gf in gpx_files:
            try:
                with open(gf, "r", encoding="utf-8", errors="ignore") as f:
                    gpx = gpxpy.parse(f)
                for wp in gpx.waypoints:
                    self.gps_waypoints.append({
                        "name": wp.name or "WP",
                        "lat": wp.latitude,
                        "lon": wp.longitude,
                        "desc": wp.description or wp.comment or ""
                    })
                    self.wp_listbox.insert(tk.END, f"{wp.name} ({wp.latitude:.4f}, {wp.longitude:.4f})")
            except Exception:
                pass
        if not self.gps_waypoints:
            messagebox.showinfo("No Waypoints", "No waypoints found in /Garmin/GPX/*.gpx on your eTrex 32x.")

    def on_gps_wp_select(self, event):
        sel = self.wp_listbox.curselection()
        if not sel:
            return
        wp = self.gps_waypoints[sel[0]]
        self.cc_code.delete(0, tk.END)
        self.cc_code.insert(0, wp["name"])
        self.cc_name.delete(0, tk.END)
        self.cc_name.insert(0, wp["desc"] or f"Cache at {wp['name']}")
        self.cc_lat.delete(0, tk.END)
        self.cc_lat.insert(0, f"{wp['lat']:.6f}")
        self.cc_lon.delete(0, tk.END)
        self.cc_lon.insert(0, f"{wp['lon']:.6f}")

    def add_custom_cache_type(self):
        new_t = self.new_type_entry.get().strip()
        if new_t and new_t not in self.cache_types:
            self.cache_types.append(new_t)
            self.save_cache_types()
            self.cc_type.configure(values=self.cache_types)
            self.cc_type.set(new_t)
            self.new_type_entry.delete(0, tk.END)
            messagebox.showinfo("Cache Type Added", f"Added '{new_t}' to your custom cache types!")

    def export_custom_cache(self, to_garmin=False):
        try:
            code = self.cc_code.get().strip() or "CUSTOM01"
            name = self.cc_name.get().strip() or code
            lat = float(self.cc_lat.get().strip())
            lon = float(self.cc_lon.get().strip())
            ctype = self.cc_type.get()
            diff = float(self.cc_diff.get())
            terr = float(self.cc_terr.get())
            size = self.cc_size.get()
            raw_hint = self.cc_hint.get().strip()
            rot13_hint = codecs.encode(raw_hint, "rot_13") if raw_hint else ""
            desc = self.cc_desc.get().strip()

            gpx_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<gpx xmlns:xsd="http://w3.org" xmlns:xsi="http://w3.org" version="1.0" creator="CachePi" xmlns="http://topografix.com">
  <wpt lat="{lat:.6f}" lon="{lon:.6f}">
    <name>{code}</name>
    <desc>{name} ({ctype}, {diff}/{terr})</desc>
    <sym>Geocache</sym>
    <type>Geocache|{ctype}</type>
    <groundspeak:cache id="999999" available="True" archived="False" xmlns:groundspeak="http://groundspeak.com">
      <groundspeak:name>{name}</groundspeak:name>
      <groundspeak:placed_by>CachePi User</groundspeak:placed_by>
      <groundspeak:type>{ctype}</groundspeak:type>
      <groundspeak:container>{size}</groundspeak:container>
      <groundspeak:difficulty>{diff}</groundspeak:difficulty>
      <groundspeak:terrain>{terr}</groundspeak:terrain>
      <groundspeak:short_description html="False">{desc}</groundspeak:short_description>
      <groundspeak:encoded_hints>{rot13_hint}</groundspeak:encoded_hints>
    </groundspeak:cache>
  </wpt>
</gpx>"""

            dest_dir = os.path.join(GARMIN_MNT, "Garmin", "GPX") if (to_garmin and self.garmin_mounted) else GPX_INBOX
            os.makedirs(dest_dir, exist_ok=True)
            out_path = os.path.join(dest_dir, f"{code}.gpx")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(gpx_xml)
            if to_garmin:
                subprocess.run(["sudo", "sync"])

            new_entry = {
                "code": code, "title": name, "lat": lat, "lon": lon,
                "sym": ctype, "diff": diff, "terr": terr, "size": size,
                "comment": desc, "hint": rot13_hint
            }
            self.loaded_caches.append(new_entry)
            self.cache_listbox.insert(tk.END, f"[{ctype[:10]}] {code} — {name}")
            self.refresh_map_markers()
            messagebox.showinfo("Cache Saved!", f"Created {code}.gpx ({ctype}) and plotted it on the Live Cache Map!")
        except Exception as e:
            messagebox.showerror("Invalid Input", f"Check your coordinates and fields:\n{e}")

    # ---------------- TAB 4: TRACKABLES (TRAVEL BUGS & GEOCOINS) ----------------
    def build_tbs_tab(self):
        container = ctk.CTkFrame(self.tab_tbs, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=10, pady=6)

        left = ctk.CTkFrame(container, fg_color="#111827", width=360)
        left.pack(side="left", fill="y", padx=(0, 12))

        ctk.CTkLabel(left, text="🪲 Add Travel Bug / Geocoin", font=("Segoe UI", 16, "bold"), text_color="#a78bfa").pack(pady=(14, 8))

        self.tb_name = ctk.CTkEntry(left, placeholder_text="TB Name (e.g. Dublin Shamrock Bug)", width=310, height=36)
        self.tb_name.pack(pady=6, padx=16)

        self.tb_ref = ctk.CTkEntry(left, placeholder_text="Public TB Ref (e.g. TB9XYZ1)", width=310, height=36)
        self.tb_ref.pack(pady=6, padx=16)

        self.tb_code = ctk.CTkEntry(left, placeholder_text="Secret 6-Digit Tracking Code (e.g. AB12CD)", width=310, height=36)
        self.tb_code.pack(pady=6, padx=16)

        self.tb_status = ctk.CTkOptionMenu(left, values=["In My Inventory", "Dropped in Cache", "Discovered", "At Home / Owned"],
                                           width=310, height=36)
        self.tb_status.pack(pady=6, padx=16)

        self.tb_location = ctk.CTkEntry(left, placeholder_text="Current Cache / Location (e.g. GC8ABCD)", width=310, height=36)
        self.tb_location.pack(pady=6, padx=16)

        self.tb_mission = ctk.CTkEntry(left, placeholder_text="Mission / Goal (e.g. Visit every county in Ireland)", width=310, height=36)
        self.tb_mission.pack(pady=6, padx=16)

        ctk.CTkButton(left, text="➕ Save Trackable", height=40, fg_color="#7c3aed", hover_color="#6d28d9",
                      command=self.add_trackable).pack(pady=14, padx=16, fill="x")

        right = ctk.CTkFrame(container, fg_color="#111827")
        right.pack(side="right", fill="both", expand=True)

        top_bar = ctk.CTkFrame(right, fg_color="transparent")
        top_bar.pack(fill="x", padx=12, pady=(12, 6))

        ctk.CTkLabel(top_bar, text="🎒 Your Trackables Log", font=("Segoe UI", 16, "bold")).pack(side="left")

        self.tb_export_btn = ctk.CTkButton(top_bar, text="📡 Export TB List to eTrex", fg_color="#059669",
                                           state="disabled", command=self.export_tbs_to_garmin)
        self.tb_export_btn.pack(side="right", padx=4)

        self.tb_listbox = tk.Listbox(right, bg="#1f2937", fg="#f3f4f6", selectbackground="#7c3aed",
                                     font=("Segoe UI", 13), borderwidth=0, highlightthickness=0, height=10)
        self.tb_listbox.pack(fill="x", padx=12, pady=6)
        self.tb_listbox.bind("<<ListboxSelect>>", self.on_tb_select)

        self.tb_detail_box = ctk.CTkTextbox(right, font=("Segoe UI", 13), fg_color="#1f2937")
        self.tb_detail_box.pack(fill="both", expand=True, padx=12, pady=6)

        action_bar = ctk.CTkFrame(right, fg_color="transparent")
        action_bar.pack(fill="x", padx=12, pady=(4, 12))

        ctk.CTkButton(action_bar, text="📦 Mark Dropped", width=130, fg_color="#2563eb",
                      command=lambda: self.update_tb_status("Dropped in Cache")).pack(side="left", padx=4)
        ctk.CTkButton(action_bar, text="🎒 Mark In Inventory", width=150, fg_color="#059669",
                      command=lambda: self.update_tb_status("In My Inventory")).pack(side="left", padx=4)
        ctk.CTkButton(action_bar, text="🗑️ Delete TB", width=110, fg_color="#dc2626",
                      command=self.delete_selected_tb).pack(side="right", padx=4)

        self.refresh_tb_list()

    def refresh_tb_list(self):
        self.tb_listbox.delete(0, tk.END)
        for tb in self.trackables:
            self.tb_listbox.insert(tk.END, f"[{tb['status']}] {tb['name']} ({tb['ref'] or tb['code']})")

    def add_trackable(self):
        name = self.tb_name.get().strip()
        code = self.tb_code.get().strip().upper()
        if not name and not code:
            messagebox.showwarning("Missing Info", "Enter at least a TB Name or Tracking Code.")
            return
        entry = {
            "name": name or f"Trackable {code}",
            "ref": self.tb_ref.get().strip().upper(),
            "code": code,
            "status": self.tb_status.get(),
            "location": self.tb_location.get().strip() or "With me",
            "mission": self.tb_mission.get().strip() or "No mission entered",
            "added_at": datetime.now().strftime("%Y-%m-%d %H:%M")
        }
        self.trackables.append(entry)
        self.save_trackables()
        self.refresh_tb_list()
        for widget in (self.tb_name, self.tb_ref, self.tb_code, self.tb_location, self.tb_mission):
            widget.delete(0, tk.END)

    def on_tb_select(self, event):
        sel = self.tb_listbox.curselection()
        if not sel:
            return
        tb = self.trackables[sel[0]]
        self.tb_detail_box.delete("1.0", tk.END)
        info = (
            f"NAME: {tb['name']}\n"
            f"PUBLIC REF: {tb['ref'] or 'N/A'}   |   SECRET TRACKING CODE: {tb['code'] or 'N/A'}\n"
            f"STATUS: {tb['status']}   |   LOCATION: {tb['location']}\n"
            f"LOGGED ON: {tb['added_at']}\n"
            f"{'-'*50}\n"
            f"MISSION:\n{tb['mission']}\n"
        )
        self.tb_detail_box.insert("1.0", info)

    def update_tb_status(self, new_status):
        sel = self.tb_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        self.trackables[idx]["status"] = new_status
        self.save_trackables()
        self.refresh_tb_list()
        self.tb_listbox.selection_set(idx)
        self.on_tb_select(None)

    def delete_selected_tb(self):
        sel = self.tb_listbox.curselection()
        if not sel:
            return
        self.trackables.pop(sel[0])
        self.save_trackables()
        self.refresh_tb_list()
        self.tb_detail_box.delete("1.0", tk.END)

    def export_tbs_to_garmin(self):
        if not self.garmin_mounted:
            return
        out_path = os.path.join(GARMIN_MNT, "Garmin", "my_trackables.txt")
        lines = ["CACHEPI TRACKABLES REFERENCE", "=" * 35, ""]
        for tb in self.trackables:
            lines.append(f"{tb['name']} ({tb['ref']}) — Code: {tb['code']}")
            lines.append(f"  Status: {tb['status']} @ {tb['location']}")
            lines.append(f"  Mission: {tb['mission']}\n")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        subprocess.run(["sudo", "sync"])
        messagebox.showinfo("Exported!", "Saved my_trackables.txt to /Garmin/ on your eTrex 32x!")

    # ---------------- TAB 5: FIELD NOTES & FIND COUNTER ----------------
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

    # ---------------- TAB 6: MAPS & SPOILER PHOTOS ----------------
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
        self.pull_wp_btn.configure(state="normal")
        self.cc_push_btn.configure(state="normal")
        self.tb_export_btn.configure(state="normal")
        self.pull_notes_btn.configure(state="normal")
        self.photo_btn.configure(state="normal")
        if self.loaded_caches:
            self.send_gpx_btn.configure(state="normal")
        self.refresh_garmin_info()

    def on_garmin_disconnected(self):
        self.status_badge.configure(text="⚪ Waiting for Garmin USB...", fg_color="#1f2937")
        self.storage_label.configure(text="Storage: --")
        self.eject_btn.configure(state="disabled")
        self.pull_wp_btn.configure(state="disabled")
        self.cc_push_btn.configure(state="disabled")
        self.tb_export_btn.configure(state="disabled")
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
