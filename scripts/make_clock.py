"""기존 Pillow 렌더러로 배율별 시계 조각 생성. 글꼴·색상·크기 변경 시 다시 실행."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import harness

def generate(w, percent):
    w.SC = percent / 100
    w.FlipCard.W, w.FlipCard.H = w.px(46), w.px(32)
    w._FLIP_FONTS.clear()
    class Canvas:
        def create_image(self, *args, **kw):
            return 1
    path = ROOT / "src" / "widget" / ("clock-%d.dat" % percent)
    with ZipFile(path, "w") as z:
        for kind, labels in [
            ("n", ["%02d" % i for i in range(60)] + list("월화수목금토일")),
            ("s", ["%02d" % i for i in range(60)]),
            ("d", ["%d/%d" % (m,d) for m,count in enumerate(
                [31,29,31,30,31,30,31,31,30,31,30,31],1) for d in range(1,count+1)])]:
            card = w.make_clock_card(Canvas(), {"n":"hh","s":"ss","d":"md"}[kind])
            for label in labels:
                im = card._full(label)
                width, height = im.size
                half = height // 2
                pieces = [im.tobytes()]
                for y1,y2 in [(0,half),(half,height)]:
                    part = im.crop((0,y1,width,y2))
                    for scale in (0.66,0.33):
                        size = width, max(1,round(half*scale))
                        pieces.append(part.resize(size,w.Image.BILINEAR).tobytes())
                z.writestr(ZipInfo(kind+label), b"".join(pieces), compress_type=ZIP_DEFLATED)
    print(percent, path.stat().st_size, flush=True)

if __name__ == "__main__":
    import os
    os.environ["WW_RENDER_CLOCK"] = "1"
    w = harness.load()
    assert w._ok and w.HAVE_FLIP and hasattr(w,"Image")
    for scale in (85,100,70,120,125,150):
        generate(w,scale)
