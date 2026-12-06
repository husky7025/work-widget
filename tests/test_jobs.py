"""작업 실행 시간 제한 · 건수 읽기 기록(같은 까닭은 한 번만) · 기록 쓰기 잠금 시험."""
import sys, threading, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness


class Jobs(unittest.TestCase):
    def setUp(self):
        self.W, self.w = harness.make({})
        self.addCleanup(harness.close, self.w)
        self.K = self.W.K
        if self.K.LOG.exists():
            self.K.LOG.unlink()

    def log(self):
        return self.K.LOG.read_text(encoding="utf-8") if self.K.LOG.exists() else ""

    def script(self, name, body):
        p = self.W.KIT / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
        self.addCleanup(p.unlink)
        return name

    def test_hung_job_is_stopped_and_unlocks(self):
        name = self.script("hang_job.py", "import time\nprint('⏳ 로그인 중', flush=True)\ntime.sleep(60)\n")
        old = self.W.JOB_TIMEOUT_S
        self.W.JOB_TIMEOUT_S = 1
        self.addCleanup(setattr, self.W, "JOB_TIMEOUT_S", old)
        self.w.busy = "로그인 중"
        self.w.run_job(name, "열었습니다", "✅ 열었습니다")
        self.assertIsNone(self.w.busy)
        self.assertTrue(self.w.lock.acquire(blocking=False))      # 잠금이 풀렸다
        self.w.lock.release()
        self.assertIn("hang_job.py", self.log())
        self.assertIn("중단했습니다", self.log())

    def test_quick_job_is_not_stopped(self):
        name = self.script("ok_job.py", "print('✅ 열었습니다', flush=True)\n")
        self.w.busy = "로그인 중"
        self.w.run_job(name, "열었습니다", "✅ 열었습니다")
        self.assertIsNone(self.w.busy)
        self.assertIn("ok_job.py", self.log())
        self.assertNotIn("FAIL", self.log())

    def test_same_jeopsu_reason_logged_once(self):
        for _ in range(3):
            self.w.show_jeopsu(None, self.W.CHROME_OFF, True)
        self.assertEqual(self.log().count("기관접수대기 못 읽음"), 1)
        self.w.show_jeopsu(None, "다른 까닭", True)
        self.assertEqual(self.log().count("기관접수대기 못 읽음"), 2)
        self.w.show_jeopsu(3, "", True)                       # 읽으면 기억을 지워 다음 실패는 다시 남긴다
        self.w.show_jeopsu(None, "다른 까닭", True)
        self.assertEqual(self.log().count("기관접수대기 못 읽음"), 3)

    def test_counts_skip_python_when_chrome_off(self):
        calls = []
        orig_up, orig_run = self.W.chrome_up, self.W.subprocess.run
        self.W.chrome_up = lambda port=0: False
        self.W.subprocess.run = lambda *a, **k: calls.append(a)
        try:
            shown = []
            self.w.show_jeopsu = lambda res, reason, fc: shown.append((res, reason))
            self.w.show_sanctn = lambda res, reason, manual: shown.append((res, reason))
            self.w.root.after = lambda ms, fn, *a: fn(*a)
            self.w.run_counts(self.W.KIT / "check_counts.py")
        finally:
            self.W.chrome_up, self.W.subprocess.run = orig_up, orig_run
            del self.w.root.after
        self.assertEqual(calls, [])
        self.assertEqual(shown, [(None, self.W.CHROME_OFF), (None, self.W.CHROME_OFF)])

    def test_log_lines_not_lost_between_threads(self):
        def write(t):
            for i in range(25):
                self.K.log_line("동시쓰기 %s-%d" % (t, i))
        ts = [threading.Thread(target=write, args=(t,)) for t in "abcd"]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(self.log().count("동시쓰기"), 100)

    def test_remember_contact_keeps_config(self):
        cfg = self.K.CONFIG
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text('{"cert_name": "홍길동", "neis_url": "https://dje.neis.go.kr"}', encoding="utf-8")
        self.addCleanup(lambda: cfg.unlink() if cfg.exists() else None)
        self.w.remember_contact("010-1234-5678")
        import json
        c = json.loads(cfg.read_text(encoding="utf-8"))
        self.assertEqual(c["cert_name"], "홍길동")
        self.assertEqual(c["neis_url"], "https://dje.neis.go.kr")
        self.assertEqual(c["contact"], "010-1234-5678")
        self.assertEqual([], [f.name for f in cfg.parent.glob("*.tmp")])

    def test_remember_contact_skips_unreadable_config(self):
        cfg = self.K.CONFIG
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text('{"cert_name": "홍길', encoding="utf-8")          # 깨진(또는 읽다 만) 설정
        self.addCleanup(lambda: cfg.unlink() if cfg.exists() else None)
        self.w.remember_contact("010-1234-5678")
        self.assertEqual(cfg.read_text(encoding="utf-8"), '{"cert_name": "홍길')    # 덮어쓰지 않았다
        cfg.unlink()
        self.w.remember_contact("010-1234-5678")
        self.assertFalse(cfg.exists())                                    # 설정이 없으면 만들지도 않는다


if __name__ == "__main__":
    unittest.main()
