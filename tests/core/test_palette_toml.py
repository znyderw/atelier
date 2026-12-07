from pathlib import Path
import sys
import tomllib
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atelier.core import palette_toml


class PaletteToml(unittest.TestCase):
    def test_simple_keys_are_bare_like_omarchy_themes(self):
        # Bar widgets parse colors.toml line by line expecting `key = "#rrggbb"`.
        text = palette_toml({'accent': '#112233', 'bright_green': '#445566', 'mode': 'dark'}).decode()
        self.assertEqual(text.splitlines(), ['accent = "#112233"', 'bright_green = "#445566"', 'mode = "dark"'])

    def test_unusual_keys_stay_quoted_and_valid(self):
        text = palette_toml({'a b': '#000000', 'x': {'y': 1}}).decode()
        self.assertIn('"a b" = "#000000"', text)
        self.assertEqual(tomllib.loads(text), {'a b': '#000000', 'x': {'y': 1}})


if __name__ == '__main__':
    unittest.main()
