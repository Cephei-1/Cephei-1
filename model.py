class HexMap:
    def __init__(self, cols=18, rows=12):
        """Initialize a map with the requested dimensions and empty route data."""
        self.cols = cols
        self.rows = rows
        self.paths = {"Fluss": [], "Straße": []}
        self.cells = {}
        self.clear()

    def clear(self):
        """Reset every cell to water and remove all routes."""
        self.paths = {"Fluss": [], "Straße": []}
        self.cells = {
            (q, r): {
                "biome": "Wasser",
                "feature": "Keins",
                "routes": {"Fluss": [], "Straße": []},
            }
            for r in range(self.rows)
            for q in range(self.cols)
        }

    def resize(self, cols, rows):
        """Change the dimensions and recreate all cells."""
        self.cols = cols
        self.rows = rows
        self.clear()

    def get_cell(self, q, r):
        """Return the cell data at axial coordinates ``(q, r)``, or ``None``."""
        return self.cells.get((q, r))

    def get_route_edges(self, data, feature):
        """Return the stored route edge indices for a cell and route feature."""
        routes = data.get("routes")
        if isinstance(routes, dict):
            return set(routes.get(feature, []))
        if data.get("feature") == feature:
            return set(range(6))
        return set()
