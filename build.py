"""업무위젯 설치 묶음 만들기·올리기 — build.cmd 로 실행한다 (키트 파이썬: 서명 열쇠를 자격 증명 관리자에서 읽으려고)

  build.cmd                    묶음만 만든다 (../업무위젯_설치묶음.zip)
  build.cmd --publish          VERSION 의 버전으로 묶음을 만들어 서명하고 GitHub 릴리스로 올린다
                               → 선생님들 위젯이 하루 안에 알아서 새 버전으로 바뀐다
  build.cmd --keygen           서명 열쇠를 처음 한 번 만든다 (비밀 열쇠는 이 PC의 Windows 자격 증명 관리자에만)
  build.cmd --export-key 폴더  비밀 열쇠를 USB 등에 백업한다 (잃어버리면 다시는 업데이트를 올릴 수 없다)
  build.cmd --import-key 파일  백업해 둔 비밀 열쇠를 새 PC에 넣는다

1) 나이스 자동화 키트(MIT)를 KIT_SHA 커밋으로 고정해 쓴다 — 저장소에 넣어 둔 vendor/kit-<sha 12자>.zip 을 먼저 쓰고,
   없을 때만 GitHub 에서 받는다 (%TEMP%\\work-widget-build\\cache 에 보관). 원본 저장소가 2026-11-23 에 404 가 되어
   v0.10.1 릴리스 묶음에서 키트를 되살려 넣었다 (vendor/rebuild_kit_from_release.py — v0.10.1 을 다시 빌드해 키트 부분이 같음을 확인)
2) src/ 의 업무 위젯 파일을 얹고, 설정 창 문구 등을 바꾼다 → payload/app.zip
3) 겉 묶음에는 영문 이름 파일만 넣는다 (일부 윈도우의 «모두 풀기»가 zip 안 한글 이름을 깨뜨려 설치가 멈추는 것을 막는다.
   한글 이름 파일은 app.zip 안에 두고, 설치기가 PowerShell Expand-Archive 로 UTF-8 이름 그대로 푼다)

키트 버전을 올리려면 KIT_SHA 만 바꾸고 다시 실행한 뒤, 깨끗한 PC에서 설치를 시험한다.
"""
import argparse
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

KIT_REPO = "workcalmkite-hue/neis-automation-kit"
KIT_SHA = "6aa5cc679809e616d9512b65c09b3a30198c46f2"   # 2026-11-23 main (육아시간) — 바탕화면 키트 clone 에서 git archive 로 vendor/ 에 넣음

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
SCRIPTS = HERE / "scripts"
BUILD = Path(tempfile.gettempdir()) / "work-widget-build"   # OneDrive 폴더 밖 (동기화가 파일을 잡고 있어 지우기 실패)
OUT_ZIP = HERE.parent / "업무위젯_설치묶음.zip"
UPDATE_ZIP = BUILD / "update-app.zip"          # 자동 업데이트로 내려 줄 묶음 (글꼴 뺀 것)
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
PUBKEY_FILE = HERE / "signing_public_key.txt"
REPO = "husky7025/work-widget"
GUIDE_NAME = "사용설명서.html"     # 겉 묶음 안 안내서 이름 (선생님들이 눌러 보시게 한글로)
KEYRING_SERVICE, KEYRING_USER = "work-widget-signing", "ed25519-seed"
sys.path.insert(0, str(SRC / "kit"))
import work_widget_update as U  # noqa: E402  (서명·검증 코드를 위젯과 같이 쓴다)

# 설정 창 맨 위 안내 문구 — 보안이 걱정되는 선생님을 위해 «서버로 보내지 않음» 등을 분명히 적는다
PW_OLD = '''    tk.Label(root, text="인증서 암호는 이 컴퓨터의 «Windows 자격 증명 관리자»에만 저장되고, 파일에는 남지 않아요.",
             font=("맑은 고딕", 9), fg=SUB, bg="white").grid(row=1, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 10))'''
# 처음 설정할 때(저장된 인증서가 없을 때)만 보인다 — 위젯 오른쪽 클릭으로 다시 열면 숨긴다
PW_NEW = '''    if not old.get("cert_name"):
        tk.Label(root, text="🔒 안심하고 쓰세요\\n"
                            " · 인증서 암호는 이 PC의 «Windows 자격 증명 관리자»에만 저장돼요.\\n"
                            "   위젯 만든 사람이나 다른 서버로 보내지 않고, 로그인할 때 대신 입력하는 데만 써요.\\n"
                            " · 위젯은 화면을 «열기만» 해요. 결재·상신·저장 버튼은 누르지 않아요.\\n"
                            " · 업데이트는 전자서명을 확인한 뒤에만 설치돼서, 가짜 업데이트는 깔리지 않아요.\\n"
                            " · 외부에서 이 PC로 들어오는 통로를 열지 않아요. 자리 비울 땐 ⊞+L 로 화면 잠금!",
                 font=("맑은 고딕", 9), fg="#166534", bg="#dcfce7", justify="left", anchor="w", padx=10, pady=6).grid(
            row=1, column=0, columnspan=2, sticky="we", padx=18, pady=(0, 10))'''

# keyring 은 처음 쓸 때 읽는다 (읽는 데 약 0.8초) — 이름·사용법은 그대로
KR_LAZY = '''class _LazyKeyring:
    def __getattr__(self, name):
        import keyring as _k
        return getattr(_k, name)


keyring = _LazyKeyring()  # noqa: E402
'''
# 저장된 암호가 있는지는 뒤에서 확인하고, 끝나면 안내 문구만 바꾼다 (그동안 저장 단추를 눌러도 «암호를 넣어 주세요»가 뜰 뿐 안전)
PW_CHECK_NEW = '''    saved_pw = False
    label(r, "③ 인증서 암호", "나이스 로그인할 때 넣는 그 암호")
    pw_hint = root.grid_slaves(row=r + 1, column=1)[0]
    pw_box = []

    def _pw_bg():
        try:
            pw_box.append(bool(old.get("cert_name") and keyring.get_password(teacher_config.KEYRING_SERVICE, old["cert_name"])))
        except Exception:
            pw_box.append(None)          # 못 읽음 — 이때는 저장된 암호를 지우지 않는다

    import threading
    threading.Thread(target=_pw_bg, daemon=True).start()

    def _pw_poll():
        nonlocal saved_pw
        if not pw_box:
            root.after(60, _pw_poll)
            return
        saved_pw = bool(pw_box[0])
        auto_box.config(state="normal")
        if saved_pw:
            auto.set(True)
            pw.config(state="normal")
            pw_hint.config(text="이미 저장돼 있어요 — 바꿀 때만 넣으세요")

    root.after(60, _pw_poll)
'''

BROWSER_PICK = '''BASE = teacher_config.CONFIG_DIR
BROWSERS = {
    "chrome": ("크롬", ("Google", "Chrome", "Application", "chrome.exe")),
    "edge": ("엣지", ("Microsoft", "Edge", "Application", "msedge.exe")),
}


def browser_path(kind):
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        if base:
            p = Path(base).joinpath(*BROWSERS[kind][1])
            if p.exists():
                return str(p)
    return None


def _pick_browser():
    """위젯 메뉴 «브라우저»에서 고른 값. 처음엔 크롬. 고른 게 안 깔려 있으면 다른 하나를 쓴다."""
    try:
        want = json.loads((BASE / "widget_state.json").read_text(encoding="utf-8")).get("browser")
    except Exception:
        want = None
    want = want if want in BROWSERS else "chrome"
    if browser_path(want):
        return want
    other = "edge" if want == "chrome" else "chrome"
    return other if browser_path(other) else want


BROWSER = _pick_browser()
BROWSER_NAME = BROWSERS[BROWSER][0]
# 엣지는 프로필을 따로 둔다 (크롬 프로필을 엣지가 열면 서로 꼬인다). 앞부분 chrome_profile 은 그대로 —
# 설치·업데이트는 이 이름의 폴더를 건너뛰고, 지우기는 이 이름으로 위젯용 창을 찾아 끈다
_PROF = "" if BROWSER == "chrome" else "_edge"
'''

# 위젯 상태 파일(widget_state.json: 설정·메모·일정) 읽기·쓰기. 키트의 save_state 는 파일을 먼저 비운 뒤 글을 바꿔 써서,
# 저장 도중 오류(짝 없는 서로게이트 등)나 중단이 나면 0바이트가 되고 다음 저장이 빈 상태로 덮었다
STATE_OLD = '''def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(**kw):
    st = load_state()
    st.update(kw)
    BASE.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
'''
STATE_NEW = '''_last_state_bytes = b"{}"


def _retry(fn):
    """백신·다른 프로그램이 파일을 잠깐 잡고 있으면(PermissionError) 0.05초씩 기다려 다시 해 본다 (모두 약 1초)."""
    for _ in range(20):
        try:
            return fn()
        except PermissionError:
            time.sleep(0.05)
    return fn()


def _read_state():
    """(상태, 깨진 원문). 파일이 없으면 ({}, b""), 내용이 깨졌으면 ({}, 원문). 있는데 읽지 못하면 OSError 를 그대로 올린다."""
    global _last_state_bytes
    try:
        raw = _retry(STATE.read_bytes)
    except FileNotFoundError:
        _last_state_bytes = b"{}"
        return {}, b""
    try:
        st = json.loads(raw.decode("utf-8"))
    except ValueError:
        st = None
    if isinstance(st, dict):
        _last_state_bytes = raw
        return st, b""
    return {}, raw


def load_state():
    try:
        return _read_state()[0]
    except OSError:
        # 읽기 전용 대체값. 매번 새 객체로 풀어 호출자의 편집이 섞이지 않게 한다.
        return json.loads(_last_state_bytes.decode("utf-8"))


def save_state(**kw):
    """임시 파일에 다 쓴 뒤 한 번에 바꿔 끼운다 — 어디서 실패해도 기존 파일은 그대로 남는다."""
    global _last_state_bytes
    st, broken = _read_state()                  # 못 읽으면 여기서 멈춘다 (빈 상태로 덮지 않게)
    st.update(kw)
    data = json.dumps(st, ensure_ascii=False).encode("utf-8")      # 인코딩이 안 되면 파일을 건드리기 전에 멈춘다
    BASE.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_name("%s.%d.%d.tmp" % (STATE.name, os.getpid(), threading.get_ident()))
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if broken:                              # 깨진 원문은 되살릴 수 있게 따로 남긴 뒤에만 덮는다
            bad = STATE.with_name("widget_state.broken-%s.json" % datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
            bad.write_bytes(broken)
            log_line("widget  상태 파일이 깨져 있어 %s 로 남기고 새로 저장" % bad.name)
        _retry(lambda: os.replace(tmp, STATE))
        _last_state_bytes = data
    finally:
        try:
            tmp.unlink()                        # 성공했으면 이미 없다
        except OSError:
            pass
'''

# 인증서 암호 자동 입력은 선택 기능 (v0.25.0) — «저장된 암호가 있으면 켬, 없으면 끔». 끔이면 로그인 창까지만 열고 선생님 손 입력을 기다린다.
FORGET_PW = '''def forget_password(*names):
    """자동 입력을 끌 때 저장해 둔 인증서 암호를 지운다. 지워지지 않고 남으면 오류를 낸다."""
    for name in {n for n in names if n}:
        if keyring.get_password(teacher_config.KEYRING_SERVICE, name):
            keyring.delete_password(teacher_config.KEYRING_SERVICE, name)
        if keyring.get_password(teacher_config.KEYRING_SERVICE, name):
            raise RuntimeError("저장된 암호를 지우지 못했어요")


def save_settings('''
# 처음 설치 창의 선택 칸
AUTO_PW_BOX = '''    pw.grid(row=r, column=1, sticky="w", **pad)

    r += 2
    auto = tk.BooleanVar(root, value=False)

    def on_auto():
        if auto.get() and not messagebox.askyesno("암호 자동 입력 켜기", AUTO_WARN + "\\n\\n그래도 켤까요?", parent=root, icon="warning", default="no"):
            auto.set(False)
        pw.config(state="normal" if auto.get() else "disabled")

    auto_box = tk.Checkbutton(root, text="인증서 암호 자동 입력 켜기 (선택 · 기본은 끔)", variable=auto, command=on_auto,
                              font=FONT, fg=INK, bg="white", activebackground="white", state="disabled")
    auto_box.grid(row=r, column=0, columnspan=2, sticky="w", padx=14)
    tk.Label(root, text="끄면 로그인 창까지만 열어 드리고, 암호는 직접 넣어요.\\n⚠ " + AUTO_WARN, font=("맑은 고딕", 9), fg=RED,
             bg="white", justify="left", wraplength=460).grid(row=r + 1, column=0, columnspan=2, sticky="w", padx=18)
    pw.config(state="disabled")
'''

PATCHES = {
    # 나이스: 인증서까지 고른 뒤 암호 칸 앞에서 멈추고 손 로그인을 기다린다
    "neis_session.py": [
        ('MANUAL_WAIT_MIN = 5\n', 'MANUAL_WAIT_MIN = 4\n'),
        ('''    """인증서 로그인 버튼 → 인증서 고르기 → 암호. 막히면 LoginBlocked (메시지에 암호는 절대 없다)."""
    if pw not in _SECRETS:''', '''    """인증서 로그인 버튼 → 인증서 고르기 → 암호. 막히면 LoginBlocked (메시지에 암호는 절대 없다)."""
    if pw and pw not in _SECRETS:'''),
        ('''        await page.wait_for_timeout(400)
        await pwd.fill(pw)
''', '''        await page.wait_for_timeout(400)
        if not pw:
            raise LoginBlocked("인증서 암호를 로그인 창에 직접 입력해 주세요 (자동 입력 꺼짐)")
        await pwd.fill(pw)
'''),
        ('''    except Exception:
        # ⚠️ playwright 의 fill''', '''    except LoginBlocked:
        raise
    except Exception:
        # ⚠️ playwright 의 fill'''),
        ('''async def login(page, cfg, pw):
    if pw not in _SECRETS:''', '''async def login(page, cfg, pw):
    if pw and pw not in _SECRETS:'''),
    ],
    # 업무포털·에듀파인: 같은 방식
    "edufine_common.py": [
        ('''    page.wait_for_timeout(400)
    pwd.fill(cert_pw)
''', '''    page.wait_for_timeout(400)
    if not cert_pw:
        log("⏸  인증서 암호를 로그인 창에 직접 입력해 주세요 (자동 입력 꺼짐)")
        end = time.time() + min(MANUAL_WAIT_MIN, 4) * 60
        while time.time() < end:
            try:
                if "bpm_man_mn00_001" in page.url:
                    log("✅ 로그인 확인 — 이어서 진행합니다")
                    return
                page.wait_for_timeout(1000)
            except Exception:
                raise SystemExit("크롬 창이 닫혔습니다. 다시 실행해 주세요.")
        raise SystemExit("%d분 안에 로그인이 안 됐습니다. 다시 눌러 주세요." % min(MANUAL_WAIT_MIN, 4))
    pwd.fill(cert_pw)
'''),
    ],
    # 설정에 지역이 아직 없을 때 쓰는 기본 나이스 주소 — 서울(sen) 대신 대전(dje)
    "teacher_config.py": [
        ('"neis_url": "https://sen.neis.go.kr/jsp/main.jsp"', '"neis_url": "https://dje.neis.go.kr/jsp/main.jsp"'),
    ],
    # 출근·퇴근 기본값 08:00 / 16:00 (처음 설치할 때 칸에 미리 채워지는 값 — 선생님이 바꿀 수는 있다)
    "widget/바로가기_설정창.pyw": [
        (PW_OLD, PW_NEW),
        ('old.get("work_start", "08:40")', 'old.get("work_start", "08:00")'),
        ('old.get("work_end", "16:20")', 'old.get("work_end", "16:00")'),
        # 출근·퇴근 시각은 설정 창에서 묻지 않는다 (v0.11) — 위젯의 복무·출장·초과근무 신청 창이 마지막에 쓴 시각을 기억한다.
        # 이미 저장된 값은 그대로 다시 저장해 처음 값으로 쓰고, 이상한 값이면 08:00 / 16:00 으로 둔다 (저장이 막히지 않게)
        ('''    label(r, "④ 출근 시각", "지각 신청할 때 시작 시각 기본값 (학교마다 달라요)")
    ws = tk.Entry(root, width=10, font=FONT, relief="solid", bd=1)
    ws.insert(0, old.get("work_start", "08:00"))
    ws.grid(row=r, column=1, sticky="w", **pad)

    r += 2
    label(r, "⑤ 퇴근 시각", "조퇴 신청할 때 끝 시각 기본값")
    we = tk.Entry(root, width=10, font=FONT, relief="solid", bd=1)
    we.insert(0, old.get("work_end", "16:00"))
    we.grid(row=r, column=1, sticky="w", **pad)

    r += 2
    label(r, "⑥ 연락처 (선택)", "복무 신청서에 적히는 번호. 비워 둬도 돼요")''',
         '''    class _Kept:                       # 업무위젯: 출근·퇴근 칸은 없앴다 — 저장돼 있던 값을 그대로 넘긴다
        def __init__(self, v, d):
            self.v = v if re.fullmatch(r"\\d{1,2}:\\d{2}", str(v or "")) else d

        def get(self):
            return self.v
    ws, we = _Kept(old.get("work_start"), "08:00"), _Kept(old.get("work_end"), "16:00")
    label(r, "④ 연락처 (선택)", "복무·출장 신청서에 적히는 번호. 비워 둬도 돼요")'''),
        ('08:40 처럼 적어 주세요', '08:00 처럼 적어 주세요'),
        # 처음 설치할 때 지역 칸에 미리 «대전»이 골라져 있게 한다 (이미 저장된 지역이 있으면 그 값이 먼저 쓰인다)
        ('            return name\n    return "서울"\n', '            return name\n    return "대전"\n'),
        # 환경설정 창이 늦게 뜨는 까닭 2: keyring 을 읽는 데 약 0.8초, 저장된 암호 확인(get_password)에 약 0.4초 — 창을 먼저 띄우고 뒤에서 확인한다
        ('import keyring  # noqa: E402\n', KR_LAZY),
        ('    saved_pw = bool(old.get("cert_name") and keyring.get_password(teacher_config.KEYRING_SERVICE, old["cert_name"]))\n'
         '    label(r, "③ 인증서 암호", "이미 저장돼 있어요 — 바꿀 때만 넣으세요" if saved_pw else "나이스 로그인할 때 넣는 그 암호")\n',
         PW_CHECK_NEW),
        ('    (pw if not saved_pw else region).focus_set()\n', '    region.focus_set()\n'),
        # 암호 자동 입력은 선택 — 저장돼 있던 분은 켠 상태, 새 설치는 끔
        ('from tkinter import ttk\n', 'from tkinter import messagebox, ttk\n\nAUTO_WARN = "켜면 나이스 정보보안 공지(인증 정보 자동 입력·저장 금지)에 어긋납니다."\n'),
        ('    pw.grid(row=r, column=1, sticky="w", **pad)\n', AUTO_PW_BOX),
        ('        if not p and not (saved_pw and name == old.get("cert_name")):\n',
         '        if not pw_box:\n'
         '            return msg.config(text="저장된 설정을 확인하는 중이에요. 잠깐 뒤에 다시 눌러 주세요.", fg=RED)\n'
         '        if not auto.get():\n'
         '            p = ""\n'
         '        elif not p and not (saved_pw and name == old.get("cert_name")):\n'),
        ('            S.save_settings(url, name, p, t1, t2, phone.get().strip())\n',
         '            if pw_box[0] is not None and not auto.get():\n'
         '                S.forget_password(old.get("cert_name"), name)\n'
         '            S.save_settings(url, name, p, t1, t2, phone.get().strip())\n'
         '            if auto.get() and old.get("cert_name") not in (None, "", name):\n'
         '                S.forget_password(old["cert_name"])\n'),
        # 입력 중인 한글이 칸 글씨와 다른 크기로 뜨지 않게 (위젯과 같은 처리)
        ('    root.mainloop()\n',
         '    try:\n        import postit\n        postit.ime_bind(root)\n    except Exception:\n        pass\n    root.mainloop()\n'),
    ],
    # 키트 설정 창이 바로가기를 만들 때도 «업무위젯» 이름·새 아이콘을 쓰게 한다
    "widget/바로가기_설정.py": [
        ('(서울이면 그냥 Enter. 아니면', '(대전이면 그냥 Enter. 아니면'),
        ('이름(예: 경기)으로 다시', '이름(예: 서울)으로 다시'),
        ('import keyring  # noqa: E402\n', KR_LAZY),
        ('def save_settings(', FORGET_PW),
        ('    pw = teacher_config.secret_input("인증서 암호: ")\n',
         '    print("   자동 입력은 선택입니다. 비워 두고 Enter 하면 저장하지 않습니다.")\n'
         '    print("   ⚠ 암호를 넣으면 나이스 정보보안 공지(인증 정보 자동 입력·저장 금지)에 어긋납니다.")\n'
         '    pw = teacher_config.secret_input("인증서 암호: ")\n'),
        ('    print("   인증서 암호   Windows 자격 증명 관리자에 저장됨 (파일엔 없음)")\n',
         '    print("   인증서 암호   " + ("Windows 자격 증명 관리자에 저장됨 (파일엔 없음)" if pw else "이번에 저장하지 않음"))\n'),
        ('''    if not pw:
        print("❌ 암호가 비어 있습니다.")
        sys.exit(1)
''', '''    # 비워 두면 암호를 저장하지 않는다 (자동 입력 끔 — 이미 저장된 값은 그대로)
'''),
        ('"나이스 에듀파인 바로가기.lnk"', '"업무위젯.lnk"'),
        ('% (lnk, pyw, target, HERE, pyw))', '% (lnk, pyw, target, HERE, HERE / "업무위젯.ico"))'),
        ('old.get("work_start", "08:40")', 'old.get("work_start", "08:00")'),
        ('old.get("work_end", "16:20")', 'old.get("work_end", "16:00")'),
    ],
    # 설정에 시각이 비어 있을 때 위젯 [복무] 창이 쓰는 값
    "widget/바로가기위젯_원본.pyw": [
        (STATE_OLD, STATE_NEW),
        ('c.get("work_end") or "16:20"', 'c.get("work_end") or "16:00"'),
        ('% (end_default, c.get("work_start") or "08:40")', '% (end_default, c.get("work_start") or "08:00")'),
        ('v_start.set(c.get("work_start") or "08:40")', 'v_start.set(c.get("work_start") or "08:00")'),
    ],
    # 위젯은 설치된 정식 크롬에 CDP 로만 붙으므로 playwright 내장 크롬(약 300MB)을 받지 않는다 (-Widget 일 때만 · 키트 단독 설치는 그대로)
    # 안내 문구에 «브라우저 제어 도구» 를 남겨 둔다 — 설치 창(install_gui.ps1)이 이 글자로 단계를 넘긴다
    "setup.ps1": [
        ('Write-Host "[4/4] 브라우저 제어 도구 설치 중..."\n',
         'Write-Host "[4/4] 브라우저 제어 도구 설치 중..."\nif ($Widget) {\n'
         '    Write-Host "  설치된 크롬을 쓰므로 내장 크롬(약 300MB)은 받지 않습니다." -ForegroundColor Green\n'
         '} else {\n'),
        ('if ($LASTEXITCODE -ne 0) { Stop-Failed "브라우저 제어 도구 설치" }\nWrite-Host "  OK" -ForegroundColor Green\n',
         'if ($LASTEXITCODE -ne 0) { Stop-Failed "브라우저 제어 도구 설치" }\n}\nWrite-Host "  OK" -ForegroundColor Green\n'),
    ],
    # 환경설정 창이 늦게 뜨는 까닭: 설정 창이 setup_wizard 를 부르면 구글 달력용 모듈(google_auth_oauthlib·googleapiclient·requests)까지
    # 한꺼번에 읽는다 (실측 약 1.8초 → 위젯엔 필요 없음). 실제로 쓸 때 읽도록 늦춘다 — 이름은 그대로라 다른 곳엔 영향 없다
    "setup_wizard.py": [
        # 안내 문구도 기본 지역(대전)에 맞춘다
        ('서울이면 기본값 그대로 Enter. 지역 이름(예: 경기)만', '대전이면 기본값 그대로 Enter. 지역 이름(예: 서울)만'),
        ('지역 이름(예: 서울 · 경기)이나', '지역 이름(예: 대전 · 서울)이나'),
        ('''import keyring
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import school_calendar
import teacher_config
''', '''import teacher_config


class _Lazy:
    """처음 쓸 때 모듈을 읽는다 (설정 창 같은 가벼운 화면이 구글·requests 를 읽느라 늦어지지 않게)."""
    def __init__(self, load):
        self._load, self._obj = load, None

    def __getattr__(self, name):
        if self._obj is None:
            self._obj = self._load()
        return getattr(self._obj, name)


def _load_flow():
    from google_auth_oauthlib.flow import InstalledAppFlow as _F
    return _F


def _load_school_calendar():
    import school_calendar as _m
    return _m


InstalledAppFlow = _Lazy(_load_flow)
school_calendar = _Lazy(_load_school_calendar)
keyring = _Lazy(lambda: __import__("keyring"))


def build(*args, **kwargs):
    from googleapiclient.discovery import build as _build
    return _build(*args, **kwargs)
'''),
    ],
    # 위젯용 크롬을 평소 크롬과 한눈에 구별되게 — 초록색 테마 + 작업표시줄 창 이름 «업무용 크롬 (위젯)»
    # (평소 크롬은 원격 조종을 막으므로 위젯은 따로 된 크롬을 쓴다. 색은 선생님이 직접 바꾼 적이 없을 때만 넣는다)
    "widget/바로가기_엔진.py": [
        # 암호가 저장돼 있지 않으면(자동 입력 끔) 멈추지 않고 빈 값을 돌려준다
        ('''    if not pw:
        raise RuntimeError("'%s' 인증서 암호가 저장돼 있지 않아요 — «인증서 설정»을 다시 해 주세요" % name)
    return cfg, pw
''', '''    return cfg, pw or ""          # 빈 값 = 자동 입력 끔 (로그인 창에서 선생님이 직접 넣는다)
'''),
        ('''        d.setdefault("browser", {}).setdefault("window_placement", {})["maximized"] = False
''', '''        d.setdefault("browser", {}).setdefault("window_placement", {})["maximized"] = False
        th = d["browser"].setdefault("theme", {})
        if "user_color2" not in th and not th.get("id"):
            th.update({"user_color2": -15293622, "color_variant2": 3, "color_scheme2": 1})   # #16A34A 초록
        if d["profile"].get("name") in (None, "", "내 Chrome", "Person 1", "사용자 1"):
            d["profile"]["name"] = "업무용 (위젯)"
'''),
        ('''    "--test-type", "--noerrdialogs", "--no-first-run", "--no-default-browser-check",
''', '''    "--test-type", "--noerrdialogs", "--no-first-run", "--no-default-browser-check",
    "--window-name=업무용 %s (위젯)" % BROWSER_NAME,
    # 엣지는 새 프로필 첫 실행 때 «동기화할까요?» 탭을 띄운다 → 위젯 프로필은 동기화하지 않는다 (2026-11-24 실측: 이 값이면 안 뜸)
    *(["--disable-sync"] if BROWSER == "edge" else []),
'''),
        # 크롬·엣지 고르기 — 위젯 메뉴 «브라우저»에서 고른 값(widget_state.json 의 browser)을 쓴다. 고른 게 없으면 다른 하나로.
        # 엣지도 크롬과 같은 크로미움이라 원격 조종(CDP)·로그인 코드가 그대로 돈다. 포트는 같고 프로필만 따로 둔다
        ('''BASE = teacher_config.CONFIG_DIR
SITES = {
    "neis": {"port": int(os.environ.get("WIDGET_NEIS_PORT", "9322")), "profile": BASE / "chrome_profile_widget_neis",
             "match": ("neis",)},
    "edufine": {"port": int(os.environ.get("WIDGET_EDUFINE_PORT", "9324")), "profile": BASE / "chrome_profile_widget_edufine",
''', BROWSER_PICK + '''SITES = {
    "neis": {"port": int(os.environ.get("WIDGET_NEIS_PORT", "9322")), "profile": BASE / ("chrome_profile_widget_neis" + _PROF),
             "match": ("neis",)},
    "edufine": {"port": int(os.environ.get("WIDGET_EDUFINE_PORT", "9324")), "profile": BASE / ("chrome_profile_widget_edufine" + _PROF),
'''),
        ('''def chrome_exe():
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        if base:
            p = Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if p.exists():
                return str(p)
    raise RuntimeError("구글 크롬(chrome.exe)을 못 찾았어요 — 크롬을 설치해 주세요")
''', '''def chrome_exe():
    p = browser_path(BROWSER)
    if p:
        return p
    raise RuntimeError("크롬도 엣지도 못 찾았어요 — 둘 중 하나를 설치해 주세요")


def same_kind(ver):
    """디버깅 포트에 떠 있는 브라우저가 지금 고른 것과 같은가 (엣지는 /json/version 의 Browser 가 «Edg/…»)."""
    return ("Edg/" in (ver or "")) == (BROWSER == "edge")


def stop_on_port(port):
    """메뉴에서 브라우저를 바꿨을 때 — 같은 포트에 떠 있는 예전 위젯 브라우저를 끈다 (위젯 전용 프로필 창만. 평소 브라우저는 포트가 없다)."""
    try:
        import psutil
        pids = {c.pid for c in psutil.net_connections(kind="tcp")
                if c.status == "LISTEN" and c.laddr.port == port and c.pid}
        for pid in pids:
            psutil.Process(pid).terminate()
    except Exception:
        pass
    for _ in range(20):
        if not alive(port):
            return True
        time.sleep(0.5)
    return False
'''),
        ('''    cfg = SITES[site]
    if alive(cfg["port"]):
        return False
    if profile_locked(cfg["profile"]):
        raise RuntimeError("위젯용 크롬이 이상한 상태예요 — 그 창을 닫고 다시 눌러 주세요")
    step("크롬 띄우는 중")
    if not launch(site, minimized):
        raise RuntimeError("크롬이 안 떴어요")
''', '''    cfg = SITES[site]
    ver = alive(cfg["port"])
    if ver and same_kind(ver):
        return False
    if ver:
        step("예전 브라우저 닫는 중")
        if not stop_on_port(cfg["port"]):
            raise RuntimeError("예전 위젯용 브라우저 창을 닫지 못했어요 — 그 창을 직접 닫고 다시 눌러 주세요")
    if profile_locked(cfg["profile"]):
        raise RuntimeError("위젯용 %s 창이 이상한 상태예요 — 그 창을 닫고 다시 눌러 주세요" % BROWSER_NAME)
    step("%s 띄우는 중" % BROWSER_NAME)
    if not launch(site, minimized):
        raise RuntimeError("%s 창이 안 떴어요" % BROWSER_NAME)
'''),
        # 앞으로 꺼낼 창 찾기 — 엣지 창 제목은 «… - Microsoft Edge»
        ('if title and buf.value.startswith(title) and "Chrome" in buf.value:',
         'if title and buf.value.startswith(title) and ("Chrome" in buf.value or "Edge" in buf.value):'),
    ],
}


def fetch_kit() -> Path:
    vendored = HERE / "vendor" / f"kit-{KIT_SHA[:12]}.zip"
    if vendored.exists():
        return vendored
    cache = BUILD / "cache" / f"kit-{KIT_SHA[:12]}.zip"
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://github.com/{KIT_REPO}/archive/{KIT_SHA}.zip"
        print("키트 받는 중:", url)
        with urllib.request.urlopen(url, timeout=60) as r:
            cache.write_bytes(r.read())
    return cache


def patch_file(p, rel):
    """PATCHES[rel] 대로 파일을 바꾼다 — 키트가 바뀌어 못 찾으면 묶음을 만들지 않고 멈춘다. (tests/harness.py 도 같이 쓴다)"""
    s = p.read_text(encoding="utf-8")
    for old, new in PATCHES[rel]:
        if s.count(old) != 1:
            sys.exit(f"X {rel} 에서 바꿀 곳을 찾지 못했습니다: {old[:60]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")


def main():
    stage = BUILD / "app"
    dist = BUILD / "dist"
    for d in (stage, dist):
        if d.exists():
            shutil.rmtree(d)
    stage.mkdir(parents=True)

    # 1) 고정 버전 키트 풀기 (맨 위 «저장소-sha/» 폴더는 벗긴다)
    with zipfile.ZipFile(fetch_kit()) as z:
        for info in z.infolist():
            rel = info.filename.split("/", 1)[1] if "/" in info.filename else ""
            if not rel or info.is_dir():
                continue
            dst = stage / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(z.read(info))

    # 2) 원본 위젯 보관 → 업무 위젯 얹기
    wdir = stage / "widget"
    shutil.copy2(wdir / "바로가기위젯.pyw", wdir / "바로가기위젯_원본.pyw")
    for f in (SRC / "widget").iterdir():
        if f.is_file():
            shutil.copy2(f, wdir / f.name)
    shutil.copy2(HERE / "안내서.html", wdir / "사용설명서.html")     # 위젯 ⚙ → 도움말 → 사용설명서 (업데이트로도 바뀐다)
    for f in (SRC / "kit").iterdir():
        if f.is_file() and f.suffix in (".py", ".pyw"):
            shutil.copy2(f, stage / f.name)

    # 3) 문구·이름 바꾸기
    for rel in PATCHES:
        patch_file(stage / rel, rel)

    # 3-1) 버전 표시 + 업데이트 확인용 공개 열쇠
    (stage / U.VERSION_FILE).write_text(json.dumps({"version": VERSION, "kit": KIT_SHA[:12]}), encoding="utf-8")
    pub = PUBKEY_FILE.read_text(encoding="ascii").strip() if PUBKEY_FILE.exists() else ""
    up = stage / "work_widget_update.py"
    if pub:
        t = up.read_text(encoding="utf-8")
        if t.count('"__WORK_WIDGET_PUBKEY__"') != 1:
            sys.exit("X work_widget_update.py 에서 공개 열쇠 자리를 찾지 못했습니다")
        up.write_text(t.replace('"__WORK_WIDGET_PUBKEY__"', '"%s"' % pub), encoding="utf-8")
    else:
        print("! 서명 공개 열쇠가 없어 자동 업데이트가 꺼진 묶음입니다 (build.cmd --keygen)")

    # 4) payload/app.zip
    payload = dist / "payload"
    payload.mkdir(parents=True)
    with zipfile.ZipFile(payload / "app.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(stage.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, f.relative_to(stage).as_posix())
    # 4-1) 자동 업데이트용 app.zip — 글꼴(.ttf)은 뺀다. 이미 깔린 위젯의 옛 업데이트 프로그램(robocopy)이 «위젯이 붙들고 있는 글꼴»을
    #      덮어쓰려다 끝없이 기다리는 문제가 있어서, 글꼴이 묶음에 없으면 그 문제가 안 생긴다 (글꼴은 처음 설치 때 이미 들어 있다)
    with zipfile.ZipFile(UPDATE_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(stage.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix.lower() not in (".ttf", ".otf"):
                z.write(f, f.relative_to(stage).as_posix())
    for name in ("install_gui.ps1", "install_widget.ps1", "uninstall_widget.ps1"):
        shutil.copy2(SCRIPTS / name, payload / name)
    shutil.copy2(SCRIPTS / "install_widget.cmd", dist / "install_widget.cmd")
    shutil.copy2(SCRIPTS / "uninstall_widget.cmd", dist / "uninstall_widget.cmd")
    shutil.copy2(HERE / "안내서.html", dist / GUIDE_NAME)

    # 5) 겉 묶음 — 사용설명서만 한글 이름(UTF-8 표시, 탐색기 «모두 풀기» 확인함 · 깨져도 .html 이라 열림), 나머지는 영문만
    names = [f.relative_to(dist).as_posix() for f in sorted(dist.rglob("*")) if f.is_file()]
    bad = [n for n in names if not n.isascii() and n != GUIDE_NAME]
    if bad:
        sys.exit(f"X 겉 묶음에 한글 이름이 있습니다: {bad}")
    tmp = OUT_ZIP.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for n in names:
            z.write(dist / n, n)
    tmp.replace(OUT_ZIP)
    print(f"OK {OUT_ZIP.name} v{VERSION} ({OUT_ZIP.stat().st_size // 1024} KB) — 키트 {KIT_SHA[:7]}")
    for n in names:
        print("  ", n)
    return payload / "app.zip"


# ── 서명 열쇠 (비밀 열쇠는 Windows 자격 증명 관리자에만 — Git·채팅·로그에 남기지 않는다) ──
def _keyring():
    try:
        import keyring
        return keyring
    except ImportError:
        sys.exit("X keyring 이 없는 파이썬입니다 — build.cmd 로 실행하세요")


def _pub_hex():
    return PUBKEY_FILE.read_text(encoding="ascii").strip()


def load_seed():
    v = _keyring().get_password(KEYRING_SERVICE, KEYRING_USER)
    if not v:
        sys.exit("X 이 PC에 서명 열쇠가 없습니다 (처음이면 build.cmd --keygen, 다른 PC면 --import-key)")
    seed = bytes.fromhex(v)
    if PUBKEY_FILE.exists() and U.public_key(seed).hex() != _pub_hex():
        sys.exit("X 저장된 비밀 열쇠가 signing_public_key.txt 와 짝이 아닙니다")
    return seed


def keygen():
    kr = _keyring()
    if kr.get_password(KEYRING_SERVICE, KEYRING_USER) or PUBKEY_FILE.exists():
        sys.exit("X 이미 서명 열쇠가 있습니다. 새로 만들면 이미 깔린 위젯들이 업데이트를 못 받습니다")
    seed = os.urandom(32)
    kr.set_password(KEYRING_SERVICE, KEYRING_USER, seed.hex())
    PUBKEY_FILE.write_text(U.public_key(seed).hex() + "\n", encoding="ascii")
    print("OK 서명 열쇠를 만들었습니다. 비밀 열쇠: Windows 자격 증명 관리자 «%s»" % KEYRING_SERVICE)
    print("   공개 열쇠: %s" % PUBKEY_FILE.name)
    print("   꼭 백업하세요: build.cmd --export-key <USB 폴더>")


def export_key(folder):
    seed = load_seed()
    out = Path(folder) / "work-widget-signing-key.txt"
    out.write_text(seed.hex() + "\n", encoding="ascii")
    print("OK 비밀 열쇠를 %s 에 저장했습니다. 남에게 주거나 클라우드·Git에 올리지 마세요." % out)


def import_key(path):
    seed = bytes.fromhex(Path(path).read_text(encoding="ascii").strip())
    if PUBKEY_FILE.exists() and U.public_key(seed).hex() != _pub_hex():
        sys.exit("X 이 비밀 열쇠는 signing_public_key.txt 와 짝이 아닙니다")
    _keyring().set_password(KEYRING_SERVICE, KEYRING_USER, seed.hex())
    print("OK 비밀 열쇠를 이 PC의 자격 증명 관리자에 넣었습니다. 백업 파일은 안전한 곳에 두세요.")


# ── GitHub 릴리스로 올리기 ──
def _run(args):
    return subprocess.run(args, cwd=str(HERE), capture_output=True, text=True, encoding="utf-8", errors="replace")


def publish(notes):
    seed = load_seed()
    listed = runpy.run_path(str(SRC / "widget" / "whatsnew_ui.py"))["WHATSNEW"]
    if not listed or listed[0][0] != VERSION:
        sys.exit("X src/widget/whatsnew_ui.py 의 WHATSNEW 맨 위에 v%s 의 바뀐 점을 적어 주세요" % VERSION)
    if not PUBKEY_FILE.exists():
        sys.exit("X signing_public_key.txt 가 없습니다")
    st = _run(["git", "status", "--porcelain"])
    if st.returncode != 0 or st.stdout.strip():
        sys.exit("X 커밋하지 않은 변경이 있습니다. 먼저 커밋·push 하세요:\n" + st.stdout[:800])
    ahead = _run(["git", "log", "@{u}..", "--oneline"])
    if ahead.returncode != 0 or ahead.stdout.strip():
        sys.exit("X push 하지 않은 커밋이 있습니다 (git push)")
    last = _run(["gh", "release", "view", "--repo", REPO, "--json", "tagName", "-q", ".tagName"])
    if last.returncode == 0 and last.stdout.strip():
        if U.vtuple(VERSION) <= U.vtuple(last.stdout.strip().lstrip("v")):
            sys.exit("X VERSION(%s) 을 지난 릴리스(%s)보다 올려 주세요" % (VERSION, last.stdout.strip()))
    main()
    app = UPDATE_ZIP                                   # 업데이트 채널에는 글꼴 없는 묶음을 올린다 (처음 설치용은 work-widget-setup.zip)
    data = app.read_bytes()
    manifest = json.dumps({"format": 1, "repo": REPO, "version": VERSION, "file": "app.zip",
                           "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
                           "published": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                          ensure_ascii=False, indent=1).encode("utf-8")
    sig = U.sign(seed, manifest)
    if not U.verify(bytes.fromhex(_pub_hex()), manifest, sig):
        sys.exit("X 서명 자체 확인 실패")
    rel = BUILD / "release"
    if rel.exists():
        shutil.rmtree(rel)
    rel.mkdir(parents=True)
    shutil.copy2(app, rel / "app.zip")
    shutil.copy2(OUT_ZIP, rel / "work-widget-setup.zip")
    (rel / "manifest.json").write_bytes(manifest)
    (rel / "manifest.sig").write_text(sig.hex() + "\n", encoding="ascii")
    head = _run(["git", "rev-parse", "HEAD"]).stdout.strip()
    r = _run(["gh", "release", "create", "v" + VERSION, "--repo", REPO, "--target", head,
              "--title", "업무위젯 v" + VERSION, "--notes", notes or ("업무위젯 v" + VERSION),
              str(rel / "app.zip"), str(rel / "manifest.json"), str(rel / "manifest.sig"), str(rel / "work-widget-setup.zip")])
    if r.returncode != 0:
        sys.exit("X 릴리스를 만들지 못했습니다: " + (r.stderr or r.stdout)[:400])
    print("OK v%s 를 올렸습니다: %s" % (VERSION, r.stdout.strip()))
    print("   새 선생님용 설치 파일: https://github.com/%s/releases/latest/download/work-widget-setup.zip" % REPO)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--notes", default="")
    ap.add_argument("--keygen", action="store_true")
    ap.add_argument("--export-key")
    ap.add_argument("--import-key")
    a = ap.parse_args()
    if a.keygen:
        keygen()
    elif a.export_key:
        export_key(a.export_key)
    elif a.import_key:
        import_key(a.import_key)
    elif a.publish:
        publish(a.notes)
    else:
        main()
