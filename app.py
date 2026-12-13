import json
import math
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox

from canvas_renderer import CanvasRenderer
from config import BG, BIOMES, FEATURES, GRID
from geometry import axial_to_pixel, edge_midpoint, hex_points
from model import HexMap
from png_renderer import PngRenderer
from project_store import ProjectStore
from world_generator import WorldGenerator


class FantasyWorldBuilder:
    def __init__(self, root):
        self.root = root
        root.title("Fantasy World Builder – Hexmap-Editor")
        root.geometry("1400x900")
        root.minsize(980, 650)

        self.hex_map = HexMap(18, 12)
        self.cols = self.hex_map.cols
        self.rows = self.hex_map.rows
        self.hex_size = 27
        self.zoom = 1.0
        self.offset_x = 30
        self.offset_y = 30
        self.show_grid = True
        self.half_grid_opacity = False
        self.show_coords = False
        self.current_tool = tk.StringVar(value="Wald")
        self.tool_type = tk.StringVar(value="biome")
        self.drag_last = None
        self.project_path = None
        self.world_generator = WorldGenerator()
        self.project_store = ProjectStore()

        self._build_ui()
        self.canvas_renderer = CanvasRenderer(
            self.canvas,
            self.hex_map,
            self,
        )
        self.png_renderer = PngRenderer(self.hex_map, self)
        self.new_map(confirm=False)

    def _build_ui(self):
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(1, weight=1)

        side = ttk.Frame(self.root, padding=10, width=270)
        side.grid(row=0, column=0, sticky="ns")
        side.grid_propagate(False)

        ttk.Label(
            side,
            text="Fantasy World Builder",
            font=("TkDefaultFont", 15, "bold"),
        ).pack(anchor="w", pady=(0, 10))

        ttk.Label(
            side,
            text="Kartengröße",
            font=("TkDefaultFont", 11, "bold"),
        ).pack(anchor="w")
        size_box = ttk.Frame(side)
        size_box.pack(fill="x", pady=5)
        self.cols_var = tk.IntVar(value=self.cols)
        self.rows_var = tk.IntVar(value=self.rows)
        ttk.Label(size_box, text="Breite").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(
            size_box,
            from_=2,
            to=100,
            width=6,
            textvariable=self.cols_var,
        ).grid(row=0, column=1, padx=4)
        ttk.Label(size_box, text="Höhe").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Spinbox(
            size_box,
            from_=2,
            to=100,
            width=6,
            textvariable=self.rows_var,
        ).grid(row=1, column=1, padx=4, pady=3)
        ttk.Button(
            size_box,
            text="Neu",
            command=self.new_map,
        ).grid(row=0, column=2, rowspan=2, padx=5, sticky="ns")

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(
            side,
            text="Werkzeug",
            font=("TkDefaultFont", 11, "bold"),
        ).pack(anchor="w")
        tool_box = ttk.Frame(side)
        tool_box.pack(fill="x", pady=4)
        ttk.Radiobutton(
            tool_box,
            text="Biome",
            value="biome",
            variable=self.tool_type,
            command=self.update_tool_options,
        ).pack(side="left")
        ttk.Radiobutton(
            tool_box,
            text="Elemente",
            value="feature",
            variable=self.tool_type,
            command=self.update_tool_options,
        ).pack(side="left")

        self.options_frame = ttk.Frame(side)
        self.options_frame.pack(fill="x", pady=3)
        self.update_tool_options()

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(
            side,
            text="Darstellung",
            font=("TkDefaultFont", 11, "bold"),
        ).pack(anchor="w")
        self.hex_var = tk.IntVar(value=self.hex_size)
        ttk.Label(side, text="Hexgröße").pack(anchor="w")
        ttk.Scale(
            side,
            from_=16,
            to=48,
            variable=self.hex_var,
            command=self.change_hex_size,
        ).pack(fill="x")
        self.grid_var = tk.BooleanVar(value=True)
        self.grid_opacity_var = tk.BooleanVar(value=False)
        self.coords_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            side,
            text="Hex-Grenzen anzeigen",
            variable=self.grid_var,
            command=self.toggle_grid,
        ).pack(anchor="w")
        ttk.Checkbutton(
            side,
            text="Hex-Raster 50% Deckkraft",
            variable=self.grid_opacity_var,
            command=self.toggle_grid_opacity,
        ).pack(anchor="w")
        ttk.Checkbutton(
            side,
            text="Koordinaten anzeigen",
            variable=self.coords_var,
            command=self.toggle_coords,
        ).pack(anchor="w")

        zoom_row = ttk.Frame(side)
        zoom_row.pack(fill="x", pady=5)
        ttk.Button(
            zoom_row,
            text="-",
            width=4,
            command=lambda: self.zoom_by(0.85),
        ).pack(side="left")
        ttk.Button(
            zoom_row,
            text="100 %",
            command=self.reset_zoom,
        ).pack(side="left", padx=5)
        ttk.Button(
            zoom_row,
            text="+",
            width=4,
            command=lambda: self.zoom_by(1.18),
        ).pack(side="left")

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(
            side,
            text="Weltgenerator",
            font=("TkDefaultFont", 11, "bold"),
        ).pack(anchor="w")
        ttk.Label(side, text="Wald / Wasser / Wüste usw.").pack(anchor="w")
        self.randomness = tk.IntVar(value=55)
        ttk.Label(side, text="Biom-Mischung").pack(anchor="w")
        ttk.Scale(
            side,
            from_=0,
            to=100,
            variable=self.randomness,
        ).pack(fill="x")
        ttk.Button(
            side,
            text="Zufällige Welt erzeugen",
            command=self.generate_world,
        ).pack(fill="x", pady=4)

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(
            side,
            text="Projekt & Export",
            font=("TkDefaultFont", 11, "bold"),
        ).pack(anchor="w")
        ttk.Button(
            side,
            text="Projekt speichern (JSON)",
            command=self.save_project,
        ).pack(fill="x", pady=2)
        ttk.Button(
            side,
            text="Projekt laden (JSON)",
            command=self.load_project,
        ).pack(fill="x", pady=2)
        ttk.Button(
            side,
            text="Als PNG exportieren",
            command=self.export_png,
        ).pack(fill="x", pady=2)
        ttk.Button(
            side,
            text="Für Foundry VTT exportieren",
            command=self.export_foundry,
        ).pack(fill="x", pady=2)
        ttk.Button(
            side,
            text="Karte leeren",
            command=self.clear_map,
        ).pack(fill="x", pady=2)

        ttk.Label(
            side,
            text="Malen: linke Maustaste\n"
                 "Verschieben: mittlere Maustaste oder Leertaste + Ziehen\n"
                 "Mausrad: Zoom",
            justify="left",
            wraplength=240,
        ).pack(anchor="w", pady=(12, 0))

        area = ttk.Frame(self.root, padding=6)
        area.grid(row=0, column=1, sticky="nsew")
        area.rowconfigure(0, weight=1)
        area.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(
            area,
            bg=BG,
            highlightthickness=1,
            highlightbackground="#999",
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        sx = ttk.Scrollbar(
            area,
            orient="horizontal",
            command=self.canvas.xview,
        )
        sy = ttk.Scrollbar(
            area,
            orient="vertical",
            command=self.canvas.yview,
        )
        sx.grid(row=1, column=0, sticky="ew")
        sy.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(
            xscrollcommand=sx.set,
            yscrollcommand=sy.set,
        )

        self.canvas.bind("<Button-1>", self.paint_event)
        self.canvas.bind("<B1-Motion>", self.paint_event)
        self.canvas.bind("<Button-2>", self.pan_begin)
        self.canvas.bind("<B2-Motion>", self.pan_move)
        self.canvas.bind("<MouseWheel>", self.mouse_zoom)
        self.canvas.bind("<Button-4>", lambda event: self.zoom_at(event, 1.12))
        self.canvas.bind("<Button-5>", lambda event: self.zoom_at(event, 0.89))
        self.canvas.bind("<space>", self.pan_begin)
        self.canvas.bind("<KeyPress-space>", self.pan_begin)
        self.canvas.bind(
            "<KeyRelease-space>",
            lambda event: setattr(self, "pan_start", None),
        )
        self.canvas.focus_set()

    def update_tool_options(self):
        for child in self.options_frame.winfo_children():
            child.destroy()
        if self.tool_type.get() == "biome":
            for name, color in BIOMES.items():
                line = ttk.Frame(self.options_frame)
                line.pack(fill="x", pady=1)
                swatch = tk.Canvas(
                    line,
                    width=17,
                    height=17,
                    highlightthickness=0,
                )
                swatch.create_rectangle(
                    1,
                    1,
                    16,
                    16,
                    fill=color,
                    outline=GRID,
                )
                swatch.pack(side="left", padx=(0, 6))
                ttk.Radiobutton(
                    line,
                    text=name,
                    value=name,
                    variable=self.current_tool,
                ).pack(side="left")
        else:
            for name in FEATURES:
                ttk.Radiobutton(
                    self.options_frame,
                    text=name,
                    value=name,
                    variable=self.current_tool,
                ).pack(anchor="w")

    def new_map(self, confirm=True):
        try:
            cols = int(self.cols_var.get())
            rows = int(self.rows_var.get())
            if not (2 <= cols <= 100 and 2 <= rows <= 100):
                raise ValueError
        except (ValueError, tk.TclError):
            messagebox.showerror(
                "Ungültige Größe",
                "Breite und Höhe müssen zwischen 2 und 100 liegen.",
            )
            return
        if confirm and self.hex_map.cells and not messagebox.askyesno(
            "Neue Karte",
            "Die aktuelle Karte wird ersetzt. Fortfahren?",
        ):
            return
        self.hex_map.resize(cols, rows)
        self.cols = cols
        self.rows = rows
        self.project_path = None
        self.draw_map()

    def clear_map(self):
        if not messagebox.askyesno(
            "Karte leeren",
            "Alle Biome und Elemente entfernen?",
        ):
            return
        for data in self.hex_map.cells.values():
            data.update(
                biome="Wasser",
                feature="Keins",
                routes={"Fluss": [], "Straße": []},
            )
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
        old_zoom = self.zoom
        self.zoom = max(0.35, min(2.5, old_zoom * factor))
        if self.zoom != old_zoom:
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
        return (
            x + margin + self.offset_x,
            y + margin + self.offset_y,
        )

    def draw_map(self):
        if hasattr(self, "canvas_renderer"):
            self.canvas_renderer.draw_map()

    def paint_event(self, event):
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        cell = self.find_cell(x, y)
        if cell is None or cell == self.drag_last:
            return
        self.drag_last = cell
        data = self.hex_map.cells[cell]
        if self.tool_type.get() == "biome":
            data["biome"] = self.current_tool.get()
        else:
            feature = self.current_tool.get()
            if feature in ("Fluss", "Straße"):
                cx, cy = self.cell_center(*cell)
                radius = self.hex_size * self.zoom
                edge = min(
                    range(6),
                    key=lambda index: math.hypot(
                        x - edge_midpoint(cx, cy, radius, index)[0],
                        y - edge_midpoint(cx, cy, radius, index)[1],
                    ),
                )
                routes = data.setdefault(
                    "routes",
                    {"Fluss": [], "Straße": []},
                )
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
        radius = self.hex_size * self.zoom
        margin = radius + 24
        approx_r = round((y - margin) / (1.5 * radius))
        for r in range(
            max(0, approx_r - 2),
            min(self.rows, approx_r + 3),
        ):
            approx_q = round(
                (x - margin) / (math.sqrt(3) * radius)
                - 0.5 * (r % 2)
            )
            for q in range(
                max(0, approx_q - 2),
                min(self.cols, approx_q + 3),
            ):
                cx, cy = self.cell_center(q, r)
                dx = abs(x - cx)
                dy = abs(y - cy)
                if dx <= math.sqrt(3) * radius / 2 and dy <= radius:
                    if (
                        dx / (math.sqrt(3) * radius / 2)
                        + dy / (2 * radius)
                        <= 1.0001
                    ):
                        return q, r
        return None

    def generate_world(self):
        if not messagebox.askyesno(
            "Zufallsgenerator",
            "Die aktuelle Karte durch eine neue Welt ersetzen?",
        ):
            return
        self.world_generator.generate(
            self.hex_map,
            self.randomness.get(),
        )
        self.draw_map()

    def save_project(self):
        path = filedialog.asksaveasfilename(
            title="Projekt speichern",
            defaultextension=".json",
            filetypes=[("Fantasy-World-Builder-Projekt", "*.json")],
        )
        if not path:
            return
        try:
            self.project_store.save(path, self.hex_map, self.hex_size)
            self.project_path = path
            messagebox.showinfo(
                "Gespeichert",
                "Das Projekt wurde gespeichert.",
            )
        except OSError as exc:
            messagebox.showerror("Speicherfehler", str(exc))

    def load_project(self):
        path = filedialog.askopenfilename(
            title="Projekt laden",
            filetypes=[("Fantasy-World-Builder-Projekt", "*.json")],
        )
        if not path:
            return
        try:
            hex_size = self.project_store.load(path, self.hex_map)
            self.cols = self.hex_map.cols
            self.rows = self.hex_map.rows
            self.hex_size = hex_size
            self.cols_var.set(self.cols)
            self.rows_var.set(self.rows)
            self.hex_var.set(self.hex_size)
            self.project_path = path
            self.draw_map()
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            json.JSONDecodeError,
        ) as exc:
            messagebox.showerror(
                "Ladefehler",
                f"Das Projekt konnte nicht geladen werden:\n{exc}",
            )

    def export_png(self):
        path = filedialog.asksaveasfilename(
            title="Karte als PNG exportieren",
            defaultextension=".png",
            filetypes=[("PNG-Bild", "*.png")],
        )
        if not path:
            return
        try:
            self.png_renderer.render().save(path, "PNG")
            messagebox.showinfo(
                "Export abgeschlossen",
                f"PNG gespeichert:\n{path}",
            )
        except OSError as exc:
            messagebox.showerror("Exportfehler", str(exc))

    def export_foundry(self):
        path = filedialog.asksaveasfilename(
            title="Karte für Foundry VTT exportieren",
            defaultextension=".png",
            filetypes=[("PNG-Bild", "*.png")],
        )
        if not path:
            return

        png_path = Path(path)
        json_path = png_path.with_suffix(".json")
        if json_path.exists() and not messagebox.askyesno(
            "Datei überschreiben",
            f"Die Datei existiert bereits:\n{json_path}\n\nÜberschreiben?",
        ):
            return

        try:
            image = self.png_renderer.render(
                scale=3,
                align_foundry_grid=True,
            )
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
                json.dump(
                    scene_data,
                    file,
                    ensure_ascii=False,
                    indent=2,
                )
            messagebox.showinfo(
                "Export abgeschlossen",
                f"PNG gespeichert:\n{png_path}\n\n"
                f"Foundry-Szenen-JSON gespeichert:\n{json_path}",
            )
        except OSError as exc:
            messagebox.showerror(
                "Exportfehler",
                "Die Foundry-Dateien konnten nicht vollständig "
                f"gespeichert werden:\n{exc}",
            )
