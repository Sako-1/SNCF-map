import math
import sqlite3
import threading
import customtkinter as ctk
from pathlib import Path
from tkintermapview.offline_loading import OfflineLoader
from tkintermapview.utility_functions import decimal_to_osm
from src.paths import MAP_CACHE_PATH, TILE_SERVER, FRANCE_NW, FRANCE_SE, CONFIG_PATH
from src.config import Config

ZOOM_LEVELS = [
    (0,  8,  "~3 MB",    "Vue nationale + régions"),
    (0, 10,  "~20 MB",   "+ villes repérables"),
    (0, 12,  "~280 MB",  "+ quartiers visibles  [recommandé]"),
    (0, 14,  "~4.5 GB",  "+ rues lisibles"),
]

def _count_tiles(zoom_a, zoom_b):
    total = 0
    for z in range(zoom_a, zoom_b + 1):
        ul = decimal_to_osm(*FRANCE_NW, z)
        lr = decimal_to_osm(*FRANCE_SE, z)
        w = math.ceil(lr[0]) - math.floor(ul[0]) + 1
        h = math.ceil(lr[1]) - math.floor(ul[1]) + 1
        total += w * h
    return max(total, 1)

def needs_setup() -> bool:
    return not Config().is_configured()

class SetupWizard:
    def __init__(self):
        self.root = ctk.CTk()
        self.root.title("transit-ai — Configuration")
        self.root.geometry("480x560")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._completed = False
        self._zoom_choice = ctk.IntVar(value=2)  # default: zoom 0-12
        self._build()

    def _build(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # ── Header ──────────────────────────────────────────────
        hdr = ctk.CTkFrame(self.root, height=56, corner_radius=0, fg_color="#1a3a5c")
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        ctk.CTkLabel(hdr, text="transit-ai",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(side="left", padx=16, pady=12)
        ctk.CTkLabel(hdr, text="Configuration initiale",
                     font=ctk.CTkFont(size=12), text_color="#aaaaaa").pack(side="left")

        # ── Scrollable body ──────────────────────────────────────
        self.body = ctk.CTkScrollableFrame(self.root)
        self.body.pack(fill="both", expand=True, padx=0, pady=0)

        # API key
        self._section("Clé API SNCF  *")
        self.key_entry = self._entry(Config().sncf_api_key,
                                     placeholder="c0a1f8e9-62c6-...")
        ctk.CTkLabel(self.body, text="Obtenez votre clé sur https://numerique.sncf.com/startup/api",
                     font=ctk.CTkFont(size=11), text_color="#777777",
                     wraplength=420, justify="left").pack(anchor="w", padx=20, pady=(0, 4))

        # Home address
        self._section("Adresse domicile  (optionnel)")
        self.addr_entry = self._entry(Config().home_address,
                                      placeholder="12 rue de la Gare, Toulouse")

        # Tile prefetch
        self._section("Préchargement des tuiles — France")
        ctk.CTkLabel(self.body,
                     text="Télécharge les tuiles CartoDB une seule fois.\n"
                          "Sans ça, les tuiles se chargent à la demande (cases blanches temporaires).",
                     font=ctk.CTkFont(size=12), text_color="#aaaaaa",
                     wraplength=420, justify="left").pack(anchor="w", padx=20, pady=(0, 8))

        ctk.CTkRadioButton(self.body, text="Passer — charger à la demande",
                           variable=self._zoom_choice, value=-1).pack(anchor="w", padx=24, pady=2)
        for i, (za, zb, size, desc) in enumerate(ZOOM_LEVELS):
            label = f"Zoom {za}–{zb}  •  {size}  •  {desc}"
            ctk.CTkRadioButton(self.body, text=label,
                               variable=self._zoom_choice, value=i).pack(anchor="w", padx=24, pady=2)

        # ── Bottom bar ───────────────────────────────────────────
        bar = ctk.CTkFrame(self.root, height=60, corner_radius=0)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)
        self.start_btn = ctk.CTkButton(bar, text="Continuer →", width=140,
                                        font=ctk.CTkFont(size=13, weight="bold"),
                                        command=self._on_continue)
        self.start_btn.pack(side="right", padx=16, pady=12)

    def _section(self, title):
        ctk.CTkLabel(self.body, text=title,
                     font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=20, pady=(16, 4))

    def _entry(self, value="", placeholder="") -> ctk.CTkEntry:
        e = ctk.CTkEntry(self.body, height=36, placeholder_text=placeholder)
        e.pack(fill="x", padx=20, pady=(0, 4))
        if value:
            e.insert(0, value)
        return e

    def _on_continue(self):
        api_key = self.key_entry.get().strip()
        if not api_key:
            self.key_entry.configure(border_color="red")
            return
        # Save config
        cfg = Config()
        cfg.sncf_api_key = api_key
        cfg.home_address = self.addr_entry.get().strip()
        cfg.save()

        choice = self._zoom_choice.get()
        if choice == -1:
            self._completed = True
            self.root.destroy()
            return

        zoom_a, zoom_b, size, _ = ZOOM_LEVELS[choice]
        self._show_download_screen(zoom_a, zoom_b, size)

    def _show_download_screen(self, zoom_a, zoom_b, size):
        for w in self.root.winfo_children():
            w.destroy()

        MAP_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)

        frame = ctk.CTkFrame(self.root, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=30, pady=30)

        ctk.CTkLabel(frame, text="Téléchargement des tuiles",
                     font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(0, 4))
        ctk.CTkLabel(frame, text=f"France complète — zoom {zoom_a}–{zoom_b} ({size})",
                     font=ctk.CTkFont(size=12), text_color="#aaaaaa").pack(pady=(0, 24))

        self.dl_zoom_label = ctk.CTkLabel(frame, text="Préparation...",
                                           font=ctk.CTkFont(size=13))
        self.dl_zoom_label.pack(pady=(0, 8))

        self.dl_bar = ctk.CTkProgressBar(frame, width=380, height=20)
        self.dl_bar.set(0)
        self.dl_bar.pack(pady=(0, 8))

        self.dl_count_label = ctk.CTkLabel(frame, text="",
                                            font=ctk.CTkFont(size=11), text_color="#aaaaaa")
        self.dl_count_label.pack()

        total_zooms = zoom_b - zoom_a + 1
        self._zoom_range = list(range(zoom_a, zoom_b + 1))
        self._total_zooms = total_zooms
        self._done_zooms = 0
        self._total_tiles_expected = _count_tiles(zoom_a, zoom_b)
        self._total_tiles_done = 0

        self._run_next_zoom(zoom_b)

    def _run_next_zoom(self, zoom_max):
        if not self._zoom_range:
            self._on_download_done()
            return
        zoom = self._zoom_range.pop(0)
        expected = _count_tiles(zoom, zoom)
        self.dl_zoom_label.configure(
            text=f"Zoom {zoom} / {zoom_max}  •  ~{expected:,} tuiles"
        )
        threading.Thread(
            target=self._download_zoom,
            args=(zoom, expected, zoom_max),
            daemon=True
        ).start()

    def _download_zoom(self, zoom, expected, zoom_max):
        loader = OfflineLoader(
            path=str(MAP_CACHE_PATH),
            tile_server=TILE_SERVER,
            max_zoom=19
        )
        loader.save_offline_tiles(FRANCE_NW, FRANCE_SE, zoom, zoom)
        self._done_zooms += 1
        self._total_tiles_done += expected
        pct = self._total_tiles_done / self._total_tiles_expected
        self.root.after(0, lambda p=pct, e=expected: self._update_progress(p, e))
        self.root.after(0, lambda: self._run_next_zoom(zoom_max))

    def _update_progress(self, pct, tiles_this_zoom):
        self.dl_bar.set(min(pct, 1.0))
        self.dl_count_label.configure(
            text=f"{self._done_zooms} / {self._total_zooms} niveaux  —  "
                 f"~{self._total_tiles_done:,} tuiles téléchargées"
        )

    def _on_download_done(self):
        for w in self.root.winfo_children():
            w.destroy()
        frame = ctk.CTkFrame(self.root, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=30, pady=60)
        ctk.CTkLabel(frame, text="Tout est prêt !",
                     font=ctk.CTkFont(size=22, weight="bold")).pack(pady=(0, 12))
        ctk.CTkLabel(frame,
                     text="La carte est disponible hors-ligne.\n"
                          "transit-ai va maintenant se lancer.",
                     font=ctk.CTkFont(size=13), text_color="#aaaaaa",
                     justify="center").pack(pady=(0, 30))
        ctk.CTkButton(frame, text="Lancer l'app →", width=160,
                      font=ctk.CTkFont(size=14, weight="bold"),
                      command=self._finish).pack()

    def _finish(self):
        self._completed = True
        self.root.destroy()

    def _on_close(self):
        self.root.destroy()

    def run(self) -> bool:
        self.root.mainloop()
        return self._completed
