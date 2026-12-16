#!/usr/bin/env python3
"""
Génère les visuels dessinés du README : bannière, GIF de démonstration, étapes, styles, aperçu social.

Ils sont dessinés avec le vrai code de la roue de Noria (draw_wheel), donc fidèles à l'application.
Les captures de la fenêtre de réglages, elles, sont de vraies captures (voir docs/tools/capture_windows.py).

Lancer depuis une session graphique, à la racine du projet :
    python3 docs/tools/make_images.py
Dépendances : python3-gi, python3-gi-cairo, python3-cairo, python3-pil
"""
import importlib.util
import math
from pathlib import Path

import cairo
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "img"
OUT.mkdir(parents=True, exist_ok=True)

spec = importlib.util.spec_from_file_location("noria", ROOT / "noria.py")
noria = importlib.util.module_from_spec(spec)
spec.loader.exec_module(noria)
from gi.repository import Gdk, GdkPixbuf  # noqa: E402

DEMO_APPS = ["org.mozilla.firefox.desktop", "org.gnome.Nautilus.desktop", "org.gnome.Terminal.desktop",
             "org.gnome.TextEditor.desktop", "org.gnome.Calculator.desktop", "org.gnome.Settings.desktop"]
ITEMS = []
for _id in DEMO_APPS:
    _info = noria.desktop_info(_id)
    if _info:
        ITEMS.append(noria.item_from_appinfo(_info))
assert len(ITEMS) >= 4, "Il faut au moins 4 applis de démonstration installées"

PALETTES = [((0.07, 0.10, 0.20), (0.20, 0.11, 0.30)), ((0.05, 0.16, 0.20), (0.10, 0.10, 0.26)),
            ((0.20, 0.10, 0.12), (0.08, 0.10, 0.22)), ((0.06, 0.18, 0.14), (0.14, 0.10, 0.24))]


# ---------------------------------------------------------------- briques de dessin

def new_surface(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    return s, cairo.Context(s)


def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def background(cr, w, h, variant=0):
    c1, c2 = PALETTES[variant % len(PALETTES)]
    g = cairo.LinearGradient(0, 0, w, h)
    g.add_color_stop_rgb(0, *c1)
    g.add_color_stop_rgb(1, *c2)
    cr.set_source(g)
    cr.paint()
    for fx, fy, r, col in ((0.15, 0.2, 0.55, (0.3, 0.5, 1.0)), (0.88, 0.92, 0.6, (0.8, 0.3, 0.7))):
        rg = cairo.RadialGradient(w * fx, h * fy, 0, w * fx, h * fy, min(w, h) * r)
        rg.add_color_stop_rgba(0, *col, 0.22)
        rg.add_color_stop_rgba(1, *col, 0)
        cr.set_source(rg)
        cr.paint()


def faux_windows(cr, w, h):
    """Deux fenêtres floues en fond : donne l'impression d'un bureau."""
    for x, y, ww, hh in ((0.05, 0.12, 0.32, 0.52), (0.64, 0.52, 0.31, 0.38)):
        X, Y, W, H = w * x, h * y, w * ww, h * hh
        rounded(cr, X, Y, W, H, 10)
        cr.set_source_rgba(1, 1, 1, 0.05)
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.08)
        cr.set_line_width(1)
        cr.stroke()
        for i, col in enumerate(((1, 0.4, 0.4), (1, 0.8, 0.3), (0.4, 0.85, 0.5))):
            cr.arc(X + 14 + i * 16, Y + 14, 4, 0, 2 * math.pi)
            cr.set_source_rgba(*col, 0.35)
            cr.fill()
        for k in range(3):
            rounded(cr, X + 16, Y + 38 + k * 22, W * (0.7 - 0.12 * k), 8, 4)
            cr.set_source_rgba(1, 1, 1, 0.06)
            cr.fill()


def cursor(cr, x, y, k=1.3):
    cr.save()
    cr.translate(x, y)
    cr.scale(k, k)
    pts = ((0, 0), (0, 17), (4.2, 13.2), (7.2, 20), (9.8, 18.9), (6.9, 12.3), (12.5, 12.3))
    for dx, dy, a in ((1.5, 2, 0.35),):
        cr.move_to(pts[0][0] + dx, pts[0][1] + dy)
        for px, py in pts[1:]:
            cr.line_to(px + dx, py + dy)
        cr.close_path()
        cr.set_source_rgba(0, 0, 0, a)
        cr.fill()
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    cr.close_path()
    cr.set_source_rgb(1, 1, 1)
    cr.fill_preserve()
    cr.set_source_rgb(0.08, 0.08, 0.1)
    cr.set_line_width(1.2)
    cr.stroke()
    cr.restore()


def text(cr, s, x, y, size, rgba=(1, 1, 1, 1), bold=False, anchor="l"):
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL,
                        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    ext = cr.text_extents(s)
    if anchor == "c":
        x -= ext.width / 2 + ext.x_bearing
    elif anchor == "r":
        x -= ext.width + ext.x_bearing
    cr.set_source_rgba(*rgba)
    cr.move_to(x, y)
    cr.show_text(s)
    return ext.width


def hud_pill(cr, x, y, on, size=15, name="suivant"):
    label = f"bouton « {name} » maintenu" if on else f"bouton « {name} » relâché"
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(size)
    tw = cr.text_extents(label).width
    w, h = tw + 2.2 * size + 8, size * 2.1
    rounded(cr, x, y, w, h, h / 2)
    cr.set_source_rgba(0.05, 0.06, 0.09, 0.62)
    cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, 0.12)
    cr.set_line_width(1)
    cr.stroke()
    cr.arc(x + h / 2, y + h / 2, size * 0.34, 0, 2 * math.pi)
    cr.set_source_rgba(*(noria.style_from_cfg({})["accent"] if on else (0.55, 0.57, 0.62)), 1)
    cr.fill()
    text(cr, label, x + h / 2 + size * 0.9, y + h / 2 + size * 0.34, size, (1, 1, 1, 0.92 if on else 0.6))


def toast(cr, cx, y, name, icon_name, alpha, size=17):
    if alpha <= 0:
        return
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(size)
    label = f"{name} lancé"
    tw = cr.text_extents(label).width
    w, h = tw + size * 3.4, size * 2.6
    x = cx - w / 2
    cr.push_group()
    rounded(cr, x, y, w, h, h / 2)
    cr.set_source_rgba(0.05, 0.06, 0.09, 0.82)
    cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, 0.16)
    cr.set_line_width(1)
    cr.stroke()
    pb = noria.load_color_icon(icon_name, 48)
    if pb:
        cr.save()
        k = (size * 1.7) / 48
        cr.translate(x + size * 0.75, y + (h - size * 1.7) / 2)
        cr.scale(k, k)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        cr.restore()
    text(cr, label, x + size * 2.75, y + h / 2 + size * 0.36, size, (1, 1, 1, 1), bold=True)
    cr.pop_group_to_source()
    cr.paint_with_alpha(alpha)


def scene(w, h, *, origin, cur, down, wheel_p, selected, toast_state=None, style=None, variant=0,
          hud=True, windows=True):
    """Une image du bureau avec (ou sans) la roue. Renvoie la surface cairo."""
    style = style or noria.style_from_cfg({"scale": 0.85})
    s, cr = new_surface(w, h)
    background(cr, w, h, variant)
    if windows:
        faux_windows(cr, w, h)
    size = noria.wheel_px(style)
    if wheel_p > 0:
        cr.save()
        cr.translate(origin[0] - size / 2, origin[1] - size / 2)
        vec = (cur[0] - origin[0], cur[1] - origin[1])
        noria.draw_wheel(cr, ITEMS, selected, vec, wheel_p, 28 * style["scale"], style, size)
        cr.restore()
    cursor(cr, *cur)
    if hud:
        hud_pill(cr, 18, 16, down)
    if toast_state:
        toast(cr, w / 2, h - 64, *toast_state)
    return s


def to_pil(surface):
    w, h = surface.get_width(), surface.get_height()
    return Image.frombuffer("RGBA", (w, h), bytes(surface.get_data()), "raw", "BGRA", 0, 1).convert("RGB")


def target_point(origin, index, dist):
    a = index * 2 * math.pi / len(ITEMS)
    return origin[0] + math.sin(a) * dist, origin[1] - math.cos(a) * dist


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- GIF de démonstration

def make_gif():
    W, H, FPS = 640, 360, 20
    origin = (W / 2, H / 2 - 6)
    style = noria.style_from_cfg({"scale": 0.8})
    gestures = [(0, "Firefox"), (2, "Terminal"), (4, "Calculatrice")]
    per = 3.6
    frames = []
    total = per * len(gestures)
    for f in range(int(total * FPS)):
        t = f / FPS
        gi = min(int(t // per), len(gestures) - 1)
        lt = t - gi * per
        idx, _name = gestures[gi]
        name = ITEMS[idx]["name"]
        tgt = target_point(origin, idx, 112 * style["scale"] + 20)
        cur, down, wp, sel, toast_state = origin, False, 0.0, -1, None
        if lt < 0.5:
            pass
        elif lt < 2.2:
            down = True
            wp = ease((lt - 0.5) / 0.2)
            m = ease((lt - 0.95) / 0.6)
            cur = (origin[0] + (tgt[0] - origin[0]) * m, origin[1] + (tgt[1] - origin[1]) * m)
            vec = (cur[0] - origin[0], cur[1] - origin[1])
            sel = noria.pick_index(vec[0], vec[1], len(ITEMS), 28 * style["scale"])
        else:
            cur = tgt
            wp = 1 - ease((lt - 2.2) / 0.14)
            sel = idx
            if 2.2 <= lt < 3.2:
                toast_state = (name, ITEMS[idx]["icon"], min(1.0, (lt - 2.25) / 0.15) * (1 if lt < 3.0 else (3.2 - lt) / 0.2))
            if lt > 2.9:                       # retour au centre pour le geste suivant
                m = ease((lt - 2.9) / 0.7)
                cur = (tgt[0] + (origin[0] - tgt[0]) * m, tgt[1] + (origin[1] - tgt[1]) * m)
        s = scene(W, H, origin=origin, cur=cur, down=down, wheel_p=wp, selected=sel,
                  toast_state=toast_state, style=style)
        frames.append(to_pil(s))
    pal = [f.quantize(colors=112, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
    pal[0].save(OUT / "demo.gif", save_all=True, append_images=pal[1:], duration=int(1000 / FPS), loop=0,
                optimize=True, disposal=1)
    frames[int(1.6 * FPS)].save(OUT / "demo-still.png", optimize=True)   # image fixe de secours


# ---------------------------------------------------------------- étapes en 3 images

def make_steps():
    PW, PH, M = 470, 330, 22
    W, H = 3 * PW + 4 * M, 470
    s, cr = new_surface(W, H)
    rounded(cr, 0, 0, W, H, 22)
    cr.set_source_rgb(0.085, 0.095, 0.13)
    cr.fill()
    style = noria.style_from_cfg({"scale": 0.62})
    origin = (PW / 2, PH / 2 - 4)
    sel = 2
    tgt = target_point(origin, sel, 92)
    panels = [
        dict(cur=origin, down=True, wheel_p=1.0, selected=-1),
        dict(cur=tgt, down=True, wheel_p=1.0, selected=sel),
        dict(cur=tgt, down=False, wheel_p=0.0, selected=sel,
             toast_state=(ITEMS[sel]["name"], ITEMS[sel]["icon"], 1.0)),
    ]
    caps = [("1", "Reste appuyé", "sur le bouton « suivant » : la roue apparaît"),
            ("2", "Vise une appli", "en bougeant la souris dans sa direction"),
            ("3", "Relâche", "elle se lance. Au centre : annuler")]
    for i, (p, (n, head, sub)) in enumerate(zip(panels, caps)):
        x = M + i * (PW + M)
        sc = scene(PW, PH, origin=origin, style=style, variant=i, hud=True, **p)
        cr.save()
        rounded(cr, x, M, PW, PH, 14)
        cr.clip()
        cr.set_source_surface(sc, x, M)
        cr.paint()
        cr.restore()
        cx = x + 26
        cr.arc(cx, M + PH + 52, 19, 0, 2 * math.pi)
        cr.set_source_rgb(*noria.style_from_cfg({})["accent"])
        cr.fill()
        text(cr, n, cx, M + PH + 59, 21, (1, 1, 1, 1), bold=True, anchor="c")
        text(cr, head, x + 58, M + PH + 60, 27, (1, 1, 1, 1), bold=True)
        text(cr, sub, x + 4, M + PH + 98, 17, (1, 1, 1, 0.66))
    s.write_to_png(str(OUT / "etapes.png"))


# ---------------------------------------------------------------- styles personnalisables

def make_styles():
    PW, PH, M = 350, 350, 20
    W, H = 4 * PW + 5 * M, PH + 2 * M + 70
    s, cr = new_surface(W, H)
    rounded(cr, 0, 0, W, H, 22)
    cr.set_source_rgb(0.085, 0.095, 0.13)
    cr.fill()
    variants = [({"accent": "#3385fa", "opacity": 0.88}, "Bleu, par défaut"),
                ({"accent": "#ff7a1a", "opacity": 0.62}, "Orange, translucide"),
                ({"accent": "#2ec27e", "opacity": 1.0, "scale": 1.12}, "Vert, opaque et plus grand"),
                ({"accent": "#c061cb", "opacity": 0.45, "scale": 0.9}, "Violet, très discret")]
    for i, (cfg, label) in enumerate(variants):
        x = M + i * (PW + M)
        st = noria.style_from_cfg({k: v for k, v in cfg.items() if k != "scale"})
        st["scale"] = 0.78 * cfg.get("scale", 1.0)
        sel = (i + 1) % len(ITEMS)
        origin = (PW / 2, PH / 2)
        a = sel * 2 * math.pi / len(ITEMS)
        cur = (origin[0] + math.sin(a) * 70, origin[1] - math.cos(a) * 70)
        sc = scene(PW, PH, origin=origin, cur=cur, down=True, wheel_p=1.0, selected=sel, style=st,
                   variant=i, hud=False)
        cr.save()
        rounded(cr, x, M, PW, PH, 14)
        cr.clip()
        cr.set_source_surface(sc, x, M)
        cr.paint()
        cr.restore()
        text(cr, label, x + PW / 2, M + PH + 42, 20, (1, 1, 1, 0.9), bold=True, anchor="c")
    s.write_to_png(str(OUT / "styles.png"))


# ---------------------------------------------------------------- roue des fenêtres (bouton « précédent »)

# (indice dans ITEMS, titre de la fenêtre, réduite ?, position/taille relatives)
DESK = [(0, "Documentation — Mozilla Firefox", False, (0.04, 0.19, 0.40, 0.40)),
        (2, "fd@zorin: ~/projets", False, (0.56, 0.08, 0.38, 0.40)),
        (1, "Téléchargements", False, (0.10, 0.56, 0.36, 0.36)),
        (3, "notes.txt", False, (0.52, 0.50, 0.40, 0.42)),
        (4, "Calculatrice", True, (0.40, 0.28, 0.22, 0.36))]
TINT = [(0.95, 0.45, 0.25), (0.25, 0.30, 0.38), (0.35, 0.60, 0.95), (0.95, 0.80, 0.30), (0.5, 0.5, 0.55)]


def desk_window(cr, W, H, k, front):
    i, title, hidden, (fx, fy, fw, fh) = DESK[k]
    if hidden and not front:      # une fenêtre réduite n'apparaît qu'une fois activée
        return
    X, Y, w, h = W * fx, H * fy, W * fw, H * fh
    rounded(cr, X + 3, Y + 7, w, h, 10)
    cr.set_source_rgba(0, 0, 0, 0.35 if front else 0.2)
    cr.fill()
    rounded(cr, X, Y, w, h, 10)
    cr.set_source_rgba(0.13, 0.145, 0.19, 1)
    cr.fill_preserve()
    cr.set_source_rgba(*noria.style_from_cfg({})["accent"], 0.95) if front else cr.set_source_rgba(1, 1, 1, 0.10)
    cr.set_line_width(2 if front else 1)
    cr.stroke()
    rounded(cr, X, Y, w, 26, 10)
    cr.set_source_rgba(*TINT[k], 0.30 if front else 0.16)
    cr.fill()
    pb = noria.load_color_icon(ITEMS[i]["icon"], 48)
    if pb:
        cr.save()
        cr.translate(X + 8, Y + 4)
        cr.scale(18 / 48, 18 / 48)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        cr.restore()
    text(cr, title, X + 32, Y + 18, 12, (1, 1, 1, 0.9 if front else 0.55))
    for r in range(4):
        rounded(cr, X + 14, Y + 42 + r * 18, w * (0.8 - 0.13 * r), 7, 3.5)
        cr.set_source_rgba(1, 1, 1, 0.09 if front else 0.05)
        cr.fill()


def win_items(mru):
    """Parts de la roue des fenêtres, dans l'ordre : la fenêtre d'avant d'abord, sans la fenêtre actuelle."""
    out = []
    for k in mru[1:]:
        i, title, hidden, _g = DESK[k]
        out.append({"name": ITEMS[i]["name"], "icon": ITEMS[i]["icon"], "subtitle": noria.shorten(title),
                    "hidden": hidden, "window": k})
    return out


def windows_scene(w, h, *, mru, origin, cur, down, wheel_p, selected, style=None, variant=1, hud=True):
    style = style or noria.style_from_cfg({"scale": 0.8})
    s, cr = new_surface(w, h)
    background(cr, w, h, variant)
    for k in reversed(mru):                     # la fenêtre actuelle est dessinée en dernier = devant
        desk_window(cr, w, h, k, front=(k == mru[0]))
    items = win_items(mru)
    size = noria.wheel_px(style)
    if wheel_p > 0:
        cr.save()
        cr.translate(origin[0] - size / 2, origin[1] - size / 2)
        vec = (cur[0] - origin[0], cur[1] - origin[1])
        noria.draw_wheel(cr, items, selected, vec, wheel_p, 28 * style["scale"], style, size)
        cr.restore()
    cursor(cr, *cur)
    if hud:
        hud_pill(cr, 18, 16, down, name="précédent")
    return s


def make_windows_gif():
    W, H, FPS = 640, 360, 20
    origin = (W / 2, H / 2)
    style = noria.style_from_cfg({"scale": 0.8})
    mru = [0, 1, 2, 3, 4]                       # indices dans DESK, le plus récent d'abord
    gestures = [0, 1, 3]                        # parts visées (0 = la fenêtre d'avant)
    per, frames = 3.4, []
    for f in range(int(per * len(gestures) * FPS)):
        t = f / FPS
        gi = min(int(t // per), len(gestures) - 1)
        lt = t - gi * per
        # l'état « mru » évolue : chaque geste amène la fenêtre visée devant
        cur_mru = list(mru)
        for g in gestures[:gi]:
            cur_mru.insert(0, cur_mru.pop(1 + g))
        n = len(cur_mru) - 1
        sl = gestures[gi]
        a = sl * 2 * math.pi / n
        tgt = (origin[0] + math.sin(a) * (112 * style["scale"] + 18), origin[1] - math.cos(a) * (112 * style["scale"] + 18))
        cur, down, wp, sel = origin, False, 0.0, -1
        shown_mru = cur_mru
        if lt < 0.45:
            pass
        elif lt < 2.1:
            down = True
            wp = ease((lt - 0.45) / 0.2)
            m = ease((lt - 0.9) / 0.55)
            cur = (origin[0] + (tgt[0] - origin[0]) * m, origin[1] + (tgt[1] - origin[1]) * m)
            sel = noria.pick_index(cur[0] - origin[0], cur[1] - origin[1], n, 28 * style["scale"])
        else:
            cur = tgt
            wp = 1 - ease((lt - 2.1) / 0.14)
            sel = sl
            shown_mru = list(cur_mru)
            shown_mru.insert(0, shown_mru.pop(1 + sl))       # la fenêtre visée passe devant
            if lt > 2.8:
                m = ease((lt - 2.8) / 0.55)
                cur = (tgt[0] + (origin[0] - tgt[0]) * m, tgt[1] + (origin[1] - tgt[1]) * m)
        s = windows_scene(W, H, mru=shown_mru, origin=origin, cur=cur, down=down, wheel_p=wp, selected=sel, style=style)
        frames.append(to_pil(s))
    pal = [f.quantize(colors=112, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
    pal[0].save(OUT / "demo-fenetres.gif", save_all=True, append_images=pal[1:], duration=int(1000 / FPS),
                loop=0, optimize=True, disposal=1)


def make_two_wheels():
    PW, PH, M = 700, 400, 24
    W, H = 2 * PW + 3 * M, PH + 2 * M + 96
    s, cr = new_surface(W, H)
    rounded(cr, 0, 0, W, H, 22)
    cr.set_source_rgb(0.085, 0.095, 0.13)
    cr.fill()
    style = noria.style_from_cfg({"scale": 0.86})
    origin = (PW / 2, PH / 2 + 6)
    # gauche : roue des applis
    a = 2 * 2 * math.pi / len(ITEMS)
    cur = (origin[0] + math.sin(a) * 122, origin[1] - math.cos(a) * 122)
    left = scene(PW, PH, origin=origin, cur=cur, down=True, wheel_p=1.0, selected=2, style=style, variant=0, hud=True)
    # droite : roue des fenêtres
    mru = [0, 1, 2, 3, 4]
    n = len(mru) - 1
    a = 1 * 2 * math.pi / n
    cur2 = (origin[0] + math.sin(a) * 122, origin[1] - math.cos(a) * 122)
    right = windows_scene(PW, PH, mru=mru, origin=origin, cur=cur2, down=True, wheel_p=1.0, selected=1, style=style)
    caps = [("Bouton « suivant »", "ta roue d'applis : lance ce que tu veux"),
            ("Bouton « précédent »", "ta roue de fenêtres : saute de l'une à l'autre")]
    for i, (sc, (head, sub)) in enumerate(zip((left, right), caps)):
        x = M + i * (PW + M)
        cr.save()
        rounded(cr, x, M, PW, PH, 14)
        cr.clip()
        cr.set_source_surface(sc, x, M)
        cr.paint()
        cr.restore()
        text(cr, head, x + PW / 2, M + PH + 44, 28, (1, 1, 1, 1), bold=True, anchor="c")
        text(cr, sub, x + PW / 2, M + PH + 78, 19, (1, 1, 1, 0.66), anchor="c")
    s.write_to_png(str(OUT / "deux-roues.png"))


# ---------------------------------------------------------------- style des icônes

def make_icon_styles():
    PW, PH, M = 460, 400, 24
    W, H = 2 * PW + 3 * M, PH + 2 * M + 70
    s, cr = new_surface(W, H)
    rounded(cr, 0, 0, W, H, 22)
    cr.set_source_rgb(0.085, 0.095, 0.13)
    cr.fill()
    sel = 1
    origin = (PW / 2, PH / 2)
    a = sel * 2 * math.pi / len(ITEMS)
    cur = (origin[0] + math.sin(a) * 78, origin[1] - math.cos(a) * 78)
    for i, (mode, label) in enumerate((("color", "En couleurs"), ("mono", "Monochrome"))):
        st = noria.style_from_cfg({"icon_style": mode})
        st["scale"] = 0.92
        sc = scene(PW, PH, origin=origin, cur=cur, down=True, wheel_p=1.0, selected=sel, style=st,
                   variant=i, hud=False)
        x = M + i * (PW + M)
        cr.save()
        rounded(cr, x, M, PW, PH, 14)
        cr.clip()
        cr.set_source_surface(sc, x, M)
        cr.paint()
        cr.restore()
        text(cr, label, x + PW / 2, M + PH + 44, 26, (1, 1, 1, 1), bold=True, anchor="c")
    s.write_to_png(str(OUT / "icones.png"))


# ---------------------------------------------------------------- bannière et aperçu social

def make_banner(name, W, H, k):
    s, cr = new_surface(W, H)
    background(cr, W, H, 0)
    # grosse roue à droite
    style = noria.style_from_cfg({"scale": 1.0 * k})
    size = noria.wheel_px(style)
    origin = (W * 0.73, H / 2)
    sel = 1
    cur = (origin[0] + math.sin(2 * math.pi / len(ITEMS) * sel) * 95 * k,
           origin[1] - math.cos(2 * math.pi / len(ITEMS) * sel) * 95 * k)
    cr.save()
    cr.translate(origin[0] - size / 2, origin[1] - size / 2)
    noria.draw_wheel(cr, ITEMS, sel, (cur[0] - origin[0], cur[1] - origin[1]), 1.0, 28 * k, style, size)
    cr.restore()
    cursor(cr, cur[0] + 30 * k, cur[1] + 22 * k, 1.9 * k)
    # icône + titre
    icon = GdkPixbuf.Pixbuf.new_from_file_at_size(str(ROOT / "data" / "noria.svg"), int(150 * k), int(150 * k))
    cr.save()
    Gdk.cairo_set_source_pixbuf(cr, icon, W * 0.07, H * 0.5 - 150 * k * 0.5 - 134 * k)
    cr.paint()
    cr.restore()
    text(cr, "Noria", W * 0.07, H * 0.5 + 48 * k, 118 * k, (1, 1, 1, 1), bold=True)
    text(cr, "Une roue d'applications au bout du pouce.", W * 0.07 + 4, H * 0.5 + 104 * k, 34 * k, (1, 1, 1, 0.9))
    text(cr, "Reste appuyé sur le bouton de ta souris, vise, relâche.", W * 0.07 + 4, H * 0.5 + 148 * k,
         24 * k, (1, 1, 1, 0.6))
    text(cr, "Linux · X11 · libre (MIT)", W * 0.07 + 4, H * 0.5 + 196 * k, 22 * k, (*noria.style_from_cfg({})["accent"], 1),
         bold=True)
    s.write_to_png(str(OUT / name))


if __name__ == "__main__":
    make_banner("banniere.png", 1500, 520, 1.0)
    make_banner("social-preview.png", 1280, 640, 1.12)
    make_steps()
    make_styles()
    make_gif()
    make_windows_gif()
    make_two_wheels()
    make_icon_styles()
    for p in sorted(OUT.glob("*")):
        print(f"{p.name:22s} {p.stat().st_size / 1024:7.0f} Ko")
