import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app import FantasyWorldBuilder


class ExportForegroundPromptTests(unittest.TestCase):
    def _app(self, biome="Wald", generated=False):
        app = FantasyWorldBuilder.__new__(FantasyWorldBuilder)
        app.hex_map = SimpleNamespace(
            cells={(0, 0): {"biome": biome}}
        )
        app.show_terrain_foregrounds = generated
        app.generate_terrain_foregrounds = Mock()
        return app

    def test_prompts_and_generates_when_user_accepts(self):
        app = self._app()

        with patch("app.messagebox.askyesnocancel", return_value=True) as prompt:
            self.assertTrue(app._confirm_foregrounds_before_export())

        prompt.assert_called_once()
        app.generate_terrain_foregrounds.assert_called_once_with()

    def test_cancel_stops_export(self):
        app = self._app()

        with patch("app.messagebox.askyesnocancel", return_value=None):
            self.assertFalse(app._confirm_foregrounds_before_export())

        app.generate_terrain_foregrounds.assert_not_called()

    def test_skips_prompt_if_no_supported_biome_or_already_generated(self):
        for app in (self._app("Wasser"), self._app(generated=True)):
            with self.subTest(app=app), patch(
                "app.messagebox.askyesnocancel"
            ) as prompt:
                self.assertTrue(app._confirm_foregrounds_before_export())
            prompt.assert_not_called()


if __name__ == "__main__":
    unittest.main()
