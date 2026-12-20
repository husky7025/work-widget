import gc, importlib.machinery, importlib.util, json, os, shutil, sys, tempfile, zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
_mod = None


def load():
    global _mod
    if _mod is None:
        tmp = Path(tempfile.mkdtemp(prefix="ww-test-"))
        os.environ["LOCALAPPDATA"] = str(tmp / "appdata")
        wdir = tmp / "kit" / "widget"
        shutil.copytree(REPO / "src" / "widget", wdir, ignore=shutil.ignore_patterns("__pycache__"))
        with zipfile.ZipFile(next(REPO.glob("vendor/kit-6aa5*.zip"))) as z:
            name = next(n for n in z.namelist() if n.endswith("/widget/바로가기위젯.pyw"))
            (wdir / "바로가기위젯_원본.pyw").write_bytes(z.read(name))
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("ww_build", REPO / "build.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        build.patch_file(wdir / "바로가기위젯_원본.pyw", "widget/바로가기위젯_원본.pyw")     # 설치 묶음과 같은 패치
        sys.path.insert(0, str(wdir))
        for m in ("postit", "calstrip"):
            sys.modules.pop(m, None)
        loader = importlib.machinery.SourceFileLoader("ww_test", str(wdir / "바로가기위젯.pyw"))
        _mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("ww_test", loader))
        loader.exec_module(_mod)
        assert str(_mod.K.STATE).startswith(str(tmp)), _mod.K.STATE
    return _mod


def make(state=None):
    # 이전 창의 Tk 객체가 다음 트레이 스레드에서 수거되지 않도록 한다.
    gc.collect()
    W = load()
    W.K.BASE.mkdir(parents=True, exist_ok=True)
    W.K.STATE.write_text(json.dumps(state or {}, ensure_ascii=False), encoding="utf-8")
    # 실제 앱은 한 프로세스에 트레이 창을 하나만 만든다. 테스트에서만
    # 같은 이름의 Win32 창과 무한 대기 스레드가 반복 등록되는 것을 막는다.
    from unittest.mock import patch
    with patch.object(W.Tray, "_loop", lambda self, ready: ready.set()):
        w = W.Widget()
    w.root.update_idletasks()
    return W, w


def close(w):
    """창을 닫기 전에 예약된 after 를 모두 끈다 — 남겨 두면 다음 시험의 update() 가 없어진 명령을 불러 오류 글을 찍는다."""
    for job in w.root.tk.splitlist(w.root.tk.call("after", "info")):
        w.root.tk.call("after", "cancel", job)     # after_cancel 은 명령을 먼저 지워 destroy 가 실패한다
    w.root.destroy()
