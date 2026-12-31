from pathlib import Path
import re
import unittest


class NavigationTest(unittest.TestCase):
    def test_shared_navigation_destinations(self):
        static = Path(__file__).resolve().parents[1] / "app" / "static"
        script = (static / "sidebar.js").read_text()
        for page in static.glob("*.html"):
            html = page.read_text()
            self.assertEqual(html.count('src="/static/sidebar.js"'), 1, page.name)
            self.assertNotIn('id="office"', html)
            self.assertNotIn('id="back"', html)
            if page.stem == "index":
                views = re.findall(r'class="view" id="(\w+)"', html)
                self.assertIn("dashboard", views)
                for view in views:
                    self.assertIn(f'["{view}",', script)
            else:
                self.assertIn(f'["{page.stem}",', script)
