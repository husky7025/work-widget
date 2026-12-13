import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch, PropertyMock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness


class Archive(unittest.TestCase):
    def setUp(self):
        self.W = harness.load()
        self.a = self.W.archive
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "copy.json"

    def test_round_trip_and_exclusions(self):
        w = self.W
        data = {"memos": [w.MEMO.new_memo(text="한글 📝")],
                "events": [w.CAL.new_event(date.today(), "회의")],
                "submenus": json.loads(json.dumps(w.sub_defaults())),
                "tiles_hidden": ["jeopsu"], "opacity": 0.5}
        self.a.write_backup(self.path, dict(data, password="secret", trip_last={}, browser="edge",
                                             ot_task="private", update_checked="time"), w.sub_job_ok)
        self.assertEqual(self.a.read_backup(self.path, w.sub_job_ok), data)

    def test_bad_backup_preserves_previous_file(self):
        self.path.write_bytes(b"original")
        with self.assertRaises(ValueError):
            self.a.write_backup(self.path, {"memos": [{"id": "bad", "items": [1]}]}, self.W.sub_job_ok)
        self.assertEqual(self.path.read_bytes(), b"original")

    def test_reject_unknown_fields_or_invalid_values(self):
        for payload in [{"password": "xx"}, {"memos": [{"id": "a"}, {"id": "a"}]},
                        {"submenus": {"mine": [{"name": "a", "job": ["bad", 9]}]}},
                        {"events": [{"id": "1", "text": "a", "date": "2026-02-31"}]},
                        {"clock_cards": [[]]}, {"memos": [{"id": "1", "alarm": "2026-01-02T09:00+09:00"}]}]:
            with self.subTest(data=payload), self.assertRaises(ValueError):
                self.a.check_data(payload, self.W.sub_job_ok)

    def test_daily_does_not_overwrite_and_only_rotates_daily(self):
        day = date(2026, 12, 1)
        for name in ("copy.json", "before-test.json", "daily-2026-02-31.json"):
            (self.folder / name).write_bytes(b"keep")
        for i in range(9):
            self.a.daily(self.folder, day + timedelta(days=i), lambda: {"memo": str(i)}, self.W.sub_job_ok)
        last = self.a.daily(self.folder, day + timedelta(days=8), lambda: self.fail("duplicate"), self.W.sub_job_ok)
        self.assertEqual(self.a.read_backup(last, self.W.sub_job_ok)["memo"], "8")
        self.assertEqual(len(list(self.folder.iterdir())), 10)
        self.assertFalse((self.folder / "daily-2026-12-02.json").exists())
        self.assertTrue((self.folder / "daily-2026-12-03.json").exists())

    def test_daily_failure_keeps_old_copy(self):
        old = self.folder / "daily-2025-12-01.json"
        old.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.a.daily(self.folder, date(2026, 1, 1), lambda: {}, self.W.sub_job_ok)
        self.assertTrue(old.exists())

    def test_daily_repairs_damaged_file_before_rotation(self):
        day = date(2026, 1, 2)
        path = self.folder / "daily-2026-01-02.json"
        path.write_bytes(b"bad")
        self.a.daily(self.folder, day, lambda: {"memo": "saved"}, self.W.sub_job_ok)
        self.assertEqual(self.a.read_backup(path, self.W.sub_job_ok)["memo"], "saved")
        self.assertEqual(next(self.folder.glob("damaged-*.json")).read_bytes(), b"bad")

    def test_merge_limit(self):
        with self.assertRaises(ValueError):
            self.a.combine({}, {"events": [{"id": i, "date": "2026-12-01"} for i in range(11)]}, True, 10)


class Widget(unittest.TestCase):
    def setUp(self):
        W = harness.load()
        m = W.MEMO.new_memo(kind="check")
        m.update(title="할 일", items=[{"t": "진행", "done": False}, {"t": "끝", "done": True}],
                 alarm=(datetime.now() - timedelta(days=1)).isoformat(), fired=True)
        other = W.MEMO.new_memo(text="오늘")
        other.update(alarm=datetime.now().isoformat(), fired=True)
        self.W, self.w = harness.make(dict(memos=[m, other], events=[W.CAL.new_event(date.today(), "회의")],
                                          pinned=True, trip_last={"private": 1}))
        self.addCleanup(harness.close, self.w)
        # harness의 공용 상태 폴더에 백업 하위 폴더를 남기지 않는다.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = patch.object(W.Widget, "backup_dir", new_callable=PropertyMock, return_value=Path(tmp.name))
        directory.start()
        self.addCleanup(directory.stop)
        self.w.open_settings("backup")
        self.w.root.update()

    def test_restore_preview_cancel(self):
        with patch.object(self.w, "ask", return_value=False), patch.object(self.w, "relaunch") as launch:
            self.w.apply_backup({"memos": []}, False)
            launch.assert_not_called()
        self.assertEqual(len(self.W.K.load_state()["memos"]), 2)

    def test_merge_existing_id_and_new_memo(self):
        old = self.W.K.load_state()["memos"][0]
        new = self.W.MEMO.new_memo(text="새 메모")
        with patch.object(self.w, "ask", return_value=True), patch.object(self.w, "relaunch") as launch:
            self.w.apply_backup({"memos": [dict(old, title="수정"), new], "pinned": False}, True)
            launch.assert_called_once()
        state = self.W.K.load_state()
        self.assertEqual(len(state["memos"]), 3)
        self.assertEqual(state["memos"][0], old)
        self.assertTrue(state["pinned"])

    def test_replace_after_pre_backup(self):
        with patch.object(self.w, "ask", return_value=True), patch.object(self.w, "relaunch"):
            self.w.apply_backup({"memos": [], "pinned": False}, False)
        state = self.W.K.load_state()
        self.assertFalse(state["pinned"])
        self.assertEqual(state["memos"], [])
        self.assertEqual(len(state["events"]), 1)
        self.assertEqual(state["trip_last"], {"private": 1})
        latest = max(self.w.backup_dir.glob("before-*.json"))
        before = self.W.archive.read_backup(latest, self.W.sub_job_ok)
        self.assertEqual(len(before["memos"]), 2)
        self.assertNotIn("trip_last", before)

    def test_restart_failure_rolls_back(self):
        with patch.object(self.w, "ask", return_value=True), patch.object(self.w, "relaunch", side_effect=OSError):
            self.w.apply_backup({"events": []}, False)
        self.assertEqual(len(self.W.K.load_state()["events"]), 1)

    def test_backup_failure_aborts_restore(self):
        with patch.object(self.w, "ask", return_value=True), patch.object(self.W.archive, "write_backup", side_effect=OSError):
            with self.assertRaises(OSError):
                self.w.apply_backup({"events": []}, False)
        self.assertEqual(len(self.W.K.load_state()["events"]), 1)

    def test_export_and_read_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            name = Path(tmp) / "backup.json"
            with patch.object(self.W.filedialog, "asksaveasfilename", return_value=str(name)):
                self.w.export_backup()
            data = self.W.archive.read_backup(name, self.W.sub_job_ok)
            self.assertIn("tile_pos", data)
            self.assertIn("submenus", data)
            name.write_text('{"memo":"legacy"}', encoding="utf8")
            with patch.object(self.W.filedialog, "askopenfilename", return_value=str(name)), patch.object(self.w, "apply_backup") as apply:
                self.w.restore_backup()
                self.assertEqual(apply.call_args.args[0]["memos"][0]["text"], "legacy")

    def test_today_and_completion(self):
        w = self.w
        w.open_today()
        w.root.update()
        win = w.today_win
        self.assertEqual([r[0] for r in win.rows.values()], ["지난 기한", "오늘 일정", "오늘 알림"])
        iid = next(iter(win.rows))
        win.tree.selection_set(iid)
        win.tree.focus(iid)
        w.root.update()
        buttons = [b for f in win.winfo_children() for b in f.winfo_children()
                   if b.winfo_class() == "Button" and b.cget("text") == "완료 체크"]
        buttons[0].invoke()
        self.assertEqual(len(win.rows), 2)
        self.assertTrue(self.W.K.load_state()["memos"][0]["items"][0]["done"])
        win.destroy()

    def test_open_original_event_with_calendar_hidden(self):
        w = self.w
        w.open_today()
        w.root.update()
        win = w.today_win
        iid = next(k for k, v in win.rows.items() if v[0] == "오늘 일정")
        win.tree.selection_set(iid)
        win.tree.focus(iid)
        w.root.update()
        source = next(b for f in win.winfo_children() for b in f.winfo_children()
                      if b.winfo_class() == "Button" and b.cget("text") == "원본 열기")
        source.invoke()
        self.assertEqual(w.cal.popup.editing, w.cal.events[0]["id"])
        self.assertEqual(w.cal.popup.entry.get(), "회의")
        w.cal.close_popup()

    def test_auto_on_off(self):
        w = self.w
        w.backup_var.set(False)
        w.toggle_backup()
        with patch.object(self.W.archive, "daily", wraps=self.W.archive.daily) as make:
            w.auto_backup()
            make.assert_not_called()
            w.backup_var.set(True)
            w.toggle_backup()
            w.auto_backup()
            make.assert_called_once()
        self.assertTrue(self.W.K.load_state()["last_backup"])

    def test_date_click_and_drag(self):
        w = self.w
        card = w.clock_tiles["md" if self.W.MINE_ON else "dd"]
        with patch.object(w, "open_today") as show:
            card.event_generate("<ButtonPress-1>", x=10, y=10)
            card.event_generate("<ButtonRelease-1>", x=10, y=10)
            show.assert_called_once()
            card.event_generate("<ButtonPress-1>", x=10, y=10)
            card.event_generate("<B1-Motion>", x=32, y=10)
            card.event_generate("<ButtonRelease-1>", x=32, y=10)
            show.assert_called_once()
