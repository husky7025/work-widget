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


    def test_depth_follows_preview_and_keeps_hinge(self):
        dlg = self.picker()
        radios = [c for c in descendants(dlg) if c.winfo_class() == "Radiobutton"]
        for radio in radios:
            radio.invoke()
            self.w.root.update()
            tiles = [c for c in descendants(dlg) if c.winfo_class() == "Canvas"]
            self.assertEqual(len(tiles), 12)
            if radio["value"] == "classic":
                self.assertFalse(any(c.find_withtag("relief") for c in tiles))
                continue
            self.assertTrue(all(len(c.find_withtag("relief")) == 1 for c in tiles))
            self.assertIs(tiles[1].relief_layer, tiles[2].relief_layer)
            self.assertIsNot(tiles[1].relief_layer, tiles[4].relief_layer)
            self.assertTrue(tiles[1].relief_layer.transparency_get(self.m.TILE//2, self.m.px(47)))
            self.assertFalse(tiles[1].relief_layer.transparency_get(self.m.px(7), self.m.px(24)))
        press(dlg, "취소")

    def test_frame_resizes(self):
        for key in ("apple", "paper", "toss", "dark"):
            c = self.m.tk.Canvas(self.w.root)
            for h in (190, 370, 58):
                c.delete("all")
                self.m.themes.panel(c, 424, h, key, int, self.m.round_rect)
                self.assertEqual(c.frame_image.height(), h)
                self.assertTrue(c.frame_image.transparency_get(0, 0))
                self.assertFalse(c.frame_image.transparency_get(211, h-2))
                self.assertFalse(c.frame_image.transparency_get(211, h//2))
            c.destroy()


class CalendarMemoThemeTests(TestCase):
    def test_dark_calendar_note_and_alarm(self):
        # 시험 환경에서는 모듈을 한 번만 읽으므로 앱 시작 시의 색 설정을 재현한다.
        m = harness.load()
        self.addCleanup(m.themes.configure_aux, m.STYLE, m.MEMO, m.CAL)
        dark = m.themes.THEMES["dark"]
        m.themes.configure_aux(dark, m.MEMO, m.CAL)
        m, w = harness.make({"memo_on": True, "cal_on": True})
        self.addCleanup(harness.close, w)
        note = m.MEMO.new_memo("테스트")
        note["color"] = "blue"
        w.memo_strip.memos.append(note)
        w.memo_strip.open(note["id"])
        win = w.memo_strip.wins[note["id"]]
        win.alarm_dialog()
        w.cal.open_day(w.cal.today)
        w.open_today()
        w.root.update()
        self.assertEqual(win.text_w["fg"], dark.ink)
        self.assertEqual(w.cal.popup.entry["fg"], dark.ink)
        self.assertTrue(win._alarm_d.winfo_exists())
        self.assertEqual(note["color"], "blue")
        self.assertEqual(m.CAL.COLORS["red"], m.MEMO.POPUP["danger"])
        self.assertEqual(w.today_win.tree["style"], "Today.WW.Treeview")
