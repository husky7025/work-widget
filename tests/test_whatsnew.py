import json, sys, unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness
sys.path.append(str(harness.REPO / "src" / "kit"))
import work_widget_update as U


class WhatsNew(unittest.TestCase):
    def make(self, version="0.24.0", fresh=False, **st):
        self.W, self.w = harness.make(st)
        self.addCleanup(harness.close, self.w)
        p = patch.object(self.W, "UPD", U)          # 시험 폴더에는 업데이트 파일이 없다
        p.start()
        self.addCleanup(p.stop)
        kit = self.W.KIT
        kit.mkdir(parents=True, exist_ok=True)
        (kit / self.W.UPD.VERSION_FILE).write_text(json.dumps({"version": version}), encoding="utf-8")
        self.w.fresh_install = fresh
        return self.w

    def shown(self):
        win = getattr(self.w, "whatsnew_win", None)
        return win is not None and bool(win.winfo_exists())

    def seen(self):
        return self.W.K.load_state().get("whatsnew_seen")

    def button(self, text):
        return next(c for c in self.w.whatsnew_win.winfo_children() if c.winfo_class() == "Button" and c.cget("text") == text)

    def test_first_upgrade_shows_until_confirmed(self):
        w = self.make(update_checked="x")
        w.whatsnew_check("0.24.0"); w.root.update()
        self.assertTrue(self.shown())
        self.assertIsNone(self.seen())                 # 확인을 누르기 전에 꺼지면 다음에 다시
        self.button("확인").invoke()
        self.assertEqual(self.seen(), "0.24.0")
        w.whatsnew_check(); w.root.update()
        self.assertFalse(self.shown())

    def test_new_install_is_silent(self):
        w = self.make(fresh=True)
        w.whatsnew_check(); w.root.update()
        self.assertFalse(self.shown())
        self.assertEqual(self.seen(), "0.24.0")

    def test_older_seen_shows_and_downgrade_does_not(self):
        w = self.make(whatsnew_seen="0.23.4")
        w.whatsnew_check(); w.root.update()
        self.assertTrue(self.shown())
        w.whatsnew_win.destroy()
        self.W.K.save_state(whatsnew_seen="0.25.0")
        w.whatsnew_check(); w.root.update()
        self.assertFalse(self.shown())

    def test_reopen_from_settings(self):
        w = self.make(whatsnew_seen="0.24.0")
        w.show_whatsnew(); w.root.update()
        self.assertTrue(self.shown())


if __name__ == "__main__":
    unittest.main()
