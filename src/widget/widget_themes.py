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


def popup_palette(key):
    """알림·확인창 전용 색. 메모의 개별 종이 색은 바꾸지 않는다."""
    t = THEMES[key]
    dark = key == "dark"
    head = {"classic": "#e0eee6", "apple": "#e3ecf9", "toss": "#e7f1ff",
            "paper": "#f9e6c9", "dark": "#1c3c48"}[key]
    return dict(bg=t.tile, head=head, field=t.panel, ink=t.ink, muted=t.muted,
                edge=mix(t.edge, t.accent, .42), accent=t.accent,
                button_ink=t.panel if dark else "#ffffff",
                danger="#ff9f95" if dark else "#b62622",
                warning="#ffd58b" if dark else "#945211",
                warning_bg="#4a2930" if dark else "#ffebe6",
                glint=mix(t.tile, t.accent, .32 if dark else .13),
                mark="✿" if key == "paper" else "●")


def popup_button(p, warning=False, secondary=False):
    bg = p["field"] if secondary else p["danger"] if warning else p["accent"]
    return dict(bg=bg, fg=p["ink"] if secondary else p["button_ink"],
                activebackground=p["head"], activeforeground=p["ink"], relief="flat",
                cursor="hand2", bd=0, pady=4, highlightthickness=0)


def list_style(sty, p, font, height, width):
    for element in ("Vertical.Scrollbar.trough", "Vertical.Scrollbar.thumb"):
        if "WW." + element not in sty.element_names():
            sty.element_create("WW." + element, "from", "clam", element)
    # Windows 기본 목록 테두리가 빈 영역을 흰색으로 그리지 않도록 한다.
    if "WW.Treeview.field" not in sty.element_names():
        sty.element_create("WW.Treeview.field", "from", "default", "Treeview.field")
    sty.layout("WW.Treeview", [("WW.Treeview.field", {"sticky": "nswe", "children": [
        ("Treeview.treearea", {"sticky": "nswe"})]})])
    sty.configure("WW.Treeview", font=font, rowheight=height,
                  background=p["bg"], fieldbackground=p["bg"], foreground=p["ink"], borderwidth=0)
    sty.map("WW.Treeview", background=[("selected", p["accent"])], foreground=[("selected", p["button_ink"])])
    sty.layout("WW.Vertical.TScrollbar", [("WW.Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("WW.Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    sty.configure("WW.Vertical.TScrollbar", background=mix(p["field"], p["accent"], .48), troughcolor=p["field"],
                  bordercolor=p["field"], lightcolor=p["field"], darkcolor=p["field"], arrowsize=width, gripcount=0)


def configure_aux(theme, memo, cal):
    key = next(k for k, t in THEMES.items() if t == theme)
    p = popup_palette(key)
    dark = key == "dark"
    saturday = "#8fc5ff" if dark else "#235db2"
    if memo:
        memo.POPUP = p
        memo.ADD_INK = theme.accent
        memo.EMPTY_INK = memo.MORE_INK = theme.muted
        memo.INK = theme.ink
        memo.DONE = memo.HINT = theme.muted
        memo.SATURDAY = saturday
        memo.NEUTRAL.update(p)
        # 원래 포스트잇 색에서 매번 계산해 테마 전환을 반복해도 색이 흐려지지 않는다.
        for name, original in memo.PAPER_COLORS.items():
            paper = memo.PALETTE[name]
            paper.update(p)
            for part, weight in (("bg", .13), ("head", .23), ("field", .07), ("edge", .52)):
                tint = original["edge"] if dark else original[part]
                paper[part] = mix(p[part], tint, weight if dark else .78)
    if cal:
        cal.CARD, cal.EDGE, cal.DAY, cal.GREEN = theme.tile, p["edge"], theme.ink, theme.accent
        cal.HEAD, cal.DIM, cal.SAT = p["head"], theme.muted, saturday
        cal.SUN, cal.ORANGE = p["danger"], "#ffbc65" if dark else "#af5500"
        cal.COLORS.update(green=theme.accent, orange=cal.ORANGE, red=cal.SUN)
        cal.LEVELS = tuple((k, label, cal.COLORS[k]) for k, label, _ in cal.LEVELS)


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
        self.layers = {}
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
            self.depth(canvas)
            canvas.theme_icon = part
        return is_button

    def depth(self, canvas, clock=None):
        if self.key == "classic":
            return
        variant = "date" if clock == "md" else "second" if clock == "ss" else "clock" if clock else "tile"
        if variant not in self.layers:
            data = relief(self.key, self.size, variant)
            self.layers[variant] = self.tk.PhotoImage(master=canvas, data=data, format="png")
        canvas.relief_layer = self.layers[variant]
        canvas.create_image(0, 0, image=canvas.relief_layer, anchor="nw", tags="relief")

    def clock_face(self, canvas, clock, px, rect, animated):
        if self.key == "classic":
            return
        if not animated:
            t = THEMES[self.key]
            margin = px(3 if clock == "md" else 7)
            rect(canvas, margin, px(8), self.size-margin, px(40), px(10),
                 fill=t.seconds if clock == "ss" else t.clock, outline="")
        self.depth(canvas, clock)

    def title(self, label):
        if self.sheet is not None:
            label.heading = self.part(6, self.widths[self.key], 19)
            label.configure(text="", image=label.heading, bd=0, padx=0, pady=0)


def arrow(key, default):
    return {"apple": "#006347", "paper": "#42532c", "toss": "#1559ec"}.get(key, default)


def digit_color(key, clock):
    if key == "toss" and clock == "ss":
        return "#ffffff"
    t = THEMES[key]
    return t.accent if key == "dark" or clock == "ss" else t.ink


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
    sheet.depth(canvas)
    if hasattr(canvas, "card_surface"):
        canvas.itemconfigure("edge", fill="", outline="")
        canvas.tag_raise("edge")
    if sheet.key == "paper":
        rect(canvas, px(5), px(40), size-px(5), px(55), px(9), fill="#ffdfbc", outline="")


# 윗면 반사광, 아래쪽 그림자, 경첩, 판 테두리. 기본 테마는 기존 경로를 그대로 쓴다.
FINISH = {
    "apple": ("#ffffff", "#495d80", "#eef4ff", "#98a8bf", 10, .30),
    "toss": ("#ffffff", "#6688bf", "#f3f9ff", "#aec7ee", 7, .17),
    "paper": ("#fff9dc", "#7d4926", "#ffedd0", "#aa7045", 6, .26),
    "dark": ("#95ebf8", "#000913", "#a4f6ff", "#346573", 7, .49),
}


def panel(canvas, width, height, key, px, rect):
    t = THEMES[key]
    if key == "classic":
        rect(canvas, 1, 1, width-2, height-2, px(16), fill=t.panel, outline="#d6d1c6", width=1)
        return
    import tkinter as tk
    # 큰 창 전체를 다시 그리지 않고 모서리와 변의 한 조각만 계산한다.
    if not hasattr(canvas, "rim_source"):
        n = px(36) | 1
        canvas.rim_source = tk.PhotoImage(master=canvas, data=frame_patch(key, n), format="png")
    patch = canvas.rim_source
    r = patch.width()//2
    frame = tk.PhotoImage(master=canvas, width=width, height=height)
    canvas.frame_image = frame
    for y, h, sy, sh in ((0,r,0,r), (r,height-2*r,r,1), (height-r,r,r+1,r)):
        for x, w, sx, sw in ((0,r,0,r), (r,width-2*r,r,1), (width-r,r,r+1,r)):
            if w > 0 and h > 0:
                frame.tk.call(frame, "copy", patch, "-from", sx, sy, sx+sw, sy+sh,
                              "-to", x, y, x+w, y+h)
    canvas.create_image(0, 0, anchor="nw", image=frame)


def rgba_png(n, raw):
    import struct
    import zlib

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name+data))

    header = struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)
    return (bytes.fromhex("89504e470d0a1a0a") + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 4)) + chunk(b"IEND", b""))


def frame_patch(key, n):
    import math
    panel_color = THEMES[key].panel
    light, shadow, highlight, edge, _, power = FINISH[key]
    # 모서리에서 빛의 방향도 조금씩 바뀌도록 좌상단과 우하단의 경계를 보간한다.
    top = [edge, highlight, light, mix(panel_color, edge, .46), mix(panel_color, light, .7), panel_color]
    bottom = [mix(edge, shadow, .38), edge, highlight, mix(panel_color, shadow, power),
              mix(panel_color, shadow, power*.44), panel_color]
    raw = bytearray()
    for j in range(n):
        raw.append(0)
        y = (j+.5)*36/n-18
        for i in range(n):
            x = (i+.5)*36/n-18
            dx, dy = max(0, abs(x)-5), max(0, abs(y)-5)
            d = 12.6 - math.hypot(dx,dy)
            if d < 0:
                raw.extend(bytes(4))
                continue
            if d >= 5:
                color = panel_color
            else:
                k = min(1, max(0, .5 + (x*.28+y*.72)/24))
                a = int(d)
                color = mix(mix(top[a], bottom[a], k), mix(top[a+1], bottom[a+1], k), d-a)
            raw.extend(bytes.fromhex(color[1:]))
            raw.append(255)
    return rgba_png(n, raw)


def relief(key, n, variant):
    """같은 크기의 시계가 한 장을 공유하는 투명 레이어. 초마다 다시 만들지 않는다."""
    import math

    def rgb(value):
        return bytes.fromhex(value[1:])

    def distance(x, y, half_x, half_y, radius):
        a, b = abs(x)-half_x+radius, abs(y)-half_y+radius
        return math.hypot(max(a, 0), max(b, 0)) + min(max(a, b), 0) - radius

    light, shadow, highlight, edge, radius, power = FINISH[key]
    dark, paper = key == "dark", key == "paper"
    clock, second = variant != "tile", variant == "second"
    t = THEMES[key]
    if dark and second:
        light, highlight, edge = "#53ffd4", "#b0ffe6", "#00c9a9"
    white, black, shine, rim, bg = map(rgb, (light, shadow, highlight, edge, t.panel))
    metal = rgb("#8a623d" if paper else "#4c6373" if dark else "#919eaf")
    scale = n/60
    hw = 27 if variant == "date" else 23
    shade = [rgb(mix(t.panel, shadow, power*(1-i/32))) for i in range(33)]
    raw = bytearray()
    for j in range(n):
        raw.append(0)
        y = (j+.5)/scale
        for i in range(n):
            x = (i+.5)/scale
            dx = x-30
            d = distance(dx, y-29.4, 28.8, 28.3, radius)
            color, alpha = white, 0
            if d > 0:
                color, alpha = bg, min(1., d*scale+.3)
                if y > 34 and d < 3.1:
                    color, alpha = shade[round(d*10)], 1
            elif d > -1.1:
                color, alpha = (shine, .87) if y < 15 else (rim, .65)
            elif d > -2.5:
                color, alpha = (white, .35) if y < 26 else (black, power*.52)
            elif y < 13:
                color, alpha = white, (1-y/13)*(.16 if dark else .24)
            elif y > 50:
                color, alpha = black, power*.32*(y-50)/10
            if clock:
                sy = y-24
                r = distance(dx, sy, hw, 16, 6)
                if r <= 0:
                    # 위아래 두 판의 서로 다른 경사와 접히는 틈
                    if r > -1:
                        color, alpha = (shine, .76) if sy < -4 else (rim, .82)
                    elif sy < 0:
                        color, alpha = (white, .21*(-sy/16)) if sy < -5 else (black, power*.55*(1+sy/5))
                    else:
                        color, alpha = (white, .15*(1-sy/6)) if sy < 6 else (black, power*.62*(sy-6)/10)
                    if abs(sy) <= .48/scale:
                        color, alpha = black, .32 if dark else .18
                    elif .48/scale < sy < 1.45/scale:
                        color, alpha = white, .13
                elif r < 3.6:
                    if dark and second:
                        color, alpha = white, .45*(1-r/3.6)
                    elif sy > 0:
                        color, alpha = black, power*(1-r/3.6)
                    else:
                        color, alpha = rim, .44*(1-r/3.6)
                # 금속 경첩은 숫자와 독립적으로 고정한다.
                pin = abs(dx)-hw
                if abs(pin) < 1.36 and abs(sy) < 2.4:
                    color, alpha = metal, .94
                    if -.9 < pin < .25 and -1.7 < sy < 1.4:
                        color, alpha = shine, .98
                    if sy > 1.5:
                        color, alpha = black, .76
            raw.extend(color)
            raw.append(round(alpha*255))
    return rgba_png(n, raw)
