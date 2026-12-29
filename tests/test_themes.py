"""설정에서 미리보기와 저장을 실제 Tk 버튼으로 확인한다."""
from unittest import TestCase
from unittest.mock import Mock, patch
import harness


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def press(widget, text):
    next(child for child in descendants(widget) if child.winfo_class() == "Button"
         and text in child["text"]).invoke()


class ThemeTests(TestCase):
    def setUp(self):
        self.m, self.w = harness.make({"memo_on": False, "mine_tile": True})
        self.addCleanup(harness.close, self.w)
        self.w.relaunch = Mock()
        self.w.open_settings()
        self.w.root.update()

    def picker(self):
        press(self.w.settings_win, "미리보기 및 변경")
        self.w.root.update()
        return self.w.settings_win.grab_current()

    def test_preview_all_and_cancel(self):
        dlg = self.picker()
        options = [c for c in descendants(dlg) if c.winfo_class() == "Radiobutton"]
        self.assertEqual(len(options), 5)
        for radio in options:
            radio.invoke()
            self.w.root.update()
            tiles = [c for c in descendants(dlg) if c.winfo_class() == "Canvas"]
            self.assertEqual(len(tiles), 12)
            if radio["text"] != "기본":
                self.assertEqual(sum(hasattr(c, "theme_icon") for c in tiles), 5)
        press(dlg, "취소")
        self.assertNotIn("theme", self.m.K.load_state())
        self.w.relaunch.assert_not_called()

    def test_save_and_restore(self):
        self.w.mine_var.set(False)
        dlg = self.picker()
        next(c for c in descendants(dlg) if c.winfo_class() == "Radiobutton" and c["text"] == "감성 문구점").invoke()
        press(dlg, "적용하고")
        self.w.root.after(350)
        self.w.root.update()
        self.w.relaunch.assert_called_once()
        state = self.m.K.load_state()
        self.assertEqual(self.m.themes.selected(state), "paper")
        self.assertTrue(state["mine_tile"])
        path = self.m.K.BASE / "themes-test.json"
        self.m.archive.write_backup(path, self.w.snapshot(), self.m.sub_job_ok)
        self.assertEqual(self.m.archive.read_backup(path, self.m.sub_job_ok)["theme"], "paper")

    def test_busy_and_write_error(self):
        self.w.busy = True
        self.w.apply_restart(theme="dark")
        self.assertNotIn("theme", self.m.K.load_state())
        self.w.busy = False
        with patch.object(self.m.K, "save_state", side_effect=OSError):
            self.w.apply_restart(theme="dark")
        self.assertIn("저장하지 못", self.w.settings_msg["text"])
        self.w.relaunch.assert_not_called()

    def test_invalid_or_missing(self):
        for state in ({}, {"theme": ["dark"]}, {"theme": "unknown"}, None):
            self.assertEqual(self.m.themes.selected(state), "classic")
        with self.assertRaises(ValueError):
            self.m.archive.check_data({"theme": "unknown"}, self.m.sub_job_ok)

