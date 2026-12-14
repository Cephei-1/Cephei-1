class HexMap:
    def __init__(self, cols=18, rows=12):
        self.cols = cols
        self.rows = rows
        self.paths = {"Fluss": [], "Straße": []}
        self.cells = {}
        self.clear()

    def clear(self):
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
        self.cols = cols
        self.rows = rows
        self.clear()

    def get_cell(self, q, r):
        return self.cells.get((q, r))

    def get_route_edges(self, data, feature):
        routes = data.get("routes")
        if isinstance(routes, dict):
            return set(routes.get(feature, []))
        if data.get("feature") == feature:
            return set(range(6))
        return set()
