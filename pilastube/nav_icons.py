"""Original two-pixel navigation sprites for QWER TUBE. MPL-2.0."""
from functools import lru_cache
from sdl2 import SDL_Rect, SDL_RenderFillRects, SDL_SetRenderDrawColor

COLORS = {
    "p": (255,122,177), "r": (213,62,128), "w": (255,245,224),
    "b": (133,212,255), "d": (50,37,73), "v": (188,151,253),
    "m": (112,230,196), "y": (255,217,113), "o": (237,148,70),
    "s": (104,127,207), "l": (224,211,255),
}
WIGE_COLORS = {
    "p": (104,252,206), "r": (10,165,144), "w": (255,245,224),
    "b": (182,245,226), "d": (50,37,73), "v": (128,229,207),
    "m": (112,230,196), "y": (212,255,93), "o": (144,192,54),
    "s": (61,154,164), "l": (222,255,238),
}
ICONS = {
    "home": (
        ".....pp.....",
        "....pwwp.rr.",
        "...pwwwwprr.",
        "..pwwppwwpr.",
        ".pwwppppwwp.",
        "prrpppppprrp",
        "..wwwwwwww..",
        "..wdwwwwdw..",
        "..wpwddwpw..",
        "..wwwwwwww..",
        "..pppppppp..",
        "............"),
    "subs": (
        ".....oo.....",
        "....oyyo....",
        "...yyyyyy...",
        "..ywwyyyyy..",
        "..ywyyyyyy..",
        "..ydyyyydy..",
        "..yppyyppy..",
        ".yyyyyyyyyy.",
        ".oooooooooo.",
        "....oyyo....",
        ".....oo.....",
        "............"),
    "search": (
        "..ppppp.....",
        ".pwwwwwp....",
        "pwwbbbbwp...",
        "pwbwwbbwp...",
        "pwbwbbbwp...",
        "pwbbbbbwp...",
        ".pwbbbwpr...",
        "..ppppprrp..",
        ".......rppp.",
        "........rppp",
        ".........rpp",
        "..........r."),
    "categories": (
        "..pp....yy..",
        ".pwpp..ywyy.",
        "ppppppyyyyyy",
        "ppppppyyyyyy",
        ".rrrr..oooo.",
        "............",
        "..mm....vv..",
        ".mwmm..vlvv.",
        "mmmmmmvvvvvv",
        "mmmmmmvvvvvv",
        ".ssss..ssss.",
        "............"),
    "history": (
        ".pp......pp.",
        "pwwp.bb.pwwp",
        ".ppbbbbbbpp.",
        "..bwwwwwwb..",
        ".bwwwdwwwwb.",
        ".bwwwdwwwwb.",
        ".bwwwdddwwb.",
        ".bwpwwwwpwb.",
        "..bwwwwwwb..",
        "...bbbbbb...",
        "..ss....ss..",
        "............"),
    "settings": (
        ".....vv.....",
        ".vv.vvvv.vv.",
        ".vlvvvvvvlv.",
        "..vvwlllvv..",
        ".vvlwdddlvv.",
        "vvvldyyydvvv",
        "vvvldyyydvvv",
        ".vvldyyydvv.",
        "..vvlddlvv..",
        ".vsvvvvvvsv.",
        ".vv.svvs.vv.",
        ".....ss....."),
}

@lru_cache(maxsize=24)
def batches(name, cx, y, active, wige):
    rows = ICONS[name]
    groups = []
    for key, color in (WIGE_COLORS if wige else COLORS).items():
        rects = [SDL_Rect(cx-12+2*i, y+2*j, 2, 2)
                 for j,row in enumerate(rows) for i,c in enumerate(row) if c == key]
        if rects:
            rgb = color if active else tuple(n*9//10 for n in color)
            groups.append((rgb, (SDL_Rect * len(rects))(*rects)))
    return groups


def draw(renderer, name, cx, y, active, wige):
    for color, pixels in batches(name, cx, y, active, wige):
        SDL_SetRenderDrawColor(renderer, *color, 255)
        SDL_RenderFillRects(renderer, pixels, len(pixels))
