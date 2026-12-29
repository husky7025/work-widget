"""업무위젯 색상과 미리보기. 선택한 테마의 아이콘만 Tk에 올린다."""
from typing import NamedTuple


class Theme(NamedTuple):
    name: str
    panel: str
    tile: str
    edge: str
    accent: str
    ink: str
    muted: str
    hover: str
    clock: str
    seconds: str
    icons: tuple


THEMES = {
    "classic": Theme("기본", "#f2f0eb", "#ffffff", "#e4e0d8", "#00754A", "#212121",
                     "#5c5c5c", "#eef6f2", "#faf8f4", "#e3f0ea", ("#00754A",)*4 + ("#946815",)),
    "apple": Theme("애플", "#e6edf8", "#fafcff", "#c7d3e4", "#007c5a", "#1c293f",
                   "#495a73", "#dcf6ef", "#edf1f7", "#c8f7e4",
                   ("#1685e8", "#21ae62", "#eb9109", "#9664dc", "#f5b218")),
    "toss": Theme("토스", "#e1edff", "#ffffff", "#ffffff", "#1559ec", "#0b0b0e",
                  "#415574", "#e7f1ff", "#f0f3f8", "#1559ec",
                  ("#1559ec", "#00ad7c", "#ff9300", "#8050ef", "#ffbc08")),
    "paper": Theme("감성 문구점", "#fff4e4", "#fff9ef", "#c29a77", "#426634", "#553425",
                   "#805940", "#fbe2c8", "#fff3dc", "#e1edcb",
                   ("#80b6db", "#9cc77d", "#ffbc65", "#cea8e4", "#ffce54")),
    "dark": Theme("다크 프리미엄", "#10212d", "#152530", "#577789", "#69f8d4", "#f1f7ff",
                  "#b6ccdf", "#26485a", "#223b49", "#096556",
                  ("#59cfff", "#79f698", "#ffb663", "#d59cff", "#ffe070")),
}
ICON_KEYS = ("portal", "neis", "edu", "dje", "mine")


def selected(state):
    key = state.get("theme") if isinstance(state, dict) else None
    return key if isinstance(key, str) and key in THEMES else "classic"


def mix(a, b, k):
    return "#" + "".join("%02x" % round(int(a[i:i+2], 16)*(1-k) + int(b[i:i+2], 16)*k)
                         for i in (1, 3, 5))


def configure_aux(theme, memo, cal):
    if memo:
        # 개별 메모 색상은 유지하고 종이와 머리글의 색조만 맞춘다.
        memo.ADD_INK = theme.accent
        memo.EMPTY_INK = theme.muted
        memo.MORE_INK = theme.muted
        wash = "#b7ccdf" if theme is THEMES["dark"] else theme.panel
        for p in [memo.NEUTRAL, *memo.PALETTE.values()]:
            for key in ("bg", "head", "edge", "field"):
                p[key] = mix(p[key], wash, .32 if key == "head" else .19)
        memo.NEUTRAL.update(bg=wash, head=mix(wash, theme.accent, .14))
    if cal:
        cal.CARD, cal.EDGE, cal.DAY, cal.GREEN = theme.tile, theme.edge, theme.ink, theme.accent
        if theme is THEMES["dark"]:
            cal.SUN, cal.SAT, cal.DIM = "#ff938a", "#82baff", "#99abb9"
        else:
            cal.COLORS["green"] = theme.accent
            cal.LEVELS = tuple((key, label, cal.COLORS[key]) for key, label, _ in cal.LEVELS)


def clock_table(ink, top, bottom, line, bg, second):
    # 기존 압축 카드의 빨강 채널로 글자와 종이의 밝기를 구분한다. 초 카드도 명암 차가 크다.
    levels = (0, 169, 212, 227, 238) if second else (33, 209, 236, 248, 255)
    points = list(zip(levels, (ink, line, bottom, top, bg)))
    colors = [ink] * levels[0]
    for (x, a), (y, b) in zip(points, points[1:]):
        colors.extend(mix(a, b, (i-x)/(y-x)) for i in range(x, y))
    colors.extend([bg] * (256 - len(colors)))
    if second and ink == "#ffffff":
        # 파란 카드의 글자 주위에서 리샘플링으로 생긴 밝은 점을 제거한다.
        colors[225:] = [top]*31
    return tuple(bytes(int(color[i:i+2], 16) for color in colors) for i in (1, 3, 5))


def recolor(data, table):
    values = data[::3]
    rgb = bytearray(len(data))
    for channel, lut in enumerate(table):
        rgb[channel::3] = values.translate(lut)
    return bytes(rgb)


class CardSheet:
    """Only the active tiles survive after a window has been built."""
    sizes = (42, 51, 60, 72, 75, 90, 120)
    widths = {"apple": 53, "paper": 87, "toss": 60, "dark": 54}

    def __init__(self, tk, parent, folder, key, size):
        self.tk, self.size, self.key = tk, size, key
        self.parts = {}
        self.sheet = None
        if key == "classic":
            return
        self.scale = min(self.sizes, key=lambda n: abs(n-size))
        self.y = sum(n for n in self.sizes if n < self.scale)
        try:
            data = (folder / ("icons-%s.png" % key)).read_bytes()
            self.sheet = tk.PhotoImage(master=parent, data=data, format="png")
            if self.sheet.width() != 1440 or self.sheet.height() != sum(self.sizes):
                self.sheet = None
        except (OSError, tk.TclError):
            pass

    def part(self, col, width=60, height=60):
        if self.sheet is None:
            return None
        if col in self.parts:
            return self.parts[col]
        n = self.scale
        x, y = n*col, self.y
        sw, sh = round(n*width/60), round(n*height/60)
        dw, dh = round(self.size*width/60), round(self.size*height/60)
        image = self.tk.PhotoImage(master=self.sheet, width=dw, height=dh)
        if self.size == n:
            image.tk.call(image, "copy", self.sheet, "-from", x, y, x+sw, y+sh)
        else:
            # Non-standard DPI, including mixed Windows/widget scaling.
            tmp = self.tk.PhotoImage(master=self.sheet, width=dw, height=sh)
            for i in range(dw):
                sx = x + int((i+.5)*sw/dw)
                tmp.tk.call(tmp, "copy", self.sheet, "-from", sx, y, sx+1, y+sh, "-to", i, 0)
            for i in range(dh):
                sy = int((i+.5)*sh/dh)
                image.tk.call(image, "copy", tmp, "-from", 0, sy, dw, sy+1, "-to", 0, i)
        self.parts[col] = image
        return image

    def tile(self, canvas, kind=None):
        is_button = kind in ICON_KEYS
        part = self.part(ICON_KEYS.index(kind) if is_button else 5)
        if part is None:
            return False
        canvas.card_surface = part
        canvas.create_image(0, 0, image=part, anchor="nw")
        if is_button:
            canvas.theme_icon = part
        return is_button

    def title(self, label):
        if self.sheet is not None:
            label.heading = self.part(6, self.widths[self.key], 19)
            label.configure(text="", image=label.heading, bd=0, padx=0, pady=0)


def arrow(key, default):
    return {"apple": "#006347", "paper": "#42532c", "toss": "#1559ec"}.get(key, default)


def label_color(key, clock):
    t = THEMES[key]
    return t.accent if key in ("classic", "apple") or key == "toss" and clock == "ss" else t.ink


def button_edge(canvas, color, fill, on=True):
    if hasattr(canvas, "card_surface"):
        canvas.itemconfigure("edge", outline=color if on else "", fill="", width=2 if on else 1)
    else:
        canvas.itemconfigure("edge", outline=color, fill=fill)


def count_surface(canvas, sheet, px, size, rect):
    sheet.tile(canvas)
    if hasattr(canvas, "card_surface"):
        canvas.itemconfigure("edge", fill="", outline="")
        canvas.tag_raise("edge")
    if sheet.key == "paper":
        rect(canvas, px(5), px(40), size-px(5), px(55), px(9), fill="#ffdfbc", outline="")


def clock_trim(canvas, clock, key, px, size):
    if key == "toss":
        return
    t = THEMES[key]
    border = t.accent if clock == "ss" and key == "dark" else t.edge
    left = size//2 - px(21 if clock == "md" else 17)
    canvas.create_line(left, px(40), size-left, px(40), fill=border)


def hinges(canvas, key, px, size, wide):
    left = size//2 - px(27 if wide else 23)
    line = {"paper": "#855934", "apple": "#a5a5ad", "toss": "#c2c9d1", "dark": "#577789"}[key]
    for x in (left, size-left):
        canvas.create_line(x, px(22), x, px(26), fill=line, width=max(2,px(2)))
        if key != "toss":
            canvas.create_line(x, px(22), x, px(24), fill="#fff4dc" if key == "paper" else "#e5edf5")
