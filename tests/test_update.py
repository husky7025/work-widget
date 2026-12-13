"""자동 업데이트(work_widget_update.py) 시험 — 서명·해시 확인, 덮어쓰기, 실패 때 되돌리기, 끊긴 업데이트 복구."""
import hashlib, importlib.util, io, json, shutil, sys, tempfile, unittest, zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SEED = bytes(range(32))                       # 시험용 열쇠 (실제 서명 열쇠와 무관)


def load_upd():
    spec = importlib.util.spec_from_file_location("upd_under_test", REPO / "src" / "kit" / "work_widget_update.py")
    U = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(U)
    U.PUBLIC_KEY_HEX = U.public_key(SEED).hex()
    U._ssl_ready = lambda: None
    return U


def make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def app_files(version, extra=None):
    f = {"work_widget_version.json": json.dumps({"version": version}),
         "widget/install.ps1": "# install",
         "widget/바로가기위젯.pyw": "print('v%s')" % version}
    f.update(extra or {})
    return f


class Version(unittest.TestCase):
    def test_vtuple(self):
        U = load_upd()
        self.assertEqual(U.vtuple("0.17.8"), (0, 17, 8))
        self.assertEqual(U.vtuple("v1.2.3-beta"), (1, 2, 3))
        self.assertEqual(U.vtuple("1.x.3"), (1, 0, 3))
        self.assertGreater(U.vtuple("0.17.10"), U.vtuple("0.17.9"))


class Base(unittest.TestCase):
    def setUp(self):
        self.U = load_upd()
        self.tmp = Path(tempfile.mkdtemp(prefix="ww-upd-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.kit = self.tmp / "neis-automation-kit"
        (self.kit / "widget").mkdir(parents=True)
        (self.kit / "work_widget_version.json").write_text(json.dumps({"version": "0.17.8"}), encoding="utf-8")
        (self.kit / "widget" / "install.ps1").write_text("# install", encoding="utf-8")
        (self.kit / "widget" / "바로가기위젯.pyw").write_text("print('v0.17.8')", encoding="utf-8")
        (self.kit / "requirements.txt").write_text("playwright\n", encoding="utf-8")
        (self.kit / "chrome_profile").mkdir()
        (self.kit / "chrome_profile" / "keep.txt").write_text("profile", encoding="utf-8")
        self.served = {}
        self.U._get = lambda url, limit=0: self.served[url.rsplit("/", 1)[-1]]

    def serve(self, version, files=None, sha=None, seed=SEED, repo=None, zip_bytes=None):
        data = zip_bytes if zip_bytes is not None else make_zip(files or app_files(version))
        m = {"format": 1, "repo": repo or self.U.REPO, "version": version, "file": "app.zip",
             "sha256": sha or hashlib.sha256(data).hexdigest()}
        raw = json.dumps(m).encode("utf-8")
        self.served = {"manifest.json": raw, "manifest.sig": self.U.sign(seed, raw).hex().encode(), "app.zip": data}
        return m

    def read(self, rel):
        return (self.kit / rel).read_text(encoding="utf-8")

    @property
    def mark(self):
        return self.tmp / "neis-automation-kit-update-pending.json"


class Check(Base):
    def test_newer_version_is_offered(self):
        self.serve("0.17.9")
        self.assertEqual(self.U.check(self.kit)["version"], "0.17.9")

    def test_same_or_older_is_ignored(self):
        self.serve("0.17.8")
        self.assertIsNone(self.U.check(self.kit))
        self.serve("0.16.0")
        self.assertIsNone(self.U.check(self.kit))

    def test_bad_signature_is_refused(self):
        self.serve("0.17.9", seed=bytes(32))
        with self.assertRaisesRegex(RuntimeError, "서명"):
            self.U.check(self.kit)

    def test_other_repo_is_refused(self):
        self.serve("0.17.9", repo="someone/else")
        with self.assertRaisesRegex(RuntimeError, "형식"):
            self.U.check(self.kit)

    def test_no_public_key_means_no_update(self):
        self.U.PUBLIC_KEY_HEX = "__WORK_WIDGET_PUBKEY__"
        self.serve("0.17.9")
        self.assertIsNone(self.U.check(self.kit))


class Apply(Base):
    def test_success_replaces_files_and_clears_mark(self):
        m = self.serve("0.17.9", app_files("0.17.9", {"widget/new_file.py": "x"}))
        self.assertEqual(self.U.apply(self.kit, m), "0.17.9")
        self.assertEqual(self.U.local_version(self.kit), "0.17.9")
        self.assertEqual(self.read("widget/바로가기위젯.pyw"), "print('v0.17.9')")
        self.assertTrue((self.kit / "widget" / "new_file.py").exists())
        self.assertEqual(self.read("chrome_profile/keep.txt"), "profile")     # 크롬 프로필은 그대로
        self.assertFalse(self.mark.exists())
        self.assertEqual(self.U.just_updated(self.kit), "0.17.9")
        self.assertEqual([], list(self.kit.rglob("*.upd-tmp")))

    def test_hash_mismatch_changes_nothing(self):
        m = self.serve("0.17.9", sha="0" * 64)
        with self.assertRaisesRegex(RuntimeError, "서명된 정보와 달라"):
            self.U.apply(self.kit, m)
        self.assertEqual(self.U.local_version(self.kit), "0.17.8")

    def test_path_escape_in_zip_is_refused(self):
        m = self.serve("0.17.9", app_files("0.17.9", {"../evil.txt": "x"}))
        with self.assertRaisesRegex(RuntimeError, "경로"):
            self.U.apply(self.kit, m)
        self.assertFalse((self.tmp / "evil.txt").exists())

    def test_version_inside_zip_must_match(self):
        m = self.serve("0.17.9", app_files("0.17.7"))
        with self.assertRaisesRegex(RuntimeError, "맞지 않습니다"):
            self.U.apply(self.kit, m)

    def test_failure_rolls_back_and_removes_added_files(self):
        # requirements.txt 가 바뀌었는데 .venv 파이썬이 없다 → 패키지 설치 단계에서 실패 → 되돌린다
        m = self.serve("0.17.9", app_files("0.17.9", {"requirements.txt": "playwright\nnewpkg\n", "widget/new_file.py": "x"}))
        with self.assertRaises(Exception):
            self.U.apply(self.kit, m)
        self.assertEqual(self.U.local_version(self.kit), "0.17.8")
        self.assertEqual(self.read("widget/바로가기위젯.pyw"), "print('v0.17.8')")
        self.assertEqual(self.read("requirements.txt"), "playwright\n")
        self.assertFalse((self.kit / "widget" / "new_file.py").exists())
        self.assertFalse(self.mark.exists())

    def test_leftover_mark_without_backup_does_not_block(self):
        self.mark.write_text(json.dumps({"to": "0.17.9", "added": []}), encoding="utf-8")
        m = self.serve("0.17.9")
        self.assertEqual(self.U.apply(self.kit, m), "0.17.9")
        self.assertFalse(self.mark.exists())


class Recover(Base):
    def test_changed_requirements_after_interrupted_copy(self):
        from unittest.mock import patch
        self.crash_midway()
        new = "playwright\nnewpkg\n"
        (self.kit / "requirements.txt").write_bytes(new.encode())
        m = self.serve("0.17.9", app_files("0.17.9", {"requirements.txt": new}))
        with patch.object(self.U.subprocess, "run") as run:
            run.return_value.returncode = 0
            self.U.apply(self.kit, m)
            run.assert_called_once()
            self.assertIn("pip", run.call_args.args[0])

    def test_locked_backup_keeps_previous_recovery(self):
        from unittest.mock import patch
        self.crash_midway()
        before = self.mark.read_bytes()
        m = self.serve("0.17.9")
        with patch.object(self.U, "_restore", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.U.apply(self.kit, m)
        self.assertEqual(self.mark.read_bytes(), before)
        self.assertIn("0.17.8", self.U.recover(self.kit))

    def crash_midway(self):
        """업데이트가 백업·표시까지 하고 파일 일부만 바꾼 뒤 꺼진 상태를 만든다"""
        backup = self.tmp / "neis-automation-kit-update-backup"
        self.U._copy_tree(self.kit, backup)
        self.mark.write_text(json.dumps({"from": "0.17.8", "to": "0.17.9", "added": ["widget/new_file.py"]}), encoding="utf-8")
        (self.kit / "widget" / "바로가기위젯.pyw").write_text("print('v0.17.9')", encoding="utf-8")
        (self.kit / "widget" / "new_file.py").write_text("x", encoding="utf-8")

    def test_nothing_to_do(self):
        self.assertIsNone(self.U.recover(self.kit))

    def test_restores_backup_after_crash(self):
        self.crash_midway()
        msg = self.U.recover(self.kit)
        self.assertIn("0.17.9", msg)
        self.assertIn("0.17.8", msg)
        self.assertEqual(self.read("widget/바로가기위젯.pyw"), "print('v0.17.8')")
        self.assertFalse((self.kit / "widget" / "new_file.py").exists())
        self.assertEqual(self.read("chrome_profile/keep.txt"), "profile")
        self.assertFalse(self.mark.exists())
        self.assertIsNone(self.U.recover(self.kit))

    def test_missing_backup_keeps_mark(self):
        self.mark.write_text("{}", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            self.U.recover(self.kit)
        self.assertTrue(self.mark.exists())

    def test_update_after_crash_recovers_first(self):
        self.crash_midway()
        m = self.serve("0.17.9")
        self.assertEqual(self.U.apply(self.kit, m), "0.17.9")
        self.assertFalse((self.kit / "widget" / "new_file.py").exists())      # 끊긴 업데이트의 찌꺼기는 지웠다
        backup = self.tmp / "neis-automation-kit-update-backup"
        self.assertEqual(self.U.local_version(backup), "0.17.8")              # 백업은 온전한 옛 버전


if __name__ == "__main__":
    unittest.main()
