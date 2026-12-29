import sys, unittest
import time
import threading
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness

ROWS = [("교무부", "가", 9), ("교무부", "나", 2), ("연구부", "다", 9)]      # 지어낸 이름


class ConnectAlert(unittest.TestCase):
    def setUp(self):
        self.W, self.w = harness.make({})
        self.addCleanup(harness.close, self.w)
        fake = patch.object(self.W, "connect_read", return_value=list(ROWS))
        self.read = fake.start()
        self.addCleanup(fake.stop)

    def wait_picker(self):
        end = time.monotonic() + 2
        while not getattr(self.w, "_connect_picker", None) and time.monotonic() < end:
            self.w.root.update()
            time.sleep(.01)
        self.assertIsNotNone(self.w._connect_picker)

    def test_arrivals(self):
        W = self.W
        off = W.connect_status(ROWS)
        on = W.connect_status([("교무부", "가", 2), ("교무부", "나", 3), ("연구부", "다", 9)])
        people = [("교무부", "가"), ("교무부", "나"), ("연구부", "다")]
        self.assertEqual(W.connect_arrivals(off, on, people), ["가"])          # 자리비움↔접속은 알리지 않는다
        self.assertEqual(W.connect_arrivals(None, on, people), [])             # 처음 읽음
        self.assertEqual(W.connect_arrivals(off, None, people), [])            # 메신저 꺼짐
        self.assertEqual(W.connect_arrivals(off, on, [("옛부서", "가")]), [])

    def test_no_false_arrivals(self):
        W = self.W
        key = ("A", "X")
        off = {key: 9, ("B", "X"): 9}
        for now in [{("B", "X"): 2}, {key: 0}, {key: 12},
                    W.connect_status([("A", "X", 2), ("A", "X", 9)])]:
            self.assertEqual(W.connect_arrivals(off, now, [key]), [])
        self.assertEqual(W.connect_arrivals(off, {key: 3}, [key]), ["X"])

    def test_incomplete_read_keeps_previous_status(self):
        W, w = self.W, self.w
        w.connect_prev = {("A", "X"): 9}
        self.read.side_effect = W.ConnectIncomplete()
        with patch.object(W, "is_daejeon", return_value=True), \
                patch.object(w, "connect_saved", return_value=(True, [("A", "X")])), \
                patch.object(w.root, "after") as schedule, patch.object(w, "connect_popup") as popup:
            w.connect_loop()
            end = time.monotonic() + 2
            while schedule.call_args.args[0] == 200 and time.monotonic() < end:
                schedule.call_args.args[1]()
                time.sleep(.01)
            self.assertGreater(schedule.call_args.args[0], 2000)
            self.assertEqual(w.connect_prev, {("A", "X"): 9})
            popup.assert_not_called()

    def test_delay_recovers(self):
        with patch.object(self.W, "LITE", False):
            delay = self.w.connect_delay
            self.assertEqual(delay(True, .01), 2000)
            self.assertGreater(delay(True, .5), 2000)
            self.assertEqual([delay(False, 0) for _ in range(6)], [4000, 8000, 16000, 32000, 60000, 60000])
            self.assertEqual(delay(True, 0), 2000)

    def test_slow_picker_is_shared_and_cancelled_by_delete(self):
        w = self.w
        self.W.K.save_state(connect_people=[["A", "X"]], connect_alert=True, events=[])
        w.open_settings("auto"); w.root.update()
        w.connect_close_var.set("60")
        w.connect_popup(["X"])
        pop = w._connect_pop
        self.assertIsNotNone(w.connect_close_job)
        gate = threading.Event()
        self.read.side_effect = lambda: (gate.wait(2), ROWS)[1]
        w.open_connect_picker()
        box = w.connect_request()
        try:
            w.root.update()
            self.assertFalse(box["done"].is_set())
            with patch.object(w, "ask", return_value=False):
                w.clear_connect_people()
            self.assertTrue(w.connect_saved()[0])
            with patch.object(w, "ask", return_value=True):
                w.clear_connect_people()
        finally:
            gate.set()
            self.assertTrue(box["done"].wait(1))
        time.sleep(.06); w.root.update()
        self.read.assert_called_once()
        self.assertFalse(w._connect_reading)
        self.assertFalse(pop._rows)
        self.assertIsNone(w.connect_close_job)
        self.assertIsNone(w._connect_picker)
        self.assertEqual(w.connect_saved(), (False, []))
        self.assertEqual(self.W.K.load_state()["events"], [])

    def test_codes_are_removed(self):
        clean = self.W.connect_clean
        self.assertEqual(clean("교무부 /add_emoticon26//S_FONT_COLOR=$00FF0000"), "교무부")
        self.assertEqual(clean("연구부//S_FONT_COLOR=$00AA (3/7)"), "연구부")
        self.assertEqual(clean("정보/과학부 (3/7)"), "정보/과학부")

    def test_select_all_and_group(self):
        W, w = self.W, self.w
        w.open_settings("auto"); w.root.update()
        w.open_connect_picker(); self.wait_picker()
        top = w._connect_picker

        def widgets(p):
            for c in p.winfo_children():
                yield c
                yield from widgets(c)

        def press(text):
            next(c for c in widgets(top) if c.winfo_class() in ("Button", "Checkbutton") and c.cget("text").startswith(text)).invoke()

        press("전체 선택"); press("교무부"); press("저장")          # 모두 고른 뒤 교무부만 해제
        self.assertEqual(w.connect_saved()[1], [("연구부", "다")])

    def test_search_reuses_controls_and_selects_only_visible_people(self):
        w = self.w
        w.open_settings("auto"); w.root.update()
        w.open_connect_picker(); self.wait_picker()
        def descendants(parent):
            for child in parent.winfo_children():
                yield child
                yield from descendants(child)
        top = w._connect_picker
        controls = list(descendants(top))
        entry = next(c for c in controls if c.winfo_class() == "Entry")
        entry.insert(0, "가")
        next(c for c in controls if c.winfo_class() == "Checkbutton" and c.cget("text").startswith("교무부")).invoke()
        entry.delete(0, "end")
        self.assertEqual(controls, list(descendants(top)))
        next(c for c in controls if c.winfo_class() == "Button" and c.cget("text") == "저장").invoke()
        self.assertEqual(w.connect_saved()[1], [("교무부", "가")])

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
        w.open_settings("auto"); w.root.update()
        w.open_connect_picker(); self.wait_picker()
        w.connect_popup(["가"]); w.connect_popup(["다"]); w.root.update()
        self.assertEqual(len(w._connect_pop._rows), 2)
        self.assertFalse(w.connect_saved()[0])                                 # 처음에는 꺼짐


if __name__ == "__main__":
    unittest.main()
