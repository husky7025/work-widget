"""상태 파일(widget_state.json) 저장 — 실패해도 설정·메모·일정이 사라지지 않아야 한다."""
import json, os, sys, threading, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness

OLD = {"x": 10, "memos": [{"id": "m", "title": "메모"}], "events": [{"id": "a", "date": "2026-12-05", "text": "상담"}]}


class StateFile(unittest.TestCase):
    def setUp(self):
        self.K = harness.load().K
        self.K.BASE.mkdir(parents=True, exist_ok=True)
        for f in self.K.BASE.glob("widget_state*"):
            f.unlink()
        self.K.load_state()  # 새 실행과 같이 이전 시험의 캐시를 비운다.

    def put(self, raw=None):
        raw = json.dumps(OLD, ensure_ascii=False).encode("utf-8") if raw is None else raw
        self.K.STATE.write_bytes(raw)
        return raw

    def files(self):
        return sorted(f.name for f in self.K.BASE.glob("widget_state*"))

    def assert_untouched(self, raw):
        self.assertEqual(self.K.STATE.read_bytes(), raw)
        self.assertEqual(self.files(), ["widget_state.json"])          # 임시 파일도 남지 않는다

    # ── 정상 저장 ──
    def test_save_merges_into_existing(self):
        self.put()
        self.K.save_state(x=20, note="한글 ✓")
        self.assertEqual(self.K.load_state(), dict(OLD, x=20, note="한글 ✓"))
        self.assertIn("한글", self.K.STATE.read_text(encoding="utf-8"))
        self.assertEqual(self.files(), ["widget_state.json"])

    def test_first_save_creates_folder_and_file(self):
        self.K.LOG.unlink(missing_ok=True)
        for f in self.K.BASE.iterdir():
            f.unlink()
        self.K.BASE.rmdir()
        self.assertEqual(self.K.load_state(), {})
        self.K.save_state(x=1)
        self.assertEqual(self.K.load_state(), {"x": 1})
        self.assertEqual(self.files(), ["widget_state.json"])

    # ── 저장 실패 → 기존 파일 그대로 ──
    def test_encoding_failure_keeps_old_file(self):
        raw = self.put()
        with self.assertRaises(UnicodeEncodeError):
            self.K.save_state(memo="\udcff")
        self.assert_untouched(raw)

    def test_unserializable_value_keeps_old_file(self):
        raw = self.put()
        with self.assertRaises(TypeError):
            self.K.save_state(memo=object())
        self.assert_untouched(raw)

    def test_interrupted_write_keeps_old_file(self):
        raw = self.put()
        with mock.patch.object(os, "fsync", side_effect=OSError(28, "disk full")):
            with self.assertRaises(OSError):
                self.K.save_state(x=99)
        self.assert_untouched(raw)

    def test_failed_replace_keeps_old_file(self):
        raw = self.put()
        with mock.patch.object(os, "replace", side_effect=PermissionError(13, "locked")):
            with self.assertRaises(PermissionError):
                self.K.save_state(x=99)
        self.assert_untouched(raw)

    def test_briefly_locked_file_is_retried(self):
        """백신·다른 프로그램이 잠깐 파일을 열고 있으면 바꿔 끼우기가 거절된다 (윈도우) — 잠시 뒤 다시 해야 한다."""
        self.put()
        holder = open(self.K.STATE, "rb")
        timer = threading.Timer(0.2, holder.close)
        timer.start()
        self.addCleanup(timer.join)
        self.K.save_state(x=99)
        self.assertEqual(self.K.load_state(), dict(OLD, x=99))
        self.assertEqual(self.files(), ["widget_state.json"])

    def test_temporary_read_error_uses_last_saved_copy(self):
        self.put()
        self.K.load_state()["memos"].clear()
        with mock.patch.object(Path, "read_bytes", side_effect=OSError):
            self.assertEqual(self.K.load_state(), OLD)
        self.K.save_state(x=30, connect_people=[])
        with mock.patch.object(Path, "read_bytes", side_effect=OSError):
            self.assertEqual(self.K.load_state(), dict(OLD, x=30, connect_people=[]))
            with self.assertRaises(OSError):
                self.K.save_state(x=40)
        self.assertEqual(self.K.load_state()["x"], 30)

    def test_unreadable_file_is_not_overwritten(self):
        raw = self.put()
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError(13, "locked")), \
                mock.patch.object(Path, "read_text", side_effect=PermissionError(13, "locked")):
            self.assertEqual(self.K.load_state(), {})
            with self.assertRaises(PermissionError):
                self.K.save_state(x=99)
        self.assert_untouched(raw)

    # ── 깨진 상태 파일 ──
    def test_broken_file_is_kept_aside_before_overwrite(self):
        for raw in (b'{"memos": [{"title": "', b"\xff\xfe junk", b"[1, 2]", b"null", b"\0" * 16):
            with self.subTest(raw=raw):
                for f in self.K.BASE.glob("widget_state*"):
                    f.unlink()
                self.put(raw)
                self.assertEqual(self.K.load_state(), {})
                self.assertEqual(self.files(), ["widget_state.json"])      # 읽기만 해서는 아무것도 안 바꾼다
                self.K.save_state(x=1)
                self.assertEqual(self.K.load_state(), {"x": 1})
                kept = list(self.K.BASE.glob("widget_state.broken-*.json"))
                self.assertEqual([f.read_bytes() for f in kept], [raw])
                self.K.save_state(x=2)                                     # 두 번째부터는 더 만들지 않는다
                self.assertEqual(len(self.files()), 2)

    def test_empty_file_saves_without_backup(self):
        self.put(b"")
        self.K.save_state(x=1)
        self.assertEqual(self.K.load_state(), {"x": 1})
        self.assertEqual(self.files(), ["widget_state.json"])

    def test_broken_file_survives_failed_save(self):
        raw = self.put(b"{broken")
        with self.assertRaises(UnicodeEncodeError):
            self.K.save_state(memo="\udcff")
        self.assert_untouched(raw)

    def test_broken_file_not_overwritten_if_backup_fails(self):
        raw = self.put(b"{broken")
        with mock.patch.object(Path, "write_bytes", side_effect=OSError(28, "disk full")):
            with self.assertRaises(OSError):
                self.K.save_state(x=1)
        self.assert_untouched(raw)


class InWidget(unittest.TestCase):
    def test_bad_memo_text_does_not_wipe_state(self):
        W, w = harness.make(OLD)
        self.addCleanup(harness.close, w)
        before = W.K.STATE.read_bytes()
        with self.assertRaises(UnicodeEncodeError):
            w.save_memos([{"id": "m", "title": "깨진 글자 \udcff"}])
        self.assertEqual(W.K.STATE.read_bytes(), before)
        self.assertNotIn("깨진 글자", W.K.LOG.read_text(encoding="utf-8"))     # 기록에 글 내용은 남기지 않는다

    def test_widget_starts_with_non_dict_state(self):
        W = harness.load()
        W.K.BASE.mkdir(parents=True, exist_ok=True)
        W.K.STATE.write_bytes(b"[1, 2]")
        w = W.Widget()
        self.addCleanup(harness.close, w)
        w.root.update_idletasks()

    # ── 꼭 필요하지 않은 저장은 실패해도 하던 일을 잇는다 ──
    def locked_save(self, W):
        W.K.LOG.unlink(missing_ok=True)
        return mock.patch.object(W.K, "save_state", side_effect=PermissionError(13, "비밀 일정"))

    def assert_logged_type_only(self, W):
        log = W.K.LOG.read_text(encoding="utf-8")
        self.assertIn("PermissionError", log)
        self.assertNotIn("비밀 일정", log)

    def test_widget_starts_when_first_save_fails(self):
        W = harness.load()
        with self.locked_save(W) as save:
            _, w = harness.make(OLD)                       # fill_added 가 없어 켤 때 저장한다
            self.addCleanup(harness.close, w)
        self.assertIn("fill_added", save.call_args_list[0].kwargs)
        self.assert_logged_type_only(W)

    def test_update_applies_when_checked_time_save_fails(self):
        W, w = harness.make(OLD)
        self.addCleanup(harness.close, w)
        newer = {"version": "999.0"}
        with mock.patch.object(w, "apply_update") as apply, mock.patch.object(w, "upd_popup"), \
                self.locked_save(W) as save:
            w.got_update(newer, "", False)
        self.assertIn("update_checked", save.call_args.kwargs)
        apply.assert_called_once_with(newer, False)
        self.assert_logged_type_only(W)


if __name__ == "__main__":
    unittest.main()
