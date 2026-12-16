#!/usr/bin/env python3
"""
Capture les vraies fenêtres de Noria (réglages, accueil, choix du bouton) pour le README.

Seul le contenu des fenêtres de Noria est photographié (jamais le bureau). Une config temporaire est
utilisée : la vraie n'est pas touchée. Les captures sont posées sur un fond neutre avec une ombre.

À lancer dans une session graphique, à la racine du projet :
    python3 docs/tools/capture_windows.py
"""
import ctypes
import ctypes.util
import importlib.util
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "img"
tmp = tempfile.mkdtemp(prefix="noria-capture-")
os.environ["XDG_CONFIG_HOME"] = tmp + "/config"      # config jetable
os.environ["XDG_STATE_HOME"] = tmp + "/state"

spec = importlib.util.spec_from_file_location("noria", ROOT / "noria.py")
noria = importlib.util.module_from_spec(spec)
spec.loader.exec_module(noria)
from gi.repository import Gdk, GLib, Gtk  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402


def polish(pb, name):
    """Pixbuf -> PNG : coins arrondis, ombre, fond dégradé."""
    w, h = pb.get_width(), pb.get_height()
    img = Image.frombytes("RGBA" if pb.get_has_alpha() else "RGB", (w, h), pb.get_pixels(), "raw",
                          "RGBA" if pb.get_has_alpha() else "RGB", pb.get_rowstride()).convert("RGBA")
    pad = 56
    W, H = w + 2 * pad, h + 2 * pad
    bg = Image.new("RGB", (W, H))
    px = bg.load()
    for y in range(H):
        for x in range(W):
            t = (x / W + y / H) / 2
            px[x, y] = (int(18 + 34 * t), int(24 + 12 * t), int(46 + 30 * t))
    bg = bg.convert("RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=12, fill=255)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((pad, pad + 14, pad + w, pad + h + 14), radius=14, fill=(0, 0, 0, 150))
    bg = Image.alpha_composite(bg, shadow.filter(ImageFilter.GaussianBlur(20)))
    bg.paste(img, (pad, pad), mask)
    bg.convert("RGB").save(OUT / name, optimize=True)
    print("capturé :", name, f"{w}x{h}")


def grab(window, name):
    gw = window.get_window()
    pb = Gdk.pixbuf_get_from_window(gw, 0, 0, gw.get_width(), gw.get_height())
    polish(pb, name)


def press_button(n):
    """Simule un appui sur le bouton n de la souris (XTest) — pour montrer la détection."""
    x = ctypes.CDLL(ctypes.util.find_library("X11"))
    t = ctypes.CDLL(ctypes.util.find_library("Xtst"))
    x.XOpenDisplay.restype = ctypes.c_void_p
    d = ctypes.c_void_p(x.XOpenDisplay(None))
    t.XTestFakeButtonEvent(d, n, 1, 0)
    x.XFlush(d)
    GLib.timeout_add(150, lambda: (t.XTestFakeButtonEvent(d, n, 0, 0), x.XFlush(d), False)[2])


def dialogs():
    return [w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Dialog) and w.get_visible()]


def main():
    app = Gtk.Application(application_id="org.noria.Capture")
    app.register(None)
    win = noria.Settings(app)
    win.set_default_size(980, 1000)
    win.show_all()
    win.select(2)

    def step_settings():
        grab(win, "reglages.png")
        GLib.timeout_add(400, lambda: (win.show_welcome(), step_button(), False)[2])
        GLib.timeout_add(1500, step_welcome)
        return False

    def step_welcome():
        d = dialogs()
        if d:
            grab(d[0], "accueil.png")
            d[0].response(Gtk.ResponseType.OK)
        return False

    def step_button():
        GLib.timeout_add(300, lambda: (win.on_change_button(None), Gtk.main_quit(), False)[2])
        GLib.timeout_add(1500, lambda: (press_button(9), False)[1])
        GLib.timeout_add(3000, step_button_capture)

    def step_button_capture():
        d = dialogs()
        if d:
            grab(d[0], "bouton.png")
            d[0].response(Gtk.ResponseType.CANCEL)
        return False

    GLib.timeout_add(1800, step_settings)
    Gtk.main()


if __name__ == "__main__":
    main()
