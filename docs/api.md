# Hexmap Creator API-Dokumentation

Diese Übersicht beschreibt die Methoden und Funktionen der produktiven Python-Module.
Tkinter-Ereignis- und Hilfsfunktionen sind nach dem Muster `parameter` dokumentiert,
wenn sie Werte annehmen. Für Einheiten und Koordinaten gilt: Hexpositionen sind
axiale Koordinaten `(q, r)`, Zeichenkoordinaten liegen in Pixeln und Routenpunkte
werden relativ zum Hexradius gespeichert.

## app.py - FantasyWorldBuilder

Die Hauptanwendung verwaltet Tkinter-Oberfläche, Karte, Werkzeuge, Zoom, Undo und Exporte.

- `__init__(root)`: Initialisiert Zustand, Widgets, Renderer und die Standardkarte.
- `_build_ui()`: Erstellt Menü, Seitenleiste, Zeichenfläche und Tastatur-/Mausbindungen.
- `update_tool_options()`: Aktualisiert die Werkzeugoptionen für Biom-, Kartenelement- oder Routenmodus.
- `update_route_controls()`: Aktiviert oder sperrt Bleistift- und Zeichnen-beenden-Buttons.
- `route_feature_changed(event=None)`: Übernimmt einen gewählten Kartenelementtyp und aktualisiert die Routeansicht.
- `_clear_route_selection()`: Löscht ausgewählte Routenpunkte, Auswahlbox und Drag-Zustände.
- `start_route_drawing()`: Schaltet in den Zeichenmodus für Flüsse oder Straßen.
- `finish_route_drawing()`: Beendet eine Routezeichnung und übernimmt sie in den Undo-Verlauf.
- `new_map(confirm=True)`: Validiert Größe und erstellt eine neue Karte; optional mit Sicherheitsabfrage.
- `clear_map()`: Setzt alle Zellen auf Wasser und entfernt alle Kartenmerkmale und Routen.
- `change_hex_size(value)`: Aktualisiert Radius, Größenanzeige und Darstellung.
- `toggle_grid()`: Schaltet das Hexraster ein oder aus.
- `toggle_grid_opacity()`: Schaltet zwischen voller und halber Rasterdeckkraft.
- `toggle_coords()`: Schaltet die Darstellung axialer Hexkoordinaten.
- `zoom_by(factor)`: Verändert den Zoom um einen Faktor.
- `reset_zoom()`: Setzt den Zoom auf 100 Prozent.
- `zoom_at(event, factor)`: Wendet eine Zoomänderung auf die aktuelle Mausposition an.
- `_set_zoom(zoom)`: Begrenzte und verzögerte Aktualisierung des Zooms.
- `_finish_zoom_redraw()`: Führt das verzögerte vollständige Neuzeichnen nach dem Zoomen aus.
- `mouse_zoom(event)`: Übersetzt ein Mausradereignis in einen Zoomfaktor.
- `pan_begin(event)`: Beginnt das Verschieben der Zeichenfläche.
- `pan_move(event)`: Verschiebt die Zeichenfläche während der Pan-Geste.
- `cell_center(q, r)`: Liefert die absolute Pixelmitte einer Hexzelle.
- `draw_map()`: Sticht ausstehendes Zoom-Neuzeichnen ab und rendert die Karte.
- `generate_terrain_foregrounds()`: Aktiviert und erzeugt die Pflanzen-Vordergrundbilder.
- `generate_coastal_water()`: Erstellt den manuellen, seed-reproduzierbaren Küstenwasser-Layer.
- `_confirm_foregrounds_before_export()`: Prüft Vordergrundbilder und fragt vor dem Export gegebenenfalls nach.
- `_capture_map_state()`: Erstellt eine tiefe Kopie des Kartenzustands für Undo.
- `_record_undo_state(state)`: Fügt einen Zustand hinzu und begrenzt den Undo-Verlauf auf zehn Einträge.
- `_begin_undo_action()`: Speichert den Zustand zu Beginn einer zusammenhängenden Aktion.
- `_commit_undo_action()`: Übernimmt eine laufende Aktion in den Undo-Verlauf.
- `undo_action(_event=None)`: Macht die letzte Aktion rückgängig und liefert für Tkinter `"break"`.
- `delete_selected_route_point(_event=None)`: Löscht ausgewählte Routenpunkte und unvollständige Teilrouten.
- `paint_event(event)`: Behandelt Mausklicks zum Malen oder Zeichnen von Routen.
- `drag_event(event)`: Malt Zellen oder erweitert/verschiebt Routen während eines Drags.
- `pointer_release(_event)`: Schließt Mal-, Drag- oder Auswahlaktionen ab.
- `paint_cell(x, y)`: Ermittelt die getroffene Zelle und setzt Biom oder Kartenelement.
- `route_point_from_canvas(x, y)`: Wandelt absolute Canvas-Koordinaten in relative Routenkoordinaten.
- `route_point_to_canvas(point)`: Wandelt einen relativen Routenpunkt in Canvas-Koordinaten.
- `extend_route_stroke(x, y)`: Fügt einer laufenden Bleistiftroute einen Punkt hinzu.
- `select_route_point(x, y)`: Wählt einen Routenpunkt, fügt einen Punkt auf einer Strecke ein oder beginnt eine Auswahlbox.
- `move_route_point(x, y)`: Verschiebt ausgewählte Routenpunkte oder aktualisiert eine Auswahlbox.
- `find_cell(x, y)`: Liefert die von einer Pixelposition getroffene Hexzelle oder `None`.
- `generate_world()`: Ersetzt die Karte nach Bestätigung durch Zufallsterrain.
- `open_coastal_water_settings()`: Öffnet den Dialog für Küstenwasserparameter und Seed.
- `save_project()`: Speichert die Karte als JSON-Projekt.
- `load_project()`: Lädt ein JSON-Projekt und aktualisiert alle abhängigen Ansichtseinstellungen.
- `export_png()`: Exportiert die Karte als hochauflösendes PNG.
- `export_foundry()`: Exportiert PNG und passende Foundry-VTT-Szenen-JSON-Daten.

## model.py - HexMap

- `__init__(cols=18, rows=12)`: Erstellt eine Karte und initialisiert Zellen und Routen.
- `clear()`: Setzt alle Zellen auf Wasser und alle Routen leer.
- `resize(cols, rows)`: Ändert Kartengröße und ersetzt die Zellenstruktur.
- `get_cell(q, r)`: Liefert die Daten einer Zelle oder `None`.
- `get_route_edges(data, feature)`: Liefert die gespeicherten Hexkanten für ein Routenmerkmal.

## world_generator.py - WorldGenerator

- `__init__()`: Initialisiert einen privaten Zufallszahlengenerator.
- `generate(hex_map, mix_percent)`: Erzeugt zufällige Biome, Merkmale und Flusslinien.

## project_store.py - ProjectStore

- `save(path, hex_map, hex_size)`: Schreibt Version, Größe, Hexradius, Zellen und Routen als JSON.
- `load(path, hex_map)`: Validiert und lädt ein Projekt; gibt den gespeicherten Hexradius zurück.

## geometry.py

- `hex_points(cx, cy, radius)`: Erzeugt die sechs Eckpunkte eines Hexagons.
- `axial_to_pixel(q, r, radius)`: Wandelt axiale Hexkoordinaten in Pixelkoordinaten.
- `hex_neighbors(q, r)`: Liefert die sechs Nachbarpositionen für versetzte Hexzeilen.
- `curved_path(x1, y1, x2, y2, seed, bend=0.075, steps=14)`: Erzeugt eine reproduzierbare quadratische Bezierkurve.
- `edge_seed(q, r, nq, nr, feature)`: Erzeugt einen deterministischen Seed für eine Hexkante.
- `edge_index_for_neighbor(q, r, nq, nr)`: Übersetzt die Richtung zum Nachbarn in eine Kantennummer von 0 bis 5.
- `edge_midpoint(cx, cy, radius, edge)`: Liefert die Mitte einer Hexkante.
- `route_segment(cx, cy, ex, ey, seed, bend=0.045, steps=12)`: Erzeugt ein reproduzierbares, leicht gekrümmtes Segment.

## canvas_renderer.py - CanvasRenderer

- `__init__(canvas, hex_map, app)`: Initialisiert Canvas, Datenmodell und Rendering-Caches.
- `clear_photo_caches(radius)`: Leert größenabhängige Caches, wenn sich der Render-Radius ändert.
- `terrain_hex_image(biome, radius, q, r)`: Rendert eine hexförmig ausgeschnittene Terraintextur.
- `_get_terrain_image(centers, radius)`: Erstellt oder verwendet eine gecachte zusammengesetzte Terrainlage.
- `draw_grid_hex(cx, cy, radius, line_width, alpha=None)`: Zeichnet ein Hexrasterelement.
- `draw_feature(cx, cy, radius, feature)`: Zeichnet ein Karteniconsymbole oder lässt unbekannte Merkmale aus.
- `_create_image_item(x, y, photo, source, **options)`: Erstellt ein Canvas-Bild und registriert Bilddaten für Zoom.
- `_make_coastal_water_cache_key(...)`: Erzeugt einen Schlüssel aus Zellen, Zentren, Größe und Einstellungen.
- `_get_coastal_water_image(...)`: Rendert oder verwendet den gecachten Küstenwasser-Layer.
- `generate_coastal_water()`: Erstellt die Küstenwasserlage und setzt den Generierungsstatus.
- `_get_cached_coastal_water_image(...)`: Gibt den passenden Cache zurück oder markiert ihn als veraltet.
- `preview_zoom(zoom)`: Skaliert bestehende Canvas-Items für eine sofortige Zoomvorschau.
- `draw_route_stroke(points, feature, radius)`: Zeichnet eine vorbereitete Routenlinie auf dem Canvas.
- `draw_map()`: Löscht und rendert Terrain, Küste, Routen, Vordergrund, Raster und Symbole.

## png_renderer.py - PngRenderer

- `load_font(size, bold=False)`: Lädt eine bevorzugte TrueType-Schrift oder die PIL-Standardschrift.
- `__init__(hex_map, app)`: Initialisiert das Modell, App-Einstellungen und Rendering-Caches.
- `terrain_hex_image(biome, radius, q, r)`: Rendert eine hexförmig ausgeschnittene Terraintextur für den Export.
- `draw_feature(image, draw, cx, cy, radius, feature)`: Zeichnet ein Feature direkt in ein Exportbild.
- `render(scale=3, align_foundry_grid=False)`: Rendert und gibt das vollständige Export-PIL-Bild zurück.

## route_rendering.py

- `load_river_texture()`: Lädt und cached die Wassertextur für Flüsse.
- `smooth_route_points(points, feature)`: Glättet Routenpunkte mit Catmull-Rom-Interpolation oder kurzer Bezierkurve.
- `make_route_image(points, feature, radius)`: Erzeugt ein transparentes Linienbild und seine obere/linke Position.

## coastal_water.py

- `_water_texture(tile_size)`: Lädt und cached eine skaliert vorbereitete Wassertextur.
- `_bay_contour(...)`: Berechnet eine unregelmäßige, verzweigte Buchtkontur.
- `_paste_mask_max(destination, source, left, top)`: Fügt eine lokale Maske ohne Überlagerungsverlust zusammen.
- `_coast_texture_layer(...)`: Erstellt eine gekachelte Wassertextur für die Karte.
- `render_coastal_water(cells, centers, radius, image_size, origin=(0, 0), frequency=100, depth=60, irregularity=55, branching=30, seed=17)`: Rendert reproducible Küstenbuchten als transparente RGBA-Lage.

## terrain_blending.py

- `blend_compatible_biome_edges(image, cells, centers, radius, origin=(0, 0))`: Weicht gemeinsame Kanten kompatibler Biome weich ineinander über.

## terrain_foreground.py

- `load_plant(filename)`: Lädt und cached ein Pflanzenasset als RGBA-Bild.
- `resize_plant(filename, width, height)`: Cached eine skalierte Pflanzenvariante.
- `_cell_biome_mask(...)`: Erstellt eine maskierte, zusammenhängende Zellfläche für Pflanzenplatzierung.
- `_fits_interior(image, center, mask, mask_origin)`: Prüft, ob ein Pflanzenbild vollständig innerhalb des Biomgebiets liegt.
- `_place_plant(...)`: Platziert eine Pflanze an der besten geeigneten Kandidatenposition.
- `_placements_for_cell(...)`: Berechnet alle Platzierungen für eine einzelne Zelle.
- `TerrainForegroundCache.__init__()`: Initialisiert Platzierungs- und Signaturcaches.
- `TerrainForegroundCache.get_placements(cells, centers, radius)`: Liefert aktuelle Vordergrundplätze und aktualisiert veränderte Zellen.

## map_icon_utils.py

- `clip_map_icon_lower_edges(icon, left, top, cx, cy, radius)`: Schneidet untere Iconbereiche in Hexform ab.

## main.py und Legacy-Entrypoint

- `main()`: Startet das Tkinter-Fenster und die Hauptschleife.
- `Hexmap_Creator_v1.5.py`: Importiert `main()` aus `main.py` und ruft sie beim direkten Skriptstart auf.
