# tests/test_calstrip.py
import sys, unittest
import tkinter as tk
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "widget"))
sys.dont_write_bytecode = True
import calstrip as C

px = lambda n: n


class Pure(unittest.TestCase):
    def test_weeks_and_height(self):
        for first, n, h in ((date(2026, 2, 1), 4, 140), (date(2026, 12, 1), 5, 164), (date(2026, 8, 1), 6, 188)):
            w = C.month_weeks(first)
            self.assertEqual((len(w), C.cal_height(len(w), px)), (n, h))
        self.assertEqual(C.month_weeks(date(2026, 12, 1))[0][:3], [None, None, date(2026, 12, 1)])

    def test_shift_month(self):
        self.assertEqual(C.shift_month(date(2026, 12, 1), 1), date(2027, 1, 1))
        self.assertEqual(C.shift_month(date(2027, 1, 1), -1), date(2026, 12, 1))
        self.assertEqual(C.shift_month(date(1900, 1, 1), -1), date(1900, 1, 1))
        self.assertEqual(C.shift_month(date(2100, 12, 1), 1), date(2100, 12, 1))

    def test_load_events_drops_broken(self):
        good = {"id": "a", "date": "2026-12-05", "text": "상담"}
        for raw in (None, "x", {}, 3):
            self.assertEqual(C.load_events(raw), [])
        bad = [None, "x", {}, dict(good, date="2026-13-01"), dict(good, date=5), dict(good, text="  "),
               dict(good, text=7), dict(good, id="")]
        self.assertEqual(C.load_events(bad + [good]), [good])

    def test_new_event_cleans_text(self):
        d = date(2026, 12, 5)
        self.assertIsNone(C.new_event(d, "   \n "))
        e = C.new_event(d, "  학부모\n상담  ")
        self.assertEqual((e["date"], e["text"]), ("2026-12-05", "학부모 상담"))
        self.assertTrue(e["id"])
        self.assertEqual(len(C.new_event(d, "가" * 200)["text"]), C.TEXT_MAX)
        C.new_event(d, "a\udcffb")["text"].encode("utf-8")        # 오류가 나면 안 된다

    def test_memo_marks(self):
        memos = [{"id": "m2", "title": "성적", "alarm": "2026-12-05T15:30", "fired": True},
                 {"id": "m1", "title": "회의", "alarm": "2026-12-05T09:00", "fired": False},
                 {"id": "m3", "alarm": None}, {"id": "m4", "alarm": "깨짐"}]
        self.assertEqual(C.memo_marks(memos), {date(2026, 12, 5): [("m1", "09:00", "회의"), ("m2", "15:30", "성적")]})

    def test_fit_home_does_not_creep(self):
        fit = lambda y, h: min(y, 1000 - h)          # 화면 높이 1000
        y, lift = 700, 0
        for h in (360, 340) * 5:
            y, lift = C.fit_home(y, lift, h, fit)
            self.assertEqual(y + lift, 700)
        self.assertEqual(C.fit_home(y, lift, 190, fit), (700, 0))


class StripBase(unittest.TestCase):
    TODAY = date(2026, 12, 1)

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.saved, self.opened, self.resized, self.memos = [], [], [], []
        self.save_fails = False
        self.cal = self.make([])

    def tearDown(self):
        self.root.destroy()

    def save(self, ev):
        if self.save_fails:
            raise OSError("disk")
        self.saved.append([dict(e) for e in ev])

    def make(self, events):
        return C.CalStrip(self.root, "#f2f0eb", px, lambda s, b=False: ("Malgun Gothic", s), 400, events,
                          self.save, lambda: self.memos, self.opened.append, lambda: self.resized.append(1), today=self.TODAY)

    def dots(self):
        c = self.cal.canvas
        return sorted(t[4:] for i in c.find_withtag("dot") for t in c.gettags(i) if t.startswith("dot-"))


class Drawing(StripBase):
    def test_one_dot_per_marked_day(self):
        self.memos = [{"id": "m", "title": "x", "alarm": "2026-12-05T09:00", "fired": False}]
        self.cal = self.make([{"id": "a", "date": "2026-12-05", "text": "상담"},
                              {"id": "b", "date": "2026-12-09", "text": "회의"},
                              {"id": "c", "date": "2027-01-02", "text": "다음 달"}])
        self.assertEqual(self.dots(), ["2026-12-05", "2026-12-09"])
        self.memos = []
        self.cal.redraw()
        self.assertEqual(self.dots(), ["2026-12-05", "2026-12-09"])      # 단독 일정이 있으면 점은 남는다

    def test_navigation_resizes_only_when_weeks_change(self):
        self.assertEqual(self.cal.need_height(), 164)
        self.cal.go(1)                                                     # 2027-01 은 6주
        self.assertEqual((self.cal.month, self.cal.need_height(), len(self.resized)), (date(2027, 1, 1), 188, 1))
        self.cal.go_today()
        self.assertEqual((self.cal.month, len(self.resized)), (date(2026, 12, 1), 2))
        self.cal.show_month(date(2026, 9, 1))                              # 5주 → 5주
        self.assertEqual(len(self.resized), 2)

    def test_hit_test(self):
        for d in (date(2026, 12, 1), date(2026, 12, 31)):
            self.assertEqual(self.cal.day_at(*self.cal.cell_center(d)), d)
        self.assertIsNone(self.cal.day_at(1, 1))
        self.assertIsNone(self.cal.cell_center(date(2027, 1, 1)))

    def test_tick_follows_current_month_only(self):
        self.cal.tick(date(2027, 1, 1))
        self.assertEqual(self.cal.month, date(2027, 1, 1))
        self.cal.show_month(date(2026, 3, 1))
        self.cal.tick(date(2027, 2, 1))
        self.assertEqual((self.cal.month, self.cal.today), (date(2026, 3, 1), date(2027, 2, 1)))


class Input(StripBase):
    def setUp(self):
        super().setUp()
        self.cal.canvas.winfo_id()                                        # 창을 만들어야 숨긴 채로도 이벤트가 닿는다

    def click(self, x, y):
        self.cal.canvas.event_generate("<Button-1>", x=x, y=y)

    def test_header_clicks(self):
        y = C.HEAD_H // 2
        self.click(390, y)                                                 # ▶
        self.assertEqual(self.cal.month, date(2027, 1, 1))
        self.click(10, y)                                                  # ◀
        self.click(10, y)
        self.assertEqual(self.cal.month, date(2026, 11, 1))
        self.click(100, y)                                                 # 빈 곳은 아무 일도 없다
        self.assertEqual(self.cal.month, date(2026, 11, 1))
        self.click(200, y)                                                 # 제목 → 이번 달
        self.assertEqual(self.cal.month, date(2026, 12, 1))

    def test_day_click_opens_that_day_only(self):
        picked = []
        self.cal.open_day = picked.append
        self.click(*self.cal.cell_center(date(2026, 12, 15)))
        self.click(10, C.HEAD_H + C.DOW_H + 5)                             # 12월 첫 주의 빈 칸
        self.click(200, C.HEAD_H + 5)                                      # 요일 줄
        self.assertEqual(picked, [date(2026, 12, 15)])

    def test_wheel_moves_month(self):
        self.cal.canvas.event_generate("<MouseWheel>", delta=-120)
        self.assertEqual(self.cal.month, date(2027, 1, 1))
        self.cal.canvas.event_generate("<MouseWheel>", delta=120)
        self.cal.canvas.event_generate("<MouseWheel>", delta=120)
        self.assertEqual(self.cal.month, date(2026, 11, 1))

    def test_canvas_height_changes_before_on_resize(self):
        seen = []
        self.cal = C.CalStrip(self.root, "#f2f0eb", px, lambda s, b=False: ("Malgun Gothic", s), 400, [],
                              self.save, lambda: self.memos, self.opened.append,
                              lambda: seen.append(int(self.cal.canvas.cget("height"))), today=self.TODAY)
        self.assertEqual((int(self.cal.canvas.cget("height")), seen), (164, []))     # 만들 때는 부르지 않는다
        self.cal.go(1)
        self.assertEqual(seen, [188])


if __name__ == "__main__":
    unittest.main()
