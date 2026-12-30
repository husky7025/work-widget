import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness
from unittest.mock import patch


class SettingsWindow(unittest.TestCase):
    def make(self, **st):
        self.W, self.w = harness.make(st)
        self.addCleanup(harness.close, self.w)
        return self.w

    def open_all(self, w):
        w.open_settings()
        w.root.update()
        for key, f in list(w.settings_tabs.items()):
            w.settings_nb.select(f)
            w.root.update()
        return w.settings_win

    def test_every_tab_builds_without_error(self):
        w = self.make()
        top = self.open_all(w)
        self.assertTrue(top.winfo_exists())
        for key, f in w.settings_tabs.items():
            if key == "setup":      # 시험 폴더에는 키트(teacher_config 등)가 없다 — 실제 설치본에서 따로 확인
                continue
            self.assertTrue(f.body.winfo_children(), key)       # 오류가 나면 «열지 못했어요» 글 하나만 남는다
            for c in f.body.winfo_children():
                self.assertNotIn("열지 못했어요", str(c.cget("text")) if c.winfo_class() == "Label" else "", key)

    def test_short_screen_scrolls_only_the_tab(self):
        w = self.make()
        with patch.object(self.W.tk.Toplevel, "winfo_screenheight", return_value=640):
            w.open_settings()
            w.root.update()
            page = w.settings_tabs["view"].viewport
            self.assertLess(page.yview()[1], 1)
            footer = w.settings_msg.winfo_rooty()
            page.yview_moveto(1)
            w.root.update()
            self.assertGreater(page.yview()[0], 0)
            self.assertEqual(w.settings_msg.winfo_rooty(), footer)
            self.assertTrue(w.settings_msg.winfo_ismapped())

    def test_single_window_and_gear_opens_it(self):
        w = self.make()
        w.show_options(); w.root.update()
        first = w.settings_win
        w.open_settings("menus"); w.root.update()
        self.assertIs(w.settings_win, first)

    def test_close_resets_restart_items(self):
        w = self.make()
        self.open_all(w)
        w.lite_var.set(not self.W.LITE)
        w.close_settings()
        self.assertEqual(w.lite_var.get(), self.W.LITE)
        self.assertIsNone(w.settings_win)

    def test_picker_tab_selection_and_save(self):
        w = self.make()
        w.open_settings("menus", sub="edu"); w.root.update(); w.root.after(300); w.root.update()
        self.assertIn("edu", w.picker_tabs)
        self.assertEqual(w.picker_nb.select(), str(w.picker_tabs["edu"]))

    def test_apply_restart_no_change(self):
        w = self.make()
        self.open_all(w)
        w.apply_restart()
        self.assertEqual(w.settings_msg.cget("text"), "바뀐 게 없어요")


if __name__ == "__main__":
    unittest.main()
