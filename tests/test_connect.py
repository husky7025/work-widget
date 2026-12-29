import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness

ROWS = [("교무부", "가", 9), ("교무부", "나", 2), ("연구부", "다", 9)]      # 지어낸 이름


class ConnectAlert(unittest.TestCase):
    def setUp(self):
        self.W, self.w = harness.make({})
        self.addCleanup(harness.close, self.w)

    def test_arrivals(self):
        W = self.W
        off = W.connect_status(ROWS)
        on = W.connect_status([("교무부", "가", 2), ("교무부", "나", 3), ("연구부", "다", 9)])
        people = [("교무부", "가"), ("교무부", "나"), ("연구부", "다")]
        self.assertEqual(W.connect_arrivals(off, on, people), ["가"])          # 자리비움↔접속은 알리지 않는다
        self.assertEqual(W.connect_arrivals(None, on, people), [])             # 처음 읽음
        self.assertEqual(W.connect_arrivals(off, None, people), [])            # 메신저 꺼짐
        self.assertEqual(W.connect_arrivals(off, on, [("옛부서", "가")]), ["가"])   # 그룹을 옮긴 분

    def test_codes_are_removed(self):
        clean = self.W.connect_clean
        self.assertEqual(clean("교무부 /add_emoticon26//S_FONT_COLOR=$00FF0000"), "교무부")
        self.assertEqual(clean("연구부//S_FONT_COLOR=$00AA (3/7)"), "연구부")
        self.assertEqual(clean("정보/과학부 (3/7)"), "정보/과학부")

    def test_select_all_and_group(self):
        W, w = self.W, self.w
        W.connect_read = lambda: list(ROWS)
        w.open_settings("auto"); w.root.update()
        w.open_connect_picker(); w.root.update()
        top = w._connect_picker

        def widgets(p):
            for c in p.winfo_children():
                yield c
                yield from widgets(c)

        def press(text):
            next(c for c in widgets(top) if c.winfo_class() in ("Button", "Checkbutton") and c.cget("text").startswith(text)).invoke()

        press("전체 선택"); press("교무부"); press("저장")          # 모두 고른 뒤 교무부만 해제
        self.assertEqual(w.connect_saved()[1], [("연구부", "다")])

    def test_popup_auto_close(self):
        W, w = self.W, self.w
        w.connect_popup(["가"]); w.root.update()
        self.assertIsNone(w.connect_close_job)                                 # 0초(기본) = 계속 떠 있음
        w.open_settings("auto"); w.root.update()
        self.assertEqual(w.connect_close_var.get(), "0")
        w.connect_close_var.set("1"); w.root.update()
        self.assertEqual(W.K.load_state()["connect_close_s"], 1)
        pop = w._connect_pop
        import time
        end = time.time() + 3
        while pop.winfo_exists() and time.time() < end:
            w.root.update(); time.sleep(0.05)
        self.assertFalse(pop.winfo_exists())

    def test_reconnect_is_silent(self):
        W = self.W
        dark = {("g", str(i)): 9 for i in range(20)}
        lit = {k: 2 for k in dark}
        self.assertEqual(W.connect_arrivals(dark, lit, [("g", "1")]), [])
        one = dict(dark, **{}); one[("g", "1")] = 2
        self.assertEqual(W.connect_arrivals(dark, one, [("g", "1")]), ["1"])   # 아침 첫 접속은 알린다

    def test_popup_picker_and_save(self):
        W, w = self.W, self.w
        W.connect_read = lambda: list(ROWS)
        w.open_settings("auto"); w.root.update()
        w.open_connect_picker(); w.root.update()
        w.connect_popup(["가"]); w.connect_popup(["다"]); w.root.update()
        self.assertEqual(len(w._connect_pop._rows), 2)
        self.assertFalse(w.connect_saved()[0])                                 # 처음에는 꺼짐


if __name__ == "__main__":
    unittest.main()
