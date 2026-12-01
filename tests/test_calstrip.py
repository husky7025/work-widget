# tests/test_calstrip.py
import sys, unittest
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


if __name__ == "__main__":
    unittest.main()
