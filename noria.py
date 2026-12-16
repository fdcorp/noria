#!/usr/bin/env python3
"""
Noria — roue de lancement d'applications pour la souris (Linux / X11).

  - Reste appuyé sur le bouton latéral de la souris (« suivant » par défaut)
    -> une roue d'applications apparaît autour du curseur.
  - Bouge la souris dans la direction d'une appli, puis relâche le bouton
    -> l'appli se lance. Relâcher au centre = annuler.

  - Le bouton « précédent » ouvre, lui, une roue de tes fenêtres ouvertes (comme Alt+Tab) :
    relâche sur l'une d'elles pour y aller.

Utilisation (noria --help pour la liste complète) :
  noria              démarre Noria si besoin et ouvre les réglages (lanceur du menu)
  noria --daemon     lance seulement le démon (démarrage de session)
  noria --status     affiche l'état
"""
import argparse
import ctypes
import ctypes.util
import fcntl
import json
import logging
import logging.handlers
import math
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

VERSION = "1.3.0"
APP = "noria"
MAX_ITEMS = 12      # au-delà, les parts sont trop étroites pour être visées
log = logging.getLogger(APP)
LEGACY_APP = "radial-launcher"   # ancien nom : la config est reprise automatiquement
SETTINGS_CMD = "@settings"   # commande spéciale : ouvre les réglages
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULTS = {
    "button": 9,              # 9 = « suivant », 8 = « précédent »
    "switcher": True,         # roue des fenêtres ouvertes (comme Alt+Tab) sur un second bouton
    "switcher_button": 8,     # par défaut « précédent »
    "focus_existing": True,   # appli déjà ouverte : on revient à sa fenêtre au lieu d'en lancer une autre
    "deadzone": 28,           # pixels au centre où relâcher = annuler
    "show_delay_ms": 120,     # la roue n'apparaît qu'après ce délai (un geste rapide marche sans la voir)
    "tap_passthrough": False, # un clic court (sans bouger) renvoie le vrai bouton « suivant »
    "scale": 1.0,             # taille de la roue (0.6 à 1.6)
    "opacity": 0.88,          # opacité du fond (0.3 à 1)
    "accent": "#3385fa",      # couleur de la part visée
    "icon_style": "color",    # icônes : "color" (couleurs d'origine) ou "mono" (monochrome)
    "enabled": True,          # False = en pause : le bouton garde son action normale
    "welcomed": False,        # le message d'accueil a été vu
    "items": [],
}

# Applis proposées par défaut au premier lancement (celles qui existent sont gardées).
DEFAULT_CANDIDATES = [
    "org.mozilla.firefox.desktop", "firefox.desktop", "google-chrome.desktop",
    "org.gnome.Nautilus.desktop", "org.gnome.Terminal.desktop",
    "org.gnome.TextEditor.desktop", "org.gnome.Calculator.desktop",
    "org.gnome.Settings.desktop",
]

# ----------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------


def icon_to_str(gicon):
    if isinstance(gicon, Gio.ThemedIcon):
        names = gicon.get_names()
        return names[0] if names else "application-x-executable"
    if isinstance(gicon, Gio.FileIcon):
        return gicon.get_file().get_path() or "application-x-executable"
    return "application-x-executable"


def desktop_info(desktop_id):
    """DesktopAppInfo ou None (la construction lève une exception si l'appli n'existe pas)."""
    try:
        return Gio.DesktopAppInfo.new(desktop_id)
    except TypeError:
        return None


def item_from_appinfo(info):
    return {
        "name": info.get_display_name(),
        "icon": icon_to_str(info.get_icon()),
        "desktop_id": info.get_id(),
    }


def _num(value, default, lo, hi, cast=float):
    try:
        value = cast(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, value))


ICON_STYLES = ("color", "mono")


def sanitize(cfg):
    """Remet d'aplomb une config modifiée à la main (valeurs absurdes, applis mal formées…)."""
    d = DEFAULTS
    b = int(_num(cfg.get("button"), d["button"], 1, 31, int))
    cfg["button"] = d["button"] if b in (1, 3, 4, 5, 6, 7) else b   # clics et molette : réservés
    cfg["deadzone"] = int(_num(cfg.get("deadzone"), d["deadzone"], 8, 120, int))
    cfg["show_delay_ms"] = int(_num(cfg.get("show_delay_ms"), d["show_delay_ms"], 0, 1000, int))
    cfg["scale"] = _num(cfg.get("scale"), d["scale"], 0.6, 1.6)
    cfg["opacity"] = _num(cfg.get("opacity"), d["opacity"], 0.3, 1.0)
    cfg["accent"] = str(cfg.get("accent") or d["accent"])
    cfg["icon_style"] = cfg["icon_style"] if cfg.get("icon_style") in ICON_STYLES else d["icon_style"]
    for key in ("tap_passthrough", "enabled", "welcomed", "switcher", "focus_existing"):
        cfg[key] = bool(cfg.get(key, d[key]))
    sb = int(_num(cfg.get("switcher_button"), d["switcher_button"], 1, 31, int))
    if sb in (1, 3, 4, 5, 6, 7) or sb == cfg["button"]:        # réservé, ou déjà pris par la roue des applis
        sb = 8 if cfg["button"] != 8 else 9
    cfg["switcher_button"] = sb
    items = cfg.get("items")
    cfg["items"] = [dict(i) for i in items if isinstance(i, dict) and str(i.get("name", "")).strip()
                    and (i.get("desktop_id") or i.get("command"))] if isinstance(items, list) else []
    return cfg


def load_config():
    cfg = dict(DEFAULTS)
    cfg["items"] = []
    legacy = CONFIG_DIR.parent / LEGACY_APP / "config.json"
    if not CONFIG_FILE.exists() and legacy.exists():
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_bytes(legacy.read_bytes())
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            log.warning("config illisible (%s), valeurs par défaut", e)
            data = {}
        if isinstance(data, dict):
            data.setdefault("welcomed", True)       # config d'une version précédente : pas d'accueil
            cfg.update(data)
        return sanitize(cfg)
    # premier lancement : on remplit avec les applis trouvées
    for did in DEFAULT_CANDIDATES:
        info = desktop_info(did)
        if info and not any(i["name"] == info.get_display_name() for i in cfg["items"]):
            cfg["items"].append(item_from_appinfo(info))
    cfg["items"] = cfg["items"][:8]
    sanitize(cfg)
    save_config(cfg)
    return cfg


def save_config(cfg):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CONFIG_FILE)


# ----------------------------------------------------------------------------
# Icônes
# ----------------------------------------------------------------------------

_icon_cache = {}


def load_icon(name, size=48):
    key = (name, size)
    if key in _icon_cache:
        return _icon_cache[key]
    pb = None
    try:
        if name and os.path.isabs(name):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_size(name, size, size)
        else:
            theme = Gtk.IconTheme.get_default()
            pb = theme.load_icon(name or "application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)
    except GLib.Error:
        try:
            pb = Gtk.IconTheme.get_default().load_icon("application-x-executable", size,
                                                       Gtk.IconLookupFlags.FORCE_SIZE)
        except GLib.Error:
            pb = None
    _icon_cache[key] = pb
    return pb


# ----------------------------------------------------------------------------
# Dessin de la roue (fonction pure : sert à l'overlay, à l'aperçu et au --snapshot)
# ----------------------------------------------------------------------------

BASE = 400          # taille de référence de la roue (en pixels, à l'échelle 100 %)
R_OUT = 150
R_IN = 60
GAP = 0.03          # radians entre deux parts
DEFAULT_ACCENT = "#3385fa"


def style_from_cfg(cfg):
    c = Gdk.RGBA()
    if not c.parse(str(cfg.get("accent", DEFAULT_ACCENT))):
        c.parse(DEFAULT_ACCENT)
    return {
        "scale": max(0.6, min(1.6, float(cfg.get("scale", 1.0)))),
        "accent": (c.red, c.green, c.blue),
        "alpha": max(0.3, min(1.0, float(cfg.get("opacity", 0.88)))),
        "mono": cfg.get("icon_style") == "mono",
    }


def wheel_px(style):
    return int(BASE * style["scale"])


def pick_index(dx, dy, n, deadzone):
    """Index de la part visée par le vecteur (dx, dy), -1 si dans la zone neutre."""
    if n == 0 or math.hypot(dx, dy) < deadzone:
        return -1
    ang = math.degrees(math.atan2(dx, -dy)) % 360  # 0° = haut, sens horaire
    sector = 360 / n
    return int(((ang + sector / 2) % 360) // sector)


def _centered_text(cr, text, max_w, size, bold=True, rgba=(1, 1, 1, 1)):
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL,
                        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    ext = cr.text_extents(text)
    if ext.width > max_w:
        cr.set_font_size(size * max_w / ext.width)
        ext = cr.text_extents(text)
    cr.set_source_rgba(*rgba)
    cr.move_to(-(ext.x_bearing + ext.width / 2), -(ext.y_bearing + ext.height / 2))
    cr.show_text(text)


FALLBACK_THEMES = ("Zorin", "Adwaita", "Yaru", "breeze", "Papirus", "hicolor")   # thèmes colorés de repli
_color_cache = {}


def is_colorful(pb):
    """Vrai si l'icône contient de vraies couleurs (un thème monochrome donne des gris)."""
    if pb is None:
        return False
    ch, stride, px = pb.get_n_channels(), pb.get_rowstride(), pb.get_pixels()
    for y in range(pb.get_height()):
        for x in range(pb.get_width()):
            i = y * stride + x * ch
            if (ch < 4 or px[i + 3] > 128) and max(px[i:i + 3]) - min(px[i:i + 3]) >= 40:
                return True
    return False


def load_color_icon(name, size=48):
    """Icône « en couleurs » : celle du thème du bureau, sauf si ce thème est monochrome — on
    cherche alors la même icône dans un thème coloré (Zorin, Adwaita…)."""
    key = (name, size)
    if key in _color_cache:
        return _color_cache[key]
    pb = load_icon(name, size)
    if not is_colorful(pb) and name and not os.path.isabs(name):
        for theme_name in FALLBACK_THEMES:
            try:
                theme = Gtk.IconTheme.new()
                theme.set_custom_theme(theme_name)
                if theme.has_icon(name):
                    cand = theme.load_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
                    if is_colorful(cand):
                        pb = cand
                        break
            except GLib.Error:
                continue
    _color_cache[key] = pb
    return pb


_mono_cache = {}


def monochrome(pb):
    """Version monochrome d'une icône : niveaux de gris relevés (le noir pur resterait invisible
    sur le fond sombre de la roue), transparence conservée. Résultat mis en cache."""
    if pb is None:
        return None
    hit = _mono_cache.get(id(pb))
    if hit and hit[0] is pb:                      # on garde pb : son id ne peut pas être réutilisé
        return hit[1]
    w, h, ch, stride = pb.get_width(), pb.get_height(), pb.get_n_channels(), pb.get_rowstride()
    src = pb.get_pixels()
    out = bytearray(w * h * 4)
    for y in range(h):
        row = y * stride
        for x in range(w):
            i = row + x * ch
            r, g, b = src[i], src[i + 1], src[i + 2]
            v = int(96 + 159 * (0.299 * r + 0.587 * g + 0.114 * b) / 255)     # 0..255 -> 96..255
            o = (y * w + x) * 4
            out[o] = out[o + 1] = out[o + 2] = v
            out[o + 3] = src[i + 3] if ch == 4 else 255
    mono = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(out)), GdkPixbuf.Colorspace.RGB,
                                           True, 8, w, h, w * 4)
    if len(_mono_cache) > 400:                    # les fenêtres changent sans cesse : on borne
        _mono_cache.clear()
    _mono_cache[id(pb)] = (pb, mono)
    return mono


def item_pixbuf(item, mono=False, size=48):
    """Icône d'une part : pixbuf déjà prêt (icône d'une fenêtre) ou icône du thème."""
    if item.get("pixbuf"):
        pb = item["pixbuf"]
    else:
        pb = load_icon(item.get("icon"), size) if mono else load_color_icon(item.get("icon"), size)
    return monochrome(pb) if mono else pb


def draw_wheel(cr, items, selected, vec, progress=1.0, deadzone=28, style=None, size=None):
    """Dessine la roue centrée dans un carré de `size` pixels."""
    style = style or style_from_cfg({})
    size = size or wheel_px(style)
    alpha = style["alpha"]
    accent = style["accent"]
    n = len(items)
    ease = 1 - (1 - progress) ** 3
    cr.save()
    cr.translate(size / 2, size / 2)
    s = style["scale"] * (0.88 + 0.12 * ease)
    cr.scale(s, s)
    cr.push_group()

    if n == 0:
        cr.arc(0, 0, R_OUT, 0, 2 * math.pi)
        cr.set_source_rgba(0.11, 0.12, 0.15, alpha)
        cr.fill()
        _centered_text(cr, "Aucune appli — ouvre les réglages", 2 * R_OUT - 40, 15)
    else:
        sector = 2 * math.pi / n
        for i, item in enumerate(items):
            a_c = i * sector - math.pi / 2          # i=0 en haut, puis sens horaire
            sel = i == selected
            gap = GAP if n > 1 else 0
            a0, a1 = a_c - sector / 2 + gap / 2, a_c + sector / 2 - gap / 2
            ro = R_OUT + (9 if sel else 0)
            cr.new_path()
            cr.arc(0, 0, ro, a0, a1)
            cr.arc_negative(0, 0, R_IN, a1, a0)
            cr.close_path()
            if sel:
                cr.set_source_rgba(*accent, min(1.0, alpha + 0.08))
            else:
                cr.set_source_rgba(0.10, 0.11, 0.14, alpha)
            cr.fill_preserve()
            cr.set_source_rgba(1, 1, 1, 0.10)
            cr.set_line_width(1)
            cr.stroke()

            rm = (R_IN + R_OUT) / 2 + (5 if sel else 0)
            ix, iy = rm * math.cos(a_c), rm * math.sin(a_c)
            pb = item_pixbuf(item, style.get("mono", False))
            if pb is not None:
                k = (54 if sel else 44) / 48
                cr.save()
                cr.translate(ix, iy)
                cr.scale(k, k)
                Gdk.cairo_set_source_pixbuf(cr, pb, -pb.get_width() / 2, -pb.get_height() / 2)
                cr.paint_with_alpha(0.5 if item.get("hidden") else 1.0)      # fenêtre réduite : estompée
                cr.restore()

    # moyeu central : nom de l'appli visée + petit point dans la direction du curseur
    if n:
        cr.arc(0, 0, R_IN - 6, 0, 2 * math.pi)
        cr.set_source_rgba(0.07, 0.08, 0.10, min(1.0, alpha + 0.04))
        cr.fill()
        if 0 <= selected < n:
            w_hub = 2 * (R_IN - 6) - 14
            sub = items[selected].get("subtitle")
            if sub:
                cr.save()
                cr.translate(0, -9)
                _centered_text(cr, items[selected]["name"], w_hub, 13)
                cr.restore()
                cr.save()
                cr.translate(0, 10)
                _centered_text(cr, sub, w_hub, 10, bold=False, rgba=(1, 1, 1, 0.62))
                cr.restore()
            else:
                _centered_text(cr, items[selected]["name"], w_hub, 14)
        else:
            _centered_text(cr, "annuler", 2 * (R_IN - 6) - 20, 12, bold=False, rgba=(1, 1, 1, 0.45))
        d = math.hypot(*vec)
        if d >= deadzone:
            cr.arc(vec[0] / d * (R_IN - 11), vec[1] / d * (R_IN - 11), 3, 0, 2 * math.pi)
            cr.set_source_rgba(*accent, 1)
            cr.fill()

    cr.pop_group_to_source()
    cr.paint_with_alpha(ease)
    cr.restore()


# ----------------------------------------------------------------------------
# Fenêtre overlay : transparente, au-dessus de tout, insensible à la souris
# ----------------------------------------------------------------------------


class Overlay(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)   # override-redirect : ne vole jamais le focus
        self.set_app_paintable(True)
        vis = self.get_screen().get_rgba_visual()
        if vis:
            self.set_visual(vis)
        self.set_decorated(False)
        self.set_accept_focus(False)
        self.set_skip_taskbar_hint(True)
        self.set_keep_above(True)
        self.set_resizable(False)
        self.items, self.selected, self.vec, self.deadzone = [], -1, (0, 0), 28
        self.style, self.size = style_from_cfg({}), BASE
        self.t0 = 0.0
        self._tick_id = 0
        self.connect("draw", self._on_draw)
        self.connect("realize", lambda w: w.get_window().input_shape_combine_region(cairo.Region(), 0, 0))

    def popup(self, cx, cy, items, deadzone, style):
        self.items, self.selected, self.vec, self.deadzone = items, -1, (0, 0), deadzone
        self.style, self.size = style, wheel_px(style)
        self.set_size_request(self.size, self.size)
        self.resize(self.size, self.size)
        s = self.get_scale_factor() or 1
        self.move(int(cx / s - self.size / 2), int(cy / s - self.size / 2))
        self.t0 = time.monotonic()
        self.show()
        if not self._tick_id:
            self._tick_id = GLib.timeout_add(16, self._tick)

    def update(self, selected, vec):
        self.selected, self.vec = selected, vec
        self.queue_draw()

    def _tick(self):
        self.queue_draw()
        if time.monotonic() - self.t0 >= 0.15 or not self.get_visible():
            self._tick_id = 0
            return False
        return True

    def _on_draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        p = min(1.0, (time.monotonic() - self.t0) / 0.12)
        draw_wheel(cr, self.items, self.selected, self.vec, p, self.deadzone, self.style, self.size)
        return False


# ----------------------------------------------------------------------------
# Accès X11 (ctypes, aucune dépendance Python à installer)
# ----------------------------------------------------------------------------

ButtonPress, ButtonRelease, MotionNotify, PropertyNotify, ClientMessage = 4, 5, 6, 28, 33
ButtonPressMask, ButtonReleaseMask, PointerMotionMask = 1 << 2, 1 << 3, 1 << 6
PropertyChangeMask, SubstructureNotifyMask, SubstructureRedirectMask = 1 << 22, 1 << 19, 1 << 20
AnyModifier, GrabModeAsync, AnyPropertyType = 1 << 15, 1, 0


class XButtonEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("root", ctypes.c_ulong),
                ("subwindow", ctypes.c_ulong), ("time", ctypes.c_ulong),
                ("x", ctypes.c_int), ("y", ctypes.c_int), ("x_root", ctypes.c_int),
                ("y_root", ctypes.c_int), ("state", ctypes.c_uint), ("button", ctypes.c_uint),
                ("same_screen", ctypes.c_int)]


class XMotionEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("root", ctypes.c_ulong),
                ("subwindow", ctypes.c_ulong), ("time", ctypes.c_ulong),
                ("x", ctypes.c_int), ("y", ctypes.c_int), ("x_root", ctypes.c_int),
                ("y_root", ctypes.c_int), ("state", ctypes.c_uint), ("is_hint", ctypes.c_char),
                ("same_screen", ctypes.c_int)]


class XPropertyEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("atom", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("state", ctypes.c_int)]


class XClientMessageEvent(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5)]


class XEvent(ctypes.Union):
    _fields_ = [("type", ctypes.c_int), ("xbutton", XButtonEvent), ("xmotion", XMotionEvent),
                ("xproperty", XPropertyEvent), ("xclient", XClientMessageEvent), ("pad", ctypes.c_long * 24)]


_XErrorHandler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


class XConn:
    def __init__(self):
        lib = ctypes.util.find_library("X11")
        if not lib:
            raise RuntimeError("libX11 introuvable")
        self.x = x = ctypes.CDLL(lib)
        vp, ul, ui, i = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_uint, ctypes.c_int
        x.XOpenDisplay.restype, x.XOpenDisplay.argtypes = vp, [ctypes.c_char_p]
        x.XDefaultRootWindow.restype, x.XDefaultRootWindow.argtypes = ul, [vp]
        x.XGrabButton.argtypes = [vp, ui, ui, ul, i, ui, i, i, ul, ul]
        x.XUngrabButton.argtypes = [vp, ui, ui, ul]
        x.XPending.restype, x.XPending.argtypes = i, [vp]
        x.XNextEvent.argtypes = [vp, ctypes.POINTER(XEvent)]
        x.XConnectionNumber.restype, x.XConnectionNumber.argtypes = i, [vp]
        x.XSync.argtypes = [vp, i]
        x.XFlush.argtypes = [vp]
        x.XSetErrorHandler.restype, x.XSetErrorHandler.argtypes = ctypes.c_void_p, [_XErrorHandler]
        x.XInternAtom.restype, x.XInternAtom.argtypes = ul, [vp, ctypes.c_char_p, i]
        x.XGetWindowProperty.restype = i
        x.XGetWindowProperty.argtypes = [vp, ul, ul, ctypes.c_long, ctypes.c_long, i, ul,
                                         ctypes.POINTER(ul), ctypes.POINTER(i), ctypes.POINTER(ul),
                                         ctypes.POINTER(ul), ctypes.POINTER(ctypes.POINTER(ctypes.c_ubyte))]
        x.XFree.argtypes = [vp]
        x.XSendEvent.restype, x.XSendEvent.argtypes = i, [vp, ul, i, ctypes.c_long, ctypes.POINTER(XEvent)]
        x.XSelectInput.argtypes = [vp, ul, ctypes.c_long]
        self.dpy = x.XOpenDisplay(None)
        if not self.dpy:
            raise RuntimeError("impossible d'ouvrir l'écran X11 (DISPLAY ?)")
        self.root = x.XDefaultRootWindow(self.dpy)
        self.fd = x.XConnectionNumber(self.dpy)
        self.xtst = None
        tl = ctypes.util.find_library("Xtst")
        if tl:
            self.xtst = ctypes.CDLL(tl)
            self.xtst.XTestFakeButtonEvent.argtypes = [vp, ui, i, ul]
            self.xtst.XTestFakeMotionEvent.argtypes = [vp, i, i, i, ul]
        self._errors = 0
        self._atoms = {}
        # Les erreurs X (fenêtre disparue, bouton déjà capturé…) sont comptées, jamais fatales :
        # sans ce gestionnaire, Xlib quitterait tout le programme.
        self._handler = _XErrorHandler(self._on_error)  # garder une référence !
        x.XSetErrorHandler(self._handler)

    def _on_error(self, _dpy, _ev):
        self._errors += 1
        return 0

    def grab(self, button):
        """Capture passive du bouton sur tout l'écran. False si quelqu'un d'autre l'a déjà."""
        self._errors = 0
        mask = ButtonPressMask | ButtonReleaseMask | PointerMotionMask
        self.x.XGrabButton(self.dpy, button, AnyModifier, self.root, 0, mask,
                           GrabModeAsync, GrabModeAsync, 0, 0)
        self.x.XSync(self.dpy, 0)
        return self._errors == 0

    def ungrab(self, button):
        self.x.XUngrabButton(self.dpy, button, AnyModifier, self.root)
        self.x.XFlush(self.dpy)

    def pending(self):
        return self.x.XPending(self.dpy)

    def next_event(self, ev):
        self.x.XNextEvent(self.dpy, ctypes.byref(ev))

    def fake_click(self, button):
        if not self.xtst:
            return
        self.xtst.XTestFakeButtonEvent(self.dpy, button, 1, 0)
        self.xtst.XTestFakeButtonEvent(self.dpy, button, 0, 0)
        self.x.XFlush(self.dpy)

    # -- fenêtres (norme EWMH, comprise par GNOME, KDE, XFCE, Cinnamon, i3…)
    def atom(self, name):
        a = self._atoms.get(name)
        if a is None:
            a = self._atoms[name] = self.x.XInternAtom(self.dpy, name.encode(), 0)
        return a

    def watch_root(self):
        """Demande à être prévenu quand la fenêtre active change (pour tenir l'ordre « récent d'abord »)."""
        self.x.XSelectInput(self.dpy, self.root, PropertyChangeMask)
        self.x.XFlush(self.dpy)

    def get_prop(self, win, name):
        """(format, nombre d'éléments, octets) d'une propriété, ou None si absente ou fenêtre disparue."""
        typ, fmt, n, after = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong()
        data = ctypes.POINTER(ctypes.c_ubyte)()
        self._errors = 0
        rc = self.x.XGetWindowProperty(self.dpy, win, self.atom(name), 0, 1 << 22, 0, AnyPropertyType,
                                       ctypes.byref(typ), ctypes.byref(fmt), ctypes.byref(n),
                                       ctypes.byref(after), ctypes.byref(data))
        if rc != 0 or not data:
            return None
        try:
            if typ.value == 0 or self._errors:
                return None
            unit = ctypes.sizeof(ctypes.c_long) if fmt.value == 32 else fmt.value // 8
            return fmt.value, n.value, ctypes.string_at(data, n.value * unit)
        finally:
            self.x.XFree(data)

    def prop_longs(self, win, name):
        got = self.get_prop(win, name)
        if not got or got[0] != 32:
            return []
        return list(struct.unpack(f"{got[1]}{'L'}", got[2]))

    def prop_text(self, win, name):
        got = self.get_prop(win, name)
        if not got or got[0] != 8:
            return ""
        return got[2].split(b"\0")[0].decode("utf-8", "replace").strip()

    def active_window(self):
        v = self.prop_longs(self.root, "_NET_ACTIVE_WINDOW")
        return v[0] if v else 0

    def stacking(self):
        """Identifiants de toutes les fenêtres gérées, de la plus basse à la plus haute."""
        return self.prop_longs(self.root, "_NET_CLIENT_LIST_STACKING") or self.prop_longs(self.root, "_NET_CLIENT_LIST")

    def window_icon(self, win, size=48):
        """Icône fournie par la fenêtre elle-même (_NET_WM_ICON) : pixbuf ou None."""
        got = self.get_prop(win, "_NET_WM_ICON")
        if not got or got[0] != 32:
            return None
        word = ctypes.sizeof(ctypes.c_long)
        longs, best, i = got[2], None, 0
        total = len(longs) // word
        while i + 2 <= total:
            w, h = struct.unpack_from("LL", longs, i * word)
            if w <= 0 or h <= 0 or i + 2 + w * h > total:
                break
            # on garde la plus petite icône d'au moins `size` pixels, à défaut la plus grande disponible
            if best is None or (best[0] < size and w > best[0]) or (size <= w < best[0]):
                best = (w, h, i + 2)
            i += 2 + w * h
        if not best:
            return None
        w, h, off = best
        raw = longs[off * word:(off + w * h) * word]
        out = bytearray(w * h * 4)
        out[0::4], out[1::4], out[2::4], out[3::4] = raw[2::word], raw[1::word], raw[0::word], raw[3::word]
        pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(out)), GdkPixbuf.Colorspace.RGB, True, 8,
                                             w, h, w * 4)
        return pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR) if (w, h) != (size, size) else pb

    def windows(self):
        """Fenêtres qu'un Alt+Tab proposerait, de la plus basse à la plus haute (pile des fenêtres)."""
        names = {self.atom(n): n for n in NOT_SWITCHABLE | {SKIP_TASKBAR, HIDDEN}}
        out = []
        for w in self.stacking():
            types = {names[a] for a in self.prop_longs(w, "_NET_WM_WINDOW_TYPE") if a in names}
            states = {names[a] for a in self.prop_longs(w, "_NET_WM_STATE") if a in names}
            if not is_switchable(types, states):
                continue
            cls = [c.decode("utf-8", "replace") for c in (self.get_prop(w, "WM_CLASS") or (0, 0, b""))[2].split(b"\0") if c]
            out.append({"id": w, "inst": cls[0] if cls else "", "cls": cls[1] if len(cls) > 1 else (cls[0] if cls else ""),
                        "title": self.prop_text(w, "_NET_WM_NAME") or self.prop_text(w, "WM_NAME"),
                        "app_id": self.prop_text(w, "_GTK_APPLICATION_ID"), "hidden": HIDDEN in states})
        return out

    def activate(self, win):
        """Met la fenêtre au premier plan (la sort de la réduction, change de bureau si besoin)."""
        ev = XEvent()
        ev.xclient.type = ClientMessage
        ev.xclient.window = win
        ev.xclient.message_type = self.atom("_NET_ACTIVE_WINDOW")
        ev.xclient.format = 32
        ev.xclient.data[0] = 2          # « demandé par un sélecteur de fenêtres » : jamais refusé par anti-vol de focus
        ev.xclient.data[1] = 0          # CurrentTime
        ev.xclient.data[2] = 0
        self.x.XSendEvent(self.dpy, self.root, 0, SubstructureRedirectMask | SubstructureNotifyMask, ctypes.byref(ev))
        self.x.XFlush(self.dpy)


# ----------------------------------------------------------------------------
# Roue des fenêtres : quelles fenêtres, dans quel ordre, avec quelle icône
# ----------------------------------------------------------------------------

SKIP_TASKBAR = "_NET_WM_STATE_SKIP_TASKBAR"
HIDDEN = "_NET_WM_STATE_HIDDEN"
NOT_SWITCHABLE = {f"_NET_WM_WINDOW_TYPE_{t}" for t in (
    "DESKTOP", "DOCK", "SPLASH", "MENU", "DROPDOWN_MENU", "POPUP_MENU", "TOOLTIP", "NOTIFICATION",
    "COMBO", "DND", "TOOLBAR")}


def is_switchable(types, states):
    """Une vraie fenêtre d'appli (pas le bureau, un tableau de bord, une bulle…), visible dans la barre des tâches."""
    return not (set(types) & NOT_SWITCHABLE) and SKIP_TASKBAR not in states


def order_windows(wins, mru, active):
    """Fenêtres de la roue : la plus récemment utilisée d'abord, sans la fenêtre actuelle.
    `wins` est dans l'ordre de la pile (basse -> haute) ; `mru` = identifiants, récents d'abord.
    La première part est donc « la fenêtre d'avant » : un petit geste vers le haut fait un aller-retour."""
    rank = {w: i for i, w in enumerate(mru)}
    far = len(mru) + 1
    keyed = [(rank.get(w["id"], far), -pos, w) for pos, w in enumerate(wins) if w["id"] != active]
    return [w for _r, _p, w in sorted(keyed, key=lambda t: (t[0], t[1]))]


def build_app_index():
    """Index des applis installées pour retrouver la fiche (nom, icône) d'une fenêtre."""
    strong, weak = {}, {}
    for info in Gio.AppInfo.get_all():
        if not isinstance(info, Gio.DesktopAppInfo):
            continue
        did = (info.get_id() or "")
        stem = did[:-8] if did.endswith(".desktop") else did
        wm = info.get_startup_wm_class()
        for key in (wm, stem):
            if key:
                strong.setdefault(key.lower(), info)
        if info.get_nodisplay():
            continue
        exe = os.path.basename(info.get_executable() or "")
        for key in (info.get_name(), stem.split(".")[-1], exe):
            if key:
                weak.setdefault(key.lower(), info)
    return strong, weak


def match_app(index, win):
    """DesktopAppInfo correspondant à la fenêtre, ou None."""
    strong, weak = index
    keys = [k.lower() for k in (win.get("app_id"), win.get("cls"), win.get("inst")) if k]
    for table in (strong, weak):
        for k in keys:
            if k in table:
                return table[k]
    return None


def app_keys(info):
    """Noms (minuscules) sous lesquels les fenêtres d'une appli se présentent : classe de fenêtre, id du .desktop."""
    did = info.get_id() or ""
    stem = did[:-8] if did.endswith(".desktop") else did
    return {k.lower() for k in (info.get_startup_wm_class(), stem) if k}


def find_app_window(wins, index, info, mru):
    """Fenêtre déjà ouverte de l'appli `info` (la plus récemment utilisée), ou None.
    `wins` : dictionnaires de XConn.windows() ; `mru` : identifiants de fenêtres, récents d'abord."""
    keys = app_keys(info)
    found = []
    for w in wins:
        m = match_app(index, w)
        if (m is not None and m.get_id() == info.get_id()) or \
                keys & {k.lower() for k in (w.get("app_id"), w.get("cls"), w.get("inst")) if k}:
            found.append(w)
    if not found:
        return None
    rank = {w: i for i, w in enumerate(mru)}
    far = len(mru) + 1
    return min(found, key=lambda w: rank.get(w["id"], far))


def pretty_class(cls):
    """« com.discordapp.Discord » -> « Discord », « Dofus.x64 » -> « Dofus.x64 »."""
    parts = cls.split(".")
    if len(parts) >= 3 and parts[0].lower() in ("com", "org", "net", "io", "fr", "de", "app", "dev"):
        cls = parts[-1]
    cls = cls.replace("-", " ").replace("_", " ").strip()
    return cls[:1].upper() + cls[1:] if cls else "Fenêtre"


def shorten(text, n=26):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def window_item(win, index, xconn=None):
    """Part de la roue pour une fenêtre : nom de l'appli, titre en sous-titre, icône."""
    info = match_app(index, win)
    item = {"name": info.get_display_name() if info else pretty_class(win.get("cls") or win.get("inst") or ""),
            "subtitle": shorten(win.get("title", "")), "window": win["id"], "hidden": bool(win.get("hidden")),
            "icon": icon_to_str(info.get_icon()) if info else "application-x-executable"}
    if not info and xconn is not None:
        try:
            pb = xconn.window_icon(win["id"])
        except (ValueError, GLib.Error, struct.error):
            pb = None
        if pb:
            item["pixbuf"] = pb
        else:
            theme = Gtk.IconTheme.get_default()
            for guess in (win.get("cls"), win.get("inst")):
                if guess and theme.has_icon(guess.lower()):
                    item["icon"] = guess.lower()
                    break
    return item


# ----------------------------------------------------------------------------
# Système : session, notifications, état du démon, démarrage automatique
# ----------------------------------------------------------------------------

SCRIPT = os.path.abspath(__file__)
def _runtime_dir():
    """Dossier du verrou/état : toujours le même pour un utilisateur, même si l'environnement diffère."""
    d = os.environ.get("XDG_RUNTIME_DIR")
    if d:
        return Path(d)
    run = Path(f"/run/user/{os.getuid()}")
    return run if run.is_dir() else Path(f"/tmp/{APP}-{os.getuid()}")


RUNTIME_DIR = _runtime_dir()
LOCK_FILE = RUNTIME_DIR / f"{APP}.lock"
STATUS_FILE = RUNTIME_DIR / f"{APP}.status"
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / APP
LOG_FILE = STATE_DIR / f"{APP}.log"
AUTOSTART_USER = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart" / f"{APP}.desktop"
AUTOSTART_SYSTEM = Path("/etc/xdg/autostart") / f"{APP}.desktop"

AUTOSTART_TEMPLATE = """[Desktop Entry]
Type=Application
Name=Noria
Comment=Roue d'applications sur le bouton latéral de la souris
Exec={exec}
Icon=noria
NoDisplay=true
X-GNOME-Autostart-enabled={enabled}
X-GNOME-Autostart-Delay=2
Hidden={hidden}
"""


def setup_logging(to_file=True, to_stderr=False):
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
    if to_file:
        try:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            h = logging.handlers.RotatingFileHandler(LOG_FILE, maxBytes=200_000, backupCount=1, encoding="utf-8")
            h.setFormatter(fmt)
            log.addHandler(h)
        except OSError:
            to_stderr = True
    if to_stderr:
        h = logging.StreamHandler(sys.stderr)
        h.setFormatter(logging.Formatter("[noria] %(message)s"))
        log.addHandler(h)


def session_problem():
    """Message d'erreur si la session ne permet pas à Noria de fonctionner, sinon None."""
    if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
        return ("Noria a besoin d'une session X11 (Xorg) et non de Wayland. À l'écran de connexion, "
                "clique sur la roue crantée et choisis la session « … sur Xorg ».")
    if not os.environ.get("DISPLAY"):
        return "Aucun écran graphique disponible (variable DISPLAY absente)."
    return None


def spawn(argv):
    """Lance un programme détaché (sans zombie, sans bloquer)."""
    try:
        p = subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        log.warning("lancement impossible %s: %s", argv, e)
        return False
    try:
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, lambda *a: None)
    except Exception:  # noqa: BLE001 — pas de boucle GLib active (mode CLI) : pas grave
        pass
    return True


def notify(title, body=""):
    if shutil.which("notify-send"):
        spawn(["notify-send", "-a", "Noria", "-i", "noria", title, body])


def daemon_running():
    """Vrai si un démon Noria tient le verrou (on teste sans le garder)."""
    try:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOCK_FILE, "a") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            fcntl.flock(f, fcntl.LOCK_UN)
            return False
    except OSError:
        return False


def take_lock():
    try:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
        f = open(LOCK_FILE, "w")
    except OSError:
        return None
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def write_status(state, **info):
    """state : running | paused | error — lu par la fenêtre de réglages."""
    data = {"state": state, "pid": os.getpid(), "version": VERSION, **info}
    try:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        tmp = STATUS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(STATUS_FILE)
    except OSError as e:
        log.warning("état non écrit: %s", e)


def read_status():
    if not daemon_running():
        return None
    try:
        return json.loads(STATUS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "running"}


def ensure_daemon():
    """Démarre le démon s'il ne tourne pas. Renvoie True si on vient de le lancer."""
    if daemon_running():
        return False
    return spawn([sys.executable, SCRIPT, "--daemon"])


def autostart_enabled():
    if AUTOSTART_USER.exists():
        try:
            txt = AUTOSTART_USER.read_text(encoding="utf-8")
        except OSError:
            return False
        off = re.search(r"^\s*Hidden\s*=\s*true\s*$", txt, re.M | re.I) or \
            re.search(r"^\s*X-GNOME-Autostart-enabled\s*=\s*false\s*$", txt, re.M | re.I)
        return not off
    return AUTOSTART_SYSTEM.exists()


def set_autostart(enabled):
    AUTOSTART_USER.parent.mkdir(parents=True, exist_ok=True)
    AUTOSTART_USER.write_text(AUTOSTART_TEMPLATE.format(
        exec=f"{shlex.quote(SCRIPT)} --daemon",
        enabled="true" if enabled else "false", hidden="false" if enabled else "true"), encoding="utf-8")


# ----------------------------------------------------------------------------
# Lancement des applis
# ----------------------------------------------------------------------------


def launch(item):
    """Lance l'appli. Renvoie False si ça n'a pas pu démarrer."""
    cmd = item.get("command")
    if cmd == SETTINGS_CMD:
        return spawn([sys.executable, SCRIPT, "--settings"])
    did = item.get("desktop_id")
    if did:
        info = desktop_info(did)
        if info:
            ctx = Gdk.Display.get_default().get_app_launch_context()
            try:
                info.launch([], ctx)
                return True
            except GLib.Error as e:
                log.warning("échec du lancement de %s: %s", did, e.message)
                return False
        log.warning("application introuvable : %s", did)
        if not cmd:
            return False
    if cmd:
        return spawn(["/bin/sh", "-c", cmd])
    return False


# ----------------------------------------------------------------------------
# Le démon
# ----------------------------------------------------------------------------


def _file_sig(path):
    try:
        st = os.stat(path)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


class Daemon:
    def __init__(self, dry_run=False):
        self.dry = dry_run
        self.cfg = load_config()
        self.cfg_sig = _file_sig(CONFIG_FILE)
        self.script_sig = _file_sig(SCRIPT)
        self.x = XConn()
        self.overlay = Overlay()
        self.active = False
        self.mode = "launcher"         # roue en cours : "launcher" (applis) ou "switcher" (fenêtres)
        self.items = []                # parts de la roue en cours
        self.active_btn = 0            # bouton qui tient la roue
        self.origin = (0, 0)
        self.selected = -1
        self._last_pos = (0, 0)
        self.t_press = 0.0
        self.show_id = 0
        self.scale = self.overlay.get_scale_factor() or 1
        self.enabled = True
        self.grabbed = set()           # boutons réellement capturés
        self.kinds = {}                # bouton -> "launcher" | "switcher" (ceux qu'on veut capturer)
        self._warned = set()           # boutons pour lesquels on a déjà prévenu d'un conflit
        self._read_cfg()
        self.atom_active = self.x.atom("_NET_ACTIVE_WINDOW")
        self.mru = list(reversed(self.x.stacking()))   # fenêtres, la plus récemment utilisée d'abord
        self.x.watch_root()
        self._track_active()
        GLib.io_add_watch(self.x.fd, GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN, self._on_x)
        GLib.timeout_add_seconds(2, self._tick)
        self._apply_grab()
        log.info("démarré (v%s) — bouton %s, %d applis, fenêtres : %s, %s", VERSION, self.button,
                 len(self.cfg["items"]), f"bouton {self.switcher_button}" if self.switcher else "désactivé",
                 "actif" if self.grabbed else "en pause ou en erreur")

    def _read_cfg(self):
        self.enabled = bool(self.cfg["enabled"])
        self.button = int(self.cfg["button"])
        self.switcher = bool(self.cfg["switcher"])
        self.switcher_button = int(self.cfg["switcher_button"])
        self.kinds = {}
        if self.enabled:
            self.kinds[self.button] = "launcher"
            if self.switcher:
                self.kinds[self.switcher_button] = "switcher"

    def _track_active(self):
        """Tient à jour l'ordre « le plus récent d'abord » à chaque changement de fenêtre active."""
        w = self.x.active_window()
        if w:
            if w in self.mru:
                self.mru.remove(w)
            self.mru.insert(0, w)
            del self.mru[200:]

    # -- capture du bouton selon l'état voulu
    def _apply_grab(self):
        """Fait correspondre les boutons capturés à ceux que la config demande, et publie l'état."""
        for b in list(self.grabbed):
            if b not in self.kinds:
                self.x.ungrab(b)
                self.grabbed.discard(b)
        failed = {}
        for b in self.kinds:
            if b in self.grabbed:
                continue
            if self.x.grab(b):
                self.grabbed.add(b)
            else:
                failed[b] = f"Le bouton {b} est déjà utilisé par un autre programme."
                if b not in self._warned:
                    self._warned.add(b)
                    log.error(failed[b])
                    notify("Noria : bouton indisponible", failed[b] + " Choisis-en un autre dans les réglages.")
        self._warned &= set(failed)                  # un conflit résolu pourra être signalé de nouveau
        extra = {"switcher_button": self.switcher_button if self.switcher else None}
        if not self.enabled:
            write_status("paused", button=self.button, **extra)
        elif self.button in failed:
            write_status("error", button=self.button, error=failed[self.button], **extra)
        else:
            write_status("running", button=self.button, items=len(self.cfg["items"]),
                         switcher_error=failed.get(self.switcher_button), **extra)

    # -- vérifications périodiques : mise à jour du programme, config à chaud
    def _tick(self):
        if self.active:
            return True
        sig = _file_sig(SCRIPT)
        if sig != self.script_sig and sig is not None:
            log.info("nouvelle version détectée, redémarrage")
            args = ["--daemon"] + [a for a in sys.argv[1:] if a != "--daemon"]
            for b in self.grabbed:
                self.x.ungrab(b)
            os.execv(sys.executable, [sys.executable, SCRIPT] + args)
        sig = _file_sig(CONFIG_FILE)
        if sig != self.cfg_sig:
            self.cfg_sig = sig
            self.cfg = load_config()
            was_enabled = self.enabled
            self._read_cfg()
            self._apply_grab()
            if was_enabled and not self.enabled:
                log.info("mis en pause")
            log.info("config rechargée (%d applis)", len(self.cfg["items"]))
        elif set(self.kinds) - self.grabbed:
            self._apply_grab()          # conflit de bouton : on réessaie discrètement
        return True

    # -- événements X
    def _on_x(self, _fd, _cond):
        ev = XEvent()
        while self.x.pending():
            self.x.next_event(ev)
            t = ev.type
            if t == ButtonPress and not self.active and ev.xbutton.button in self.grabbed:
                self._press(ev.xbutton.x_root, ev.xbutton.y_root, ev.xbutton.button)
            elif t == ButtonRelease and self.active and ev.xbutton.button == self.active_btn:
                self._release()
            elif t == MotionNotify and self.active:
                self._motion(ev.xmotion.x_root, ev.xmotion.y_root)
            elif t == PropertyNotify and ev.xproperty.atom == self.atom_active:
                self._track_active()
        return True

    def _window_items(self):
        """Parts de la roue des fenêtres : instantané pris au moment de l'appui."""
        wins = order_windows(self.x.windows(), self.mru, self.x.active_window())
        index = build_app_index()
        return [window_item(w, index, self.x) for w in wins[:MAX_ITEMS]]

    def _existing_window(self, item):
        """Fenêtre déjà ouverte de l'appli de cette part, ou None (aussi si on ne peut pas savoir)."""
        if not self.cfg.get("focus_existing", True) or not item.get("desktop_id"):
            return None
        info = desktop_info(item["desktop_id"])
        if info is None:
            return None
        try:
            return find_app_window(self.x.windows(), build_app_index(), info, self.mru)
        except Exception:  # noqa: BLE001 — au pire on relance l'appli comme avant
            log.exception("recherche de la fenêtre de %s impossible", item["desktop_id"])
            return None

    def _press(self, x, y, button):
        self.mode = self.kinds.get(button, "launcher")
        self.active_btn = button
        if self.mode == "switcher":
            try:
                self.items = self._window_items()
            except Exception:  # noqa: BLE001 — une fenêtre qui disparaît ne doit jamais planter le démon
                log.exception("lecture des fenêtres impossible")
                self.items = []
        else:
            self.items = self.cfg["items"]
        self.active = True
        self.origin = (x, y)
        self._last_pos = self.origin
        self.selected = -1
        self.t_press = time.monotonic()
        delay = int(self.cfg["show_delay_ms"])
        if delay <= 0:
            self._show()
        else:
            self.show_id = GLib.timeout_add(delay, self._show)

    def _show(self):
        self.show_id = 0
        if self.active and self.items:
            self.overlay.popup(*self.origin, self.items, int(self.cfg["deadzone"]), style_from_cfg(self.cfg))
            self.overlay.update(self.selected, self._vec(self._last_pos))
        return False

    def _vec(self, pos):
        return ((pos[0] - self.origin[0]) / self.scale, (pos[1] - self.origin[1]) / self.scale)

    def _motion(self, x, y):
        self._last_pos = (x, y)
        vec = self._vec((x, y))
        self.selected = pick_index(vec[0], vec[1], len(self.items), int(self.cfg["deadzone"]))
        if self.overlay.get_visible():
            self.overlay.update(self.selected, vec)

    def _release(self):
        self.active = False
        if self.show_id:
            GLib.source_remove(self.show_id)
            self.show_id = 0
        self.overlay.hide()
        self._last_pos = self.origin
        items, btn = self.items, self.active_btn
        if 0 <= self.selected < len(items):
            item = items[self.selected]
            if self.mode == "switcher":
                if self.dry:
                    print(f"ACTIVATE {item['name']} | {item.get('subtitle', '')}", flush=True)
                else:
                    self.x.activate(item["window"])
            elif (win := self._existing_window(item)) is not None:
                if self.dry:
                    print(f"FOCUS {item['name']} | {win.get('title', '')}", flush=True)
                else:
                    self.x.activate(win["id"])
            elif self.dry:
                print(f"LAUNCH {item['name']}", flush=True)
            elif not launch(item):
                notify("Noria : impossible de lancer « %s »" % item["name"],
                       "L'application a peut-être été désinstallée. Modifie-la dans les réglages.")
        else:
            short = time.monotonic() - self.t_press < 0.3
            if short and self.cfg.get("tap_passthrough") and self.x.xtst:
                self._replay_click(btn)
                if self.dry:
                    print("TAP", flush=True)
            elif self.dry:
                print("CANCEL", flush=True)
        self.selected = -1
        self.items = []

    def _replay_click(self, button):
        # on lâche la capture le temps d'envoyer un vrai clic, puis on la reprend
        self.x.ungrab(button)
        self.x.fake_click(button)
        GLib.timeout_add(120, lambda: (self.x.grab(button), False)[1])


def run_daemon(dry_run=False):
    lock = take_lock()
    if lock is None:
        return 0                                   # déjà actif : rien à faire
    setup_logging(to_file=not dry_run, to_stderr=dry_run or sys.stderr.isatty())
    problem = session_problem()
    if problem:
        log.error(problem)
        return 2
    try:
        Daemon(dry_run=dry_run)
    except RuntimeError as e:
        log.error("démarrage impossible : %s", e)
        return 2
    quit_ = lambda *_: Gtk.main_quit()  # noqa: E731
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, quit_)  # SIGTERM
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 2, quit_)   # SIGINT
    Gtk.main()
    try:
        STATUS_FILE.unlink()
    except OSError:
        pass
    log.info("arrêté")
    return 0


# ----------------------------------------------------------------------------
# Fenêtre de réglages
# ----------------------------------------------------------------------------

def button_name(n):
    return {2: "molette (clic du milieu)", 8: "« précédent »", 9: "« suivant »"}.get(n, "bouton supplémentaire")


PREVIEW = 320


class Preview(Gtk.DrawingArea):
    """Aperçu de la roue. Clic = sélectionne, glisser une part sur une autre = échange leurs places."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.set_size_request(PREVIEW, PREVIEW)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.hover, self.drag_from, self.pos = -1, -1, (0, 0)
        self.connect("draw", self._draw)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", self._release)
        self.connect("motion-notify-event", self._motion)
        self.connect("leave-notify-event", self._leave)

    def _pstyle(self):
        st = style_from_cfg(self.win.cfg)
        st["scale"] *= 0.7            # l'aperçu garde les proportions mais tient dans le cadre
        return st

    def _index(self, x, y, anywhere=False):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        k = self._pstyle()["scale"]
        dx, dy = x - w / 2, y - h / 2
        d = math.hypot(dx, dy)
        if not anywhere and d > (R_OUT + 12) * k:
            return -1
        return pick_index(dx, dy, len(self.win.cfg["items"]), R_IN * k * 0.8)

    def _draw(self, _w, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        size = min(w, h)
        items = self.win.cfg["items"]
        st = self._pstyle()
        sel = self.hover if self.hover >= 0 else self.win.sel
        vec = (0, 0)
        if self.hover >= 0 or self.drag_from >= 0:
            vec = (self.pos[0] - w / 2, self.pos[1] - h / 2)
        cr.save()
        cr.translate((w - size) / 2, (h - size) / 2)
        draw_wheel(cr, items, sel, vec, 1.0, R_IN * st["scale"] * 0.8, st, size)
        cr.restore()
        if self.drag_from >= 0:
            pb = item_pixbuf(items[self.drag_from], st["mono"])
            if pb:
                Gdk.cairo_set_source_pixbuf(cr, pb, self.pos[0] - 24, self.pos[1] - 24)
                cr.paint_with_alpha(0.85)
        return False

    def _press(self, _w, ev):
        if ev.button == 1:
            self.drag_from = self._index(ev.x, ev.y)
            self.pos = (ev.x, ev.y)
            self.queue_draw()

    def _motion(self, _w, ev):
        self.pos = (ev.x, ev.y)
        self.hover = self._index(ev.x, ev.y, anywhere=self.drag_from >= 0)
        self.queue_draw()

    def _leave(self, _w, _ev):
        if self.drag_from < 0:
            self.hover = -1
            self.queue_draw()

    def _release(self, _w, ev):
        src, self.drag_from = self.drag_from, -1
        dst = self._index(ev.x, ev.y, anywhere=True)
        if src >= 0:
            if dst >= 0 and dst != src:
                self.win.swap(src, dst)
            else:
                self.win.select(src)
        self.hover = self._index(ev.x, ev.y)
        self.queue_draw()


class Settings(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Noria — Réglages")
        self.cfg = load_config()
        self.sel = 0 if self.cfg["items"] else -1
        self._save_id = 0
        try:                                            # tient sur les petits écrans (portables 768 px)
            work = Gdk.Display.get_default().get_primary_monitor().get_workarea().height
        except (AttributeError, TypeError):
            work = 900
        self.set_default_size(980, max(480, min(800, work - 70)))
        self.set_icon_name("noria")
        self._dead = False

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=14)
        self.add(outer)
        # ---- bandeau d'état : interrupteur + état du démon
        bar = Gtk.Box(spacing=12)
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.set_active(bool(self.cfg.get("enabled", True)))
        self.switch.connect("notify::active", lambda sw, _p: self.set_opt("enabled", sw.get_active()))
        bar.pack_start(self.switch, False, False, 0)
        name = Gtk.Label(xalign=0)
        name.set_markup("<b>Noria</b>")
        bar.pack_start(name, False, False, 0)
        self.status_lbl = Gtk.Label(xalign=0, wrap=True, hexpand=True)
        bar.pack_start(self.status_lbl, True, True, 0)
        self.start_btn = Gtk.Button(label="Démarrer")
        self.start_btn.set_no_show_all(True)
        self.start_btn.connect("clicked", lambda _b: (ensure_daemon(), None)[1])
        bar.pack_start(self.start_btn, False, False, 0)
        outer.pack_start(bar, False, False, 0)
        outer.pack_start(Gtk.Separator(), False, False, 0)

        root = Gtk.Box(spacing=18)
        outer.pack_start(root, True, True, 0)

        # ---- colonne de gauche : la liste
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.pack_start(left, True, True, 0)
        intro = Gtk.Label(
            label="Les applis de la roue. La 1re est en haut, les suivantes tournent dans le sens "
                  "des aiguilles d'une montre. Tu peux aussi les placer en les glissant sur l'aperçu.",
            xalign=0, wrap=True, max_width_chars=44)
        left.pack_start(intro, False, False, 0)
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.set_vexpand(True)
        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.listbox.connect("row-selected", self._on_row_selected)
        sw.add(self.listbox)
        left.pack_start(sw, True, True, 0)
        b_add = Gtk.Button(label="Ajouter une application…")
        b_add.connect("clicked", self.on_add_app)
        b_cmd = Gtk.Button(label="Ajouter une commande personnalisée…")
        b_cmd.connect("clicked", self.on_add_cmd)
        b_set = Gtk.Button(label="Ajouter un accès à ces réglages dans la roue (⚙)")
        b_set.connect("clicked", self.on_add_settings)
        for b in (b_add, b_cmd, b_set):
            left.pack_start(b, False, False, 0)

        # ---- colonne de droite : aperçu + apparence + options
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_right=4)
        rscroll = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.NONE)
        rscroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)    # défile seulement si l'écran est trop petit
        rscroll.set_propagate_natural_width(True)
        rscroll.add(right)
        root.pack_start(rscroll, False, False, 0)
        self.preview = Preview(self)
        right.pack_start(self.preview, False, False, 0)
        hint = Gtk.Label(label="Glisse une part sur une autre pour échanger leurs places.", xalign=0.5)
        hint.get_style_context().add_class("dim-label")
        right.pack_start(hint, False, False, 0)

        grid = Gtk.Grid(row_spacing=6, column_spacing=10)
        right.pack_start(grid, False, False, 0)
        r = 0

        def add_row(label, widget):
            nonlocal r
            grid.attach(Gtk.Label(label=label, xalign=0), 0, r, 1, 1)
            widget.set_hexpand(True)
            grid.attach(widget, 1, r, 1, 1)
            r += 1

        def slider(key, lo, hi, step, factor=1, fmt=None):
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
            sc.set_digits(0)
            sc.set_value(float(self.cfg.get(key, DEFAULTS[key])) * factor)
            if fmt:
                sc.connect("format-value", lambda _s, v: fmt % v)
            sc.connect("value-changed", lambda s: self.set_opt(key, s.get_value() / factor))
            return sc

        add_row("Taille", slider("scale", 60, 160, 5, 100, "%d %%"))
        add_row("Opacité du fond", slider("opacity", 30, 100, 5, 100, "%d %%"))
        c = Gdk.RGBA()
        c.parse(str(self.cfg.get("accent", DEFAULT_ACCENT)))
        self.color = Gtk.ColorButton.new_with_rgba(c)
        self.color.connect("color-set", lambda b: self.set_opt("accent", b.get_rgba().to_string()))
        add_row("Couleur de la part visée", self.color)
        self.mono_check = Gtk.CheckButton(label="Icônes monochromes")
        self.mono_check.set_active(self.cfg.get("icon_style") == "mono")
        self.mono_check.connect("toggled", self._on_icon_style)
        grid.attach(self.mono_check, 0, r, 2, 1)
        r += 1
        add_row("Zone neutre au centre", slider("deadzone", 10, 80, 2, 1, "%d px"))
        add_row("Délai avant d'afficher la roue", slider("show_delay_ms", 0, 500, 10, 1, "%d ms"))

        btn_box = Gtk.Box(spacing=8)
        self.btn_label = Gtk.Label(xalign=0)
        btn_box.pack_start(self.btn_label, True, True, 0)
        b_change = Gtk.Button(label="Changer…")
        b_change.connect("clicked", self.on_change_button)
        btn_box.pack_start(b_change, False, False, 0)
        add_row("Bouton de la souris", btn_box)

        self.sw_check = Gtk.CheckButton(label="Roue des fenêtres ouvertes (comme Alt+Tab)")
        self.sw_check.set_active(bool(self.cfg.get("switcher", True)))
        self.sw_check.connect("toggled", self._on_switcher_toggled)
        grid.attach(self.sw_check, 0, r, 2, 1)
        r += 1
        sw_box = Gtk.Box(spacing=8)
        self.sw_label = Gtk.Label(xalign=0)
        sw_box.pack_start(self.sw_label, True, True, 0)
        self.sw_change = Gtk.Button(label="Changer…")
        self.sw_change.connect("clicked", lambda b: self.on_change_button(b, "switcher_button"))
        sw_box.pack_start(self.sw_change, False, False, 0)
        add_row("Bouton des fenêtres", sw_box)
        self.sw_hint = Gtk.Label(label="Reste appuyé : tes fenêtres ouvertes s'affichent, la plus récente en haut. "
                                       "Relâche sur l'une d'elles pour y aller.",
                                 xalign=0, wrap=True, max_width_chars=50)
        self.sw_hint.get_style_context().add_class("dim-label")
        grid.attach(self.sw_hint, 0, r, 2, 1)
        r += 1
        self._update_btn_label()

        self.focus_check = Gtk.CheckButton(label="Appli déjà ouverte : revenir à sa fenêtre")
        self.focus_check.set_active(bool(self.cfg.get("focus_existing", True)))
        self.focus_check.connect("toggled", lambda c: self.set_opt("focus_existing", c.get_active()))
        grid.attach(self.focus_check, 0, r, 2, 1)
        r += 1
        self.chk = Gtk.CheckButton(label="Un clic bref (sans bouger) garde l'action normale du bouton")
        self.chk.set_active(bool(self.cfg.get("tap_passthrough")))
        self.chk.connect("toggled", lambda c: self.set_opt("tap_passthrough", c.get_active()))
        grid.attach(self.chk, 0, r, 2, 1)
        r += 1
        self.chk_auto = Gtk.CheckButton(label="Lancer Noria à l'ouverture de session")
        self.chk_auto.set_active(autostart_enabled())
        self.chk_auto.connect("toggled", lambda c: set_autostart(c.get_active()))
        grid.attach(self.chk_auto, 0, r, 2, 1)
        r += 1
        note = Gtk.Label(label=f"Noria {VERSION} — tout est enregistré automatiquement et pris en compte en 2 secondes.",
                         xalign=0, wrap=True, max_width_chars=50)
        note.get_style_context().add_class("dim-label")
        grid.attach(note, 0, r, 2, 1)

        self.connect("destroy", self._on_destroy)
        self.refresh()
        self._poll_status()
        GLib.timeout_add(1000, self._poll_status)

    def _on_destroy(self, _w):
        self._dead = True
        self._flush()

    # ---- enregistrement
    def _flush(self):
        if self._save_id:
            GLib.source_remove(self._save_id)
            self._save_id = 0
            save_config(self.cfg)

    def _on_icon_style(self, check):
        self.set_opt("icon_style", "mono" if check.get_active() else "color")
        self.refresh()                          # la liste des applis suit le style choisi

    def set_opt(self, key, value):
        self.cfg[key] = value
        if self._save_id:
            GLib.source_remove(self._save_id)
        self._save_id = GLib.timeout_add(300, self._do_save)
        self.preview.queue_draw()

    def _do_save(self):
        self._save_id = 0
        save_config(self.cfg)
        return False

    def changed(self):
        self._flush()
        save_config(self.cfg)
        self.refresh()

    # ---- liste
    def refresh(self):
        self._busy = True                      # ignore les signaux « ligne sélectionnée » pendant la reconstruction
        for ch in self.listbox.get_children():
            self.listbox.remove(ch)
        items = self.cfg["items"]
        if self.sel >= len(items):
            self.sel = len(items) - 1
        for i, it in enumerate(items):
            r = Gtk.Box(spacing=6, margin=5)
            pb = item_pixbuf(it, self.cfg.get("icon_style") == "mono", 32)
            r.pack_start(Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Image(), False, False, 0)
            r.pack_start(Gtk.Label(label=f"{i + 1}.  {it['name']}", xalign=0), True, True, 0)
            for icon, tip, cb, ok in (
                    ("document-edit-symbolic", "Modifier le nom, l'icône, la commande", self.edit_item(i), True),
                    ("go-up-symbolic", "Monter", self.move_item(i, -1), i > 0),
                    ("go-down-symbolic", "Descendre", self.move_item(i, 1), i < len(items) - 1),
                    ("user-trash-symbolic", "Retirer de la roue", self.remove_item(i), True)):
                b = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
                b.set_relief(Gtk.ReliefStyle.NONE)
                b.set_tooltip_text(tip)
                b.set_sensitive(ok)
                b.connect("clicked", cb)
                r.pack_start(b, False, False, 0)
            row = Gtk.ListBoxRow()
            row.add(r)
            self.listbox.add(row)
        self.listbox.show_all()
        self._busy = False
        if 0 <= self.sel < len(items):
            self.listbox.select_row(self.listbox.get_row_at_index(self.sel))
        self.preview.queue_draw()

    def _on_row_selected(self, _lb, row):
        if getattr(self, "_busy", False):
            return
        self.sel = row.get_index() if row else -1
        self.preview.queue_draw()

    def select(self, i):
        row = self.listbox.get_row_at_index(i)
        if row:
            self.listbox.select_row(row)

    def swap(self, a, b):
        it = self.cfg["items"]
        it[a], it[b] = it[b], it[a]
        self.sel = b
        self.changed()

    def move_item(self, i, d):
        def cb(_b):
            it = self.cfg["items"]
            it[i], it[i + d] = it[i + d], it[i]
            self.sel = i + d
            self.changed()
        return cb

    def remove_item(self, i):
        def cb(_b):
            del self.cfg["items"][i]
            self.changed()
        return cb

    def edit_item(self, i):
        def cb(_b):
            new = self.item_dialog(self.cfg["items"][i])
            if new:
                self.cfg["items"][i] = new
                self.sel = i
                self.changed()
        return cb

    # ---- ajout / édition
    def on_add_app(self, _b):
        if not self.can_add():
            return
        dlg = Gtk.Dialog(title="Choisir une application", transient_for=self, modal=True)
        dlg.add_buttons("Annuler", Gtk.ResponseType.CANCEL, "Ajouter", Gtk.ResponseType.OK)
        dlg.set_default_size(380, 500)
        area = dlg.get_content_area()
        area.set_spacing(8)
        area.set_border_width(10)
        entry = Gtk.SearchEntry(placeholder_text="Rechercher…")
        area.pack_start(entry, False, False, 0)

        store = Gtk.ListStore(GdkPixbuf.Pixbuf, str, object)
        apps = sorted((a for a in Gio.AppInfo.get_all() if a.should_show()),
                      key=lambda a: a.get_display_name().lower())
        for a in apps:
            store.append([load_icon(icon_to_str(a.get_icon()), 24), a.get_display_name(), a])
        flt = store.filter_new()
        flt.set_visible_func(lambda m, it, _d: entry.get_text().lower() in m[it][1].lower())
        entry.connect("search-changed", lambda _e: flt.refilter())

        tree = Gtk.TreeView(model=flt, headers_visible=False)
        tree.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererPixbuf(), pixbuf=0))
        tree.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=1))
        tree.connect("row-activated", lambda *_a: dlg.response(Gtk.ResponseType.OK))
        sw = Gtk.ScrolledWindow()
        sw.add(tree)
        area.pack_start(sw, True, True, 0)
        dlg.show_all()
        if dlg.run() == Gtk.ResponseType.OK:
            model, it = tree.get_selection().get_selected()
            if it:
                self.cfg["items"].append(item_from_appinfo(model[it][2]))
                self.sel = len(self.cfg["items"]) - 1
                self.changed()
        dlg.destroy()

    def on_add_cmd(self, _b):
        if not self.can_add():
            return
        new = self.item_dialog(None)
        if new:
            self.cfg["items"].append(new)
            self.sel = len(self.cfg["items"]) - 1
            self.changed()

    def on_add_settings(self, _b):
        if any(i.get("command") == SETTINGS_CMD for i in self.cfg["items"]) or not self.can_add():
            return
        self.cfg["items"].append({"name": "Réglages", "icon": "preferences-system", "command": SETTINGS_CMD})
        self.sel = len(self.cfg["items"]) - 1
        self.changed()

    def item_dialog(self, item):
        """Boîte « nom / commande / icône ». item=None : création. Renvoie le dict ou None."""
        editing = item is not None
        dlg = Gtk.Dialog(title="Modifier" if editing else "Commande personnalisée",
                         transient_for=self, modal=True)
        dlg.add_buttons("Annuler", Gtk.ResponseType.CANCEL, "Enregistrer" if editing else "Ajouter",
                        Gtk.ResponseType.OK)
        grid = Gtk.Grid(row_spacing=8, column_spacing=8, margin=12)
        is_app = bool(item and item.get("desktop_id"))
        is_settings = bool(item and item.get("command") == SETTINGS_CMD)
        e_name = Gtk.Entry(hexpand=True, activates_default=True, placeholder_text="Ma super appli")
        e_cmd = Gtk.Entry(hexpand=True, activates_default=True,
                          placeholder_text="ex. gnome-calculator ou ~/script.sh")
        e_icon = Gtk.Entry(hexpand=True, activates_default=True,
                           placeholder_text="nom d'icône ou chemin d'une image")
        if item:
            e_name.set_text(item.get("name", ""))
            e_cmd.set_text(item.get("command", "") if not is_app else "(application installée)")
            e_icon.set_text(item.get("icon", ""))
        e_cmd.set_sensitive(not (is_app or is_settings))
        grid.attach(Gtk.Label(label="Nom", xalign=1), 0, 0, 1, 1)
        grid.attach(e_name, 1, 0, 2, 1)
        grid.attach(Gtk.Label(label="Commande", xalign=1), 0, 1, 1, 1)
        grid.attach(e_cmd, 1, 1, 2, 1)
        grid.attach(Gtk.Label(label="Icône", xalign=1), 0, 2, 1, 1)
        grid.attach(e_icon, 1, 2, 1, 1)
        b = Gtk.Button(label="Parcourir…")

        def browse(_b):
            fc = Gtk.FileChooserDialog(title="Choisir une image", transient_for=dlg,
                                       action=Gtk.FileChooserAction.OPEN)
            fc.add_buttons("Annuler", Gtk.ResponseType.CANCEL, "Choisir", Gtk.ResponseType.OK)
            flt = Gtk.FileFilter()
            flt.set_name("Images")
            flt.add_pixbuf_formats()
            fc.add_filter(flt)
            if fc.run() == Gtk.ResponseType.OK:
                e_icon.set_text(fc.get_filename())
            fc.destroy()
        b.connect("clicked", browse)
        grid.attach(b, 2, 2, 1, 1)
        dlg.get_content_area().add(grid)
        dlg.set_default_response(Gtk.ResponseType.OK)
        dlg.show_all()
        result = None
        if dlg.run() == Gtk.ResponseType.OK:
            name, cmd = e_name.get_text().strip(), e_cmd.get_text().strip()
            icon = e_icon.get_text().strip() or "application-x-executable"
            if name and (cmd or editing):
                result = dict(item) if editing else {}
                result.update({"name": name, "icon": icon})
                if not (is_app or is_settings):
                    result["command"] = cmd
        dlg.destroy()
        return result

    # ---- bouton de la souris
    def _update_btn_label(self):
        self.btn_label.set_text(f"Bouton {int(self.cfg['button'])} — {button_name(int(self.cfg['button']))}")
        sb = int(self.cfg["switcher_button"])
        self.sw_label.set_text(f"Bouton {sb} — {button_name(sb)}")
        on = bool(self.cfg.get("switcher", True))
        for w in (self.sw_label, self.sw_change, self.sw_hint):
            w.set_sensitive(on)

    def _on_switcher_toggled(self, chk):
        self.set_opt("switcher", chk.get_active())
        self._update_btn_label()

    def on_change_button(self, _b, key="button"):
        other = "switcher_button" if key == "button" else "button"
        what = "des applis" if key == "button" else "des fenêtres"
        dlg = Gtk.Dialog(title=f"Choisir le bouton de la roue {what}", transient_for=self, modal=True)
        dlg.add_buttons("Annuler", Gtk.ResponseType.CANCEL, "Utiliser ce bouton", Gtk.ResponseType.OK)
        area = dlg.get_content_area()
        area.set_spacing(10)
        area.set_border_width(14)
        msg = Gtk.Label(xalign=0, wrap=True, max_width_chars=46)
        area.pack_start(msg, False, False, 0)
        choice = {"n": int(self.cfg[key])}
        combo = Gtk.ComboBoxText()
        numbers = sorted({2, 8, 9, 10, 11, 12, 13, 14, 15, choice["n"]})
        for n in numbers:
            combo.append_text(f"Bouton {n} — {button_name(n)}")
        area.pack_start(Gtk.Label(label="Ou choisis-le dans la liste :", xalign=0), False, False, 0)
        area.pack_start(combo, False, False, 0)
        guard = {"on": False}

        def set_choice(n, detected):
            choice["n"] = n
            guard["on"] = True
            combo.set_active(numbers.index(n) if n in numbers else 0)
            guard["on"] = False
            if detected:
                msg.set_markup(f"<b>Bouton {n} détecté</b> ({button_name(n)}). "
                               "Clique sur « Utiliser ce bouton », ou appuie sur un autre.")

        combo.connect("changed", lambda c: None if guard["on"] or c.get_active() < 0
                      else choice.update(n=numbers[c.get_active()]))
        proc, source = None, 0
        if shutil.which("xinput"):
            msg.set_text("Appuie maintenant sur le bouton de ta souris que tu veux utiliser "
                         "(un bouton sur le côté, par exemple).")
            argv = ["xinput", "test-xi2", "--root"]
            if shutil.which("stdbuf"):
                argv = ["stdbuf", "-oL"] + argv
            try:
                proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            except OSError:
                proc = None
        if proc is None:
            msg.set_text("Choisis le bouton dans la liste ci-dessous. Les boutons du côté sont en général "
                         "le 8 (précédent) et le 9 (suivant).")
        else:
            state = {"buf": b"", "press": False}

            def on_data(fd, _cond):
                chunk = os.read(fd, 4096)
                if not chunk:
                    return False
                state["buf"] += chunk
                *lines, state["buf"] = state["buf"].split(b"\n")
                for raw in lines:
                    line = raw.decode("utf-8", "replace").strip()
                    if "RawButtonPress" in line:
                        state["press"] = True
                    elif state["press"] and line.startswith("detail:"):
                        state["press"] = False
                        try:
                            n = int(line.split(":")[1])
                        except ValueError:
                            continue
                        if n == 2 or n >= 8:          # 1/3 = clics, 4-7 = molette : ignorés
                            set_choice(n, True)
                return True

            source = GLib.io_add_watch(proc.stdout.fileno(), GLib.PRIORITY_DEFAULT,
                                       GLib.IOCondition.IN | GLib.IOCondition.HUP, on_data)
        set_choice(choice["n"], False)
        dlg.show_all()
        ok = dlg.run() == Gtk.ResponseType.OK
        if source:
            GLib.source_remove(source)
        if proc:
            proc.terminate()
            proc.wait()
        dlg.destroy()
        if ok and choice["n"] == int(self.cfg[other]):
            d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.INFO,
                                  buttons=Gtk.ButtonsType.OK, text="Ce bouton est déjà pris",
                                  secondary_text="Il sert à l'autre roue (applis ou fenêtres). "
                                                 "Choisis un bouton différent pour chacune.")
            d.run()
            d.destroy()
        elif ok and choice["n"] != int(self.cfg[key]):
            self.set_opt(key, choice["n"])
            self._update_btn_label()

    # ---- état du démon
    def _poll_status(self):
        if self._dead:
            return False
        problem = session_problem()
        st = read_status()
        self.start_btn.set_visible(False)
        if problem:
            text, color = "⚠ " + problem, "#e01b24"
        elif st is None:
            text, color = "Noria n'est pas lancé.", "#e5a50a"
            self.start_btn.set_visible(True)
        elif st.get("state") == "error":
            text, color = "⚠ " + st.get("error", "Erreur."), "#e01b24"
        elif st.get("state") == "paused" or not self.cfg.get("enabled", True):
            text, color = "En pause — ton bouton garde son action normale.", "#e5a50a"
        else:
            text, color = (f"En marche — bouton {st.get('button', self.cfg['button'])} "
                           f"({button_name(int(st.get('button', self.cfg['button'])))})."), "#2ec27e"
            if st.get("switcher_error"):
                text += " ⚠ Fenêtres : " + st["switcher_error"]
            elif st.get("switcher_button"):
                text += f" Fenêtres : bouton {st['switcher_button']}."
        self.status_lbl.set_markup(f'<span foreground="{color}">{GLib.markup_escape_text(text)}</span>')
        return True

    def can_add(self):
        if len(self.cfg["items"]) < MAX_ITEMS:
            return True
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.INFO,
                              buttons=Gtk.ButtonsType.OK,
                              text=f"{MAX_ITEMS} applis au maximum",
                              secondary_text="Au-delà, les parts deviennent trop étroites pour être visées "
                                             "facilement. Retire-en une avant d'en ajouter.")
        d.run()
        d.destroy()
        return False

    # ---- accueil au premier lancement
    def show_welcome(self):
        d = Gtk.Dialog(title="Bienvenue dans Noria", transient_for=self, modal=True)
        d.add_button("C'est compris !", Gtk.ResponseType.OK)
        a = d.get_content_area()
        a.set_spacing(12)
        a.set_border_width(18)
        title = Gtk.Label(xalign=0)
        title.set_markup("<span size='x-large' weight='bold'>Ta souris a maintenant une roue d'applis</span>")
        a.pack_start(title, False, False, 0)
        steps = Gtk.Label(xalign=0, wrap=True, max_width_chars=52, use_markup=True)
        steps.set_markup(
            "<b>1.</b>  Reste appuyé sur le bouton <b>« suivant »</b> de ta souris (celui du côté, sous le pouce).\n"
            "<b>2.</b>  La roue apparaît : bouge la souris vers l'appli voulue.\n"
            "<b>3.</b>  Relâche : elle se lance. Relâcher au centre annule.\n\n"
            "Avec l'habitude, un geste rapide suffit : pas besoin d'attendre que la roue s'affiche.\n\n"
            "Le bouton <b>« précédent »</b> ouvre, lui, la roue de tes <b>fenêtres ouvertes</b> (comme Alt+Tab) : "
            "la plus récente est en haut, relâche sur l'une d'elles pour y aller.\n\n"
            "Ici, tu choisis les applis, tu les glisses à la bonne place et tu règles l'apparence.\n"
            "Si ton bouton n'est pas le bon, utilise « Changer… » à côté de « Bouton de la souris ».")
        a.pack_start(steps, False, False, 0)
        d.show_all()
        d.run()
        d.destroy()
        self.set_opt("welcomed", True)
        self._flush()
        save_config(self.cfg)



class SettingsApp(Gtk.Application):
    """Une seule fenêtre de réglages : relancer la commande remet la fenêtre existante au premier plan."""

    def __init__(self):
        super().__init__(application_id="org.noria.Settings")

    def do_activate(self):
        first = self.props.active_window is None
        win = self.props.active_window or Settings(self)
        win.show_all()
        win.present()
        if first and not win.cfg.get("welcomed", True):
            GLib.idle_add(win.show_welcome)


def run_settings():
    return SettingsApp().run([sys.argv[0]])


# ----------------------------------------------------------------------------


def print_status():
    st = read_status()
    problem = session_problem()
    print(f"Noria {VERSION}")
    if problem:
        print("Problème :", problem)
    if st is None:
        print("Démon : arrêté")
    else:
        print("Démon : lancé (pid %s) — état : %s" % (st.get("pid"), st.get("state")))
        if st.get("error"):
            print("Erreur :", st["error"])
    cfg = load_config()
    print(f"Bouton : {cfg['button']} ({button_name(int(cfg['button']))}) — {len(cfg['items'])} applis")
    sb = int(cfg["switcher_button"])
    print(f"Fenêtres : bouton {sb} ({button_name(sb)})" if cfg["switcher"] else "Fenêtres : désactivées")
    print(f"Config : {CONFIG_FILE}\nJournal : {LOG_FILE}")
    return 0


def print_windows():
    """Liste les fenêtres comme la roue les verrait (utile pour comprendre ce qui s'y affiche)."""
    problem = session_problem()
    if problem:
        print("Problème :", problem)
        return 2
    try:
        x = XConn()
    except RuntimeError as e:
        print("Impossible :", e)
        return 2
    active, index = x.active_window(), build_app_index()
    wins = x.windows()
    if not wins:
        print("Aucune fenêtre.")
    for w in reversed(wins):                 # de la plus haute à la plus basse
        it = window_item(w, index, x)
        print(f"{'►' if w['id'] == active else ' '} {it['name']:<26} {it['subtitle']}"
              f"{'  (réduite)' if it['hidden'] else ''}")
    print("\n► = fenêtre actuelle (absente de la roue).")
    return 0


def stop_daemon_cli():
    st = read_status()
    if st is None or not st.get("pid"):
        print("Noria n'est pas lancé.")
        return 0
    try:
        os.kill(int(st["pid"]), 15)
    except OSError as e:
        print("Impossible d'arrêter Noria :", e, file=sys.stderr)
        return 1
    print("Noria arrêté. (Il se relancera à la prochaine ouverture de session ; "
          "pour l'empêcher, décoche le démarrage automatique dans les réglages.)")
    return 0


def main():
    ap = argparse.ArgumentParser(
        prog="noria", description="Noria — roue d'applications pour la souris (Linux / X11).",
        epilog="Sans option : démarre Noria si besoin et ouvre les réglages.")
    ap.add_argument("--daemon", action="store_true", help="lance uniquement le démon (utilisé au démarrage de session)")
    ap.add_argument("--settings", action="store_true", help="ouvre seulement la fenêtre de réglages")
    ap.add_argument("--status", action="store_true", help="affiche l'état de Noria")
    ap.add_argument("--stop", action="store_true", help="arrête le démon")
    ap.add_argument("--windows", action="store_true", help="liste les fenêtres que la roue des fenêtres proposerait")
    ap.add_argument("--version", action="store_true", help="affiche la version")
    ap.add_argument("--dry-run", action="store_true", help="démon de test : affiche au lieu de lancer les applis")
    ap.add_argument("--snapshot", nargs="+", metavar=("FICHIER.png", "INDEX"),
                    help="dessine la roue dans une image (index = part mise en surbrillance)")
    args = ap.parse_args()

    if args.version:
        print(f"Noria {VERSION}")
        return 0
    if args.status:
        return print_status()
    if args.stop:
        return stop_daemon_cli()
    if args.windows:
        return print_windows()

    if args.snapshot:
        cfg = load_config()
        st = style_from_cfg(cfg)
        size = wheel_px(st)
        sel = int(args.snapshot[1]) if len(args.snapshot) > 1 else -1
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        cr = cairo.Context(surf)
        cr.set_source_rgb(0.42, 0.50, 0.62)       # faux fond d'écran pour juger de la transparence
        cr.paint()
        ang = (sel * 2 * math.pi / max(1, len(cfg["items"])) - math.pi / 2) if sel >= 0 else 0
        vec = (80 * math.cos(ang), 80 * math.sin(ang)) if sel >= 0 else (0, 0)
        draw_wheel(cr, cfg["items"], sel, vec, 1.0, int(cfg["deadzone"]), st, size)
        surf.write_to_png(args.snapshot[0])
        return 0

    # lancé par la session (anciens fichiers de démarrage sans option) -> démon
    autostarted = bool(os.environ.get("DESKTOP_AUTOSTART_ID")) and len(sys.argv) == 1
    if args.daemon or args.dry_run or autostarted:
        return run_daemon(dry_run=args.dry_run)
    if args.settings:
        return run_settings()
    # par défaut (menu des applications) : démarre le démon si besoin, puis ouvre les réglages
    ensure_daemon()
    return run_settings()


if __name__ == "__main__":
    sys.exit(main())
