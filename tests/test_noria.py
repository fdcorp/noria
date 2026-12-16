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


class FakeApp:
    def __init__(self, did, wm=None):
        self.did, self.wm = did, wm

    def get_id(self):
        return self.did

    def get_startup_wm_class(self):
        return self.wm


class FocusExisting(unittest.TestCase):
    def setUp(self):
        self.ff = FakeApp("org.mozilla.firefox.desktop", "firefox")
        self.nau = FakeApp("org.gnome.Nautilus.desktop")
        self.index = ({"firefox": self.ff, "org.mozilla.firefox": self.ff, "org.gnome.nautilus": self.nau}, {})

    def test_default_on_and_sanitized(self):
        self.assertTrue(noria.sanitize({})["focus_existing"])
        self.assertFalse(noria.sanitize({"focus_existing": False})["focus_existing"])

    def test_no_window_means_launch(self):
        wins = [W(1, cls="org.gnome.Nautilus")]
        self.assertIsNone(noria.find_app_window(wins, self.index, self.ff, []))
        self.assertIsNone(noria.find_app_window([], self.index, self.ff, []))

    def test_finds_by_window_class(self):
        wins = [W(1, cls="org.gnome.Nautilus"), W(2, cls="firefox")]
        self.assertEqual(noria.find_app_window(wins, self.index, self.ff, [])["id"], 2)

    def test_finds_by_other_class_spelling(self):
        # le .desktop dit « firefox » mais la fenêtre se présente par l'id du .desktop
        wins = [W(3, cls="Navigator", app_id="org.mozilla.firefox")]
        self.assertEqual(noria.find_app_window(wins, self.index, self.ff, [])["id"], 3)

    def test_several_windows_take_most_recent(self):
        wins = [W(1, cls="firefox"), W(2, cls="firefox"), W(3, cls="firefox")]
        self.assertEqual(noria.find_app_window(wins, self.index, self.ff, [2, 3, 1])["id"], 2)
        self.assertEqual(noria.find_app_window(wins, self.index, self.ff, [])["id"], 1)    # sans historique : la 1re

    def test_unknown_window_does_not_match(self):
        self.assertIsNone(noria.find_app_window([W(1, cls="autre chose")], self.index, self.ff, [1]))


class IconStyle(unittest.TestCase):
    def _pixbuf(self, rgba, w=4, h=3):
        from gi.repository import GdkPixbuf, GLib
        data = bytes(rgba) * (w * h)
        return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(data), GdkPixbuf.Colorspace.RGB, True, 8, w, h, w * 4)

    def test_default_is_color(self):
        self.assertEqual(noria.sanitize({})["icon_style"], "color")
        self.assertFalse(noria.style_from_cfg(noria.sanitize({}))["mono"])

    def test_mono_is_kept_and_garbage_repaired(self):
        self.assertEqual(noria.sanitize({"icon_style": "mono"})["icon_style"], "mono")
        self.assertTrue(noria.style_from_cfg({"icon_style": "mono"})["mono"])
        for bad in ("noir", 3, None, ["mono"]):
            self.assertEqual(noria.sanitize({"icon_style": bad})["icon_style"], "color")

    def test_mono_pixbuf_is_gray_keeps_alpha_and_is_cached(self):
        pb = self._pixbuf([200, 30, 30, 128])                 # rouge à moitié transparent
        m = noria.monochrome(pb)
        px = m.get_pixels()
        self.assertEqual((m.get_width(), m.get_height()), (4, 3))
        self.assertTrue(m.get_has_alpha())
        r, g, b, a = px[0], px[1], px[2], px[3]
        self.assertEqual((r, g), (g, b))                        # gris : R = G = B
        self.assertEqual(a, 128)                                # transparence conservée
        self.assertIs(noria.monochrome(pb), m)                  # cache

    def test_black_stays_visible_and_white_stays_white(self):
        black = noria.monochrome(self._pixbuf([0, 0, 0, 255])).get_pixels()[0]
        white = noria.monochrome(self._pixbuf([255, 255, 255, 255])).get_pixels()[0]
        self.assertGreater(black, 60)
        self.assertEqual(white, 255)

    def test_rgb_without_alpha_and_none(self):
        from gi.repository import GdkPixbuf, GLib
        pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes([10, 200, 10]) * 4), GdkPixbuf.Colorspace.RGB,
                                             False, 8, 2, 2, 6)
        self.assertEqual(noria.monochrome(pb).get_pixels()[3], 255)
        self.assertIsNone(noria.monochrome(None))

    def test_item_pixbuf_and_wheel_draw_in_both_styles(self):
        import cairo
        items = [{"name": f"a{i}", "pixbuf": self._pixbuf([20 * i, 100, 200, 255], 48, 48)} for i in range(5)]
        self.assertIsNot(noria.item_pixbuf(items[0], True), items[0]["pixbuf"])
        self.assertIs(noria.item_pixbuf(items[0], False), items[0]["pixbuf"])
        for mono in (False, True):
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 400)
            noria.draw_wheel(cairo.Context(surf), items, 1, (0, -60), 1.0, 28,
                             noria.style_from_cfg({"icon_style": "mono" if mono else "color"}), 400)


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


def W(i, cls="App", title="", hidden=False, **kw):
    return {"id": i, "cls": cls, "inst": cls.lower(), "title": title, "app_id": "", "hidden": hidden, **kw}


class SwitcherConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = noria.sanitize({"items": []})
        self.assertTrue(cfg["switcher"])
        self.assertEqual((cfg["button"], cfg["switcher_button"]), (9, 8))

    def test_same_button_is_repaired(self):
        cfg = noria.sanitize({"button": 9, "switcher_button": 9})
        self.assertNotEqual(cfg["button"], cfg["switcher_button"])
        cfg = noria.sanitize({"button": 8, "switcher_button": 8})
        self.assertEqual((cfg["button"], cfg["switcher_button"]), (8, 9))

    def test_reserved_and_garbage_switcher_buttons(self):
        self.assertEqual(noria.sanitize({"switcher_button": 1})["switcher_button"], 8)
        self.assertEqual(noria.sanitize({"switcher_button": "x"})["switcher_button"], 8)
        self.assertEqual(noria.sanitize({"switcher_button": 12})["switcher_button"], 12)

    def test_switcher_can_be_turned_off(self):
        self.assertFalse(noria.sanitize({"switcher": False})["switcher"])


class WindowFilter(unittest.TestCase):
    def test_normal_window_is_kept(self):
        self.assertTrue(noria.is_switchable(set(), set()))
        self.assertTrue(noria.is_switchable({"_NET_WM_WINDOW_TYPE_NORMAL"}, {noria.HIDDEN}))   # réduite = gardée

    def test_desktop_dock_and_skip_taskbar_are_dropped(self):
        self.assertFalse(noria.is_switchable({"_NET_WM_WINDOW_TYPE_DESKTOP"}, set()))
        self.assertFalse(noria.is_switchable({"_NET_WM_WINDOW_TYPE_DOCK"}, set()))
        self.assertFalse(noria.is_switchable(set(), {noria.SKIP_TASKBAR}))


class WindowOrder(unittest.TestCase):
    wins = [W(1), W(2), W(3), W(4)]            # pile : 4 est tout en haut

    def test_current_window_is_excluded_and_previous_comes_first(self):
        out = noria.order_windows(self.wins, mru=[3, 1, 4, 2], active=3)
        self.assertEqual([w["id"] for w in out], [1, 4, 2])

    def test_unknown_windows_follow_stack_order_top_first(self):
        out = noria.order_windows(self.wins, mru=[2], active=2)
        self.assertEqual([w["id"] for w in out], [4, 3, 1])

    def test_mru_beats_stack(self):
        out = noria.order_windows(self.wins, mru=[1, 2, 3, 4], active=0)
        self.assertEqual([w["id"] for w in out], [1, 2, 3, 4])

    def test_no_windows(self):
        self.assertEqual(noria.order_windows([], [], 0), [])
        self.assertEqual(noria.order_windows([W(1)], [1], 1), [])      # seule fenêtre = la courante


class FakeInfo:
    def __init__(self, name):
        self.name = name

    def get_display_name(self):
        return self.name

    def get_icon(self):
        return None


class WindowItems(unittest.TestCase):
    def test_match_prefers_exact_ids_over_names(self):
        ff, other = FakeInfo("Firefox"), FakeInfo("Autre")
        index = ({"firefox": ff}, {"navigator": other})
        self.assertIs(noria.match_app(index, W(1, cls="firefox", inst="Navigator")), ff)
        self.assertIs(noria.match_app(index, W(1, cls="Firefox")), ff)          # insensible à la casse
        self.assertIsNone(noria.match_app(index, W(1, cls="inconnu")))

    def test_gtk_application_id_wins(self):
        calc, other = FakeInfo("Calculatrice"), FakeInfo("X")
        index = ({"org.gnome.calculator": calc, "x": other}, {})
        self.assertIs(noria.match_app(index, W(1, cls="x", app_id="org.gnome.Calculator")), calc)

    def test_pretty_class(self):
        self.assertEqual(noria.pretty_class("com.discordapp.Discord"), "Discord")
        self.assertEqual(noria.pretty_class("Dofus.x64"), "Dofus.x64")
        self.assertEqual(noria.pretty_class("my-app"), "My app")
        self.assertEqual(noria.pretty_class(""), "Fenêtre")

    def test_shorten(self):
        self.assertEqual(noria.shorten("court"), "court")
        self.assertEqual(len(noria.shorten("x" * 80)), 26)
        self.assertTrue(noria.shorten("x" * 80).endswith("…"))
        self.assertEqual(noria.shorten("  a \n b  "), "a b")

    def test_item_without_desktop_file_uses_class_name(self):
        it = noria.window_item(W(7, cls="Zorglub", title="Mon titre", hidden=True), ({}, {}))
        self.assertEqual((it["name"], it["subtitle"], it["window"], it["hidden"]), ("Zorglub", "Mon titre", 7, True))

    def test_wheel_with_window_items_draws(self):
        import cairo
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 400)
        cr = cairo.Context(surf)
        items = [noria.window_item(W(i, cls=f"app{i}", title="Un titre de fenêtre très très long"), ({}, {}))
                 for i in range(5)]
        noria.draw_wheel(cr, items, 2, (0, -60), 1.0, 28, noria.style_from_cfg({}), 400)
