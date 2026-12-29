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
    "apple": Theme("애플", "#e3eaf5", "#fafcff", "#c7d3e4", "#007c5a", "#1c293f",
                   "#495a73", "#dcf6ef", "#edf1f7", "#c8f7e4",
                   ("#1685e8", "#21ae62", "#eb9109", "#9664dc", "#f5b218")),
    "toss": Theme("토스", "#e1edff", "#ffffff", "#ffffff", "#1559ec", "#121926",
                  "#415574", "#e7f1ff", "#f0f3f8", "#1559ec",
                  ("#1559ec", "#00ad7c", "#ff9300", "#8050ef", "#ffbc08")),
    "paper": Theme("감성 문구점", "#f7e9d6", "#fff9ef", "#c29a77", "#426634", "#553425",
                   "#805940", "#fbe2c8", "#fff3dc", "#e1edcb",
                   ("#80b6db", "#9cc77d", "#ffbc65", "#cea8e4", "#ffce54")),
    "dark": Theme("다크 프리미엄", "#101e2c", "#1c3041", "#416071", "#69f8d4", "#f1f7ff",
                  "#b6ccdf", "#26485a", "#253f52", "#105750",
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


def icon(tk, canvas, folder, key, kind, x, y, size):
    if kind not in ICON_KEYS:
        kind = "edu"
    # 가능한 한 실제 출력 크기에 가까운 래스터를 사용한다.
    scale = min((20, 24, 28, 32, 36, 42, 48, 56), key=lambda n: abs(n-size))
    try:
        sheet = tk.PhotoImage(master=canvas, data=(folder / ("icons-%s.png" % key)).read_bytes(), format="png")
        image = tk.PhotoImage(master=canvas, width=scale, height=scale)
        sx = ICON_KEYS.index(kind)*56
        sy = sum(n for n in (20, 24, 28, 32, 36, 42, 48, 56) if n < scale)
        image.tk.call(image, "copy", sheet, "-from", sx, sy, sx+scale, sy+scale)
        canvas.theme_icon = image
        canvas.create_image(x, y, image=image)
        return True
    except (OSError, tk.TclError):
        return False
