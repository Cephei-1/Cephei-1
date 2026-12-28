import json
import math
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from copy import deepcopy

from canvas_renderer import CanvasRenderer
from config import BG, BIOMES, FEATURES, GRID, TERRAIN_FOREGROUNDS
from geometry import axial_to_pixel
from model import HexMap
from png_renderer import PngRenderer
from project_store import ProjectStore
from world_generator import WorldGenerator


class FantasyWorldBuilder:
    def __init__(self, root):
        self.root = root
        root.title("SnuX presents – Hexmap-Creator")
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
        self.show_terrain_foregrounds = False
        self.coastal_water_frequency = 100
        self.coastal_water_depth = 60
        self.coastal_water_irregularity = 55
        self.coastal_water_branching = 30
        self.coastal_water_seed = 17
        self.coastal_water_generated = False
        self.current_tool = tk.StringVar(value="Wald")
        self.tool_type = tk.StringVar(value="biome")
        self.drag_last = None
        self.route_mode = "edit"
        self.current_route_stroke = None
        self.current_route_feature = None
        self.selected_route_point = None
        self.selected_route_points = set()
        self.route_drag_mode = None
        self.route_drag_last = None
        self.route_selection_box = None
        self.pencil_button = None
        self.finish_route_button = None
        self.project_path = None
        self.world_generator = WorldGenerator()
        self.project_store = ProjectStore()
        self.undo_history = []
        self.pending_undo_state = None
        self.zoom_redraw_job = None

        self._build_ui()
        self.canvas_renderer = CanvasRenderer(
            self.canvas,
            self.hex_map,
            self,
        )
        self.png_renderer = PngRenderer(self.hex_map, self)
        self.new_map(confirm=False)

    def _build_ui(self):
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(
            ".",
            font=("Segoe UI", 9),
            foreground="#29372F",
        )
        style.configure("TFrame", background="#F2F4F0")
        style.configure(
            "TLabel",
            background="#F2F4F0",
            foreground="#29372F",
        )
        style.configure(
            "Title.TLabel",
            font=("Segoe UI", 15, "bold"),
            foreground="#294332",
        )
        style.configure(
            "Section.TLabel",
            font=("Segoe UI", 10, "bold"),
            foreground="#405B48",
        )
        style.configure(
            "Muted.TLabel",
            font=("Segoe UI", 8),
            foreground="#6E7C73",
        )
        style.configure(
            "TButton",
            padding=(8, 5),
            background="#E2E9E2",
            borderwidth=0,
        )
        style.map(
            "TButton",
            background=[
                ("pressed", "#C9D8CA"),
                ("active", "#D5E1D6"),
            ],
        )
        style.configure(
            "Primary.TButton",
            padding=(8, 6),
            background="#52795A",
            foreground="#FFFFFF",
        )
        style.map(
            "Primary.TButton",
            background=[
                ("pressed", "#3D6245"),
                ("active", "#456E4D"),
            ],
            foreground=[("disabled", "#E0E7E1")],
        )
        style.configure(
            "Danger.TButton",
            background="#F0E3DF",
            foreground="#87483D",
        )
        style.configure(
            "TCheckbutton",
            background="#F2F4F0",
            padding=(1, 3),
        )
        style.configure(
            "TRadiobutton",
            background="#F2F4F0",
            padding=(2, 3),
        )
        style.configure(
            "TSpinbox",
            fieldbackground="#FFFFFF",
            padding=4,
        )
        style.configure(
            "TCombobox",
            fieldbackground="#FFFFFF",
            padding=4,
        )
        style.configure(
            "TScale",
            background="#F2F4F0",
            troughcolor="#DCE4DC",
        )
        style.configure("TSeparator", background="#D8DED8")
        self.root.configure(bg="#F2F4F0")
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(1, weight=1)

        side_container = ttk.Frame(self.root, width=286)
        side_container.grid(row=0, column=0, sticky="ns")
        side_container.grid_propagate(False)
        side_container.rowconfigure(0, weight=1)
        side_container.columnconfigure(0, weight=1)

        side_canvas = tk.Canvas(
            side_container,
            bg="#F2F4F0",
            highlightthickness=0,
            width=270,
        )
        side_canvas.grid(row=0, column=0, sticky="nsew")
        side_scroll = ttk.Scrollbar(
            side_container,
            orient="vertical",
            command=side_canvas.yview,
        )
        side_scroll.grid(row=0, column=1, sticky="ns")
        side_canvas.configure(yscrollcommand=side_scroll.set)

        side = ttk.Frame(side_canvas, padding=14)
        side_window = side_canvas.create_window(
            (0, 0),
            window=side,
            anchor="nw",
            width=270,
        )

        def update_side_scroll_region(_event=None):
            canvas_width = side_canvas.winfo_width()
            viewport_height = side_canvas.winfo_height()
            content_height = side.winfo_reqheight()
            side_canvas.itemconfigure(side_window, width=canvas_width)
            side_canvas.configure(
                scrollregion=(
                    0,
                    0,
                    canvas_width,
                    max(viewport_height, content_height),
                )
            )
            if content_height <= viewport_height:
                side_canvas.yview_moveto(0)

        side.bind(
            "<Configure>",
            update_side_scroll_region,
        )
        side_canvas.bind("<Configure>", update_side_scroll_region)
        self.root.after_idle(lambda: side_canvas.yview_moveto(0))

        def scroll_side_menu(event):
            x_root = event.x_root
            left = side_container.winfo_rootx()
            right = left + side_container.winfo_width()
            if left <= x_root <= right:
                if event.delta > 0 and side_canvas.yview()[0] <= 0:
                    side_canvas.yview_moveto(0)
                elif side.winfo_reqheight() > side_canvas.winfo_height():
                    side_canvas.yview_scroll(
                        int(-1 * (event.delta / 120)),
                        "units",
                    )
                return "break"

        self.root.bind_all("<MouseWheel>", scroll_side_menu)

        ttk.Label(
            side,
            text="Kartengröße",
            style="Section.TLabel",
        ).pack(anchor="w")
        size_box = ttk.Frame(side)
        size_box.pack(fill="x", pady=(4, 8))
        self.cols_var = tk.IntVar(value=self.cols)
        self.rows_var = tk.IntVar(value=self.rows)
        size_box.columnconfigure(0, weight=1)
        size_box.columnconfigure(1, weight=1)
        size_box.columnconfigure(2, weight=1)
        ttk.Spinbox(
            size_box,
            from_=2,
            to=100,
            width=5,
            textvariable=self.cols_var,
        ).grid(row=0, column=0, sticky="ew")
        ttk.Label(size_box, text="×").grid(row=0, column=1, sticky="ew")
        ttk.Spinbox(
            size_box,
            from_=2,
            to=100,
            width=5,
            textvariable=self.rows_var,
        ).grid(row=0, column=2, sticky="ew")
        ttk.Button(
            size_box,
            text="Neu",
            command=self.new_map,
        ).grid(row=0, column=3, padx=(6, 0), sticky="e")
        size_box.columnconfigure(3, weight=0)

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(
            side,
            text="Werkzeug",
            style="Section.TLabel",
        ).pack(anchor="w")
        tool_box = ttk.Frame(side)
        tool_box.pack(fill="x", pady=(4, 3))
        tool_box.columnconfigure(0, weight=1)
        tool_box.columnconfigure(1, weight=1)
        ttk.Radiobutton(
            tool_box,
            text="Biome",
            value="biome",
            variable=self.tool_type,
            command=self.update_tool_options,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 2))
        ttk.Radiobutton(
            tool_box,
            text="Elemente",
            value="feature",
            variable=self.tool_type,
            command=self.update_tool_options,
        ).grid(row=0, column=1, sticky="ew", padx=(2, 0))

        self.options_frame = ttk.Frame(side)
        self.options_frame.pack(fill="x", pady=3)
        self.update_tool_options()

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(
            side,
            text="Darstellung",
            style="Section.TLabel",
        ).pack(anchor="w")
        self.hex_var = tk.IntVar(value=self.hex_size)
        hex_row = ttk.Frame(side)
        hex_row.pack(fill="x", pady=(4, 2))
        hex_row.columnconfigure(1, weight=1)
        ttk.Label(hex_row, text="Hexgröße").grid(row=0, column=0, sticky="w")
        self.hex_value_label = ttk.Label(
            hex_row,
            text=str(self.hex_size),
            style="Muted.TLabel",
        )
        self.hex_value_label.grid(row=0, column=2, sticky="e")
        ttk.Scale(
            hex_row,
            from_=16,
            to=48,
            variable=self.hex_var,
            command=self.change_hex_size,
        ).grid(row=0, column=1, sticky="ew", padx=8)
        self.grid_var = tk.BooleanVar(value=True)
        self.grid_opacity_var = tk.BooleanVar(value=False)
        self.coords_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            side,
            text="Hex-Grenzen anzeigen",
            variable=self.grid_var,
            command=self.toggle_grid,
        ).pack(anchor="w", pady=(1, 0))
        ttk.Checkbutton(
            side,
            text="Hex-Raster 50% Deckkraft",
            variable=self.grid_opacity_var,
            command=self.toggle_grid_opacity,
        ).pack(anchor="w", pady=(1, 0))
        ttk.Checkbutton(
            side,
            text="Koordinaten anzeigen",
            variable=self.coords_var,
            command=self.toggle_coords,
        ).pack(anchor="w", pady=(1, 0))

        zoom_row = ttk.Frame(side)
        zoom_row.pack(fill="x", pady=(5, 2))
        zoom_row.columnconfigure(1, weight=1)
        ttk.Button(
            zoom_row,
            text="-",
            width=4,
            command=lambda: self.zoom_by(0.85),
        ).grid(row=0, column=0)
        self.zoom_label = ttk.Button(
            zoom_row,
            text="100 %",
            command=self.reset_zoom,
        )
        self.zoom_label.grid(row=0, column=1, padx=5, sticky="ew")
        ttk.Button(
            zoom_row,
            text="+",
            width=4,
            command=lambda: self.zoom_by(1.18),
        ).grid(row=0, column=2)

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(
            side,
            text="Weltgenerator",
            style="Section.TLabel",
        ).pack(anchor="w")
        self.randomness = tk.IntVar(value=55)
        mix_row = ttk.Frame(side)
        mix_row.pack(fill="x", pady=(4, 2))
        mix_row.columnconfigure(1, weight=1)
        ttk.Label(mix_row, text="Biom-Mischung").grid(row=0, column=0, sticky="w")
        self.mix_value_label = ttk.Label(
            mix_row,
            text="55 %",
            style="Muted.TLabel",
        )
        self.mix_value_label.grid(row=0, column=2, sticky="e")
        ttk.Scale(
            mix_row,
            from_=0,
            to=100,
            variable=self.randomness,
            command=lambda value: self.mix_value_label.config(
                text=f"{int(float(value))} %"
            ),
        ).grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Button(
            side,
            text="Zufällige Welt erzeugen",
            command=self.generate_world,
            style="Primary.TButton",
        ).pack(fill="x", pady=4)
        ttk.Label(
            side,
            text="Küsten",
            style="Section.TLabel",
        ).pack(anchor="w", pady=(4, 2))
        coastal_buttons = ttk.Frame(side)
        coastal_buttons.pack(fill="x", pady=(0, 4))
        coastal_buttons.columnconfigure(0, weight=1)
        coastal_buttons.columnconfigure(1, weight=1)
        ttk.Button(
            coastal_buttons,
            text="Einstellungen",
            command=self.open_coastal_water_settings,
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 2))
        ttk.Button(
            coastal_buttons,
            text="Zeichnen",
            command=self.generate_coastal_water,
            style="Primary.TButton",
        ).grid(row=0, column=1, sticky="nsew", padx=(2, 0))
        ttk.Button(
            side,
            text="Vordergrund erzeugen",
            command=self.generate_terrain_foregrounds,
        ).pack(fill="x", pady=(2, 0))

        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(
            side,
            text="Projekt & Export",
            style="Section.TLabel",
        ).pack(anchor="w")
        export_buttons = ttk.Frame(side)
        export_buttons.pack(fill="x", pady=(4, 2))
        export_buttons.columnconfigure(0, weight=1)
        export_buttons.columnconfigure(1, weight=1)
        ttk.Button(
            export_buttons,
            text="Speichern",
            command=self.save_project,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 2), pady=(0, 4))
        ttk.Button(
            export_buttons,
            text="Laden",
            command=self.load_project,
        ).grid(row=0, column=1, sticky="ew", padx=(2, 0), pady=(0, 4))
        ttk.Button(
            export_buttons,
            text="PNG Export",
            command=self.export_png,
        ).grid(row=1, column=0, sticky="ew", padx=(0, 2))
        ttk.Button(
            export_buttons,
            text="Foundry VTT",
            command=self.export_foundry,
        ).grid(row=1, column=1, sticky="ew", padx=(2, 0))

        ttk.Separator(side).pack(fill="x", pady=8)
        shortcuts_frame = ttk.Frame(side)
        shortcuts_frame.pack(fill="x")
        shortcuts_content = ttk.Label(
            shortcuts_frame,
            text="Malen: linke Maustaste\n"
                 "Fluss/Straße: Bleistift, Zeichnen beenden, Punkte ziehen "
                 "oder auf der Linie klicken; auf freier Fläche ziehen, "
                 "um Punkte gemeinsam zu wählen und zu bewegen; Entf löscht\n"
                 "Strg+Z: letzte 10 Kartenaktionen rückgängig machen\n"
                 "Verschieben: mittlere Maustaste oder Leertaste + Ziehen\n"
                 "Mausrad: Zoom",
            justify="left",
            wraplength=240,
        )

        shortcuts_open = {"value": False}

        def toggle_shortcuts():
            if shortcuts_open["value"]:
                shortcuts_content.pack_forget()
                shortcuts_toggle.configure(text="▸ Shortcuts & Hinweise")
                shortcuts_open["value"] = False
            else:
                shortcuts_content.pack(fill="x", pady=(6, 0))
                shortcuts_toggle.configure(text="▾ Shortcuts & Hinweise")
                shortcuts_open["value"] = True

        shortcuts_toggle = ttk.Button(
            shortcuts_frame,
            text="▸ Shortcuts & Hinweise",
            command=toggle_shortcuts,
        )
        shortcuts_toggle.pack(fill="x")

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
        self.canvas.bind("<B1-Motion>", self.drag_event)
        self.canvas.bind("<ButtonRelease-1>", self.pointer_release)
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
        self.root.bind_all("<Control-z>", self.undo_action)
        self.root.bind_all("<Delete>", self.delete_selected_route_point)
        self.canvas.focus_set()

    def update_tool_options(self):
        if (
            self.tool_type.get() != "feature"
            and self.route_mode == "pencil"
        ):
            self.finish_route_drawing()
        self.pencil_button = None
        self.finish_route_button = None
        for child in self.options_frame.winfo_children():
            child.destroy()
        if self.tool_type.get() == "biome":
            if self.current_tool.get() not in BIOMES:
                self.current_tool.set(next(iter(BIOMES)))
            for index, (name, color) in enumerate(BIOMES.items()):
                line = ttk.Frame(self.options_frame)
                line.grid(
                    row=index // 2,
                    column=index % 2,
                    sticky="w",
                    pady=1,
                )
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
            for column in range(2):
                self.options_frame.columnconfigure(column, weight=1)
        else:
            if self.current_tool.get() not in FEATURES:
                self.current_tool.set(FEATURES[0])
            feature_selector = ttk.Combobox(
                self.options_frame,
                textvariable=self.current_tool,
                values=FEATURES,
                state="readonly",
            )
            feature_selector.pack(fill="x")
            feature_selector.bind(
                "<<ComboboxSelected>>",
                self.route_feature_changed,
            )
            route_buttons = ttk.Frame(self.options_frame)
            route_buttons.pack(fill="x", pady=(5, 0))
            self.pencil_button = ttk.Button(
                route_buttons,
                text="Bleistift",
                command=self.start_route_drawing,
            )
            self.pencil_button.pack(side="left", fill="x", expand=True)
            self.finish_route_button = ttk.Button(
                route_buttons,
                text="Zeichnen beenden",
                command=self.finish_route_drawing,
            )
            self.finish_route_button.pack(
                side="left",
                fill="x",
                expand=True,
                padx=(4, 0),
            )
            self.update_route_controls()

    def update_route_controls(self):
        if self.pencil_button is None or self.finish_route_button is None:
            return
        route_selected = self.current_tool.get() in ("Fluss", "Straße")
        self.pencil_button.configure(
            state=(
                "normal"
                if route_selected and self.route_mode == "edit"
                else "disabled"
            )
        )
        self.finish_route_button.configure(
            state=(
                "normal"
                if route_selected and self.route_mode == "pencil"
                else "disabled"
            )
        )

    def route_feature_changed(self, event=None):
        if event is not None:
            self.current_tool.set(event.widget.get())
        if self.route_mode == "pencil":
            self.finish_route_drawing()
        self._clear_route_selection()
        self.update_route_controls()
        self.draw_map()

    def _clear_route_selection(self):
        self.selected_route_point = None
        self.selected_route_points.clear()
        self.route_drag_mode = None
        self.route_drag_last = None
        self.route_selection_box = None

    def start_route_drawing(self):
        if self.current_tool.get() not in ("Fluss", "Straße"):
            return
        self.route_mode = "pencil"
        self.current_route_stroke = None
        self._clear_route_selection()
        self.update_route_controls()
        self.draw_map()

    def finish_route_drawing(self):
        if self.current_route_stroke is not None:
            if len(self.current_route_stroke) < 2:
                paths = self.hex_map.paths.get(
                    self.current_route_feature,
                    [],
                )
                if self.current_route_stroke in paths:
                    paths.remove(self.current_route_stroke)
            self.current_route_stroke = None
        self._commit_undo_action()
        self.current_route_feature = None
        self.route_mode = "edit"
        self._clear_route_selection()
        self.update_route_controls()
        self.draw_map()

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
        previous_state = self._capture_map_state()
        self.hex_map.resize(cols, rows)
        self._record_undo_state(previous_state)
        self.route_mode = "edit"
        self.current_route_stroke = None
        self.current_route_feature = None
        self._clear_route_selection()
        self.update_route_controls()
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
        previous_state = self._capture_map_state()
        for data in self.hex_map.cells.values():
            data.update(
                biome="Wasser",
                feature="Keins",
                routes={"Fluss": [], "Straße": []},
            )
        self.hex_map.paths = {"Fluss": [], "Straße": []}
        self._record_undo_state(previous_state)
        self.route_mode = "edit"
        self.current_route_stroke = None
        self.current_route_feature = None
        self._clear_route_selection()
        self.update_route_controls()
        self.draw_map()

    def change_hex_size(self, value):
        self.hex_size = int(float(value))
        if hasattr(self, "hex_value_label"):
            self.hex_value_label.configure(text=str(self.hex_size))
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
        self._set_zoom(self.zoom * factor)

    def reset_zoom(self):
        self._set_zoom(1.0)

    def zoom_at(self, event, factor):
        self._set_zoom(self.zoom * factor)

    def _set_zoom(self, zoom):
        zoom = max(0.35, min(2.5, zoom))
        if zoom == self.zoom:
            return
        self.zoom = zoom
        if hasattr(self, "zoom_label"):
            self.zoom_label.configure(text=f"{round(self.zoom * 100)} %")
        self.canvas_renderer.preview_zoom(self.zoom)
        if self.zoom_redraw_job is not None:
            self.root.after_cancel(self.zoom_redraw_job)
        self.zoom_redraw_job = self.root.after(
            180,
            self._finish_zoom_redraw,
        )

    def _finish_zoom_redraw(self):
        self.zoom_redraw_job = None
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
        if self.zoom_redraw_job is not None:
            self.root.after_cancel(self.zoom_redraw_job)
            self.zoom_redraw_job = None
        if hasattr(self, "canvas_renderer"):
            self.canvas_renderer.draw_map()

    def generate_terrain_foregrounds(self):
        self.show_terrain_foregrounds = True
        self.draw_map()

    def generate_coastal_water(self):
        self.canvas_renderer.generate_coastal_water()
        self.draw_map()

    def _confirm_foregrounds_before_export(self):
        if self.show_terrain_foregrounds or not any(
            data.get("biome") in TERRAIN_FOREGROUNDS
            for data in self.hex_map.cells.values()
        ):
            return True

        choice = messagebox.askyesnocancel(
            "Vordergrund nicht erzeugt",
            "Für diese Karte wurden noch keine Vordergrundbilder erzeugt.\n\n"
            "Ja: Vordergrund jetzt erzeugen und anschließend exportieren.\n"
            "Nein: Ohne Vordergrund exportieren.\n"
            "Abbrechen: Export abbrechen.",
        )
        if choice is None:
            return False
        if choice:
            self.generate_terrain_foregrounds()
        return True

    def _capture_map_state(self):
        return {
            "cols": self.hex_map.cols,
            "rows": self.hex_map.rows,
            "cells": deepcopy(self.hex_map.cells),
            "paths": deepcopy(self.hex_map.paths),
            "hex_size": self.hex_size,
        }

    def _record_undo_state(self, state):
        if state == self._capture_map_state():
            return
        self.undo_history.append(state)
        del self.undo_history[:-10]

    def _begin_undo_action(self):
        if self.pending_undo_state is None:
            self.pending_undo_state = self._capture_map_state()

    def _commit_undo_action(self):
        if self.pending_undo_state is None:
            return
        state = self.pending_undo_state
        self.pending_undo_state = None
        self._record_undo_state(state)

    def undo_action(self, _event=None):
        self._commit_undo_action()
        if not self.undo_history:
            return "break"
        state = self.undo_history.pop()
        self.hex_map.cols = state["cols"]
        self.hex_map.rows = state["rows"]
        self.hex_map.cells = state["cells"]
        self.hex_map.paths = state["paths"]
        self.cols = state["cols"]
        self.rows = state["rows"]
        self.hex_size = state["hex_size"]
        self.cols_var.set(self.cols)
        self.rows_var.set(self.rows)
        self.hex_var.set(self.hex_size)
        self.route_mode = "edit"
        self.current_route_stroke = None
        self.current_route_feature = None
        self._clear_route_selection()
        self.update_route_controls()
        self.draw_map()
        return "break"

    def delete_selected_route_point(self, _event=None):
        if (
            self.tool_type.get() != "feature"
            or self.current_tool.get() not in ("Fluss", "Straße")
            or self.route_mode != "edit"
        ):
            return "break"
        selected_points = self.selected_route_points or (
            {self.selected_route_point}
            if self.selected_route_point is not None
            else set()
        )
        if not selected_points:
            return "break"
        paths = self.hex_map.paths[self.current_tool.get()]
        valid_points = {
            (stroke_index, point_index)
            for stroke_index, point_index in selected_points
            if 0 <= stroke_index < len(paths)
            and 0 <= point_index < len(paths[stroke_index])
        }
        if not valid_points:
            self._clear_route_selection()
            return "break"
        self._begin_undo_action()
        for stroke_index, point_index in sorted(valid_points, reverse=True):
            paths[stroke_index].pop(point_index)
        for stroke_index in range(len(paths) - 1, -1, -1):
            if len(paths[stroke_index]) < 2:
                paths.pop(stroke_index)
        self._clear_route_selection()
        self._commit_undo_action()
        self.draw_map()
        return "break"

    def paint_event(self, event):
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        if (
            self.tool_type.get() == "feature"
            and self.current_tool.get() in ("Fluss", "Straße")
        ):
            if self.route_mode == "pencil":
                point = self.route_point_from_canvas(x, y)
                self.current_route_stroke = [point]
                self.current_route_feature = self.current_tool.get()
            else:
                self.select_route_point(x, y)
            self.draw_map()
            return
        self.drag_last = None
        self.paint_cell(x, y)

    def drag_event(self, event):
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        if (
            self.tool_type.get() == "feature"
            and self.current_tool.get() in ("Fluss", "Straße")
        ):
            if self.route_mode == "pencil":
                self.extend_route_stroke(x, y)
            else:
                self.move_route_point(x, y)
            return
        self.paint_cell(x, y)

    def pointer_release(self, _event):
        if (
            self.route_mode == "pencil"
            and self.current_route_stroke is not None
            and len(self.current_route_stroke) < 2
        ):
            paths = self.hex_map.paths.get(
                self.current_route_feature,
                [],
            )
            if self.current_route_stroke in paths:
                paths.remove(self.current_route_stroke)
        self._commit_undo_action()
        self.current_route_stroke = None
        self.current_route_feature = None
        if self.route_mode == "pencil":
            self._clear_route_selection()
        elif self.route_drag_mode == "box" and self.route_selection_box:
            left, top, right, bottom = self.route_selection_box
            left, right = sorted((left, right))
            top, bottom = sorted((top, bottom))
            self.selected_route_points = {
                (stroke_index, point_index)
                for stroke_index, stroke in enumerate(
                    self.hex_map.paths.get(self.current_tool.get(), [])
                )
                for point_index, point in enumerate(stroke)
                for px, py in [self.route_point_to_canvas(point)]
                if left <= px <= right and top <= py <= bottom
            }
            self.selected_route_point = (
                min(self.selected_route_points)
                if self.selected_route_points
                else None
            )
        self.route_drag_mode = None
        self.route_drag_last = None
        self.route_selection_box = None
        self.draw_map()

    def paint_cell(self, x, y):
        cell = self.find_cell(x, y)
        if cell is None or cell == self.drag_last:
            return
        self.drag_last = cell
        data = self.hex_map.cells[cell]
        key = "biome" if self.tool_type.get() == "biome" else "feature"
        value = self.current_tool.get()
        if data[key] == value:
            return
        self._begin_undo_action()
        data[key] = value
        self.draw_map()

    def route_point_from_canvas(self, x, y):
        radius = self.hex_size * self.zoom
        margin = radius + 24
        return (
            (x - margin - self.offset_x) / radius,
            (y - margin - self.offset_y) / radius,
        )

    def route_point_to_canvas(self, point):
        radius = self.hex_size * self.zoom
        margin = radius + 24
        return (
            margin + self.offset_x + point[0] * radius,
            margin + self.offset_y + point[1] * radius,
        )

    def extend_route_stroke(self, x, y):
        if self.current_route_stroke is None:
            return
        last_x, last_y = self.route_point_to_canvas(
            self.current_route_stroke[-1]
        )
        if math.hypot(x - last_x, y - last_y) < max(2, 4 * self.zoom):
            return
        if len(self.current_route_stroke) == 1:
            self._begin_undo_action()
            self.hex_map.paths.setdefault(
                self.current_route_feature,
                [],
            ).append(self.current_route_stroke)
        self.current_route_stroke.append(self.route_point_from_canvas(x, y))
        self.draw_map()

    def select_route_point(self, x, y):
        feature = self.current_tool.get()
        paths = self.hex_map.paths.get(feature, [])
        hit_radius = max(9, 10 * self.zoom)
        for stroke_index, stroke in enumerate(paths):
            for point_index, point in enumerate(stroke):
                px, py = self.route_point_to_canvas(point)
                if math.hypot(x - px, y - py) <= hit_radius:
                    point_index_pair = (
                        stroke_index,
                        point_index,
                    )
                    if point_index_pair not in self.selected_route_points:
                        self.selected_route_points = {point_index_pair}
                    self.selected_route_point = point_index_pair
                    self.route_drag_mode = "move"
                    self.route_drag_last = (x, y)
                    self.route_selection_box = None
                    return

        radius = self.hex_size * self.zoom
        insert_distance = max(8, radius * 0.14)
        nearest = None
        for stroke_index, stroke in enumerate(paths):
            for point_index in range(len(stroke) - 1):
                start = self.route_point_to_canvas(stroke[point_index])
                end = self.route_point_to_canvas(stroke[point_index + 1])
                dx, dy = end[0] - start[0], end[1] - start[1]
                length_squared = dx * dx + dy * dy
                fraction = (
                    0
                    if length_squared == 0
                    else max(
                        0,
                        min(
                            1,
                            ((x - start[0]) * dx + (y - start[1]) * dy)
                            / length_squared,
                        ),
                    )
                )
                px, py = start[0] + fraction * dx, start[1] + fraction * dy
                distance = math.hypot(x - px, y - py)
                if distance <= insert_distance and (
                    nearest is None or distance < nearest[0]
                ):
                    nearest = (
                        distance,
                        stroke_index,
                        point_index,
                        fraction,
                    )
        if nearest is None:
            self.selected_route_point = None
            self.selected_route_points.clear()
            self.route_drag_mode = "box"
            self.route_drag_last = (x, y)
            self.route_selection_box = (x, y, x, y)
            return
        _, stroke_index, point_index, fraction = nearest
        stroke = paths[stroke_index]
        start, end = stroke[point_index], stroke[point_index + 1]
        point = (
            start[0] + fraction * (end[0] - start[0]),
            start[1] + fraction * (end[1] - start[1]),
        )
        self._begin_undo_action()
        stroke.insert(point_index + 1, point)
        self.selected_route_point = (stroke_index, point_index + 1)
        self.selected_route_points = {self.selected_route_point}
        self.route_drag_mode = "move"
        self.route_drag_last = (x, y)
        self.route_selection_box = None

    def move_route_point(self, x, y):
        if self.route_drag_mode == "box":
            if self.route_drag_last is None:
                return
            start_x, start_y = self.route_drag_last
            self.route_selection_box = (start_x, start_y, x, y)
            self.draw_map()
            return
        if self.route_drag_mode != "move" or not self.selected_route_points:
            return
        if self.route_drag_last is None:
            return
        last_x, last_y = self.route_drag_last
        delta_x = (x - last_x) / (self.hex_size * self.zoom)
        delta_y = (y - last_y) / (self.hex_size * self.zoom)
        if delta_x == 0 and delta_y == 0:
            return
        self._begin_undo_action()
        paths = self.hex_map.paths[self.current_tool.get()]
        for stroke_index, point_index in self.selected_route_points:
            point_x, point_y = paths[stroke_index][point_index]
            paths[stroke_index][point_index] = (
                point_x + delta_x,
                point_y + delta_y,
            )
        self.route_drag_last = (x, y)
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
        previous_state = self._capture_map_state()
        self.world_generator.generate(
            self.hex_map,
            self.randomness.get(),
        )
        self._record_undo_state(previous_state)
        self.route_mode = "edit"
        self.current_route_stroke = None
        self.current_route_feature = None
        self._clear_route_selection()
        self.update_route_controls()
        self.draw_map()

    def open_coastal_water_settings(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Küstenwasser")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        frame = ttk.Frame(dialog, padding=14)
        frame.pack(fill="both", expand=True)

        ttk.Label(
            frame,
            text="Unregelmäßige, mit dem Ozean verbundene Buchten",
            wraplength=300,
        ).pack(anchor="w", pady=(0, 8))

        controls = (
            ("Häufigkeit", self.coastal_water_frequency),
            ("Eindringtiefe", self.coastal_water_depth),
            ("Küsten-Unregelmäßigkeit", self.coastal_water_irregularity),
            ("Verzweigungen", self.coastal_water_branching),
        )
        variables = []
        for label, value in controls:
            ttk.Label(frame, text=label).pack(anchor="w")
            variable = tk.IntVar(value=value)
            ttk.Scale(
                frame,
                from_=0,
                to=100,
                variable=variable,
                orient="horizontal",
                length=280,
            ).pack(fill="x", pady=(0, 5))
            variables.append(variable)

        seed_row = ttk.Frame(frame)
        seed_row.pack(fill="x", pady=(2, 8))
        ttk.Label(seed_row, text="Zufalls-Seed").pack(side="left")
        seed_var = tk.StringVar(value=str(self.coastal_water_seed))
        ttk.Entry(
            seed_row,
            textvariable=seed_var,
            width=14,
        ).pack(side="right")

        def apply_settings():
            try:
                seed = int(seed_var.get().strip())
            except ValueError:
                messagebox.showerror(
                    "Ungültiger Seed",
                    "Der Zufalls-Seed muss eine ganze Zahl sein.",
                    parent=dialog,
                )
                return

            (
                self.coastal_water_frequency,
                self.coastal_water_depth,
                self.coastal_water_irregularity,
                self.coastal_water_branching,
            ) = (variable.get() for variable in variables)
            self.coastal_water_seed = seed
            self.draw_map()
            dialog.destroy()

        button_row = ttk.Frame(frame)
        button_row.pack(fill="x", pady=(5, 0))
        ttk.Button(
            button_row,
            text="Abbrechen",
            command=dialog.destroy,
        ).pack(side="right")
        ttk.Button(
            button_row,
            text="Anwenden",
            command=apply_settings,
            style="Primary.TButton",
        ).pack(side="right", padx=(0, 6))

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
            previous_state = self._capture_map_state()
            hex_size = self.project_store.load(path, self.hex_map)
            self.hex_size = hex_size
            self._record_undo_state(previous_state)
            self.route_mode = "edit"
            self.current_route_stroke = None
            self.current_route_feature = None
            self._clear_route_selection()
            self.update_route_controls()
            self.cols = self.hex_map.cols
            self.rows = self.hex_map.rows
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
        if not self._confirm_foregrounds_before_export():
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
        if not self._confirm_foregrounds_before_export():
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
