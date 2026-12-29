import unittest
from unittest.mock import Mock, patch

import harness


class Stability(unittest.TestCase):
    def setUp(self):
        self.W, self.w = harness.make({})
        self.addCleanup(harness.close, self.w)
        self.strip = self.w.memo_strip
        self.strip.notify = Mock()

    def change(self):
        self.strip.memos.append({"id": "test", "items": [{"t": "test", "done": True}]})
        self.strip.changed()

    def test_quit_writes_pending_checklist(self):
        self.change()
        with patch.object(self.w, "finish_exit") as finish:
            self.assertTrue(self.w.quit())
            finish.assert_called_once()
        self.assertIsNone(self.strip.save_job)
        self.assertEqual(self.W.K.load_state()["memos"], self.strip.memos)

    def test_save_failure_blocks_restart_and_quit_until_retry(self):
        self.change()
        with patch.object(self.strip, "_save", side_effect=PermissionError), patch.object(self.W.subprocess, "Popen") as launch:
            self.w.relaunch()
            launch.assert_not_called()
            self.assertFalse(self.w.quit())
            self.strip.notify.assert_called_once()
            self.assertTrue(self.strip.dirty)
            self.assertIsNotNone(self.strip.save_job)
        self.assertTrue(self.strip.flush())
        self.assertFalse(self.strip.dirty)
        self.assertEqual(self.strip.notify.call_count, 2)
        self.assertTrue(self.w.prepare_exit())

    def test_failed_restart_keeps_window_and_explains_manual_start(self):
        w = self.w
        with patch.object(self.W.subprocess, "Popen", side_effect=OSError) as launch, \
                patch.object(w, "upd_popup") as popup, patch.object(w, "finish_exit") as finish:
            w.relaunch_after_update()
            self.assertEqual(launch.call_count, 2)
            compile(launch.call_args.args[0][2], "<restart>", "exec")
            finish.assert_not_called()
            self.assertIn("바로가기", popup.call_args.args[1])

    def test_long_update_keeps_jobs_and_exit_locked(self):
        w = self.w
        with patch.object(w, "upd_popup"), patch.object(w.root, "after") as after, patch.object(self.W.threading, "Thread") as thread:
            w.apply_update({"version": "1.0"})
            after.call_args.args[1]()
            w.click("dje")
            self.assertEqual(thread.call_count, 1)
            self.assertEqual(w.busy, "업데이트 중")
            self.assertFalse(w.quit())
            self.assertFalse(w.refresh_counts())

    def test_missing_script_does_not_announce_start(self):
        with patch.object(self.W.K, "configured", return_value=True):
            self.w.refresh_counts_now()
        self.assertIn("다시 설치", self.w.status.cget("text"))
        self.assertFalse(self.w.jeopsu_busy)

    def test_partial_failure_preserves_previous_success_time(self):
        w = self.w
        w.show_jeopsu(0, "", True)
        last = w.count_times["jeopsu"]
        w.count_manual = True
        w.show_sanctn((0, 0), "", False)
        w.show_jeopsu(None, "internal detail", True)
        self.assertIn(last, w.count_info("jeopsu"))
        self.assertNotIn("internal detail", w.count_info("jeopsu"))
        self.assertIn("기관접수 조회 실패", w.status.cget("text"))
        self.assertNotIn("결재대기", w.status.cget("text"))
        w.show_tip(w.jeopsu_cv, w.count_info("jeopsu"))
        w.hide_tip()
