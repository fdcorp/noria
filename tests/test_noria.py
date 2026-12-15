"""Tests de la logique de Noria (sans souris ni écran). Lancer : python3 -m unittest discover -s tests -v"""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_TMP = tempfile.mkdtemp(prefix="noria-test-")
os.environ["XDG_CONFIG_HOME"] = _TMP + "/config"
os.environ["XDG_STATE_HOME"] = _TMP + "/state"
os.environ["XDG_RUNTIME_DIR"] = _TMP + "/run"
Path(os.environ["XDG_RUNTIME_DIR"]).mkdir(mode=0o700)

spec = importlib.util.spec_from_file_location("noria", ROOT / "noria.py")
noria = importlib.util.module_from_spec(spec)
sys.modules["noria"] = noria
spec.loader.exec_module(noria)


class PickIndex(unittest.TestCase):
    def test_deadzone_cancels(self):
        self.assertEqual(noria.pick_index(5, 5, 6, 28), -1)
        self.assertEqual(noria.pick_index(0, 0, 6, 28), -1)

    def test_no_items(self):
        self.assertEqual(noria.pick_index(100, 0, 0, 28), -1)

    def test_six_sectors_clockwise_from_top(self):
        # (dx, dy) en pixels écran : y vers le bas. Part 0 en haut, puis sens horaire.
        self.assertEqual(noria.pick_index(0, -100, 6, 28), 0)      # haut
        self.assertEqual(noria.pick_index(87, -50, 6, 28), 1)      # 60°
        self.assertEqual(noria.pick_index(87, 50, 6, 28), 2)       # 120°
        self.assertEqual(noria.pick_index(0, 100, 6, 28), 3)       # bas
        self.assertEqual(noria.pick_index(-87, 50, 6, 28), 4)
        self.assertEqual(noria.pick_index(-87, -50, 6, 28), 5)

    def test_boundaries_belong_to_one_sector(self):
        for n in range(1, 13):
            seen = {noria.pick_index(100 * __import__("math").sin(a / 10), -100 * __import__("math").cos(a / 10), n, 10)
                    for a in range(0, 63)}
            self.assertEqual(seen, set(range(n)))

    def test_single_item_always_selected_outside_deadzone(self):
        for dx, dy in ((50, 0), (-50, 0), (0, 50), (0, -50)):
            self.assertEqual(noria.pick_index(dx, dy, 1, 28), 0)


class Config(unittest.TestCase):
    def test_sanitize_clamps_and_repairs(self):
        c = noria.sanitize({"button": "banane", "deadzone": 9999, "scale": 0, "opacity": "x",
                            "items": [{"name": "ok", "command": "true"}, {"name": ""}, "pas un dict",
                                      {"name": "sans action"}]})
        self.assertEqual(c["button"], 9)
        self.assertEqual(c["deadzone"], 120)
        self.assertEqual(c["scale"], 0.6)
        self.assertEqual(c["opacity"], noria.DEFAULTS["opacity"])
        self.assertEqual([i["name"] for i in c["items"]], ["ok"])

    def test_reserved_buttons_are_refused(self):
        for b in (1, 3, 4, 5, 6, 7):
            self.assertEqual(noria.sanitize({"button": b})["button"], 9)
        for b in (2, 8, 9, 10, 15):
            self.assertEqual(noria.sanitize({"button": b})["button"], b)

    def test_items_not_a_list(self):
        self.assertEqual(noria.sanitize({"items": "oups"})["items"], [])

    def test_roundtrip_and_old_config_skips_welcome(self):
        noria.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        noria.CONFIG_FILE.write_text(json.dumps({"button": 8, "items": [{"name": "T", "command": "true"}]}))
        cfg = noria.load_config()
        self.assertEqual(cfg["button"], 8)
        self.assertTrue(cfg["welcomed"])            # config d'une version précédente
        self.assertTrue(cfg["enabled"])
        noria.CONFIG_FILE.write_text("{ceci n'est pas du json")
        self.assertEqual(noria.load_config()["button"], 9)   # config illisible -> défauts
        noria.CONFIG_FILE.unlink()

    def test_defaults_not_shared_between_loads(self):
        a = noria.load_config()
        a["items"].append({"name": "x", "command": "y"})
        noria.CONFIG_FILE.unlink()
        self.assertEqual(noria.DEFAULTS["items"], [])


class Style(unittest.TestCase):
    def test_bad_color_falls_back(self):
        st = noria.style_from_cfg({"accent": "pas une couleur"})
        self.assertEqual(len(st["accent"]), 3)

    def test_scale_changes_pixel_size(self):
        self.assertEqual(noria.wheel_px({"scale": 1.0}), noria.BASE)
        self.assertGreater(noria.wheel_px({"scale": 1.5}), noria.BASE)


class Autostart(unittest.TestCase):
    def test_toggle(self):
        noria.set_autostart(False)
        self.assertFalse(noria.autostart_enabled())
        noria.set_autostart(True)
        self.assertTrue(noria.autostart_enabled())
        txt = noria.AUTOSTART_USER.read_text()
        self.assertIn("--daemon", txt)
        self.assertIn("Hidden=false", txt)


class Status(unittest.TestCase):
    def test_no_daemon_means_none(self):
        self.assertFalse(noria.daemon_running())
        self.assertIsNone(noria.read_status())

    def test_lock_is_exclusive(self):
        lock = noria.take_lock()
        self.assertIsNotNone(lock)
        self.assertTrue(noria.daemon_running())
        self.assertIsNone(noria.take_lock())
        noria.write_status("running", button=9)
        self.assertEqual(noria.read_status()["state"], "running")
        lock.close()
        self.assertFalse(noria.daemon_running())


class Session(unittest.TestCase):
    def test_wayland_is_reported(self):
        old = dict(os.environ)
        try:
            os.environ["XDG_SESSION_TYPE"] = "wayland"
            self.assertIn("X11", noria.session_problem())
            os.environ["XDG_SESSION_TYPE"] = "x11"
            os.environ["DISPLAY"] = ":0"
            self.assertIsNone(noria.session_problem())
        finally:
            os.environ.clear()
            os.environ.update(old)


class Launch(unittest.TestCase):
    def test_missing_app_returns_false(self):
        self.assertFalse(noria.launch({"name": "fantôme", "desktop_id": "n-existe-pas.desktop"}))
        self.assertFalse(noria.launch({"name": "vide"}))


if __name__ == "__main__":
    unittest.main()
