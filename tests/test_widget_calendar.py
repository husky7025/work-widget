import sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness

EV = [{"id": "a", "date": date.today().isoformat(), "text": "상담"}]


class Calendar(unittest.TestCase):
    def make(self, **st):
        self.W, self.w = harness.make(st)
        self.addCleanup(harness.close, self.w)
        return self.w

    def order(self):
        return list(self.w.root.pack_slaves())

    def test_default_off_keeps_layout(self):
        w = self.make()
        self.assertFalse(w.cal_on())
        self.assertEqual((w.cal_extra(), w.base_h), (0, self.W.SIZE_H))
        self.assertNotIn(w.cal, self.order())

    def test_toggle_height_order_and_persistence(self):
        w = self.make(events=EV, x=100, y=40)
        w.cal_var.set(True); w.apply_cal()
        w.root.update_idletasks()
        self.assertEqual(w.base_h, self.W.SIZE_H + w.cal.need_height() + self.W.px(4))
        self.assertEqual(self.order()[:2], [w.bar, w.cal])
        w.cal.open_day(date.today())
        w.cal_var.set(False); w.apply_cal()
        self.assertEqual((w.base_h, w.cal.popup), (self.W.SIZE_H, None))
        self.assertEqual(self.W.K.load_state()["events"], EV)
        self.assertFalse(self.W.K.load_state()["cal_on"])

    def test_memo_alarm_marks_follow_memo_switch(self):
        memo = {"id": "m", "title": "x", "kind": "text", "alarm": date.today().isoformat() + "T23:59", "fired": True}
        w = self.make(cal_on=True, memo_on=True, memos=[memo])
        self.assertTrue(w.cal.canvas.find_withtag("dot"))
        w.memo_var.set(False); w.apply_memo()
        self.assertFalse(w.cal.canvas.find_withtag("dot"))
        w.memo_var.set(True); w.apply_memo()
        w.memo_strip.find("m")["alarm"] = None
        w.memo_strip.changed(now=True)
        self.assertFalse(w.cal.canvas.find_withtag("dot"))

    def test_bottom_position_returns_home(self):
        w = self.make(x=100, y=40)
        home = w.root.winfo_screenheight() - self.W.SIZE_H - 2
        w.root.geometry("+100+%d" % home); w.root.update_idletasks()
        w.cal_var.set(True); w.apply_cal()
        for n in (1, -1) * 3:
            w.cal.go(n)
        w.root.update_idletasks()
        self.assertLess(w.root.winfo_y(), home)
        self.assertEqual(w.root.winfo_y() + w.cal_lift, home)
        w.save_pos()
        self.assertEqual(self.W.K.load_state()["y"], home)
        w.cal_var.set(False); w.apply_cal(); w.root.update_idletasks()
        self.assertEqual((w.root.winfo_y(), w.cal_lift), (home, 0))

    def test_popup_closes_on_fold_and_blocks_autofold(self):
        w = self.make(cal_on=True)
        w.cal.open_day(date.today()); w.root.update()
        self.assertTrue(w.fold_blocked())
        w.fold()
        self.assertIsNone(w.cal.popup)

    def test_fold_level_is_kept_and_changes_height(self):
        W = harness.load()
        row, head = W.px(22 + 18 + 30 + 6), W.px(22 + 6)
        for level, extra in ((1, row), (2, head)):
            w = self.make(cal_on=True, cal_fold=level)
            self.assertEqual((w.cal.level, w.base_h), (level, W.SIZE_H + W.px(4) + extra))
        w = self.make(cal_on=True, cal_fold=1)
        w.cal.fold_more()
        w.root.update_idletasks()
        self.assertEqual((self.W.K.load_state()["cal_fold"], w.base_h), (2, self.W.SIZE_H + self.W.px(4) + head))
        w.cal.fold_less()
        w.cal.fold_less()
        self.assertEqual(self.W.K.load_state()["cal_fold"], 0)
        self.assertEqual(w.base_h, self.W.SIZE_H + self.W.px(4) + w.cal.need_height())

    def test_fold_default_and_broken_values_open_fully(self):
        self.assertEqual(self.make(cal_on=True).cal.level, 0)
        for bad in ("접힘", 7, None, [1]):
            self.assertEqual(self.make(cal_on=True, cal_fold=bad).cal.level, 0)

    def test_old_bool_fold_value_still_reads(self):
        self.assertEqual(self.make(cal_on=True, cal_fold=True).cal.level, 1)       # 미리보기 때 저장한 값

    def test_fold_save_failure_does_not_break_folding(self):
        w = self.make(cal_on=True)
        orig = self.W.K.save_state
        def boom(**kw):
            raise ValueError("비밀")
        self.W.K.save_state = boom
        self.addCleanup(setattr, self.W.K, "save_state", orig)
        w.cal.fold_more()
        self.assertEqual(w.cal.level, 1)                                    # 저장 실패는 접기를 막지 않는다
        log = self.W.K.LOG.read_text(encoding="utf-8")
        self.assertIn("ValueError", log)
        self.assertNotIn("비밀", log)

    def test_save_error_logs_no_content(self):
        w = self.make(cal_on=True)
        orig = self.W.K.save_state
        def boom(**kw):
            raise ValueError("비밀 일정")
        self.W.K.save_state = boom
        self.addCleanup(setattr, self.W.K, "save_state", orig)
        self.assertFalse(w.cal.add_event(date.today(), "비밀 일정"))
        log = self.W.K.LOG.read_text(encoding="utf-8")
        self.assertIn("ValueError", log)
        self.assertNotIn("비밀 일정", log)
