"""
Fantasy World Builder – Hexmap-Editor für Pen-and-Paper
======================================================

Installation:
    pip install pillow

Start:
    python fantasy_world_builder.py

Enthalten:
- Kartengröße frei einstellen
- Sechs Biome mit gezeichneten Landschaftsdetails
- Zoomen und Verschieben der Karte
- Biome und Kartenelemente auf Hexfelder malen
- Berge, Flüsse, Straßen, Burgen und Dörfer
- Zufallsgenerator mit einstellbarer Biome-Verteilung
- Hex-Raster, Koordinaten und Hexgröße ein-/ausblenden bzw. ändern
- Projekte als JSON speichern und laden
- Hochauflösender PNG-Export
- PNG- und Szenen-JSON-Export für Foundry VTT
"""

import json
import math
import random
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox, colorchooser

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageTk


BIOMES = {
    "Wald": "#4D8A45",
    "Wasser": "#397FAE",
    "Eis": "#DCEEF0",
    "Wüste": "#D8B66A",
    "Dschungel": "#276B45",
    "Stadt": "#858585",
    "Sumpf": "#064B06",
    "Wiese": "#A4CE56",
}
TERRAIN_BACKGROUNDS = {
    "Wald": "grassBright2.png",
    "Wasser": "wasser1.png",
    "Eis": "snow1.png",
    "Wüste": "desert2.png",
    "Dschungel": "grass1.png",
    "Stadt": "city1.png",
    "Sumpf": "swamp2.png",
    "Wiese": "grassBright3.png",
}
FEATURES = ["Keins", "Berge", "Fluss", "Straße", "Burg", "Dorf"]
FEATURE_COLORS = {
    "Berge": "#77736B", "Fluss": "#55BCEB", "Straße": "#B99A69",
    "Burg": "#E4E0D5", "Dorf": "#A84F35",
}
BG = "#E8E5DC"
GRID = "#5B5C5C"
SAVE_VERSION = 1


def hex_points(cx, cy, radius):
    return [
        (cx + radius * math.cos(math.radians(60 * i - 30)),
         cy + radius * math.sin(math.radians(60 * i - 30)))
        for i in range(6)
    ]


def axial_to_pixel(q, r, radius):
    """Pointy-top Hexfelder in rechteckiger Odd-R-Anordnung."""
    return (radius * math.sqrt(3) * (q + 0.5 * (r % 2)),
            radius * 1.5 * r)


def hex_neighbors(q, r):
    """Nachbarn für die versetzt angeordneten, rechteckigen Hex-Reihen."""
    if r % 2 == 0:
        offsets = [(-1, 0), (1, 0), (-1, -1), (0, -1), (-1, 1), (0, 1)]
    else:
        offsets = [(-1, 0), (1, 0), (0, -1), (1, -1), (0, 1), (1, 1)]
    return [(q + dq, r + dr) for dq, dr in offsets]


def curved_path(x1, y1, x2, y2, seed, bend=0.075, steps=14):
    """Deterministische, leicht geschwungene quadratische Bézier-Kurve."""
    dx, dy = x2 - x1, y2 - y1
    distance = math.hypot(dx, dy)
    if distance == 0:
        return [(x1, y1), (x2, y2)]
    rng = random.Random(seed)
    # Senkrechter Versatz der Kontrollposition erzeugt eine kleine Kurve.
    offset = rng.uniform(-bend, bend) * distance
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    cx = mx - (dy / distance) * offset
    cy = my + (dx / distance) * offset
    points = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x = u*u*x1 + 2*u*t*cx + t*t*x2
        y = u*u*y1 + 2*u*t*cy + t*t*y2
        points.append((x, y))
    return points


def edge_seed(q, r, nq, nr, feature):
    """Stabiler Seed für dieselbe gemeinsame Kante in Anzeige und PNG."""
    a, b = sorted(((q, r), (nq, nr)))
    return (a[0] * 73856093 + a[1] * 19349663
            + b[0] * 83492791 + b[1] * 297121507
            + (1 if feature == "Fluss" else 2) * 104729)


def edge_index_for_neighbor(q, r, nq, nr):
    """Kantenindex 0..5 anhand der Richtung zum Nachbarhex (im Uhrzeigersinn)."""
    dx, dy = axial_to_pixel(nq, nr, 1)
    cx, cy = axial_to_pixel(q, r, 1)
    angle = math.atan2(dy-cy, dx-cx)
    return int(round(angle / (math.pi / 3))) % 6


def edge_midpoint(cx, cy, radius, edge):
    """Mitte der Hexkante; Hexecken liegen bei -30°, 30° usw."""
    angle = math.radians(edge * 60)
    return (cx + radius * math.cos(angle), cy + radius * math.sin(angle))


def route_segment(cx, cy, ex, ey, seed, bend=0.045, steps=12):
    """Kurviges Teilstück vom Hexzentrum zur Kante mit weichem Abgang am Zentrum."""
    dx, dy = ex-cx, ey-cy
    dist = math.hypot(dx, dy) or 1
    rng = random.Random(seed)
    offset = rng.uniform(-bend, bend) * dist
    # Kontrollpunkt liegt nahe der Mitte und erzeugt einen sanften statt spitzen Abgang.
    mx, my = (cx+ex)/2, (cy+ey)/2
    ctrl = (mx - dy/dist*offset, my + dx/dist*offset)
    pts = []
    for i in range(steps+1):
        t = i/steps
        u = 1-t
        pts.append((u*u*cx+2*u*t*ctrl[0]+t*t*ex,
                    u*u*cy+2*u*t*ctrl[1]+t*t*ey))
    return pts


def load_font(size, bold=False):
    candidates = (
        ["DejaVuSans-Bold.ttf", "arialbd.ttf"] if bold
        else ["DejaVuSans.ttf", "arial.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


class FantasyWorldBuilder:
    def __init__(self, root):
        self.root = root
        root.title("Fantasy World Builder – Hexmap-Editor")
        root.geometry("1400x900")
        root.minsize(980, 650)

        self.cols, self.rows = 18, 12
        self.hex_size = 27
        self.zoom = 1.0
        self.offset_x = 30
        self.offset_y = 30
        self.show_grid = True
        self.half_grid_opacity = False
        self.show_coords = False
        self.current_tool = tk.StringVar(value="Wald")
        self.tool_type = tk.StringVar(value="biome")
        self.cells = {}
        self._terrain_photo_cache = {}
        self._terrain_source_cache = {}
        self._terrain_sampling_cache = {}
        self._terrain_render_radius = None
        self.drag_last = None
        self.pan_start = None
        self.project_path = None

        self._build_ui()
        self.new_map()

    def _build_ui(self):
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(1, weight=1)

        side = ttk.Frame(self.root, padding=10, width=270)
        side.grid(row=0, column=0, sticky="ns")
        side.grid_propagate(False)

        ttk.Label(side, text="Fantasy World Builder",
                  font=("TkDefaultFont", 15, "bold")).pack(anchor="w", pady=(0, 10))

        # Kartengröße
        ttk.Label(side, text="Kartengröße", font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
        size_box = ttk.Frame(side)
        size_box.pack(fill="x", pady=5)
        self.cols_var = tk.IntVar(value=self.cols)
        self.rows_var = tk.IntVar(value=self.rows)
        ttk.Label(size_box, text="Breite").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(size_box, from_=2, to=100, width=6,
                    textvariable=self.cols_var).grid(row=0, column=1, padx=4)
        ttk.Label(size_box, text="Höhe").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Spinbox(size_box, from_=2, to=100, width=6,
                    textvariable=self.rows_var).grid(row=1, column=1, padx=4, pady=3)
        ttk.Button(size_box, text="Neu", command=self.new_map).grid(
            row=0, column=2, rowspan=2, padx=5, sticky="ns")

        ttk.Separator(side).pack(fill="x", pady=8)

        # Werkzeuge
        ttk.Label(side, text="Werkzeug", font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
        tool_box = ttk.Frame(side)
        tool_box.pack(fill="x", pady=4)
        ttk.Radiobutton(tool_box, text="Biome", value="biome",
                        variable=self.tool_type, command=self.update_tool_options).pack(side="left")
        ttk.Radiobutton(tool_box, text="Elemente", value="feature",
                        variable=self.tool_type, command=self.update_tool_options).pack(side="left")

        self.options_frame = ttk.Frame(side)
        self.options_frame.pack(fill="x", pady=3)
        self.update_tool_options()

        ttk.Separator(side).pack(fill="x", pady=8)

        # Kartenansicht
        ttk.Label(side, text="Darstellung", font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
        self.hex_var = tk.IntVar(value=self.hex_size)
        ttk.Label(side, text="Hexgröße").pack(anchor="w")
        ttk.Scale(side, from_=16, to=48, variable=self.hex_var,
                  command=self.change_hex_size).pack(fill="x")
        self.grid_var = tk.BooleanVar(value=True)
        self.grid_opacity_var = tk.BooleanVar(value=False)
        self.coords_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(side, text="Hex-Grenzen anzeigen", variable=self.grid_var,
                        command=self.toggle_grid).pack(anchor="w")
        ttk.Checkbutton(side, text="Hex-Raster 50% Deckkraft",
                        variable=self.grid_opacity_var,
                        command=self.toggle_grid_opacity).pack(anchor="w")
        ttk.Checkbutton(side, text="Koordinaten anzeigen", variable=self.coords_var,
                        command=self.toggle_coords).pack(anchor="w")

        zoom_row = ttk.Frame(side)
        zoom_row.pack(fill="x", pady=5)
        ttk.Button(zoom_row, text="−", width=4, command=lambda: self.zoom_by(0.85)).pack(side="left")
        ttk.Button(zoom_row, text="100 %", command=self.reset_zoom).pack(side="left", padx=5)
        ttk.Button(zoom_row, text="+", width=4, command=lambda: self.zoom_by(1.18)).pack(side="left")

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(side, text="Weltgenerator", font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
        ttk.Label(side, text="Wald / Wasser / Wüste usw.").pack(anchor="w")
        self.randomness = tk.IntVar(value=55)
        ttk.Label(side, text="Biom-Mischung").pack(anchor="w")
        ttk.Scale(side, from_=0, to=100, variable=self.randomness).pack(fill="x")
        ttk.Button(side, text="Zufällige Welt erzeugen",
                   command=self.generate_world).pack(fill="x", pady=4)

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(side, text="Projekt & Export",
                  font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
        ttk.Button(side, text="Projekt speichern (JSON)",
                   command=self.save_project).pack(fill="x", pady=2)
        ttk.Button(side, text="Projekt laden (JSON)",
                   command=self.load_project).pack(fill="x", pady=2)
        ttk.Button(side, text="Als PNG exportieren",
                   command=self.export_png).pack(fill="x", pady=2)
        ttk.Button(side, text="Für Foundry VTT exportieren",
                   command=self.export_foundry).pack(fill="x", pady=2)
        ttk.Button(side, text="Karte leeren",
                   command=self.clear_map).pack(fill="x", pady=2)

        ttk.Label(side, text="Malen: linke Maustaste\nVerschieben: mittlere Maustaste oder Leertaste + Ziehen\nMausrad: Zoom",
                  justify="left", wraplength=240).pack(anchor="w", pady=(12, 0))

        # Canvas und Scrollbars
        area = ttk.Frame(self.root, padding=6)
        area.grid(row=0, column=1, sticky="nsew")
        area.rowconfigure(0, weight=1)
        area.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(area, bg=BG, highlightthickness=1,
                                highlightbackground="#999")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        sx = ttk.Scrollbar(area, orient="horizontal", command=self.canvas.xview)
        sy = ttk.Scrollbar(area, orient="vertical", command=self.canvas.yview)
        sx.grid(row=1, column=0, sticky="ew")
        sy.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(xscrollcommand=sx.set, yscrollcommand=sy.set)

        self.canvas.bind("<Button-1>", self.paint_event)
        self.canvas.bind("<B1-Motion>", self.paint_event)
        self.canvas.bind("<Button-2>", self.pan_begin)
        self.canvas.bind("<B2-Motion>", self.pan_move)
        self.canvas.bind("<MouseWheel>", self.mouse_zoom)
        self.canvas.bind("<Button-4>", lambda e: self.zoom_at(e, 1.12))
        self.canvas.bind("<Button-5>", lambda e: self.zoom_at(e, 0.89))
        self.canvas.bind("<space>", self.pan_begin)
        self.canvas.bind("<KeyPress-space>", self.pan_begin)
        self.canvas.bind("<KeyRelease-space>", lambda e: setattr(self, "pan_start", None))
        self.canvas.focus_set()

    def update_tool_options(self):
        for child in self.options_frame.winfo_children():
            child.destroy()
        if self.tool_type.get() == "biome":
            for name, color in BIOMES.items():
                line = ttk.Frame(self.options_frame)
                line.pack(fill="x", pady=1)
                sw = tk.Canvas(line, width=17, height=17, highlightthickness=0)
                sw.create_rectangle(1, 1, 16, 16, fill=color, outline=GRID)
                sw.pack(side="left", padx=(0, 6))
                ttk.Radiobutton(line, text=name, value=name,
                                variable=self.current_tool).pack(side="left")
        else:
            for name in FEATURES:
                ttk.Radiobutton(self.options_frame, text=name,
                                value=name, variable=self.current_tool).pack(anchor="w")

    def new_map(self):
        try:
            cols, rows = int(self.cols_var.get()), int(self.rows_var.get())
            if not (2 <= cols <= 100 and 2 <= rows <= 100):
                raise ValueError
        except (ValueError, tk.TclError):
            messagebox.showerror("Ungültige Größe", "Breite und Höhe müssen zwischen 2 und 100 liegen.")
            return
        if self.cells and not messagebox.askyesno("Neue Karte", "Die aktuelle Karte wird ersetzt. Fortfahren?"):
            return
        self.cols, self.rows = cols, rows
        self.cells = {(q, r): {"biome": "Wasser", "feature": "Keins"}
                      for r in range(rows) for q in range(cols)}
        self.project_path = None
        self.draw_map()

    def clear_map(self):
        if not messagebox.askyesno("Karte leeren", "Alle Biome und Elemente entfernen?"):
            return
        for data in self.cells.values():
            data.update(biome="Wasser", feature="Keins")
        self.draw_map()

    def change_hex_size(self, value):
        self.hex_size = int(float(value))
        self.draw_map()

    def toggle_grid(self):
        self.show_grid = self.grid_var.get()
        self.draw_map()

    def toggle_grid_opacity(self):
        self.half_grid_opacity = self.grid_opacity_var.get()
        self.draw_map()

    def toggle_coords(self):
        self.show_coords = self.coords_var.get()
        self.draw_map()

    def zoom_by(self, factor):
        self.zoom = max(0.35, min(2.5, self.zoom * factor))
        self.draw_map()

    def reset_zoom(self):
        self.zoom = 1.0
        self.draw_map()

    def zoom_at(self, event, factor):
        old = self.zoom
        self.zoom = max(0.35, min(2.5, old * factor))
        if self.zoom != old:
            self.draw_map()

    def mouse_zoom(self, event):
        self.zoom_at(event, 1.12 if event.delta > 0 else 0.89)

    def pan_begin(self, event):
        self.canvas.scan_mark(event.x, event.y)

    def pan_move(self, event):
        self.canvas.scan_dragto(event.x, event.y, gain=1)

    def cell_center(self, q, r):
        radius = self.hex_size * self.zoom
        x, y = axial_to_pixel(q, r, radius)
        margin = radius + 24
        return x + margin + self.offset_x, y + margin + self.offset_y

    def get_route_edges(self, data, feature):
        """Liest neue Kantenlisten und migriert alte Fluss-/Straßenfelder."""
        routes = data.get("routes")
        if isinstance(routes, dict):
            return set(routes.get(feature, []))
        if data.get("feature") == feature:
            # Alte Projekte hatten ein ganzes Hex als Fluss/Straße markiert.
            return set(range(6))
        return set()

    def draw_route_stroke(self, points, feature, radius):
        flat = [v for point in points for v in point]
        if feature == "Fluss":
            outer, inner = "#147BAF", "#8EDAF4"
            ow, iw = max(4, int(radius*.19)), max(2, int(radius*.075))
        else:
            outer, inner = "#6F5335", "#D6BD8D"
            ow, iw = max(5, int(radius*.22)), max(2, int(radius*.11))
        for color, width in ((outer, ow), (inner, iw)):
            self.canvas.create_line(*flat, fill=color, width=width,
                                    smooth=True, splinesteps=20,
                                    capstyle=tk.ROUND, joinstyle=tk.ROUND)

    def draw_map(self):
        self.canvas.delete("all")
        radius = self.hex_size * self.zoom
        if radius != self._terrain_render_radius:
            self._terrain_photo_cache.clear()
            self._terrain_sampling_cache.clear()
            self._terrain_render_radius = radius
        line_width = max(1, self.zoom)
        max_x = max_y = 0

        # Erst alle Geländegrundflächen zeichnen, damit Verbindungen nicht
        # von später gezeichneten Hexfeldern übermalt werden.
        for (q, r), data in self.cells.items():
            cx, cy = self.cell_center(q, r)
            grid_alpha = 128 if self.show_grid and self.half_grid_opacity else None
            self.draw_terrain_hex(cx, cy, radius, data["biome"], q, r,
                                  grid_alpha=grid_alpha, grid_width=line_width)
            max_x = max(max_x, cx + radius + 10)
            max_y = max(max_y, cy + radius + 10)

        # Jedes Hex besitzt sechs getrennte Fluss-/Straßenarme.
        # Über eine Kante wird nur verbunden, wenn beide Hexe dort ein
        # passendes Teilstück besitzen.
        for (q, r), data in self.cells.items():
            cx, cy = self.cell_center(q, r)
            for feature in ("Fluss", "Straße"):
                for edge in self.get_route_edges(data, feature):
                    ex, ey = edge_midpoint(cx, cy, radius, edge)
                    # Nur ein kleines Stück bis zur Kante zeichnen; der Nachbar
                    # zeichnet sein Gegenstück nur bei passender Gegenkante.
                    points = route_segment(cx, cy, ex, ey,
                                           edge_seed(q, r, q+edge+1, r-edge, feature))
                    self.draw_route_stroke(points, feature, radius)

        # Übrige Symbole, Raster und Koordinaten zuletzt zeichnen.
        for (q, r), data in self.cells.items():
            cx, cy = self.cell_center(q, r)
            feature = data["feature"]
            if feature not in ("Keins", "Fluss", "Straße"):
                self.draw_feature(cx, cy, radius, feature)

            pts = hex_points(cx, cy, radius)
            if self.show_grid and not self.half_grid_opacity:
                self.canvas.create_polygon(pts, fill="", outline=GRID, width=line_width)
            if self.show_coords and radius >= 12:
                self.canvas.create_text(cx, cy + radius * 0.63,
                                        text=f"{q},{r}", fill="#1C2428",
                                        font=("TkDefaultFont", max(6, int(7 * self.zoom))))

        self.canvas.configure(scrollregion=(0, 0, max_x + 20, max_y + 20))

    def draw_connected_feature(self, q, r, nq, nr, feature, radius):
        """Zeichnet eine leicht kurvige, an beiden Enden abgerundete Verbindung."""
        x1, y1 = self.cell_center(q, r)
        x2, y2 = self.cell_center(nq, nr)
        points = curved_path(x1, y1, x2, y2,
                             edge_seed(q, r, nq, nr, feature))
        flat = [coordinate for point in points for coordinate in point]

        if feature == "Fluss":
            outer, inner = "#147BAF", "#8EDAF4"
            outer_width = max(4, int(radius * .19))
            inner_width = max(2, int(radius * .075))
        else:
            outer, inner = "#6F5335", "#D6BD8D"
            outer_width = max(5, int(radius * .22))
            inner_width = max(2, int(radius * .11))

        self.canvas.create_line(*flat, fill=outer, width=outer_width,
                                smooth=True, splinesteps=20,
                                capstyle=tk.ROUND, joinstyle=tk.ROUND)
        self.canvas.create_line(*flat, fill=inner, width=inner_width,
                                smooth=True, splinesteps=20,
                                capstyle=tk.ROUND, joinstyle=tk.ROUND)

    def _terrain_hex_image(self, biome, radius, q, r, grid_alpha=None,
                           grid_width=1):
        size = max(1, int(math.ceil(radius * 2)))
        if biome not in self._terrain_source_cache:
            filename = TERRAIN_BACKGROUNDS[biome]
            asset_path = (Path(__file__).resolve().parent / "assets"
                          / "terrain" / filename)
            with Image.open(asset_path) as source:
                self._terrain_source_cache[biome] = source.convert("RGB")

        sampling_size = int(math.ceil(size / 0.7))
        sampling_key = (biome, sampling_size)
        if sampling_key not in self._terrain_sampling_cache:
            self._terrain_sampling_cache[sampling_key] = (
                self._terrain_source_cache[biome].resize(
                    (sampling_size, sampling_size), Image.LANCZOS))

        rng = random.Random(
            q * 73856093 + r * 19349663 + len(biome) * 83492791)
        max_offset = sampling_size - size
        left = rng.randint(0, max_offset)
        top = rng.randint(0, max_offset)
        texture = self._terrain_sampling_cache[sampling_key].crop(
            (left, top, left + size, top + size)).convert("RGBA")

        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).polygon(
            hex_points(size / 2, size / 2, radius), fill=255)
        texture.putalpha(mask)
        if grid_alpha is not None:
            grid_layer = Image.new("RGBA", texture.size, (*(
                int(GRID[index:index + 2], 16) for index in (1, 3, 5)), 0))
            line_alpha = Image.new("L", texture.size, 0)
            ImageDraw.Draw(line_alpha).line(
                hex_points(size / 2, size / 2, radius) +
                [hex_points(size / 2, size / 2, radius)[0]],
                fill=grid_alpha, width=max(1, int(round(grid_width))),
                joint="curve")
            grid_layer.putalpha(ImageChops.multiply(line_alpha, mask))
            texture = Image.alpha_composite(texture, grid_layer)
        return texture

    def draw_terrain_hex(self, cx, cy, radius, biome, q, r, grid_alpha=None,
                         grid_width=1):
        cache_key = (biome, int(math.ceil(radius * 2)), radius, q, r,
                     grid_alpha, grid_width)
        photo = self._terrain_photo_cache.get(cache_key)
        if photo is None:
            image = self._terrain_hex_image(
                biome, radius, q, r, grid_alpha=grid_alpha,
                grid_width=grid_width)
            photo = ImageTk.PhotoImage(image, master=self.canvas)
            self._terrain_photo_cache[cache_key] = photo
        self.canvas.create_image(cx, cy, image=photo)

    def draw_feature(self, cx, cy, radius, feature):
        # Markierungen sind bewusst kontrastreich und bleiben auch im Export lesbar.
        if feature == "Berge":
            s = radius * .48
            self.canvas.create_polygon(cx-s, cy+s*.35, cx, cy-s,
                                       cx+s, cy+s*.35, fill="#77736B",
                                       outline="#37332E", width=1.5)
            self.canvas.create_polygon(cx-s*.22, cy-s*.55, cx, cy-s,
                                       cx+s*.23, cy-s*.55, fill="#F2F0E9", outline="")
        elif feature == "Fluss":
            self.canvas.create_line(cx-radius*.55, cy-radius*.1,
                                    cx-radius*.1, cy+radius*.15,
                                    cx+radius*.12, cy-radius*.2,
                                    cx+radius*.55, cy+radius*.08,
                                    fill="#147BAF", width=max(3, int(radius*.16)),
                                    smooth=True)
            self.canvas.create_line(cx-radius*.55, cy-radius*.1,
                                    cx-radius*.1, cy+radius*.15,
                                    cx+radius*.12, cy-radius*.2,
                                    cx+radius*.55, cy+radius*.08,
                                    fill="#8EDAF4", width=max(1, int(radius*.06)),
                                    smooth=True)
        elif feature == "Straße":
            self.canvas.create_line(cx-radius*.55, cy+radius*.25,
                                    cx-radius*.05, cy-radius*.05,
                                    cx+radius*.55, cy+radius*.2,
                                    fill="#6F5335", width=max(4, int(radius*.2)),
                                    smooth=True)
            self.canvas.create_line(cx-radius*.55, cy+radius*.25,
                                    cx-radius*.05, cy-radius*.05,
                                    cx+radius*.55, cy+radius*.2,
                                    fill="#D6BD8D", width=max(2, int(radius*.11)),
                                    smooth=True)
        elif feature == "Burg":
            s = radius*.38
            self.canvas.create_rectangle(cx-s, cy-s*.35, cx+s, cy+s*.55,
                                         fill="#D9D4C7", outline="#4D4A45", width=2)
            self.canvas.create_rectangle(cx-s*1.1, cy-s*.7, cx-s*.48, cy+s*.55,
                                         fill="#B9B3A7", outline="#4D4A45")
            self.canvas.create_rectangle(cx+s*.48, cy-s*.7, cx+s*1.1, cy+s*.55,
                                         fill="#B9B3A7", outline="#4D4A45")
            self.canvas.create_polygon(cx-radius*.18, cy+s*.55,
                                       cx, cy+s*.05, cx+radius*.18, cy+s*.55,
                                       fill="#463D35")
        elif feature == "Dorf":
            s = radius*.24
            for dx, dy in [(-.35, .1), (.15, -.2), (.32, .28)]:
                x, y = cx+dx*radius, cy+dy*radius
                self.canvas.create_polygon(x-s, y, x, y-s*.8, x+s, y,
                                           fill="#8B3F2B", outline="#4B2D22")
                self.canvas.create_rectangle(x-s*.8, y, x+s*.8, y+s*.85,
                                             fill="#E0C89A", outline="#4B2D22")

    def paint_event(self, event):
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        cell = self.find_cell(x, y)
        if cell is None or cell == self.drag_last:
            return
        self.drag_last = cell
        data = self.cells[cell]
        if self.tool_type.get() == "biome":
            data["biome"] = self.current_tool.get()
        else:
            feature = self.current_tool.get()
            if feature in ("Fluss", "Straße"):
                cx, cy = self.cell_center(*cell)
                radius = self.hex_size * self.zoom
                # Das angeklickte Teilstück gehört zur nächstgelegenen der sechs Kanten.
                edge = min(range(6), key=lambda i: math.hypot(
                    x-edge_midpoint(cx, cy, radius, i)[0],
                    y-edge_midpoint(cx, cy, radius, i)[1]))
                routes = data.setdefault("routes", {"Fluss": [], "Straße": []})
                routes.setdefault("Fluss", [])
                routes.setdefault("Straße", [])
                if edge in routes[feature]:
                    routes[feature].remove(edge)
                else:
                    routes[feature].append(edge)
                data["feature"] = "Keins"
            else:
                data["feature"] = feature
        self.draw_map()

    def find_cell(self, x, y):
        # Hex-Prüfung in nächster Umgebung; zuverlässiger als find_closest auf Polygonkanten.
        radius = self.hex_size * self.zoom
        margin = radius + 24
        approx_r = round((y - margin) / (1.5 * radius))
        for r in range(max(0, approx_r-2), min(self.rows, approx_r+3)):
            approx_q = round((x - margin) / (math.sqrt(3)*radius) - 0.5 * (r % 2))
            for q in range(max(0, approx_q-2), min(self.cols, approx_q+3)):
                cx, cy = self.cell_center(q, r)
                dx, dy = abs(x-cx), abs(y-cy)
                if dx <= math.sqrt(3)*radius/2 and dy <= radius:
                    if dx/(math.sqrt(3)*radius/2) + dy/(2*radius) <= 1.0001:
                        return q, r
        return None

    def generate_world(self):
        if not messagebox.askyesno("Zufallsgenerator", "Die aktuelle Karte durch eine neue Welt ersetzen?"):
            return
        rng = random.Random()
        mix = self.randomness.get() / 100
        biome_names = list(BIOMES)
        # Grobe Regionen durch verrauschte Koordinaten statt völlig zufälliger Einzelhexfelder.
        seeds = []
        for _ in range(max(5, int(self.cols*self.rows/35))):
            seeds.append((rng.randrange(self.cols), rng.randrange(self.rows),
                          rng.choice(biome_names)))
        for r in range(self.rows):
            for q in range(self.cols):
                if rng.random() < mix * .22:
                    biome = rng.choice(biome_names)
                else:
                    biome = min(
                        seeds,
                        key=lambda s: (q-s[0])**2 + (r-s[1])**2
                    )[2]
                # Wasserhäufung an zufälligen Rändern und verstreute Details
                self.cells[(q, r)] = {"biome": biome, "feature": "Keins", "routes": {"Fluss": [], "Straße": []}}
                # Berge und Dörfer nur auf Landbiomen erzeugen.
                if biome != "Wasser" and rng.random() < .07:
                    self.cells[(q, r)]["feature"] = rng.choice(["Berge", "Dorf"])
        # Flussläufe ebenfalls nur über Landfelder führen. Wasserfelder
        # bleiben frei von Kartenelementen.
        for _ in range(max(1, self.cols // 12)):
            q = rng.randrange(self.cols)
            r = 0
            while r < self.rows:
                cell = self.cells.get((q, r))
                if cell and cell["biome"] != "Wasser":
                    # Ein zufälliger Flussarm pro Hex; Nachbarverbindungen
                    # entstehen nur bei passender Gegenkante.
                    routes = cell.setdefault("routes", {"Fluss": [], "Straße": []})
                    edge = rng.randrange(6)
                    routes["Fluss"].append(edge)
                    cell["feature"] = "Keins"
                q = max(0, min(self.cols-1, q + rng.choice([-1, 0, 0, 1])))
                r += 1
        self.draw_map()

    def save_project(self):
        path = filedialog.asksaveasfilename(
            title="Projekt speichern", defaultextension=".json",
            filetypes=[("Fantasy-World-Builder-Projekt", "*.json")]
        )
        if not path:
            return
        payload = {
            "version": SAVE_VERSION, "cols": self.cols, "rows": self.rows,
            "hex_size": self.hex_size,
            "cells": {f"{q},{r}": data for (q, r), data in self.cells.items()}
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            self.project_path = path
            messagebox.showinfo("Gespeichert", "Das Projekt wurde gespeichert.")
        except OSError as exc:
            messagebox.showerror("Speicherfehler", str(exc))

    def load_project(self):
        path = filedialog.askopenfilename(
            title="Projekt laden", filetypes=[("Fantasy-World-Builder-Projekt", "*.json")]
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            cols, rows = int(payload["cols"]), int(payload["rows"])
            if not (2 <= cols <= 100 and 2 <= rows <= 100):
                raise ValueError("Ungültige Kartengröße.")
            new_cells = {}
            for r in range(rows):
                for q in range(cols):
                    item = payload["cells"].get(f"{q},{r}", {})
                    biome = item.get("biome", "Wasser")
                    feature = item.get("feature", "Keins")
                    if biome not in BIOMES or feature not in FEATURES:
                        raise ValueError("Unbekanntes Biom oder Kartenelement.")
                    new_cells[(q, r)] = {"biome": biome, "feature": feature}
            self.cols, self.rows, self.cells = cols, rows, new_cells
            self.cols_var.set(cols)
            self.rows_var.set(rows)
            self.hex_size = max(16, min(48, int(payload.get("hex_size", 27))))
            self.hex_var.set(self.hex_size)
            self.project_path = path
            self.draw_map()
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            messagebox.showerror("Ladefehler", f"Das Projekt konnte nicht geladen werden:\n{exc}")

    def render_png(self, scale=3, align_foundry_grid=False):
        radius = int(self.hex_size * scale)
        if align_foundry_grid:
            margin_x = radius * math.sqrt(3)
            margin_y = radius
            width = math.ceil(radius * math.sqrt(3) * (self.cols + 1))
            height = math.ceil(radius * (1.5 * (self.rows - 1) + 2))
        else:
            margin_x = margin_y = radius + 30 * scale
            width = int(radius * math.sqrt(3) * (self.cols + (self.rows-1)/2) + 2*margin_x)
            height = int(radius * 1.5 * (self.rows-1) + 2*margin_y + radius)
        image = Image.new("RGB", (width, height), BG)
        d = ImageDraw.Draw(image)
        coord_font = load_font(max(10, int(10*scale/2)))
        # Gelände zuerst, damit die anschließenden Linien über Hexgrenzen
        # hinweg durchgehend sichtbar bleiben.
        centers = {}
        for (q, r), data in self.cells.items():
            px, py = axial_to_pixel(q, r, radius)
            cx, cy = px+margin_x, py+margin_y
            centers[(q, r)] = (cx, cy)
            grid_alpha = 128 if self.show_grid and self.half_grid_opacity else None
            terrain_image = self._terrain_hex_image(
                data["biome"], radius, q, r, grid_alpha=grid_alpha,
                grid_width=max(2, scale))
            left = int(round(cx - terrain_image.width / 2))
            top = int(round(cy - terrain_image.height / 2))
            image.paste(terrain_image, (left, top), terrain_image)

        # Sechs unabhängige, kurvige Arme pro Hex; die Gegenkante des
        # Nachbarfeldes muss separat belegt sein, damit eine Verbindung entsteht.
        for (q, r), data in self.cells.items():
            cx, cy = centers[(q, r)]
            for feature in ("Fluss", "Straße"):
                for edge in self.get_route_edges(data, feature):
                    ex, ey = edge_midpoint(cx, cy, radius, edge)
                    points = route_segment(cx, cy, ex, ey,
                                           edge_seed(q, r, q+edge+1, r-edge, feature))
                    if feature == "Fluss":
                        outer, inner = "#147BAF", "#8EDAF4"
                        ow, iw = max(4, int(radius*.19)), max(2, int(radius*.075))
                    else:
                        outer, inner = "#6F5335", "#D6BD8D"
                        ow, iw = max(5, int(radius*.22)), max(2, int(radius*.11))
                    d.line(points, fill=outer, width=ow, joint="curve")
                    d.line(points, fill=inner, width=iw, joint="curve")

        for (q, r), data in self.cells.items():
            cx, cy = centers[(q, r)]
            if data["feature"] not in ("Keins", "Fluss", "Straße"):
                self.draw_pil_feature(d, cx, cy, radius, data["feature"], scale)
            pts = hex_points(cx, cy, radius)
            if self.show_grid and not self.half_grid_opacity:
                d.line(pts+[pts[0]], fill=GRID, width=max(2, scale))
            if self.show_coords:
                d.text((cx, cy+radius*.62), f"{q},{r}", fill="#1C2428",
                       font=coord_font, anchor="mm")
        return image

    def draw_pil_feature(self, d, cx, cy, radius, feature, scale):
        s = radius*.4
        w = max(2, scale*2)
        if feature == "Berge":
            d.polygon([(cx-s, cy+s*.4), (cx, cy-s), (cx+s, cy+s*.4)],
                      fill="#77736B", outline="#37332E")
            d.polygon([(cx-s*.22, cy-s*.55), (cx, cy-s), (cx+s*.23, cy-s*.55)],
                      fill="#F2F0E9")
        elif feature == "Fluss":
            points = [(cx-radius*.55, cy-radius*.1),
                      (cx-radius*.1, cy+radius*.15),
                      (cx+radius*.12, cy-radius*.2),
                      (cx+radius*.55, cy+radius*.08)]
            d.line(points, fill="#147BAF", width=max(4, int(radius*.16)), joint="curve")
            d.line(points, fill="#8EDAF4", width=max(2, int(radius*.06)), joint="curve")
        elif feature == "Straße":
            points = [(cx-radius*.55, cy+radius*.25),
                      (cx-radius*.05, cy-radius*.05),
                      (cx+radius*.55, cy+radius*.2)]
            d.line(points, fill="#6F5335", width=max(5, int(radius*.2)), joint="curve")
            d.line(points, fill="#D6BD8D", width=max(2, int(radius*.1)), joint="curve")
        elif feature == "Burg":
            d.rectangle((cx-s, cy-s*.35, cx+s, cy+s*.55),
                        fill="#D9D4C7", outline="#4D4A45", width=w)
            d.rectangle((cx-s*1.1, cy-s*.7, cx-s*.48, cy+s*.55),
                        fill="#B9B3A7", outline="#4D4A45", width=w)
            d.rectangle((cx+s*.48, cy-s*.7, cx+s*1.1, cy+s*.55),
                        fill="#B9B3A7", outline="#4D4A45", width=w)
            d.polygon([(cx-radius*.18, cy+s*.55), (cx, cy+s*.05),
                       (cx+radius*.18, cy+s*.55)], fill="#463D35")
        elif feature == "Dorf":
            s2 = radius*.22
            for dx, dy in [(-.35, .1), (.15, -.2), (.32, .28)]:
                x, y = cx+dx*radius, cy+dy*radius
                d.polygon([(x-s2, y), (x, y-s2*.8), (x+s2, y)],
                          fill="#8B3F2B", outline="#4B2D22")
                d.rectangle((x-s2*.8, y, x+s2*.8, y+s2*.85),
                            fill="#E0C89A", outline="#4B2D22")

    def export_png(self):
        path = filedialog.asksaveasfilename(
            title="Karte als PNG exportieren", defaultextension=".png",
            filetypes=[("PNG-Bild", "*.png")]
        )
        if not path:
            return
        try:
            self.render_png().save(path, "PNG")
            messagebox.showinfo("Export abgeschlossen", f"PNG gespeichert:\n{path}")
        except OSError as exc:
            messagebox.showerror("Exportfehler", str(exc))

    def export_foundry(self):
        path = filedialog.asksaveasfilename(
            title="Karte für Foundry VTT exportieren", defaultextension=".png",
            filetypes=[("PNG-Bild", "*.png")]
        )
        if not path:
            return

        png_path = Path(path)
        json_path = png_path.with_suffix(".json")
        if json_path.exists() and not messagebox.askyesno(
                "Datei überschreiben",
                f"Die Datei existiert bereits:\n{json_path}\n\nÜberschreiben?"):
            return

        try:
            image = self.render_png(scale=3, align_foundry_grid=True)
            image.save(png_path, "PNG")
            radius = int(self.hex_size * 3)
            scene_data = {
                "name": png_path.stem,
                "navigation": True,
                "background": {"src": png_path.name},
                "img": png_path.name,
                "width": image.width,
                "height": image.height,
                "padding": 0,
                "backgroundColor": BG,
                "grid": {
                    "type": 2,
                    "size": radius * 2,
                    "distance": 1,
                    "units": "",
                    "color": "#000000",
                    "alpha": 0.2,
                },
                "initial": {
                    "x": image.width / 2,
                    "y": image.height / 2,
                    "scale": 1,
                },
                "tokenVision": False,
            }
            with json_path.open("w", encoding="utf-8") as file:
                json.dump(scene_data, file, ensure_ascii=False, indent=2)
            messagebox.showinfo(
                "Export abgeschlossen",
                f"PNG gespeichert:\n{png_path}\n\n"
                f"Foundry-Szenen-JSON gespeichert:\n{json_path}\n\n"
                "Lade das PNG in deinen Foundry-Datenordner hoch und importiere "
                "das JSON über das Szenenverzeichnis. Die Szene ist bereits auf "
                "das pointy-top Hex-Raster und die PNG-Größe eingestellt."
            )
        except OSError as exc:
            messagebox.showerror(
                "Exportfehler",
                f"Die Foundry-Dateien konnten nicht vollständig gespeichert werden:\n{exc}"
            )


if __name__ == "__main__":
    root = tk.Tk()
    app = FantasyWorldBuilder(root)
    root.mainloop()
