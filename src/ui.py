import math
import customtkinter as ctk
import tkintermapview
from threading import Thread
from pathlib import Path
from src.config import Config
from src.llm import LLMEngine
from src.tools import ToolRouter, ContextResult
from src.paths import MAP_CACHE_PATH, TILE_SERVER, CONFIG_PATH

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


MARKER_COLORS = {
    "green":  ("#00aa00", "#90ee90"),
    "red":    ("#cc0000", "#ff9999"),
    "blue":   ("#0055cc", "#99bbff"),
}

class TransitApp:
    def __init__(self):
        self.config = Config(CONFIG_PATH)
        self.llm = LLMEngine()
        self.tools = ToolRouter(self.config)
        self.history: list = []
        self._station_markers: list = []
        self._build_ui()

    def _build_ui(self):
        self.root = ctk.CTk()
        self.root.title("transit-ai")
        self.root.geometry("1100x700")
        self.root.minsize(800, 500)

        # Top bar
        top = ctk.CTkFrame(self.root, height=42, corner_radius=0)
        top.pack(fill="x", side="top")
        top.pack_propagate(False)
        ctk.CTkLabel(top, text="transit-ai",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(side="left", padx=14, pady=8)
        ctk.CTkButton(top, text="Parametres", width=100,
                      command=self._open_settings).pack(side="right", padx=10, pady=7)

        # Bottom bar
        bottom = ctk.CTkFrame(self.root, corner_radius=0)
        bottom.pack(fill="x", side="bottom", padx=10, pady=(0, 8))
        self.status_var = ctk.StringVar(value="Chargement du modele...")
        ctk.CTkLabel(bottom, textvariable=self.status_var,
                     font=ctk.CTkFont(size=11), text_color="gray").pack(anchor="w", padx=4, pady=(4, 2))
        input_row = ctk.CTkFrame(bottom, fg_color="transparent")
        input_row.pack(fill="x")
        self.input_field = ctk.CTkEntry(input_row,
                                         placeholder_text="Posez votre question en langage naturel...",
                                         height=38)
        self.input_field.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.input_field.bind("<Return>", lambda e: self._send())
        self.send_btn = ctk.CTkButton(input_row, text="Envoyer", width=90, command=self._send)
        self.send_btn.pack(side="right")

        # Main content: chat left, map right
        content = ctk.CTkFrame(self.root, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=0, pady=0)

        chat_outer = ctk.CTkFrame(content, width=360)
        chat_outer.pack(side="left", fill="both", padx=(8, 4), pady=4)
        chat_outer.pack_propagate(False)
        self.chat_frame = ctk.CTkScrollableFrame(chat_outer)
        self.chat_frame.pack(fill="both", expand=True)

        map_outer = ctk.CTkFrame(content)
        map_outer.pack(side="right", fill="both", expand=True, padx=(4, 8), pady=4)

        MAP_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.map_widget = tkintermapview.TkinterMapView(
            map_outer,
            corner_radius=8,
            database_path=str(MAP_CACHE_PATH),
            max_zoom=19,
        )
        self.map_widget.set_tile_server(TILE_SERVER, max_zoom=19)
        self.map_widget.pack(fill="both", expand=True)
        self.map_widget.set_position(46.603354, 1.888334)
        self.map_widget.set_zoom(6)
        # Fast scroll zoom: 2 levels per tick instead of 1
        self.map_widget.canvas.bind("<MouseWheel>", self._map_scroll_zoom, add=True)
        self.map_widget.canvas.bind("<Button-4>", self._map_scroll_zoom, add=True)
        self.map_widget.canvas.bind("<Button-5>", self._map_scroll_zoom, add=True)

        if not self.config.is_configured():
            self.root.after(300, self._open_settings)
        else:
            Thread(target=self._load_all, daemon=True).start()

    def _map_scroll_zoom(self, event):
        if hasattr(event, 'delta'):
            delta = 2 if event.delta > 0 else -2
        else:
            delta = 2 if event.num == 4 else -2

        old_zoom = self.map_widget.zoom
        new_zoom = max(0, min(19, old_zoom + delta))
        if new_zoom == old_zoom:
            return

        W = self.map_widget.canvas.winfo_width()
        H = self.map_widget.canvas.winfo_height()
        if W == 0 or H == 0:
            self.map_widget.set_zoom(new_zoom)
            return

        # lat/lon under the cursor using tkintermapview's own conversion
        cursor_lat, cursor_lon = self.map_widget.convert_canvas_coords_to_decimal_coords(
            event.x, event.y
        )

        # Offset from cursor to canvas center, in tiles at new zoom
        tile_size = 256
        n = 2 ** new_zoom
        dx_px = event.x - W / 2
        dy_px = event.y - H / 2

        cx = (cursor_lon + 180) / 360 * n
        lat_rad = math.radians(cursor_lat)
        cy = (1 - math.log(math.tan(lat_rad) + 1 / math.cos(lat_rad)) / math.pi) / 2 * n

        new_lon = (cx - dx_px / tile_size) / n * 360 - 180
        new_lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (cy - dy_px / tile_size) / n))))

        self.map_widget.set_zoom(new_zoom)
        self.map_widget.set_position(new_lat, new_lon)

    def _load_all(self):
        self.tools.ensure_gtfs(on_progress=lambda m: self.status_var.set(m))
        self.llm.load(on_progress=lambda m: self.status_var.set(m))
        self.status_var.set("Pret — posez une question")
        if self.config.home_address:
            Thread(target=self._show_nearby_stations, daemon=True).start()

    def _show_nearby_stations(self):
        try:
            coords = self.tools.geocode_home()
            if not coords:
                return
            lat, lon = coords
            self.root.after(0, lambda: self.map_widget.set_position(lat, lon))
            self.root.after(0, lambda: self.map_widget.set_zoom(11))
            if not self.tools.sncf:
                return
            stops = self.tools.sncf.get_nearby_stop_areas(lat, lon, count=15)
            for s in stops:
                self.root.after(0, lambda stop=s: self._add_station_marker(stop.lat, stop.lon, stop.name, "blue"))
        except Exception:
            pass

    def _add_station_marker(self, lat, lon, name, color):
        outside, circle = MARKER_COLORS.get(color, MARKER_COLORS["blue"])
        m = self.map_widget.set_marker(lat, lon, text=name,
                                        marker_color_outside=outside,
                                        marker_color_circle=circle)
        self._station_markers.append(m)

    def _send(self):
        msg = self.input_field.get().strip()
        if not msg or not self.llm.loaded:
            return
        self.input_field.delete(0, "end")
        self._add_bubble(msg, role="user")
        self.send_btn.configure(state="disabled")
        Thread(target=self._generate, args=(msg,), daemon=True).start()

    def _generate(self, msg: str):
        result = self.tools.build_context(msg)
        context = result.text
        label = self._add_bubble("", role="assistant")
        tokens = []

        def on_token(tok):
            tokens.append(tok)
            label.configure(text="".join(tokens))

        llm_result = self.llm.generate_stream(msg, context, self.history, on_token=on_token)
        self.history.append({"role": "user", "content": msg})
        self.history.append({"role": "assistant", "content": llm_result})

        if result.markers:
            self.root.after(0, lambda r=result: self._update_map(r))

        self.root.after(0, lambda: self.send_btn.configure(state="normal"))

    def _update_map(self, result: ContextResult):
        # Clear previous itinerary markers (keep station markers)
        self.map_widget.delete_all_marker()
        self._station_markers.clear()

        for m in result.markers:
            self._add_station_marker(m.lat, m.lon, m.name, m.color)

        if result.center:
            self.map_widget.set_position(*result.center)
        elif result.markers:
            self.map_widget.set_position(result.markers[0].lat, result.markers[0].lon)

        if result.zoom:
            self.map_widget.set_zoom(result.zoom)

    def _add_bubble(self, text: str, role: str) -> ctk.CTkLabel:
        color = "#1a4a7a" if role == "user" else "#2b2b2b"
        anchor = "e" if role == "user" else "w"
        frame = ctk.CTkFrame(self.chat_frame, fg_color=color, corner_radius=10)
        frame.pack(anchor=anchor, pady=4, padx=8, fill="x")
        label = ctk.CTkLabel(frame, text=text, wraplength=310,
                              justify="left", font=ctk.CTkFont(size=13))
        label.pack(padx=10, pady=6)
        self.chat_frame._parent_canvas.yview_moveto(1.0)
        return label

    def _open_settings(self):
        win = ctk.CTkToplevel(self.root)
        win.title("Parametres")
        win.geometry("460x240")
        win.grab_set()

        def labeled_entry(label: str, value: str = "") -> ctk.CTkEntry:
            ctk.CTkLabel(win, text=label, anchor="w").pack(fill="x", padx=20, pady=(10, 2))
            e = ctk.CTkEntry(win, height=34)
            e.insert(0, value)
            e.pack(fill="x", padx=20)
            return e

        key_e  = labeled_entry("Cle API SNCF  *", self.config.sncf_api_key)
        addr_e = labeled_entry("Adresse domicile  (optionnel — pour gares proches)",
                               self.config.home_address)

        def save():
            self.config.sncf_api_key = key_e.get().strip()
            self.config.home_address  = addr_e.get().strip()
            self.config.save()
            self.tools = ToolRouter(self.config)
            win.destroy()
            if not self.llm.loaded:
                Thread(target=self._load_all, daemon=True).start()
            elif self.config.home_address:
                Thread(target=self._show_nearby_stations, daemon=True).start()

        ctk.CTkButton(win, text="Enregistrer", command=save).pack(pady=16)

    def run(self):
        self.root.mainloop()
