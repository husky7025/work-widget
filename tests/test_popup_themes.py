"""가상 알림으로 테마, 상태 전환, 닫기 동작을 검사한다."""
import unittest
from unittest.mock import patch
import harness


class PopupThemes(unittest.TestCase):
    def setUp(self):
        self.m, self.w = harness.make({})
        self.addCleanup(harness.close, self.w)

    def test_notice_and_warning_each_theme(self):
        m = self.m
        with patch.object(m.tk.Misc, "bell"):
            for key in m.themes.THEMES:
                colors = m.themes.popup_palette(key)
                with self.subTest(key=key), patch.object(m.MEMO, "POPUP", colors):
                    for warn in (True, False):
                        popup = m.MEMO.notice_popup(self.w.root, m.px, m.F, "알림", body=["예시"], warn=warn)
                        inner = popup.winfo_children()[0]
                        self.assertEqual(popup["bg"], colors["danger" if warn else "edge"])
                        self.assertEqual(inner["bg"], colors["bg"])
                        button = next(c for c in inner.winfo_children() if c.winfo_class() == "Button")
                        self.assertEqual(button["fg"], colors["button_ink"])
                        button.invoke()
                        self.assertFalse(popup.winfo_exists())

    def test_connect_names_align_and_close(self):
        w = self.w
        self.m.K.save_state(connect_close_s=1)
        with patch.object(self.m.winsound, "MessageBeep"):
            w.connect_popup(["예시%d" % i for i in range(12)])
            w.connect_popup(["예시4"])
        pop = w._connect_pop
        self.assertEqual(len(pop._list["text"].splitlines()), 10)
        self.assertEqual(len(pop._times["text"].splitlines()), 10)
        self.assertEqual(pop._list["text"].splitlines()[-1], "예시4 선생님")
        w.root.after(1100)
        w.root.update()
        self.assertFalse(pop.winfo_exists())

    def test_update_reuses_window_and_clears_warning(self):
        w = self.w
        w.upd_popup("실패", "예시", "#c82014", 1000)
        pop = w._upd_pop
        self.assertEqual(pop._t["fg"], self.m.POPUP["danger"])
        w.upd_popup("완료")
        self.assertIs(w._upd_pop, pop)
        self.assertEqual(pop._t["fg"], self.m.POPUP["accent"])
        self.assertIsNone(w._upd_pop_after)
        w.root.update()
        self.assertTrue(pop._t.winfo_ismapped())
        pop._t.event_generate("<Button-1>", x=4, y=4)
        w.root.update()
        self.assertFalse(pop.winfo_exists())

    def test_click_does_not_leave_old_timer(self):
        w = self.w
        w.upd_popup("첫 알림", "예시", close_ms=5000)
        w.root.update()
        old = w._upd_pop_after
        w._upd_pop._s.event_generate("<Button-1>", x=2, y=1)
        w.root.update()
        self.assertNotIn(old, w.root.tk.call("after", "info"))
        w.upd_popup("다음 알림", close_ms=50)
        w.root.after(90)
        w.root.update()
        self.assertIsNone(w._upd_pop)

    def test_confirm_keys(self):
        w = self.w
        for key, answer in (("Escape", False), ("Return", True)):
            w.root.after(100, lambda: w.root.grab_current().event_generate("<%s>" % key))
            self.assertIs(w.ask("확인", "테스트"), answer)
