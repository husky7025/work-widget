"""Draw original toolbar glyphs at the widget's common Windows display sizes."""
import math
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFilter
ROOT = Path(__file__).resolve().parents[1] / "src" / "widget"
sys.path.insert(0, str(ROOT))
from widget_themes import THEMES, mix


def draw(key, index, color):
    paper, neon = key == "paper", key == "dark"
    fg = "#704328" if paper else color
    im = Image.new("RGBA", (112, 112))
    d = ImageDraw.Draw(im)

    def shape(fn, coords, paint=color, **kw):
        fn(coords, fill=None if neon else paint, outline=fg if neon or paper else None,
           width=6 if neon else 5, **kw)

    def box(coords, paint=color, r=10):
        shape(d.rounded_rectangle, coords, paint, radius=r)

    def dot(x, y, r, paint="white"):
        d.ellipse((x-r,y-r,x+r,y+r), fill=fg if neon or paper else paint)

    pale = mix(color, "#ffffff", .48)
    if index == 0:
        box((8,49,104,97), pale)
        shape(d.polygon, [(28,97),(28,42),(56,22),(84,42),(84,97)])
        d.line((19,46,56,18,93,46), fill=fg, width=7)
        d.line((56,22,56,6,77,10,56,14), fill=fg, width=4)
        dot(56,47,10)
        box((46,69,66,100), "white", 5)
        for x in (18,94):
            for y in (65,82):
                dot(x,y,4)
    elif index in (1,2):
        shape(d.polygon, [(10,88),(10,24),(43,24),(53,34),(98,34),(98,88)], mix(color,"#000000",.14))
        box((19,33,90,74), pale, 5)
        box((23,43,87,74), "#ffffff", 4)
        if index == 1:
            box((7,52,105,96))
            d.line((43,69,69,69), fill="white" if not paper and not neon else fg, width=7)
        else:
            shape(d.polygon, [(8,96),(21,50),(106,50),(94,96)])
    elif index == 3:
        shape(d.polygon, [(30,73),(19,103),(61,82)])
        shape(d.ellipse, (6,13,106,88))
        for x in (34,56,78):
            dot(x,51,6)
    else:
        pts = [(56 + r*math.sin(i*math.pi/5), 58 - r*math.cos(i*math.pi/5))
               for i in range(10) for r in [51 if i%2 == 0 else 28]]
        shape(d.polygon, pts)
    if neon:
        im = Image.alpha_composite(im.filter(ImageFilter.GaussianBlur(6)), im)
    if key == "apple":
        # Rounded highlights on top of the coloured shapes.
        mask = im.getchannel("A")
        shade = Image.new("RGBA", im.size)
        shine = ImageDraw.Draw(shade)
        for y in range(112):
            shine.line((0,y,111,y), fill=(255,255,255,max(0,150-2*y)))
        im = Image.alpha_composite(im, shade)
        im.putalpha(mask)
        shadow = Image.new("RGBA", im.size, "#29466a")
        shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(4)).point(lambda v: v//3))
        shadow.alpha_composite(im, (0,-4))
        im = shadow
    return im


if __name__ == "__main__":
    for key, theme in THEMES.items():
        if key == "classic":
            continue
        sizes = (20, 24, 28, 32, 36, 42, 48, 56)
        sheet = Image.new("RGBA", (280, sum(sizes)))
        for i, color in enumerate(theme.icons):
            glyph = draw(key, i, color)
            y = 0
            for n in sizes:
                sheet.paste(glyph.resize((n,n), Image.Resampling.LANCZOS), (56*i,y))
                y += n
        sheet.save(ROOT / ("icons-%s.png" % key))
