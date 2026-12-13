"""삭제 본문을 실행하지 않고 Windows PowerShell에서 백업 함수만 시험한다."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "uninstall_widget.ps1"
CHECK = r"""
$ErrorActionPreference = 'Stop'
$tokens = $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $pwd 'uninstall_widget.ps1'), [ref]$tokens, [ref]$errors)
if ($errors) { throw $errors[0] }
$fn = $ast.Find({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
    $node.Name -eq 'Export-WidgetNotes'}, $false)
. ([scriptblock]::Create($fn.Extent.Text))
Export-WidgetNotes (Join-Path $pwd 'state.json') (Join-Path $pwd 'out')
"""


class Backup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / SCRIPT.name).write_bytes(SCRIPT.read_bytes())

    def export(self, data):
        path = self.root / "state.json"
        path.write_bytes(data)
        p = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", CHECK],
                           cwd=self.root, capture_output=True, timeout=25)
        self.assertEqual(path.read_bytes(), data)
        return p

    def test_export_keeps_only_user_content(self):
        notes = {"memo": "예전 메모", "memos": [{"id": "1", "text": "한글 📝", "items": [{"done": False}]}],
                 "events": [{"day": "2026-12-13", "text": "회의"}]}
        data = dict(notes, browser="edge", trip_last={"place": "private"})
        p = self.export(json.dumps(data, ensure_ascii=False).encode())
        self.assertEqual(p.returncode, 0, p.stderr)
        exported, = (self.root / "out").glob("*.json")
        self.assertEqual(json.loads(exported.read_bytes()), notes)

    def test_bad_input_stops_export(self):
        self.assertNotEqual(self.export(b'{"events": "bad"}').returncode, 0)
        self.assertFalse((self.root / "out").exists())
