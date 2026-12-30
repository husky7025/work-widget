# -*- coding: utf-8 -*-
"""업무 위젯 — 윗줄: 날짜·요일·시계 + 통합관리 기관접수대기 / 아랫줄: 업무포털 · 나이스 ▾ · 에듀파인 ▾ · DJE Talk · 업무전용 ▾ + 에듀파인 결재대기 건수 타일 (⚙ 에서 투명도·시계 카드, 마지막 위치 기억).

키트의 «바로가기위젯.pyw» 를 이 파일로 바꿔 끼워 쓴다 (설치 파일이 원본을 «바로가기위젯_원본.pyw» 로 보관한다).
한 개만 뜨기·바탕화면/시작프로그램 바로가기·설정 창의 «위젯 켜기»·화면 밖 되돌리기는 원본의 것을 그대로 가져다 쓴다.

단추는 키트 폴더의 open_portal.py · open_neis.py · open_gian.py · open_pumui.py 를 돌리고, 결재대기 칸은 check_sanctn.py(읽기만)를 켠 지 5분·10분 뒤, 그 뒤 30분마다 돌린다.
  업무포털 — 인증서 로그인 후 업무포털 메인 화면까지
  나이스   — 인증서 로그인 후 나이스 화면까지
  내부기안 — 에듀파인 공용서식 «표준 서식(결재4인,협조4인)» 빈 기안 창
  품의등록 — 에듀파인 학교회계 > 사업담당 > 품의/정산 > 품의등록 빈 화면
  «▾» 단추(나이스·에듀파인·업무전용)는 누르면 칸 한 줄을 아래로(화면 아래가 모자라면 위로) 펼친다 — SUBMENUS 참고.
  펼친 칸의 하위 메뉴는 work_widget_menu.py 가 연다 (나이스: 메뉴 글자를 차례로 누름 / 에듀파인: 메뉴ID 로 gfnOpenMenu).
  나이스 ▾ «복무·출장·초과근무 신청» — 작은 창에서 고른 값으로 나이스 신청 창의 칸만 채운다 (fill_bokmu.py · fill_trip.py · fill_ot.py). 승인요청은 선생님이 직접 누른다.
모두 신청·저장·결재·상신은 하지 않는다. 인증서 암호는 이 파일이 다루지 않는다 (키트가 자격 증명 관리자에서 읽는다).
"""
import contextlib
import importlib.machinery
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import threading
import zipfile
import zlib
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, ttk
from datetime import datetime
from pathlib import Path

HERE0 = Path(__file__).resolve().parent
try:                                         # 자동 업데이트 (서명 확인) — 없거나 고장 나도 위젯은 그대로 뜬다
    _uspec = importlib.util.spec_from_file_location("work_widget_update", HERE0.parent / "work_widget_update.py")
    UPD = importlib.util.module_from_spec(_uspec)
    _uspec.loader.exec_module(UPD)
except Exception:
    UPD = None
RECOVERED, RECOVER_ERR = None, None          # 지난 업데이트가 도중에 끊겼으면 원본을 읽기 전에 백업으로 되돌린다


def _widget_running():
    """다른 업무위젯이 떠 있나 (한 개만 뜨기 뮤텍스) — 떠 있으면 그 위젯이 업데이트 중일 수 있으니 되돌리지 않는다"""
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenMutexW(0x00100000, False, "neis-edufine-widget")
        if h:
            ctypes.windll.kernel32.CloseHandle(h)
        return bool(h)
    except Exception:
        return True


if UPD is not None and hasattr(UPD, "recover") and __name__ == "__main__" and not _widget_running():
    try:
        RECOVERED = UPD.recover(HERE0.parent)
    except Exception as _e:
        RECOVER_ERR = (str(_e).splitlines() or [type(_e).__name__])[0][:120]
    if RECOVERED:                            # 이 파일도 되돌려졌을 수 있다 → 되돌린 파일로 다시 켜고 끝낸다
        (HERE0.parent / ".work_widget_recovered").write_text(RECOVERED, encoding="utf-8")
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]], cwd=str(HERE0),
                         creationflags=0x08000000 | 0x00000200, close_fds=True)
        raise SystemExit(0)
_orig = HERE0 / "바로가기위젯_원본.pyw"
if not _orig.exists():                       # 설치가 덜 됐거나 원본을 지운 경우 — 원본 없이는 뜨지 않는다
    raise SystemExit("바로가기위젯_원본.pyw 가 없습니다. 업무위젯 설치를 다시 실행하세요.")
_loader = importlib.machinery.SourceFileLoader("kit_widget_orig", str(_orig))
K = importlib.util.module_from_spec(importlib.util.spec_from_loader("kit_widget_orig", _loader))
_loader.exec_module(K)

KIT = K.HERE.parent
# 기록(widget.log)은 파일 전체를 읽고 다시 쓴다 → 작업 스레드 여럿이 동시에 쓰면 한 줄이 사라질 수 있어 한 번에 하나씩만 쓰게 묶는다
_LOG_LOCK = threading.Lock()


def _locked(fn):
    def run(*a, **kw):
        with _LOG_LOCK:
            return fn(*a, **kw)
    return run


K.log_line = _locked(K.log_line)          # 원본 안에서 부르는 log_line 도 모듈 이름으로 찾으므로 같이 묶인다
K.log = _locked(K.log)
if RECOVER_ERR:
    K.log_line("업무위젯 끊긴 업데이트 되돌리기 실패: " + RECOVER_ERR)
try:                                         # 메모·알림 창 — 없거나 고장 나도 위젯은 그대로 뜬다
    sys.path.insert(0, str(HERE0))
    import postit as MEMO
    MEMO.log = K.log_line                # 알림 창 자리를 바로잡으면 widget.log 에 남긴다
except Exception:
    MEMO = None
try:                                         # 제목 줄 아래 달력 (calstrip.py · postit.py 를 쓴다) — 없거나 고장 나도 위젯은 달력 없이 뜬다
    import calstrip as CAL
except Exception:
    CAL = None
UPDATE_HOUR = 12                        # 새 버전 확인: 위젯을 켤 때(2분쯤 뒤) 한 번 + 매일 정오에 한 번 (정오에 꺼져 있었으면 켤 때 확인으로 대신)
UPDATE_POLL_MS = 5 * 60 * 1000           # 정오가 됐는지 5분마다 본다 (절전에서 깨어나도 놓치지 않게)
import ctypes as _c0


def _screen_dpi():
    """윈도우 «화면 배율» 인식을 켜서(안 켜면 윈도우가 흐릿하게 늘려 그린다) 지금 배율을 돌려준다 (1.0 = 100%, 1.5 = 150%). 못 켜면 1.0."""
    try:
        try:
            _c0.windll.shcore.SetProcessDpiAwareness(1)           # 시스템 DPI 인식 — 이미 정해져 있어 실패해도 괜찮다
        except Exception:
            _c0.windll.user32.SetProcessDPIAware()
        aw = _c0.c_int(-1)
        if _c0.windll.shcore.GetProcessDpiAwareness(None, _c0.byref(aw)) != 0 or aw.value < 1:
            return 1.0                                                 # 인식이 안 켜졌으면 윈도우가 알아서 늘리니 우리는 그대로
        return max(1.0, _c0.windll.user32.GetDpiForSystem() / 96.0)
    except Exception:
        return 1.0


SIZE_CHOICES = ((70, "아주 작게 (70%)"), (85, "작게 (85%)"), (100, "보통 (100%)"), (120, "크게 (120%)"))
try:
    UI_PCT = int(K.load_state().get("ui_scale", 100))
except Exception:
    UI_PCT = 100
if UI_PCT not in [c[0] for c in SIZE_CHOICES]:
    UI_PCT = 100
try:                                     # «업무전용 칸 쓰기» (⚙ → 화면) — 끄면 예전 배치: 월·일 따로, 아랫줄에 결재대기·기관접수 (바꾸면 위젯을 다시 켠다)
    MINE_ON = bool(K.load_state().get("mine_tile", True))
except Exception:
    MINE_ON = True
try:                                     # «가벼운 모드» (⚙ → 화면) — 느린 PC용: 넘김 시계·반짝임·서서히 사라지기·건수 자동 읽기를 끈다 (바꾸면 위젯을 다시 켠다)
    LITE = bool(K.load_state().get("lite", False))
except Exception:
    LITE = False


def low_spec():
    """메모리 6GB 미만 또는 논리 코어 2개 이하면 True — 처음 켤 때 가벼운 모드를 권한다."""
    try:
        class _MS(_c0.Structure):
            _fields_ = [("dwLength", _c0.c_ulong), ("dwMemoryLoad", _c0.c_ulong), ("ullTotalPhys", _c0.c_ulonglong),
                        ("ullAvailPhys", _c0.c_ulonglong), ("ullTotalPageFile", _c0.c_ulonglong), ("ullAvailPageFile", _c0.c_ulonglong),
                        ("ullTotalVirtual", _c0.c_ulonglong), ("ullAvailVirtual", _c0.c_ulonglong), ("ullAvailExtendedVirtual", _c0.c_ulonglong)]
        ms = _MS()
        ms.dwLength = _c0.sizeof(_MS)
        ram = ms.ullTotalPhys / 1024 ** 3 if _c0.windll.kernel32.GlobalMemoryStatusEx(_c0.byref(ms)) else 99
    except Exception:
        ram = 99
    return ram < 6 or (os.cpu_count() or 4) <= 2


DPI = _screen_dpi()
SC = DPI * UI_PCT / 100.0              # 그림 크기 배율 (글자는 윈도우가 화면 배율을 따로 곱해 주므로 UI_PCT 만)


def px(n):
    return int(round(n * SC))


SIZE_W, SIZE_H = px(424), px(190)
TILE, GAP, PAD = px(60), px(6), px(12)
import widget_themes as themes
try:
    THEME = themes.selected(K.load_state())
except (OSError, ValueError):
    THEME = "classic"
STYLE = themes.THEMES[THEME]
CUSTOM, DARK = THEME != "classic", THEME == "dark"
PANEL, TILE_BG, EDGE, GREEN, WHITE = STYLE.panel, STYLE.tile, STYLE.edge, STYLE.accent, STYLE.ink
if CUSTOM:
    themes.configure_aux(STYLE, MEMO, CAL)
SECOND_BG = STYLE.hover if CUSTOM else "#eef6f2"
SECOND_EDGE = GREEN if CUSTOM else "#a9cdbf"
BORDER = EDGE if CUSTOM else "#d6d1c6"
ACTION_INK = PANEL if DARK else "#ffffff"
POPUP = themes.popup_palette(THEME)
if MEMO is not None:
    MEMO.POPUP = POPUP


def panel_ink(color):
    if not CUSTOM:
        return color
    if color.lower() == "#00754a":
        return GREEN
    if DARK:
        return "#ff9d92" if color in ("#c82014", "#b53d30") else STYLE.muted
    return color
FONT = "Malgun Gothic"
# 페이퍼로지 글꼴 — 위젯 폴더의 ttf 를 이 프로그램에서만 쓰게 올린다 (PC에 설치 안 해도 됨 · 실패하면 맑은 고딕)
_PL = {"r": HERE0 / "Paperlogy-4Regular.ttf", "b": HERE0 / "Paperlogy-7Bold.ttf"}
try:
    import ctypes as _ct
    _ok = all(p.exists() and _ct.windll.gdi32.AddFontResourceExW(str(p), 0x10, 0) > 0 for p in _PL.values())
except Exception:
    _ok = False
FONT_R, FONT_B = ("Paperlogy 4 Regular", "Paperlogy 7 Bold") if _ok else (FONT, FONT)


def FS(size):
    return max(6, int(round(size * UI_PCT / 100.0)))


def F(size, bold=False):
    size = FS(size)
    return (FONT_B, size) if (bold and _ok) else ((FONT_R, size, "bold") if bold else (FONT_R, size))


def fit_font(text, max_w, size=8, bold=True, smallest=6):
    """칸 안에 들어가도록 글자 크기를 줄인다 (가장 긴 줄 기준). 그래도 넘치면 가장 작은 크기."""
    lines = str(text).split("\n")
    for s in range(size, smallest - 1, -1):
        f = tkfont.Font(font=F(s, bold))
        if max(f.measure(t) for t in lines) <= max_w:
            return F(s, bold)
    return F(smallest, bold)


KEY = "#010203"        # 이 색은 투명하게 빠진다 (둥근 모서리용)
# 자동 접기 — 정해 둔 시간 동안 위젯을 안 쓰면 작은 둥근 단추로 접히고, 단추를 누르면 펼쳐진다 (투명도로 서서히)
FOLD_CHOICES = (0, 1, 3, 5, 10, 30)    # 분 (0 = 끔, 처음 값)
BUB = px(46)                           # 접힌 단추 지름
FADE_OUT_MS, FADE_IN_MS, FADE_STEP_MS = 150, 200, 20
ACCENT = {"portal": ("#00754A", "#d4e9e2", "#eef6f2"), "neis": ("#006241", "#d4e9e2", "#eef6f2"),
          "gian": ("#1E3932", "#d4e9e2", "#eef6f2"), "pumui": ("#2b5148", "#d4e9e2", "#eef6f2"),
          "dje": ("#2b5148", "#d4e9e2", "#eef6f2"), "edu": ("#1E3932", "#d4e9e2", "#eef6f2"),
          "mine": ("#7a5a12", "#f3e6c4", "#fbf5e6")}      # (강조색, 아이콘 배경, 눌렀을 때 타일 바탕)
FILL_TONE = ("#c25a12", "#f0b47e", "#fff1e3")     # 나이스에 «신청» 칸을 채우는 펼침 칸 (주황) — 화면만 여는 초록 칸과 구분 (강조색, 테두리, 바탕)
FILL_INK = "#7a3608"                              # 그 칸의 글자색

JOBS = {
    "portal": ("open_portal.py", "업무포털 메인 화면을 열었습니다", "✅ 업무포털 메인 화면을 열었습니다"),
    "neis":   ("open_neis.py", "나이스 화면을 열었습니다", "✅ 나이스 화면을 열었습니다 (로그인됨)"),
    "gian":   ("open_gian.py", "내부기안 창을 열었습니다", "✅ 내부기안 창을 열었습니다 (작성·저장·상신은 안 함)"),
    "pumui":  ("open_pumui.py", "품의등록 화면을 열었습니다", "✅ 품의등록 화면을 열었습니다 (입력·저장·결재요청은 안 함)"),
    "jeopsu": ("open_jeopsu.py", "기관접수대기 화면을 열었습니다", "✅ 기관접수대기 화면을 열었습니다 (접수·제출은 안 함)"),
    "sanctn": ("open_sanctn.py", "결재대기함을 열었습니다", "✅ 결재대기함을 열었습니다 (결재·반려는 안 함)"),
    "dje":    ("open_dje.py", "DJE 메신저에 로그인했습니다", "✅ DJE 메신저에 로그인했습니다"),
}
BUTTONS = [("portal", "🏫", "1. 업무포털"), ("neis", "🗂", "2. 나이스"), ("edu", "📁", "3. 에듀파인"), ("dje", "💬", "4. DJE Talk")]
BUTTON_NOT_DJE = ("gian", "📝", "4. 내부기안")
BUTTON_MINE = ("mine", "⭐", "5. 업무전용")         # 선생님이 직접 넣는 프로그램·사이트·폴더 칸 (펼침 메뉴, 처음엔 비어 있다)      # DJE Talk 는 대전교육청 메신저 — 지역이 대전이 아니면 4번 칸은 내부기안
# «▾» 단추를 누르면 위젯 아래(화면 아래가 모자라면 위)로 펼쳐지는 칸들 — (칸 글자, 상태 줄 이름, 할 일)
# 할 일: JOBS 의 열쇠(문자열) 또는 ("neis", [[메뉴, 단계]…]) / ("edufine", 에듀파인 메뉴ID) — work_widget_menu.py 가 연다
SUBMENUS = {
    "neis": [("나이스\n첫 화면", "나이스", "neis"),
             ("개인근무\n상황관리", "개인근무상황관리", ("neis", [["복무", 0], ["개인근무상황관리", 1]])),
             ("개인초과\n근무관리", "개인초과근무관리", ("neis", [["복무", 0], ["개인초과근무관리", 1]])),
             ("복무\n신청", "복무 신청", "bokmu"),          # 여기부터 «신청» 칸 (주황 ✎) — 화면 여는 칸 뒤에 모아 둔다
             ("출장\n신청", "출장 신청", "trip"),
             ("초과근무\n신청", "초과근무 신청", "ot")],
    "edu": [("내부기안", "내부기안", "gian"),
            ("품의등록", "품의등록", "pumui"),
            ("기안한\n문서", "기안한문서", ("edufine", "A00AAB0106001")),
            ("문서등록\n대장", "문서등록대장", ("edufine", "A00AAB0107001")),
            ("품의목록", "품의목록", ("edufine", "A00FAA0104001002")),
            ("사업관리\n카드(담당)", "사업관리카드(담당)", ("edufine", "A00FAA0101001"))],
    "mine": [],
}
SUB_COLS = 6
CREDIT = "만든 사람 · 대전동산고 J.S."           # 제목에 마우스를 올렸을 때만 보인다
SUB_MAX = 12                     # 펼침 칸은 두 줄(12칸)까지
SUB_IDLE_S = 10                  # 펼친 채 마우스가 위젯 밖에 이만큼 있으면 저절로 접는다
SUB_BUILTIN = {"neis": [("나이스 첫 화면", "neis"), ("복무 신청", "bokmu"), ("출장 신청", "trip"), ("초과근무 신청", "ot")], "edu": [("내부기안", "gian"), ("품의등록", "pumui")], "mine": []}   # 메뉴를 안 읽어도 고를 수 있는 것
GUIDE_FILE = "사용설명서.html"                 # 위젯 폴더에 같이 들어가는 사용설명서 (build.py 가 안내서.html 을 넣는다)
GUIDE_URL = "https://github.com/husky7025/work-widget/blob/main/%EC%95%88%EB%82%B4%EC%84%9C.md"   # 파일이 없을 때 (안내서.md)
MENUS_FILE_NAME = "work_widget_menus.json"   # work_widget_menu.py read 가 적는 «내 메뉴» 목록 (키트 폴더)


FILL_JOBS = {"bokmu": "bokmu_form", "trip": "trip_form", "ot": "ot_form"}   # 펼침 칸 → 나이스 칸 채우기 입력 창 (승인요청은 선생님이 직접)
FILL_CELLS = [("bokmu", "복무 신청", "복무\n신청"), ("trip", "출장 신청", "출장\n신청"), ("ot", "초과근무 신청", "초과근무\n신청")]


if CUSTOM:
    for _key in ACCENT:
        _index = themes.ICON_KEYS.index(_key) if _key in themes.ICON_KEYS else 2
        _color = STYLE.icons[_index]
        ACCENT[_key] = (_color, themes.mix(TILE_BG, _color, .54), themes.mix(TILE_BG, _color, .14))
    if DARK:
        FILL_TONE = ("#ffbe78", "#d28c4a", "#463526")
        FILL_INK = "#ffdda6"


def is_fill_job(job):
    """펼침 칸의 할 일이 «칸 채우기 입력 창»인가 — 할 일은 글자이거나 [사이트, 경로] 목록이라 목록은 사전 열쇠로 못 쓴다"""
    return isinstance(job, str) and job in FILL_JOBS


def ot_days_text(days):
    """초과근무로 고른 날 → «11-25(수) · 11-26(목) · 11-28(토·휴일)  — 3일» (다섯 날마다 줄을 바꾼다)"""
    from datetime import date
    out = []
    for d in sorted(days):
        wd = date.fromisoformat(d).weekday()
        out.append("%s(%s%s)" % (d[5:], "월화수목금토일"[wd], "·휴일" if wd >= 5 else ""))
    lines = [" · ".join(out[i:i + 5]) for i in range(0, len(out), 5)]
    return "\n".join(lines) + ("  — %d일" % len(out) if len(out) > 1 else "")


def norm_hm(t):
    """13:00 · 1300 · 13 · 930 · 13시 · 13시30분 · 13.30 → «13:00» 꼴 (못 읽으면 None)"""
    t = re.sub(r"\s+", "", str(t)).replace("시", ":").replace("분", "").replace(".", ":").rstrip(":")
    if re.fullmatch(r"\d{3,4}", t):
        t = t[:-2] + ":" + t[-2:]
    elif re.fullmatch(r"\d{1,2}", t):
        t += ":00"
    m = re.fullmatch(r"(\d{1,2}):(\d{1,2})", t)
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    return "%02d:%02d" % (int(m.group(1)), int(m.group(2)))


def sub_defaults():
    return {k: [{"name": n, "text": t, "job": j} for t, n, j in v] for k, v in SUBMENUS.items()}


def sub_text(name):
    """칸에 쓸 글자 (세 줄까지). 띄어쓰기가 있으면 낱말을 5글자 안쪽으로 묶고, 없으면 4글자씩 끊는다.
    끝에 붙은 (괄호)는 끝줄에 붙이거나 한 줄로 둔다. 세 줄이 넘으면 «…» 로 줄인다."""
    name = str(name).strip()

    def chunks(t):
        n = len(t)
        return [t] if n <= 4 else [t[:3], t[3:]] if n == 5 else [t[i:i + 4] for i in range(0, n, 4)]

    if " " in name:
        lines, cur = [], ""
        for wd in name.split():
            if cur and len(cur) + 1 + len(wd) > 5:
                lines.append(cur)
                cur = wd
            else:
                cur = (cur + " " + wd).strip()
        lines.append(cur)
    elif name.endswith(")") and "(" in name[1:]:
        i = name.index("(", 1)
        lines, paren = chunks(name[:i]), name[i:]
        if len(lines[-1]) + len(paren) <= 6:
            lines[-1] += paren
        else:
            lines.append(paren)
    else:
        lines = chunks(name)
    if len(lines) > 3:
        lines = lines[:3]
        lines[2] = lines[2][:3] + "…"
    return "\n".join(lines)


def sub_job_ok(job):
    if isinstance(job, str):
        return job in ("neis", "gian", "pumui") or job in FILL_JOBS
    if not (isinstance(job, (list, tuple)) and len(job) == 2):
        return False
    site, target = job
    if site == "open":
        return open_target_ok(target)
    if site == "edufine":
        return isinstance(target, str) and bool(re.fullmatch(r"[A-Z0-9]{4,20}", target))
    if site == "neis":
        return (isinstance(target, list) and 0 < len(target) <= 4
                and all(isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and isinstance(x[1], int) for x in target))
    return False


# 시작 메뉴 앱 (Store 앱·Windows 기본 도구·앱ID 로만 등록된 프로그램) — shell:AppsFolder\앱ID 로 연다 (2026-11-24 채팅+·알집·제어판 실측)
#   패밀리!앱 (Store 앱)  /  {알려진 폴더 GUID}\경로\프로그램.exe  /  Microsoft.AutoGenerated.{GUID}  /  Microsoft.Windows.ControlPanel 같은 이름
_START_APP = re.compile(r"(?i)shell:AppsFolder\\(?:[\w.\-]+(?:![\w.\-]+)?|Microsoft\.AutoGenerated\.\{[0-9A-F\-]{36}\}"
                        r"|\{[0-9A-F\-]{36}\}\\[^\r\n\t\"<>|*?:]{1,400})")


def is_store_app(target):
    """시작 메뉴 앱ID 로 여는 칸인가 (Store 앱만이 아니라 앱ID 로 등록된 시작 메뉴 앱 모두)."""
    return isinstance(target, str) and ".." not in target and bool(_START_APP.fullmatch(target))


def open_target_ok(target):
    """«내 프로그램» 칸이 열 수 있는 것: 이 PC·공유 폴더의 파일·폴더 경로(C:\\…, \\\\서버\\…), http(s) 웹 주소,
    또는 시작 메뉴 앱(shell:AppsFolder\\앱ID) 만."""
    if not isinstance(target, str) or not 0 < len(target) <= 1000 or any(ch in target for ch in "\r\n\t\"<>|"):
        return False
    return bool(re.match(r"(?i)https?://[^\s/]+", target) or re.match(r"[A-Za-z]:\\", target) or re.match(r"\\\\[^\\]+\\", target)
                or is_store_app(target))


_STORE_APPS_CACHE = []
_STORE_APPS_LOCK = threading.Lock()


def store_apps():
    with _STORE_APPS_LOCK:                 # 위젯이 켤 때 뒤에서 미리 읽는다 (약 3초) — 그사이 창을 열면 그 읽기를 기다린다
        return _store_apps()


def _store_apps():
    """Windows 시작 메뉴에 보이는 앱 전부 — [(이름, 열 것)]. Get-StartApps 로 읽는다 (한 번 읽으면 기억). 못 읽으면 빈 목록.
    .lnk 폴더만 읽으면 Store 앱(채팅+)·Windows 도구(파일 탐색기·제어판)·앱ID 로 등록된 프로그램(알집·알씨)이 빠진다 (실측 59개).
    열 것: 앱ID 가 C:\\… 경로면 그 경로, 웹 주소면 그 주소, 나머지는 shell:AppsFolder\\앱ID."""
    if _STORE_APPS_CACHE:
        return _STORE_APPS_CACHE[0]
    out = []
    try:
        ps = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
        p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, timeout=15,
                           creationflags=getattr(K, "NO_WINDOW", 0x08000000))
        data = json.loads(p.stdout.decode("utf-8", "replace") or "[]")
        for x in ([data] if isinstance(data, dict) else data):
            name, aid = str(x.get("Name") or "").strip(), str(x.get("AppID") or "").strip()
            if not name or not aid or _APP_SKIP.search(name):
                continue
            if re.match(r"(?i)https?://", aid) or re.match(r"[A-Za-z]:\\", aid):
                target = aid
            else:
                target = "shell:AppsFolder\\" + aid
            if open_target_ok(target):
                out.append((name, target))
    except Exception:
        pass
    _STORE_APPS_CACHE.append(out)
    return out


_APP_SKIP = re.compile(r"(?i)uninstall|제거|삭제|readme|manual|도움말|\bhelp\b|module docs|documentation|\bfaqs?\b|website|홈페이지|release notes|license|자동 업데이트")


def installed_apps():
    """이 PC 에 설치된 프로그램 — 시작 메뉴 바로가기(.lnk)를 읽는다 (모든 사용자 + 나). [(이름, 경로)] 가나다순.
    제거·도움말·자동 시작 같은 것은 뺀다. 같은 이름은 한 번만."""
    roots = [os.path.join(os.environ.get(v, ""), r"Microsoft\Windows\Start Menu\Programs") for v in ("APPDATA", "PROGRAMDATA")]
    seen = {}
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, files in os.walk(root):
            dirnames[:] = [d for d in dirnames if d.lower() not in ("startup", "시작프로그램")]
            for f in files:
                stem, ext = os.path.splitext(f)
                if ext.lower() != ".lnk" or _APP_SKIP.search(stem):
                    continue
                seen.setdefault(stem.strip().lower(), (stem.strip(), os.path.normpath(os.path.join(dirpath, f))))
    for name, target in store_apps():           # 시작 메뉴의 나머지 앱 (채팅+·알집·파일 탐색기 같은 것 — .lnk 가 없어 위에서 안 잡힌다)
        seen.setdefault(name.lower(), (name, target))
    return sorted(seen.values(), key=lambda x: x[0].lower())


def sub_load(st):
    """저장된 펼침 메뉴 — 이상한 값은 버리고, 없으면 기본값."""
    out = sub_defaults()
    saved = st.get("submenus")
    if isinstance(saved, dict):
        for k in SUBMENUS:
            v = saved.get(k)
            if isinstance(v, list):
                items = [x for x in v if isinstance(x, dict) and isinstance(x.get("name"), str) and sub_job_ok(x.get("job"))]
                out[k] = items[:SUB_MAX]
    return out
# md = 날짜(11/21) — 업무전용 칸을 쓰면 «월»«일» 두 카드를 한 칸으로 합쳐 자리를 만든다
CLOCK_KEYS = ("md", "wk", "hh", "mi", "ss") if MINE_ON else ("mo", "dd", "wk", "hh", "mi", "ss")
CLOCK_LABEL = {"md": "날짜", "mo": "월", "dd": "일", "wk": "요일", "hh": "시", "mi": "분", "ss": "초"}


def clock_saved_on(saved):
    """저장된 «켠 시계 카드» — 배치가 바뀌어도 이어지게: 월·일 중 하나라도 켰으면 날짜 카드를, 날짜 카드를 켰으면 월·일 카드를 켠다."""
    if not isinstance(saved, list):
        return {k: True for k in CLOCK_KEYS}
    s = set(saved)
    if "mo" in s or "dd" in s:
        s.add("md")
    if "md" in s:
        s.update(("mo", "dd"))
    return {k: k in s for k in CLOCK_KEYS}
SANCTN_EVERY_MS =30 * 60 * 1000        # 에듀파인 결재대기 건수를 30분마다 읽는다 (읽기만 함)
COUNTS_FIRST_MS = 5 * 60 * 1000        # 위젯을 켠 지 5분 뒤 1차 읽기, 그 5분 뒤(켠 지 10분) 2차 읽기, 이후 30분마다
COUNTS_SECOND_GAP_MS = 5 * 60 * 1000
JOB_TIMEOUT_S = 6 * 60                   # 로그인·화면 열기·칸 채우기 한 번에 쓸 수 있는 가장 긴 시간 (넘으면 끊는다)
DJE_TIMEOUT_S = 150
CHROME_PORT = 9324                       # 위젯 크롬 원격 디버깅 포트 (check_sanctn.PORT 와 같다)
CHROME_OFF = "위젯 크롬이 꺼져 있습니다 — 업무포털 버튼으로 로그인하세요"


class _ChromeOff(Exception):
    pass


def write_json_atomic(path, data, indent=None):
    """옆 임시 파일에 다 쓴 뒤 한 번에 바꿔 끼운다 — 도중에 꺼지거나 실패해도 원래 파일은 그대로 남는다."""
    path = Path(path)
    raw = json.dumps(data, ensure_ascii=False, indent=indent).encode("utf-8")
    tmp = path.with_name("%s.%d.tmp" % (path.name, os.getpid()))
    try:
        with open(tmp, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(5):                # 백신·탐색기가 잠깐 붙들고 있으면 바꿔 끼우기가 실패한다 → 잠깐 뒤 다시
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.2)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def chrome_up(port=CHROME_PORT):
    """위젯 크롬이 켜져 있나 — 꺼져 있으면 건수를 읽으려고 파이썬을 새로 띄우지 않는다"""
    import urllib.request
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port, timeout=2).read()
        return True
    except Exception:
        return False


BROWSERS = (("chrome", "구글 크롬", ("Google", "Chrome", "Application", "chrome.exe")),
            ("edge", "마이크로소프트 엣지", ("Microsoft", "Edge", "Application", "msedge.exe")))


def browser_installed(kind):
    rel = next(r for k, _, r in BROWSERS if k == kind)
    return any(Path(b).joinpath(*rel).exists()
               for b in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")) if b)


def browser_now(st=None):
    """위젯이 지금 쓰는 브라우저 — 엔진(바로가기_엔진.py _pick_browser)과 같은 규칙: 고른 값, 처음엔 크롬, 안 깔려 있으면 다른 하나."""
    want = (st if st is not None else K.load_state()).get("browser")
    want = want if want in ("chrome", "edge") else "chrome"
    if browser_installed(want):
        return want
    other = "edge" if want == "chrome" else "chrome"
    return other if browser_installed(other) else want


def is_daejeon():
    """환경설정의 지역이 대전이면 True. 지역이 아직 없으면 대전(기본값)으로 본다."""
    try:
        url = (K.cfg() or {}).get("neis_url") or ""
    except Exception:
        url = ""
    return (not url) or "//dje." in url


def round_rect(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


# ── 시스템 트레이 아이콘 (순수 윈도우 API — 추가 설치 없음) ──
import ctypes
import queue
from ctypes import wintypes as _wt

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_shell32 = ctypes.WinDLL("shell32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_LRESULT = ctypes.c_ssize_t
_WNDPROC = ctypes.WINFUNCTYPE(_LRESULT, _wt.HWND, _wt.UINT, _wt.WPARAM, _wt.LPARAM)


class _WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", _wt.UINT), ("lpfnWndProc", _WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", _wt.HINSTANCE), ("hIcon", _wt.HICON), ("hCursor", _wt.HANDLE), ("hbrBackground", _wt.HBRUSH),
                ("lpszMenuName", _wt.LPCWSTR), ("lpszClassName", _wt.LPCWSTR)]


class _NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", _wt.DWORD), ("hWnd", _wt.HWND), ("uID", _wt.UINT), ("uFlags", _wt.UINT), ("uCallbackMessage", _wt.UINT),
                ("hIcon", _wt.HICON), ("szTip", ctypes.c_wchar * 128), ("dwState", _wt.DWORD), ("dwStateMask", _wt.DWORD),
                ("szInfo", ctypes.c_wchar * 256), ("uVersion", _wt.UINT), ("szInfoTitle", ctypes.c_wchar * 64),
                ("dwInfoFlags", _wt.DWORD), ("guidItem", ctypes.c_ubyte * 16), ("hBalloonIcon", _wt.HICON)]


_user32.DefWindowProcW.argtypes = [_wt.HWND, _wt.UINT, _wt.WPARAM, _wt.LPARAM]
_user32.DefWindowProcW.restype = _LRESULT
_user32.CreateWindowExW.argtypes = [_wt.DWORD, _wt.LPCWSTR, _wt.LPCWSTR, _wt.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, _wt.HINSTANCE, ctypes.c_void_p]
_user32.CreateWindowExW.restype = _wt.HWND
_user32.RegisterClassW.argtypes = [ctypes.POINTER(_WNDCLASSW)]
_user32.GetMessageW.argtypes = [ctypes.POINTER(_wt.MSG), _wt.HWND, _wt.UINT, _wt.UINT]
_user32.CreatePopupMenu.restype = ctypes.c_void_p
_user32.AppendMenuW.argtypes = [ctypes.c_void_p, _wt.UINT, ctypes.c_size_t, _wt.LPCWSTR]
_user32.TrackPopupMenu.argtypes = [ctypes.c_void_p, _wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, _wt.HWND, ctypes.c_void_p]
_user32.DestroyMenu.argtypes = [ctypes.c_void_p]
_user32.LoadImageW.argtypes = [_wt.HINSTANCE, _wt.LPCWSTR, _wt.UINT, ctypes.c_int, ctypes.c_int, _wt.UINT]
_user32.LoadImageW.restype = _wt.HANDLE
_user32.PostMessageW.argtypes = [_wt.HWND, _wt.UINT, _wt.WPARAM, _wt.LPARAM]
_user32.SetForegroundWindow.argtypes = [_wt.HWND]
_kernel32.GetModuleHandleW.restype = _wt.HINSTANCE
_shell32.Shell_NotifyIconW.argtypes = [_wt.DWORD, ctypes.POINTER(_NOTIFYICONDATAW)]


class Tray:
    """시스템 트레이(작업표시줄 오른쪽 아래) 아이콘. 왼쪽 클릭=열기, 오른쪽 클릭=메뉴. 눌림은 queue 로 Tk 쪽에 넘긴다."""
    CB = 0x8000 + 1          # WM_APP+1
    UID = 1

    def __init__(self, ico_path, tip, get_auto):
        self.q = queue.Queue()
        self.tip = tip
        self.get_auto = get_auto       # 자동 실행이 켜져 있는지 (캐시된 값 — 다른 스레드에서 Tk 를 건드리지 않는다)
        self.added = False
        self.hwnd = None
        self.hicon = _user32.LoadImageW(None, str(ico_path), 1, 16, 16, 0x10) if Path(ico_path).exists() else None
        if not self.hicon:
            self.hicon = _user32.LoadImageW(None, "#32512", 1, 16, 16, 0x8000) or None   # 기본 아이콘
        self.taskbar_created = _user32.RegisterWindowMessageW("TaskbarCreated")
        self._proc = _WNDPROC(self._wndproc)       # 파이썬이 지우지 못하게 붙들어 둔다
        ready = threading.Event()
        threading.Thread(target=self._loop, args=(ready,), daemon=True).start()
        ready.wait(3)

    def _loop(self, ready):
        wc = _WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = _kernel32.GetModuleHandleW(None)
        wc.lpszClassName = "UpmuWidgetTray"
        _user32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = _user32.CreateWindowExW(0, "UpmuWidgetTray", "UpmuWidgetTray", 0, 0, 0, 0, 0,
                                            ctypes.c_void_p(-3), None, wc.hInstance, None)   # -3 = 메시지 전용 창
        ready.set()
        msg = _wt.MSG()
        while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            _user32.TranslateMessage(ctypes.byref(msg))
            _user32.DispatchMessageW(ctypes.byref(msg))

    def _data(self):
        nid = _NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = self.UID
        nid.uFlags = 0x1 | 0x2 | 0x4          # MESSAGE | ICON | TIP
        nid.uCallbackMessage = self.CB
        nid.hIcon = self.hicon
        nid.szTip = self.tip[:120]
        return nid

    def add(self):
        if self.hwnd and not self.added:
            self.added = bool(_shell32.Shell_NotifyIconW(0, ctypes.byref(self._data())))   # NIM_ADD
        return self.added

    def balloon(self, title, text, warn=False):
        """트레이 풍선 알림(윈도우 알림). 아이콘이 없으면 잠깐 달고 True 를 돌려준다(→ 부른 쪽이 나중에 떼어 준다)."""
        if not self.hwnd:
            return False
        temp = not self.added
        if temp and not self.add():
            return False
        nid = self._data()
        nid.uFlags |= 0x10                                  # NIF_INFO
        nid.szInfoTitle = title[:60]
        nid.szInfo = text[:250]
        nid.dwInfoFlags = 0x2 if warn else 0x1              # NIIF_WARNING / NIIF_INFO
        _shell32.Shell_NotifyIconW(1, ctypes.byref(nid))    # NIM_MODIFY
        return temp

    def remove(self):
        if self.hwnd and self.added:
            _shell32.Shell_NotifyIconW(2, ctypes.byref(self._data()))                     # NIM_DELETE
            self.added = False

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == self.CB:
                ev = lparam & 0xFFFF
                if ev in (0x202, 0x203, 0x405):   # 왼쪽 단추 뗌 / 더블클릭 / 알림 풍선을 누름 → 열기
                    self.q.put("show")
                elif ev == 0x205:                 # 오른쪽 단추 뗌 → 메뉴
                    self._menu(hwnd)
                return 0
            if msg == self.taskbar_created and self.added:     # 탐색기가 다시 떠도 아이콘을 되살린다
                self.added = False
                self.add()
                return 0
        except Exception:
            pass
        return _user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _menu(self, hwnd):
        m = _user32.CreatePopupMenu()
        _user32.AppendMenuW(m, 0, 1, "열기")
        _user32.AppendMenuW(m, 0x8 if self.get_auto() else 0, 2, "윈도우 시작할 때 자동 실행")   # 0x8 = 체크
        _user32.AppendMenuW(m, 0x800, 0, None)                                                   # 구분선
        _user32.AppendMenuW(m, 0, 3, "위젯 완전 종료")
        pt = _wt.POINT()
        _user32.GetCursorPos(ctypes.byref(pt))
        _user32.SetForegroundWindow(hwnd)
        cmd = _user32.TrackPopupMenu(m, 0x100 | 0x80, pt.x, pt.y, 0, hwnd, None)    # RETURNCMD | NONOTIFY
        _user32.PostMessageW(hwnd, 0, 0, 0)
        _user32.DestroyMenu(m)
        if cmd:
            self.q.put({1: "show", 2: "auto", 3: "quit"}.get(cmd))


# ── 플립 시계 카드 (Pillow 가 있을 때만 — 없으면 그냥 숫자가 바뀐다) ──
def clock_archive():
    # 배율이 정확히 일치할 때만 사용. 파일을 열어 두면 Windows에서 업데이트 교체가 막힌다.
    if LITE or not _ok or os.environ.get("WW_RENDER_CLOCK") or abs(SC * 100 - round(SC * 100)) > 1e-6:
        return None
    try:
        import io
        path = HERE0 / ("clock-%d.dat" % round(SC * 100))
        return zipfile.ZipFile(io.BytesIO(path.read_bytes()))
    except Exception:
        return None


_CLOCK = clock_archive()


def load_pillow():
    global Image, ImageDraw, ImageFont, ImageTk, _FLIP_FONT, _FLIP_FONTS
    from PIL import Image, ImageDraw, ImageFont, ImageTk
    _FLIP_FONT = str(_PL["b"]) if _ok else r"C:\Windows\Fonts\malgunbd.ttf"
    ImageFont.truetype(_FLIP_FONT, 10)
    _FLIP_FONTS = {}


def _flip_font(size):
    """카드 글꼴 — 크기마다 한 번만 읽는다 (글꼴 파일이 약 680KB)."""
    f = _FLIP_FONTS.get(size)
    if f is None:
        f = _FLIP_FONTS[size] = ImageFont.truetype(_FLIP_FONT, size)
    return f


try:
    if not LITE and _CLOCK is None:
        load_pillow()
    HAVE_FLIP = not LITE
except Exception:
    HAVE_FLIP = False


class FlipCard:
    """숫자 카드. 값이 바뀌면 윗조각이 접혀 내려오고 아랫조각이 펼쳐지는 모양으로 넘어간다."""
    W, H, SS = px(46), px(32), 4
    TOP, BOTTOM, LINE = "#faf8f4", "#efece5", "#d6d1c6"
    FRAMES = 6
    DELAY = 32

    def __init__(self, canvas, cx, cy, bg, color, top=None, bottom=None, line=None, w=None, font_px=21):
        self.c, self.bg, self.color = canvas, bg, color
        if w:
            self.W = w
        self.font_px = font_px
        self.top, self.bottom, self.line = top or self.TOP, bottom or self.BOTTOM, line or self.LINE
        self.cache = {}
        self.cur = None
        self.busy = False
        self.photo = None
        self.item = canvas.create_image(cx, cy, image="")

    def _full(self, text):
        im = self.cache.get(text)
        if im is not None:
            return im
        W, H, S = self.W * self.SS, self.H * self.SS, self.SS
        base = Image.new("RGB", (W, H), self.top)
        ImageDraw.Draw(base).rectangle((0, H // 2, W, H), fill=self.bottom)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), radius=px(7) * S, fill=255)
        card = Image.new("RGB", (W, H), self.bg)
        card.paste(base, (0, 0), mask)
        d = ImageDraw.Draw(card)
        d.text((W // 2, H // 2), text, font=_flip_font(px(self.font_px) * S), fill=self.color, anchor="mm")
        d.line((0, H // 2, W, H // 2), fill=self.line, width=max(2, S // 2))
        im = card.resize((self.W, self.H), Image.LANCZOS)
        self.cache[text] = im
        return im

    def _show(self, im):
        # 그림 한 장을 만들어 두고 내용만 덮어쓴다 — 장마다 새 PhotoImage 를 만들어 붙이면 넘김 한 번에 CPU 를 약 5배 쓴다 (2026-11-24 실측)
        if self.photo is None or (self.photo.width(), self.photo.height()) != im.size:
            self.photo = ImageTk.PhotoImage(im)
            self.c.itemconfigure(self.item, image=self.photo)
        else:
            self.photo.paste(im)

    def set(self, text):
        self.cur = text
        self._show(self._full(text))

    def flip(self, text):
        if text == self.cur:
            return
        if self.cur is None or self.busy:
            return self.set(text)
        frames = self._frames(text)
        self.cur = text
        self.busy = True

        def run(i=0):
            try:
                self._show(frames[i])
            except Exception:
                self.busy = False
                return
            if i + 1 < len(frames):
                self.c.after(self.DELAY, run, i + 1)
            else:
                self.busy = False
        run()

    def _frames(self, text):
        old, new = self._full(self.cur), self._full(text)
        half = self.H // 2
        frames = []
        for step, s in enumerate((0.66, 0.33, 0.0, 0.33, 0.66, 1.0)):
            if step == 5:
                frames.append(new)
                continue
            im = Image.new("RGB", (self.W, self.H), self.bg)
            im.paste(new.crop((0, 0, self.W, half)), (0, 0))
            im.paste(old.crop((0, half, self.W, self.H)), (0, half))
            if 0 < s < 1 and step < 3:                      # 윗조각이 접힌다 (힌지는 가운데 줄)
                part = old.crop((0, 0, self.W, half)).resize((self.W, max(1, round(half * s))), Image.BILINEAR)
                im.paste(part, (0, half - part.height))
            elif 0 < s < 1:                                 # 아랫조각이 펼쳐진다
                part = new.crop((0, half, self.W, self.H)).resize((self.W, max(1, round(half * s))), Image.BILINEAR)
                im.paste(part, (0, half))
            frames.append(im)

        return frames


class PackedCard(FlipCard):
    """기존 그림과 접힌 조각을 읽어 같은 6장으로 조립한다. 직전 숫자만 보관."""
    def _pieces(self, text):
        if text in self.cache:
            return self.cache[text]
        data = _CLOCK.read(self.kind + text)
        half = self.H // 2
        stride = self.W * 3
        a, b = (max(1, round(half * ratio)) * stride for ratio in (0.66, 0.33))
        end = self.H * stride
        if len(data) != end + 2 * (a + b):
            raise ValueError("잘못된 시계 조각")
        if getattr(self, "table", None):
            data = themes.recolor(data, self.table)
        pieces = (data[:end], data[end:end+a], data[end+a:end+a+b],
                  data[end+a+b:end+2*a+b], data[-b:])
        self.cache = {text: pieces}
        return pieces

    def _full(self, text):
        return self._pieces(text)[0]

    def _frames(self, text):
        old, top1, top2, _, _ = self._pieces(self.cur)
        new, _, _, bottom1, bottom2 = self._pieces(text)
        mid = self.W * 3 * (self.H // 2)
        top, bottom = new[:mid], old[mid:]
        return [top[:-len(top1)] + top1 + bottom, top[:-len(top2)] + top2 + bottom,
                top + bottom, top + bottom2 + bottom[len(bottom2):],
                top + bottom1 + bottom[len(bottom1):], new]

    def _show(self, im):
        if self.photo is None:
            self.photo = tk.PhotoImage(width=self.W, height=self.H)
            self.c.itemconfigure(self.item, image=self.photo)
        self.photo.configure(data=b"P6 %d %d 255\n" % (self.W, self.H) + im, format="PPM")

    def flip(self, text):
        try:
            super().flip(text)
        except (KeyError, ValueError, OSError, RuntimeError, zipfile.BadZipFile, zlib.error):
            # 자료가 불완전하면 원래 렌더러로 전환
            load_pillow()
            self.cache.clear()
            self.photo = None
            self.__class__ = FlipCard
            self.set(text)


def count_font(value):
    if not CUSTOM:
        return {}
    return {"font": fit_font(str(value), TILE-px(8), size=21, smallest=8)}


def make_clock_card(c, key, theme=THEME):
    wide, second = key == "md", key == "ss"
    style = themes.THEMES[theme]
    renderer = PackedCard if _CLOCK else FlipCard
    card = renderer(c, TILE // 2, px(24), style.hover if second else style.tile,
                    style.accent if second else style.ink,
                    top="#e3f0ea" if second else None, bottom="#d4e9e2" if second else None,
                    line="#a9cdbf" if second else None,
                    w=px(54) if wide else None, font_px=15 if wide else 21)
    if theme != "classic":
        if theme == "dark":
            card.color = style.accent
        elif second and theme == "toss":
            card.color = "#ffffff"
        card.top = style.seconds if second else style.clock
        card.bottom = themes.mix(card.top, "#000000", .09 if theme == "dark" else .045)
        card.line = themes.mix(card.top, card.color, .24)
        if _CLOCK:
            card.table = themes.clock_table(card.color, card.top, card.bottom, card.line, card.bg, second)
    card.kind = "d" if wide else "s" if key == "ss" else "n"
    return card


def load_part(name, cls):
    """같은 폴더의 메서드 묶음 파일(settings_ui.py · picker_ui.py)을 이 파일의 이름들과 함께 읽어 cls 이름의 클래스를 돌려준다.
    못 읽으면 빈 클래스 — 위젯은 그 기능만 빼고 뜬다 (기록에 남긴다)."""
    try:
        path = HERE0 / name
        ns = globals()
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), ns)
        return ns[cls]
    except Exception as e:
        K.log_line("업무위젯 %s 를 읽지 못함 %r" % (name, e))
        return type(cls, (), {})


def lazy_part(name, cls, methods):
    """Tk에 등록한 콜백은 유지하고, 처음 호출할 때만 창 코드를 읽는다."""
    loaded = None

    def wrapper(method):
        def invoke(self, *args, **kwargs):
            nonlocal loaded
            if loaded is None:
                loaded = load_part(name, cls)
            return getattr(loaded, method)(self, *args, **kwargs)
        return invoke

    def preload():
        nonlocal loaded
        if loaded is None:
            loaded = load_part(name, cls)

    body = {m: wrapper(m) for m in methods.split()}
    body["_preload"] = staticmethod(preload)
    return type(cls, (), body)


SettingsMixin = lazy_part("settings_ui.py", "SettingsMixin",
                          "show_options settings_note open_settings toggle_arrange on_tile_reset "
                          "close_settings quit_from_menu_settings apply_restart build_setup_tab")
PickerMixin = lazy_part("picker_ui.py", "PickerMixin", "open_picker")
LAZY_PRELOAD = (SettingsMixin._preload, PickerMixin._preload)   # 파일을 읽으면 같은 이름이 덮어써지므로 미리 잡아 둔다
TileOrderMixin = load_part("tile_order.py", "TileOrderMixin")


BackupMixin = load_part("backup_ui.py", "BackupMixin")
TodayMixin = load_part("today_ui.py", "TodayMixin")
ConnectMixin = load_part("connect_ui.py", "ConnectMixin")
WhatsNewMixin = load_part("whatsnew_ui.py", "WhatsNewMixin")


class Widget(SettingsMixin, PickerMixin, TileOrderMixin, BackupMixin, TodayMixin, ConnectMixin, WhatsNewMixin):
    def __init__(self):
        self.fresh_install = not K.STATE.exists()     # 처음 설치 — 새 소식 창을 띄우지 않는다
        st = K.load_state()
        self.root = tk.Tk()
        if MEMO:
            MEMO.ime_bind(self.root)                       # 신청 창 등 모든 글칸 — 입력 중인 한글이 크게 뜨지 않게
        self.root.title("업무 위젯")
        self.root.overrideredirect(True)
        self.notify_on = bool(st.get("notify_sanctn", True))      # 결재대기가 새로 오면 윈도우 알림
        self.glow_on = bool(st.get("glow_sanctn", True))          # 결재대기가 있으면 칸이 은은하게 숨 쉬듯 반짝인다
        self.dje_auto = bool(st.get("dje_autostart", False))      # 위젯을 켤 때 DJE 메신저에 자동 로그인 (기본 꺼짐)
        self.sanctn_last = st.get("sanctn_last")                  # 마지막으로 읽은 [결재대기, 긴급] — 껐다 켜도 같은 건으로 또 알리지 않게
        self.pinned = bool(st.get("pinned", True))              # 📍 항상 위 — 껐으면 다음에도 꺼진 채로
        self.root.attributes("-topmost", self.pinned)
        self.root.configure(bg=KEY)
        self.root.attributes("-transparentcolor", KEY)
        self.opacity = min(1.0, max(0.3, float(st.get("opacity", 1.0))))
        self.root.attributes("-alpha", self.opacity)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x, y = K.fit_on_screen(int(st.get("x", sw - SIZE_W - 40)), int(st.get("y", 40)), SIZE_W, SIZE_H)
        self.root.geometry("%dx%d+%d+%d" % (SIZE_W, SIZE_H, x, y))
        self.bgc = tk.Canvas(self.root, width=SIZE_W, height=SIZE_H, bg=KEY, highlightthickness=0)
        self.bgc.place(x=0, y=0)
        themes.panel(self.bgc, SIZE_W, SIZE_H, THEME, px, round_rect)
        tk.Misc.lower(self.bgc)
        self.busy = None
        self.dje_busy = False                 # DJE 메신저 로그인 중 (크롬을 안 쓰므로 self.busy 와 따로 센다)
        self.lock = threading.Lock()
        self.dragging = False
        self.ticks = 0
        self.cal = None                       # 제목 줄 아래 달력 (CalStrip) — 만들지 못하면 None
        self.cal_lift = 0                     # 달력 때문에 화면 아래에서 위젯을 올린 만큼 (줄면 제자리로)
        self.root.report_callback_exception = lambda *a: K.log_line("ERROR  " + " ".join(str(v) for v in a[:2]))
        k = K._kernel32()
        self.ev_show = k.CreateEventW(None, False, False, K.SHOW_EVENT)      # 바로가기를 또 누르면 «앞으로 나와»
        self.ev_ack = k.CreateEventW(None, False, False, K.ACK_EVENT)

        # 위쪽 줄: 📍(항상 위) ⚙(환경설정) –(트레이로 내리기) ✕(작은 단추로 접기)
        bar = tk.Frame(self.root, bg=PANEL)
        bar.pack(fill="x", padx=PAD - px(4), pady=(px(8), 0))
        self.title_lb = tk.Label(bar, text="업무위젯  ✿" if THEME == "paper" else "업무위젯", bg=PANEL, fg=WHITE if CUSTOM else "#6b6b6b", font=F(9, True))
        sheet = themes.CardSheet(tk, bar, HERE0, THEME, TILE)
        sheet.title(self.title_lb)
        self.title_lb.pack(side="left", padx=(px(10), 0))
        if THEME == "paper" and sheet.sheet:
            tape = tk.Label(bar, bg=PANEL, bd=0, padx=0, pady=0)
            tape.pattern = sheet.part(8, 100, 15)
            tape.configure(image=tape.pattern)
            tape.place(relx=.5, rely=.5, anchor="center")
            self.bind_drag(tape)
        self.tip = None                       # 제목에 마우스를 올리면 만든 사람이 작게 뜬다
        self.title_lb.bind("<Enter>", lambda e: self.show_tip(), add="+")
        self.title_lb.bind("<Leave>", lambda e: self.hide_tip(), add="+")
        for text, cmd, tip in (("✕", self.fold, "작은 단추로 접기 (단추를 누르면 다시 펼쳐져요)"),
                               ("–", self.minimize, "시스템 트레이로 내리기 (완전 종료: 톱니바퀴 → 위젯 완전 종료)"),
                               ("⚙", self.show_options, "환경설정"),
                               ("📍", self.toggle_pin, "항상 위 켜기/끄기")):
            b = tk.Label(bar, text=text, bg=PANEL, fg=STYLE.muted, font=F(10), cursor="hand2", padx=px(5))
            b.pack(side="right")
            b.bind("<Button-1>", lambda e, c=cmd: c())
            if text == "📍":
                self.pin_label = b
            if text == "⚙":
                self.gear = b
        self.pin_label.configure(fg=STYLE.muted if self.pinned else "#b5b0a5")
        self.bar = bar
        grid = tk.Frame(self.root, bg=PANEL)
        grid.pack(padx=PAD, pady=(px(2), 0))
        self.grid = grid
        self.tiles = []
        self.clock = {}
        self.cards = {}
        # 윗줄: 날짜 요일 시 분 초 + 기관접수대기 — 시계 카드는 따로 된 줄(clock_row, 앞 5칸)에 둬서 끈 카드는 빠지고 남은 카드끼리 붙는다.
        # 기관접수대기 칸은 맨 오른쪽(6번째) 자리에 고정 — 아랫줄 결재대기 칸 바로 위 (업무전용 칸을 끄면 예전처럼 아랫줄 끝)
        self.clock_row = tk.Frame(grid, bg=PANEL)
        self.clock_row.grid(row=0, column=0, columnspan=5 if MINE_ON else 6)
        self.bind_drag(self.clock_row)
        self.clock_on = clock_saved_on(st.get("clock_cards"))
        self.clock_vars = {}
        for i, key in enumerate(CLOCK_KEYS):
            c = self.make_tile(self.clock_row, 0, i)
            label = CLOCK_LABEL[key]
            if CUSTOM and key != "ss":
                sheet.tile(c)
            if THEME == "paper":
                round_rect(c, px(13), px(41), TILE-px(13), px(54), px(8),
                           fill="#e4ebca" if i%2 == 0 else "#fce0c5", outline="")
            c.create_text(TILE // 2, px(47), text=label, fill=themes.label_color(THEME, key), font=F(8 if CUSTOM else 7, True))
            if key == "ss":
                c.itemconfigure("edge", fill=SECOND_BG, outline=SECOND_EDGE)
            wide = key == "md"                   # «11/21» 다섯 글자 — 카드를 넓히고 글자를 줄인다
            if HAVE_FLIP:
                num = None
                self.cards[key] = make_clock_card(c, key)
            sheet.clock_face(c, key, px, round_rect, HAVE_FLIP)
            if not HAVE_FLIP:
                num = c.create_text(TILE // 2, px(24 if CUSTOM else 26), text="--",
                                    fill=themes.digit_color(THEME, key),
                                    font=F(13 if wide else 18, True))
            if key in ("md", "dd", "mo") and hasattr(self, "open_today"):
                c.bind("<Enter>", lambda e: self.show_tip(e.widget, "클릭해서 오늘 할 일 보기"), add="+")
                c.bind("<Leave>", lambda e: self.hide_tip(), add="+")
            self.clock[key] = (c, num)
            self.clock_vars[key] = tk.BooleanVar(value=self.clock_on[key])
        # 아랫줄: 단추 4 + 업무전용 ▾ + 결재대기 칸 (투명도는 ⚙ 메뉴)
        self.slot_tiles = {}         # 자리를 바꿀 수 있는 단추 카드들 (이름 → 칸)
        self.arranging = False       # 카드 자리 바꾸는 중 (tile_order.py)
        self.sub_tiles = {}          # 펼침 단추(나이스 ▾ · 에듀파인 ▾ · 업무전용 ▾)의 칸
        self.sub_open = None         # 지금 펼친 단추 (없으면 None)
        self.sub_frame = None
        self.sub_extra = 0           # 펼쳐서 늘어난 높이
        self.sub_up = False          # 위로 펼쳤나 (그만큼 위젯을 위로 올렸다)
        self.base_h = SIZE_H
        self.submenus = sub_load(st)
        added = st.get("fill_added") if isinstance(st.get("fill_added"), list) else (["bokmu"] if st.get("bokmu_added") else [])
        if len(added) < len(FILL_CELLS):         # v0.11: 펼침 칸을 이미 저장해 둔 선생님에게도 «복무·출장·초과근무 신청» 칸을 한 번씩 넣어 준다
            nl = self.submenus.setdefault("neis", [])
            for job, name, text in FILL_CELLS:
                if job in added:
                    continue
                added.append(job)
                if any(x.get("job") == job for x in nl) or len(nl) >= SUB_MAX:
                    continue
                nl.append({"name": name, "text": text, "job": job})     # 선생님이 둔 «화면 열기» 칸들 뒤에 모아 붙인다
            try:
                K.save_state(submenus=self.submenus, fill_added=added)
            except Exception as e:                          # 저장을 못 해도 위젯은 떠야 한다 (다음에 켤 때 다시 넣는다)
                K.log_line("업무위젯 펼침 칸 저장 오류 %s" % type(e).__name__)
        self.sub_idle = 0
        self.picker = None
        buttons = BUTTONS if is_daejeon() else [b if b[0] != "dje" else BUTTON_NOT_DJE for b in BUTTONS]
        if MINE_ON:
            buttons = buttons + [BUTTON_MINE]
        if CUSTOM:
            buttons = [(k, icon, label.partition(". ")[2] or label) for k, icon, label in buttons]
        lab_font = min((fit_font(b[2], TILE - px(8)) for b in buttons), key=lambda f: f[1])   # 다섯 칸 모두 같은 크기로
        for i, (kind, icon, label) in enumerate(buttons):
            c = self.make_tile(grid, 2, i, hand=True)
            self.slot_tiles[kind] = c
            acc, badge, tint = ACCENT[kind]
            if not sheet.tile(c, kind):
                c.create_oval(TILE // 2 - px(14), px(7), TILE // 2 + px(14), px(35), fill=badge, outline="")
                c.create_text(TILE // 2, px(21), text=icon, fill=acc, font=("Segoe UI Emoji", FS(14)))
                c.create_text(TILE // 2, px(46), text=label, fill=WHITE, font=lab_font, anchor="center")
            elif CUSTOM:
                # The live outline stays above the artwork for hover and drag feedback.
                c.itemconfigure("edge", fill="", outline="")
                c.tag_raise("edge")
            if kind in SUBMENUS:                  # 펼침 단추 표시: 오른쪽 위 작은 화살표 (펼치면 위로 뒤집힌다)
                c.create_polygon(self.chev_pts(False), fill=themes.arrow(THEME, acc), outline="", tags="chev")
                c.bind("<Button-1>", lambda e, k=kind: self.toggle_sub(k))
                self.sub_tiles[kind] = c
            else:
                c.bind("<Button-1>", lambda e, k=kind: self.click(k))
            c.bind("<Enter>", lambda e, w=c, a=acc, tt=tint: themes.button_edge(w, a, tt))
            c.bind("<Leave>", lambda e, w=c, k=kind: self.sub_open != k and themes.button_edge(w, EDGE, TILE_BG, False))
        sc = self.make_tile(grid, 2, 5 if MINE_ON else 4, hand=True)
        self.sanctn_cv = sc
        themes.count_surface(sc, sheet, px, TILE, round_rect)
        self.slot_tiles["sanctn"] = sc
        self.sanctn_num = sc.create_text(TILE // 2, px(21 if CUSTOM else 17), text="--", fill=GREEN if CUSTOM else "#a8a49b", font=F(21 if CUSTOM else 17, True))
        self.sanctn_lab = sc.create_text(TILE // 2, px(47 if CUSTOM else 44), text="결재대기" if CUSTOM else "에듀파인\n결재대기", fill=WHITE, font=F(8, True), justify="center")
        sc.bind("<Button-1>", lambda e: self.click("sanctn"))                 # 눌러서 결재대기함 열기
        sc.bind("<Button-3>", lambda e: ((self.refresh_counts_now() if LITE else self.refresh_sanctn(manual=True)), "break")[1])   # 오른쪽 클릭 = 숫자만 새로고침 (가벼운 모드: 기관접수도 같이)
        self.sanctn_look = (TILE_BG, EDGE, 1, False)           # (바탕, 테두리, 테두리 굵기, 알림 중?) — 결재대기가 있으면 눈에 띄게 바뀐다
        self.sanctn_hover = False
        self.glow_id = None          # 반짝임 타이머 (after id)
        self.glow_t0 = 0.0
        sc.bind("<Enter>", lambda e: self.paint_sanctn(hover=True))
        sc.bind("<Leave>", lambda e: self.paint_sanctn())
        self.sanctn_busy = False
        # 기관접수대기 칸 — 숫자는 30분마다 읽고(check_jeopsu.py), 누르면 그 화면을 연다(open_jeopsu.py)
        jc = self.make_tile(grid, *((0, 5) if MINE_ON else (2, 5)), hand=True)
        self.jeopsu_cv = jc
        themes.count_surface(jc, sheet, px, TILE, round_rect)
        self.slot_tiles["jeopsu"] = jc
        self.jeopsu_num = jc.create_text(TILE // 2, px(21 if CUSTOM else 17), text="--", fill=GREEN if CUSTOM else "#a8a49b", font=F(21 if CUSTOM else 17, True))
        self.jeopsu_lab = jc.create_text(TILE // 2, px(47 if CUSTOM else 44), text="기관접수" if CUSTOM else "교데통\n기관접수", fill=WHITE, font=F(8, True), justify="center")
        self.jeopsu_wait, self.jeopsu_mine, self.jeopsu_due = None, 0, None      # 기관접수대기 건수 · 내 접수(내담당) 건수 · 내담당 중 가장 이른 종료일시
        jc.bind("<Button-1>", lambda e: self.click("jeopsu"))
        jc.bind("<Button-3>", lambda e: (self.refresh_counts_now(), "break")[1])   # 오른쪽 클릭 = 결재대기·기관접수 숫자 새로고침
        jc.bind("<Enter>", lambda e: themes.button_edge(jc, GREEN if CUSTOM else "#2b5148", STYLE.hover))
        jc.bind("<Leave>", lambda e: themes.button_edge(jc, EDGE, TILE_BG, False))
        self.jeopsu_busy = False
        self.count_times = {}
        self.count_errors = {}
        for card, key in ((sc, "sanctn"), (jc, "jeopsu")):
            card.bind("<Enter>", lambda e, k=key: self.show_tip(e.widget, self.count_info(k)), add="+")
            card.bind("<Leave>", lambda e: self.hide_tip(), add="+")
        self.opa_var = tk.IntVar(value=int(round(self.opacity * 10) * 10))
        # 단추 카드 보이기·끄기 (⚙ → 화면) — 끈 카드는 빠지고 남은 카드끼리 붙는다. 저장: tiles_hidden (끈 카드 이름 목록)
        self.tile_label = {b[0]: b[2] for b in buttons}
        self.tile_label["sanctn"] = "결재대기"
        self.tile_label["jeopsu"] = "기관접수"
        hid = st.get("tiles_hidden") if isinstance(st.get("tiles_hidden"), list) else []
        self.tile_vars = {k: tk.BooleanVar(value=k not in hid) for k in self.slot_tiles}

        self.status = tk.Label(self.root, text="", bg=PANEL, fg=panel_ink("#c82014"), font=F(8), anchor="w")
        if CUSTOM:
            self.status.configure(bd=0, pady=0)
        self.status.pack(fill="x", padx=PAD + px(2), pady=(px(2 if CUSTOM else 6), 0))
        self.tile_order_init(st)                  # 카드를 끌어 바꾼 자리 되살리기 (v0.19)
        self.build_memo(st)
        self.build_cal(st)
        for w in (self.root, self.bgc, bar, self.title_lb, grid, self.status):
            self.bind_drag(w)

        try:                                  # 단추를 마지막으로 끌어 둔 자리 (없으면 None → 접을 때 위젯 오른쪽 위 모서리)
            self.bub_pos = (int(st["bub_x"]), int(st["bub_y"])) if "bub_x" in st and "bub_y" in st else None
        except (TypeError, ValueError):
            self.bub_pos = None
        self.mini = None
        self.folded = False                   # 자동 접기로 작은 단추(self.bubble)가 된 동안 True — 트레이(self.mini)와는 따로
        try:
            self.fold_after = max(0.0, float(st.get("fold_after", 0) or 0))      # 분 (0 = 끔)
        except (TypeError, ValueError):
            self.fold_after = 0.0
        self.last_active = time.monotonic()   # 마지막으로 위젯을 쓴(마우스를 올린·누른) 때
        self.menu_open = False
        self.bubble = None
        self.bdrag = None
        self.fade_ids = {}
        self.sanctn_badge = None              # 마지막으로 읽은 (결재대기, 긴급) — 접힌 단추에 숫자로 보인다
        self.auto_var = tk.BooleanVar(value=self.autostart_on())
        self.auto_cache = self.auto_var.get()
        self.tray = Tray(HERE0 / "업무위젯.ico", "업무위젯 (누르면 열려요)", lambda: self.auto_cache)
        # 설정은 ⚙ 로 여는 «설정 창»(탭)에서 한다 — 여기서는 설정 창이 쓰는 값(변수)만 만들고, 오른쪽 클릭 메뉴는 설정 열기·종료만 둔다
        self.size_var = tk.IntVar(value=UI_PCT)
        self.fold_var = tk.IntVar(value=int(self.fold_after) if self.fold_after in FOLD_CHOICES else -1)
        self.fold_custom_btn = None
        self.mine_var = tk.BooleanVar(value=MINE_ON)
        self.lite_var = tk.BooleanVar(value=LITE)
        self.settings_win = None
        self.browser_var = tk.StringVar(value=browser_now())   # 위젯이 띄우는 창: 크롬 / 엣지
        self.notify_var = tk.BooleanVar(value=self.notify_on)
        self.glow_var = tk.BooleanVar(value=self.glow_on)
        if is_daejeon():                      # DJE 메신저는 대전교육청용 — 지역이 대전일 때만 설정에 보인다
            self.dje_auto_var = tk.BooleanVar(value=self.dje_auto)
        self.m = tk.Menu(self.root, tearoff=0, font=F(10))
        if hasattr(self, "open_today"):
            self.m.add_command(label="오늘 할 일", command=self.open_today)
        self.m.add_command(label="설정 열기", command=self.open_settings)
        self.m.add_separator()
        self.m.add_command(label="위젯 완전 종료", command=self.quit_from_menu)
        self.upd_busy = False
        self.upd_start_pending = True                     # 켤 때 한 번 확인 (성공하면 got_update 에서 내린다)
        self.root.bind("<Button-3>", lambda e: self.popup(e.x_root, e.y_root))
        self.apply_clock(save=False)

    # ── 메모 줄 (메모마다 칩 → 누르면 포스트잇 창 · 메모장/체크리스트 · 알림 시각) — postit.py ──
    def build_memo(self, st):
        self.memo_var = tk.BooleanVar(value=bool(st.get("memo_on", False)))
        self.memo_strip = None
        if MEMO is None:
            return
        has_list = isinstance(st.get("memos"), list)
        memos = st.get("memos") if has_list else []
        legacy = str(st.get("memo") or "").strip()                    # 예전 한 줄 메모 (이전 버전)
        if legacy and not has_list:                                   # 메모 목록을 한 번도 저장한 적 없을 때만 첫 포스트잇으로 옮긴다
            memos = [MEMO.new_memo(text=legacy)]
        if legacy:                                                    # 옮겼든 이미 지웠든, 예전 칸은 비운다 (안 그러면 지운 메모가 켤 때마다 되살아난다)
            try:
                K.save_state(memos=memos, memo="")
            except Exception as e:
                K.log_line("업무위젯 예전 메모 정리 오류 %s" % type(e).__name__)     # %r 은 메모 글까지 기록에 남긴다
        self.memo_strip = MEMO.MemoStrip(self.root, PANEL, px, F, memos, save=self.save_memos,
                                         notify=lambda t, x: self.show_notice(t, x), topmost=lambda: self.pinned)
        self.memo_strip.update_idletasks()                            # 높이를 미리 재 둔다 (위젯 높이 계산용)
        self.memo_h = self.memo_strip.winfo_reqheight()
        self.apply_memo(save=False)
        if self.memo_var.get():
            self.root.after(800, self.memo_strip.reopen)              # 열어 둔 채로 끈 포스트잇은 다시 연다

    def save_memos(self, ms):
        """메모를 위젯 상태 파일에 저장 (이 PC에만). 실패하면 오류 종류를 기록에 남긴다 — 조용히 넘기면 메모가 사라진 줄 모른다."""
        try:
            K.save_state(memos=ms, memo="")
        except Exception as e:
            K.log_line("업무위젯 메모 저장 오류 %s" % type(e).__name__)           # %r 은 메모 글까지 기록에 남긴다
            raise
        if getattr(self, "cal", None) is not None:        # 메모 알림 날짜가 바뀌었을 수 있다 → 달력 점 다시 그리기
            self.cal.redraw()

    def memo_extra(self):
        return self.memo_h + px(6) if self.memo_strip is not None and self.memo_var.get() else 0

    def apply_memo(self, save=True):
        if self.memo_strip is None:
            return
        on = self.memo_var.get()
        self.memo_strip.pack_forget()
        if on:
            self.memo_strip.pack(fill="x", padx=PAD, pady=(px(4), px(2)), before=self.grid)      # 날짜 카드들 바로 위
        self.memo_strip.set_active(on)
        if save:
            try:
                K.save_state(memo_on=on)
            except Exception:
                pass
            if on:
                self.memo_strip.reopen()
            self.apply_clock(save=False)                  # 위젯 높이 다시 맞추기
            self.keep_visible()
        if getattr(self, "cal", None) is not None:        # 메모를 끄면 달력의 메모 알림 점도 뺀다 (build_memo 때는 달력이 아직 없다)
            self.cal.redraw()

    # ── 달력 (제목 줄 바로 아래 · 일정과 메모 알림을 날짜 점으로) — calstrip.py ──
    def build_cal(self, st):
        self.cal_var = tk.BooleanVar(value=bool(st.get("cal_on", False)))
        if MEMO is None or CAL is None:                   # 날짜 창이 postit.py 의 창을 쓴다
            return
        try:
            self.cal = CAL.CalStrip(self.root, PANEL, px, F, SIZE_W - 2 * PAD, CAL.load_events(st.get("events")),
                                    save=self.save_events,
                                    memos=lambda: self.memo_strip.memos if self.memo_strip is not None and self.memo_var.get() else [],
                                    open_memo=lambda mid: self.memo_strip.open(mid, flash=True),
                                    on_resize=lambda: self.cal_on() and self.apply_clock(save=False),   # 주 수가 바뀌면 위젯 높이도
                                    fold=st.get("cal_fold"), on_fold=self.save_cal_fold)
        except Exception as e:
            K.log_line("업무위젯 달력 만들기 오류 %s" % type(e).__name__)
            self.cal = None
            return
        self.apply_cal(save=False)

    def save_cal_fold(self, level):
        """달력을 얼마나 접었는지(0 펼침 · 1 한 줄 · 2 머리줄만) 기억. 저장이 안 돼도 접고 펼치는 것은 막지 않는다."""
        try:
            K.save_state(cal_fold=int(level))
        except Exception as e:
            K.log_line("업무위젯 달력 접기 저장 오류 %s" % type(e).__name__)

    def save_events(self, events):
        """일정을 위젯 상태 파일에 저장 (이 PC에만). 실패하면 오류 종류만 기록에 남긴다 — 일정 글은 남기지 않는다."""
        try:
            K.save_state(events=events)
        except Exception as e:
            K.log_line("업무위젯 일정 저장 오류 %s" % type(e).__name__)
            raise

    def cal_on(self):
        return self.cal is not None and self.cal_var.get()

    def cal_extra(self):
        return self.cal.need_height() + px(4) if self.cal_on() else 0

    def cal_anchor(self):
        """제목 줄 아래에 붙는 것들이 따라 붙을 자리 — 달력이 보이면 달력 아래"""
        return self.cal if self.cal_on() else self.bar

    def home_fit(self, height):
        """키가 height 가 될 때의 y. 화면 아래에서 올린 만큼은 cal_lift 에 기억해 두고, 키가 줄면 제자리(저장된 자리)로 돌아온다."""
        if CAL is None or (not self.cal_on() and not self.cal_lift):     # 달력을 안 쓰면 예전처럼 자리를 건드리지 않는다
            return None
        self.root.update_idletasks()
        y, self.cal_lift = CAL.fit_home(self.root.winfo_y(), self.cal_lift, height,
                                        lambda yy, h: K.fit_on_screen(self.root.winfo_x(), yy, SIZE_W, h)[1])
        return y

    def apply_cal(self, save=True):
        if self.cal is None:
            return
        on = self.cal_var.get()
        self.cal.pack_forget()
        if on:
            self.cal.tick(datetime.now().date())
            self.cal.redraw()
            self.cal.pack(padx=PAD, pady=(px(4), 0), after=self.bar)
        else:
            self.cal.close_popup()                        # 꺼도 일정은 그대로 둔다
        if save:
            try:
                K.save_state(cal_on=on)
            except Exception:
                pass
            self.apply_clock(save=False)                  # 위젯 높이 다시 맞추기
            self.keep_visible()

    # ── 시계 카드 켜기·끄기(끈 카드는 빠지고 남은 카드끼리 붙는다. 예전 배치에서 모두 끄면 윗줄이 빠지고 위젯 높이가 줄어든다) ──
    def set_all_clock(self, on):
        for v in self.clock_vars.values():
            v.set(on)
        self.apply_clock()

    def apply_clock(self, save=True):
        self.close_sub()
        on = [k for k in CLOCK_KEYS if self.clock_vars[k].get()]
        self.tiles_grid()
        for k in CLOCK_KEYS:
            cv = self.clock[k][0]
            if k in on:
                cv.grid()
            else:
                cv.grid_remove()
        if save and on:
            self.tick_now()
        if on:
            self.clock_row.grid()
        else:
            self.clock_row.grid_remove()
        rows = {self.tile_cell(cv)[0] for k, cv in self.slot_tiles.items() if self.tile_vars[k].get()}   # 단추 카드가 있는 줄 (업무전용 배치는 윗줄에도 기관접수 칸이 있을 수 있다)
        if on:
            rows.add(0)
        self.base_h = SIZE_H - (TILE + GAP) * (2 - len(rows & {0, 2}))     # 카드가 하나도 없는 줄은 높이에서 뺀다
        self.base_h += self.memo_extra() + self.cal_extra()
        self.set_height(self.base_h, self.home_fit(self.base_h))     # 달력으로 길어져 화면 아래로 넘치면 올린다
        if save:
            try:
                K.save_state(clock_cards=on)
            except Exception:
                pass
            self.keep_visible()

    # ── 단추 카드 켜기·끄기 (업무포털·나이스·에듀파인·DJE·업무전용·결재대기·기관접수) ──
    def tiles_grid(self):
        """꺼 둔 단추 카드는 화면에서 빼고, 켠 카드는 제자리에 다시 놓는다 (자리 정보는 그대로 기억된다)."""
        for k, cv in self.slot_tiles.items():
            if self.tile_vars[k].get():
                cv.grid()
            else:
                cv.grid_remove()

    def set_all_tiles(self, on):
        for v in self.tile_vars.values():
            v.set(on)
        self.apply_tiles()

    def apply_tiles(self):
        self.arr_clear()
        self.apply_clock(save=False)                      # 카드를 빼고 넣고 → 위젯 높이 다시 맞추기
        try:
            K.save_state(tiles_hidden=[k for k, v in self.tile_vars.items() if not v.get()])
        except Exception as e:
            K.log_line("업무위젯 카드 보이기 저장 오류 %s" % type(e).__name__)
        self.keep_visible()

    @staticmethod
    def chev_pts(up):
        x0, x1, xm = TILE - px(13), TILE - px(6), TILE - px(9.5)
        y0, y1 = px(6), px(10)
        return (x0, y1, x1, y1, xm, y0) if up else (x0, y0, x1, y0, xm, y1)

    def set_height(self, h, y=None):
        self.root.geometry("%dx%d" % (SIZE_W, h) + ("" if y is None else "+%d+%d" % (self.root.winfo_x(), y)))
        self.bgc.configure(height=h)
        self.bgc.delete("all")
        themes.panel(self.bgc, SIZE_W, h, THEME, px, round_rect)

    # ── 펼침 단추 (나이스 ▾ · 에듀파인 ▾) — 아래로 한 줄 펼치고, 화면 아래가 모자라면 위로 펼친다 ──
    def toggle_sub(self, kind):
        if self.arranging:
            return
        was = self.sub_open
        self.close_sub()
        if was != kind:
            self.open_sub(kind)

    def open_sub(self, kind):
        items = self.submenus.get(kind) or []
        if not items:
            if kind == "mine":
                self.say("업무전용 칸이 비어 있어요 — «＋ 내 프로그램 넣기»로 넣어 주세요", "#00754A")
                self.open_picker("mine")
            else:
                self.say("펼칠 메뉴가 없어요 — ⚙ → 펼침 메뉴에서 넣어 주세요", "#c82014")
            return
        acc, badge, tint = ACCENT[kind]
        rows = (len(items) + SUB_COLS - 1) // SUB_COLS
        self.sub_extra = rows * (TILE + GAP) + px(8)
        self.root.update_idletasks()
        y = self.root.winfo_y()
        bottom = self.root.winfo_screenheight() - px(48)          # 작업표시줄 몫을 남긴다
        self.sub_up = y + self.base_h + self.sub_extra > bottom and y - self.sub_extra >= 0
        if self.sub_up:                                            # 위로: 시계 카드와 단추 줄 사이(1번 줄)에 넣고 위젯을 그만큼 올린다
            f = tk.Frame(self.grid, bg=PANEL)
            f.grid(row=1, column=0, columnspan=6, pady=(px(4), px(4)))
        else:
            f = tk.Frame(self.root, bg=PANEL)
            f.pack(after=self.grid, padx=PAD, pady=(px(4), 0))
        self.bind_drag(f)
        for i, it in enumerate(items):
            name, job = it["name"], it["job"]
            text = it.get("text") or sub_text(name)
            fill = is_fill_job(job)                # 신청(칸 채우기) 칸은 주황 + ✎ — 화면만 여는 초록 칸과 한눈에 구분
            acc, badge, tint = FILL_TONE if fill else ACCENT[kind]
            c = tk.Canvas(f, width=TILE, height=TILE, bg=PANEL, highlightthickness=0, cursor="hand2")
            c.grid(row=i // SUB_COLS, column=i % SUB_COLS, padx=GAP // 2, pady=GAP // 2)
            round_rect(c, px(2), px(2), TILE - px(2), TILE - px(2), px(12), fill=tint, outline=badge, width=2 if fill else 1, tags="edge")
            c.create_rectangle(px(16), px(7), TILE - px(16), px(10), fill=acc, outline="")
            if fill:
                c.create_text(TILE - px(10), px(11), text="✎", fill=acc, font=F(8, True))
            c.create_text(TILE // 2, TILE // 2 + px(3), text=text, fill=FILL_INK if fill else WHITE, font=fit_font(text, TILE - px(8)), justify="center")
            c.bind("<Button-1>", lambda e, j=job, n=name: self.click_sub(j, n))
            c.bind("<Enter>", lambda e, w=c, a=acc: w.itemconfigure("edge", outline=a, fill=TILE_BG))
            c.bind("<Leave>", lambda e, w=c, t=tint, b=badge: w.itemconfigure("edge", outline=b, fill=t))
        self.sub_frame = f
        self.sub_open = kind
        themes.button_edge(self.sub_tiles[kind], ACCENT[kind][0], ACCENT[kind][2])
        self.sub_tiles[kind].coords("chev", *self.chev_pts(True))
        self.set_height(self.base_h + self.sub_extra, y - self.sub_extra if self.sub_up else None)
        self.sub_idle = 0
        self.sub_watch_id = self.root.after(1000, self.sub_watch)

    def sub_watch(self):
        """펼친 채 마우스가 위젯 밖에 SUB_IDLE_S 초 있으면 접는다 (위젯 위에 있으면 계속 펼쳐 둔다)."""
        if self.sub_open is None:
            return
        try:
            mx, my = self.root.winfo_pointerxy()
            x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
            inside = x <= mx < x + self.root.winfo_width() and y <= my < y + self.root.winfo_height()
        except Exception:
            inside = False
        self.sub_idle = 0 if inside else self.sub_idle + 1
        if self.sub_idle >= SUB_IDLE_S:
            self.close_sub()
            return
        self.sub_watch_id = self.root.after(1000, self.sub_watch)

    def close_sub(self):
        if self.sub_open is None:
            return
        kind, self.sub_open = self.sub_open, None
        if getattr(self, "sub_watch_id", None):            # 펼칠 때마다 감시가 하나씩 쌓이지 않게 앞의 것을 끈다
            self.root.after_cancel(self.sub_watch_id)
            self.sub_watch_id = None
        themes.button_edge(self.sub_tiles[kind], EDGE, TILE_BG, False)
        self.sub_tiles[kind].coords("chev", *self.chev_pts(False))
        if self.sub_frame is not None:
            self.sub_frame.destroy()
            self.sub_frame = None
        self.root.update_idletasks()
        y = self.root.winfo_y() + (self.sub_extra if self.sub_up else 0)
        self.sub_up = False
        self.sub_extra = 0
        self.set_height(self.base_h, y)

    def click_sub(self, job, name):
        self.close_sub()
        if is_fill_job(job):                      # 복무·출장·초과근무 신청 — 작은 창에서 고르고, 나이스 칸만 채운다
            getattr(self, FILL_JOBS[job])()
            return
        if isinstance(job, str):                  # 원래 단추 하나와 같은 일 (나이스 첫 화면 · 내부기안 · 품의등록)
            self.click(job)
            return
        site, target = job[0], job[1]
        if site == "open":
            self.open_mine(target, name)
            return
        arg = json.dumps(target, ensure_ascii=False) if site == "neis" else target
        self.click(("work_widget_menu.py", ("open-" + site, arg, name),
                    "✅  열었습니다", "✅ %s 화면을 열었습니다 (신청·저장·결재는 안 함)" % name))

    # ── 복무 신청 (조퇴·외출·지각·병가·육아시간) — 나이스 근무상황신청 칸만 채운다. 승인요청은 선생님이 직접 ──
    def bokmu_form(self):
        made = self.fill_window("bokmu_win", "복무 신청", "고르고 [나이스에 채우기]를 누르면 나이스 근무상황신청 창에 칸을 채워 둡니다.\n"
                                                         "결재선을 확인하고 [승인요청]은 나이스에서 직접 눌러 주세요.")
        if not made:
            return
        top, g, lab, entry = made
        from datetime import timedelta
        c = K.cfg() or {}
        work_start, work_end = self.work_times()
        now = K.round5(datetime.now().strftime("%H:%M"))
        types = list(getattr(K, "BOKMU_TYPES", ["조퇴", "외출", "지각", "병조퇴", "병외출", "병지각"]))
        if "육아시간" not in types and (KIT / "main_bokmu.py").exists() and "육아시간" in (KIT / "main_bokmu.py").read_text(encoding="utf-8", errors="replace"):
            types.append("육아시간")
        kind = tk.StringVar(value="조퇴")
        v_date = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        v_end_date = tk.StringVar(value=v_date.get())
        v_start, v_end = tk.StringVar(value=now), tk.StringVar(value=work_end)
        v_reason = tk.StringVar(value="개인용무")
        v_contact = tk.StringVar(value=c.get("contact", ""))
        v_child = tk.StringVar(value=c.get("child", ""))
        lab(0, "종류")
        kf = tk.Frame(g, bg=PANEL)
        kf.grid(row=0, column=1, sticky="w", padx=(px(10), 0))
        for i, k in enumerate(types):
            tk.Radiobutton(kf, text=k, variable=kind, value=k, bg=PANEL, activebackground=PANEL, font=F(9),
                           width=6, anchor="w").grid(row=i // 4, column=i % 4, sticky="w")
        lab(1, "날짜")
        dwrap = tk.Frame(g, bg=PANEL)
        dwrap.grid(row=1, column=1, sticky="w", padx=(px(10), 0), pady=px(3))
        df = tk.Frame(dwrap, bg=PANEL)
        df.pack(anchor="w")
        end_btn = None

        def start_picked(iso):                     # 시작을 고르면 끝 날짜도 같은 날로 (하루짜리가 대부분)
            v_end_date.set(iso)
            end_btn.refresh()
            multi_note()

        def multi_note(*_):
            many = v_end_date.get() > v_date.get()
            rep.config(text="↻ 매일 같은 시각 (나이스 «일반복» · 주말은 나이스가 뺌)" if many else "끝 날짜를 다른 날로 고르면 매일 같은 시각으로 «일반복»")
            rep.config(fg=FILL_TONE[0] if many else "#8a8a8a")
        self.date_button(df, v_date, start_picked).pack(side="left", anchor="n")
        tk.Label(df, text=" ~ ", bg=PANEL, fg=WHITE, font=F(9)).pack(side="left", anchor="n")
        end_btn = self.date_button(df, v_end_date, multi_note)
        end_btn.pack(side="left", anchor="n")
        lab(2, "시각")
        self.time_row(g, 2, v_start, v_end)
        rep = tk.Label(dwrap, text="", bg=PANEL, font=F(8))      # 날짜 바로 밑 — 여러 날이면 «일반복» 안내
        rep.pack(anchor="w", pady=(px(2), 0))
        multi_note()
        lab(3, "사유")
        e_reason = entry(3, v_reason, 30)
        lab(4, "연락처")
        entry(4, v_contact, 16)
        lab(5, "자녀")
        e_child = entry(5, v_child, 12)
        tk.Label(g, text="자녀 = 육아시간일 때만 (자녀가 한 명이면 비워 둬도 돼요)\n병원 진료면 병조퇴·병외출·병지각을 고르세요",
                 bg=PANEL, fg=panel_ink("#8a8a8a"), font=F(8), justify="left").grid(row=6, column=0, columnspan=2, sticky="w", pady=(px(2), 0))

        def on_kind(*_):
            k = kind.get()
            e_child.config(state="normal" if k == "육아시간" else "disabled")
            t = datetime.now()
            if k in ("조퇴", "병조퇴"):
                v_start.set(K.round5(t.strftime("%H:%M")))
                v_end.set(work_end)
            elif k == "육아시간":                  # 보통 퇴근 전 2시간 (하루 최대 2시간)
                v_start.set((datetime.strptime(work_end, "%H:%M") - timedelta(hours=2)).strftime("%H:%M"))
                v_end.set(work_end)
            elif k in ("외출", "병외출"):
                v_start.set(K.round5(t.strftime("%H:%M")))
                v_end.set(K.round5((t + timedelta(hours=1)).strftime("%H:%M")))
            else:                                  # 지각 / 병지각
                v_start.set(work_start)
                v_end.set(K.round5(t.strftime("%H:%M")))
        kind.trace_add("write", on_kind)
        on_kind()
        self.fill_buttons(top, lambda: self.bokmu_fill(top, kind.get(), v_date.get().strip(), v_start.get().strip(), v_end.get().strip(),
                                                       v_reason.get().strip(), v_contact.get().strip(), v_child.get().strip(),
                                                       v_end_date.get().strip()))
        e_reason.focus_set()
        e_reason.select_range(0, "end")

    def fill_bad(self, top, msg):
        """입력 창의 틀린 곳 — 창 안(빨간 글씨)과 위젯 상태 줄에 함께 보여 준다."""
        if getattr(top, "err", None) is not None:
            top.err.config(text="⚠️ " + msg)
        self.say("⚠️ " + msg, "#c82014")
        top.bell()

    def fill_window(self, attr, title, intro):
        """나이스 칸 채우기 입력 창 (복무·출장·초과근무 공통) — (top, g, lab, entry). 이미 떠 있으면 None."""
        old = getattr(self, attr, None)
        if old is not None and old.winfo_exists():
            old.deiconify()
            old.lift()
            return None
        top = tk.Toplevel(self.root)
        setattr(self, attr, top)
        top.title(title)
        top.configure(bg=PANEL)
        top.attributes("-topmost", True)
        top.resizable(False, False)
        try:
            top.iconbitmap(str(HERE0 / "업무위젯.ico"))
        except Exception:
            pass
        tk.Label(top, text=intro, bg=PANEL, fg=STYLE.muted, font=F(9), justify="left").pack(anchor="w", padx=px(14), pady=(px(12), px(6)))
        g = tk.Frame(top, bg=PANEL)
        g.pack(padx=px(14), anchor="w")

        def lab(r, text):
            tk.Label(g, text=text, bg=PANEL, fg=WHITE, font=F(9, True)).grid(row=r, column=0, sticky="nw", pady=px(3))

        def entry(r, var, width):
            e = tk.Entry(g, textvariable=var, font=F(9), width=width)
            e.grid(row=r, column=1, sticky="w", padx=(px(10), 0), pady=px(3))
            return e
        return top, g, lab, entry

    def date_button(self, parent, var, on_pick=None):
        """누르면 작은 달력이 펼쳐지는 날짜 단추 (날짜는 치지 않고 고른다)."""
        f = tk.Frame(parent, bg=PANEL)
        b = tk.Button(f, text=K.date_label(var.get()), font=F(9), relief="groove", bg=TILE_BG, fg=WHITE, cursor="hand2", anchor="w")
        b.pack(anchor="w")
        cal = {"box": None}

        def picked(iso):
            b.config(text=K.date_label(iso))
            toggle()
            if on_pick:
                on_pick(iso)

        def toggle(*_):
            if cal["box"]:
                cal["box"].destroy()
                cal["box"] = None
            else:
                cal["box"] = K.date_picker(f, var, PANEL, picked)
                cal["box"].pack(anchor="w", pady=(px(4), px(2)))
        b.config(command=toggle)
        f.refresh = lambda: b.config(text=K.date_label(var.get()))
        return f

    def time_row(self, g, r, v_start, v_end, note="  (5분 단위)"):
        tf = tk.Frame(g, bg=PANEL)
        tf.grid(row=r, column=1, sticky="w", padx=(px(10), 0), pady=px(3))
        tk.Entry(tf, textvariable=v_start, font=F(9), width=6).pack(side="left")
        tk.Label(tf, text=" ~ ", bg=PANEL, fg=WHITE, font=F(9)).pack(side="left")
        tk.Entry(tf, textvariable=v_end, font=F(9), width=6).pack(side="left")
        tk.Label(tf, text=note, bg=PANEL, fg=panel_ink("#8a8a8a"), font=F(8)).pack(side="left")

    def fill_buttons(self, top, command):
        top.err = tk.Label(top, text="", bg=PANEL, fg=panel_ink("#c82014"), font=F(9, True))   # 틀린 곳은 이 창 안에 보여 준다
        top.err.pack(anchor="w", padx=px(14), pady=(px(6), 0))
        bf = tk.Frame(top, bg=PANEL)
        bf.pack(pady=(px(4), px(12)))
        tk.Button(bf, text="나이스에 채우기", font=F(9, True), bg=GREEN, fg=ACTION_INK, relief="flat", padx=px(14), cursor="hand2",
                  command=command).pack(side="left", padx=px(4))
        tk.Button(bf, text="닫기", font=F(9), relief="groove", bg=TILE_BG, fg=WHITE, padx=px(10), command=top.destroy).pack(side="left", padx=px(4))
        top.update_idletasks()
        w, h = top.winfo_reqwidth(), top.winfo_reqheight()
        sw, sh = top.winfo_screenwidth(), top.winfo_screenheight()
        x = min(max(0, self.root.winfo_x() + self.root.winfo_width() // 2 - w // 2), sw - w)
        y = self.root.winfo_y() + self.root.winfo_height() + px(6)
        if y + h > sh - px(60):
            y = max(0, self.root.winfo_y() - h - px(6))
        top.geometry("+%d+%d" % (x, y))

    def fill_ready(self, top, d, start, end, step5=True):
        """날짜·시각 검사 → (start, end) 또는 None (틀린 곳은 창에 보여 준다)."""
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            return self.fill_bad(top, "날짜를 달력에서 골라 주세요")
        start, end = norm_hm(start), norm_hm(end)
        if not start or not end:
            return self.fill_bad(top, "시각은 13:00 처럼 적어 주세요 (1300 도 돼요)")
        if step5:
            start, end = K.round5(start), K.round5(end)
        if self.busy or self.sanctn_busy or self.jeopsu_busy:
            return self.fill_bad(top, "다른 작업이 끝난 뒤 다시 눌러 주세요")
        return start, end

    @staticmethod
    def work_times():
        """(출근, 퇴근) 처음 값 — 신청 창에서 마지막에 쓴 시각(work_times) → 예전 설정의 출근·퇴근 → 08:00 / 16:00.
        v0.11 부터 설정 창에서 묻지 않고, 지각 시작·조퇴 끝 시각을 쓸 때마다 기억한다."""
        st = K.load_state()
        c = K.cfg() or {}
        saved = st.get("work_times") if isinstance(st.get("work_times"), dict) else {}
        out = []
        for key, d in (("start", c.get("work_start") or "08:00"), ("end", c.get("work_end") or "16:00")):
            v = norm_hm(saved.get(key) or "") or norm_hm(d) or ("08:00" if key == "start" else "16:00")
            out.append(v)
        return tuple(out)

    def remember_work_time(self, key, value):
        st = K.load_state()
        wt = dict(st.get("work_times")) if isinstance(st.get("work_times"), dict) else {}
        if wt.get(key) != value:
            wt[key] = value
            K.save_state(work_times=wt)

    def remember_contact(self, contact, child=""):
        """신청 창에 넣은 연락처·자녀 이름을 다음부터 기본값으로 — 설정 파일을 못 읽으면 아예 쓰지 않는다
        (예전엔 못 읽으면 빈 설정으로 치고 덮어써서 인증서 이름·지역이 지워질 수 있었다)."""
        try:
            c = json.loads(K.CONFIG.read_text(encoding="utf-8"))
        except Exception as e:
            K.log_line("업무위젯 연락처 기억 건너뜀 — 설정 파일을 못 읽음 (%s)" % type(e).__name__)
            return
        if not isinstance(c, dict) or not c.get("cert_name"):
            return
        if (contact and c.get("contact") != contact) or (child and c.get("child") != child):   # 다음부터 기본값으로
            c.update({k: v for k, v in (("contact", contact), ("child", child)) if v})
            try:
                write_json_atomic(K.CONFIG, c, indent=2)
            except Exception as e:
                K.log_line("업무위젯 연락처 기억 실패 (%s)" % type(e).__name__)

    # ── 출장 신청 — 나이스 출장신청 창의 칸만 채운다 ──
    def trip_form(self):
        made = self.fill_window("trip_win", "출장 신청", "고르고 [나이스에 채우기]를 누르면 나이스 출장신청 창에 칸을 채워 둡니다.\n"
                                                        "일수·결재선을 확인하고 [승인요청]은 나이스에서 직접 눌러 주세요.")
        if not made:
            return
        top, g, lab, entry = made
        st = K.load_state()
        last = st.get("trip_last") if isinstance(st.get("trip_last"), dict) else {}
        c = K.cfg() or {}
        work_end = self.work_times()[1]
        kinds = ["국내출장(관내)", "국내출장(관외)", "출장(연수)", "국외출장"]
        kind = tk.StringVar(value=last.get("kind") if last.get("kind") in kinds else kinds[0])
        today = datetime.now().strftime("%Y-%m-%d")
        v_date, v_end_date = tk.StringVar(value=today), tk.StringVar(value=today)
        v_start = tk.StringVar(value=norm_hm(last.get("start") or "") or "13:00")     # 지난번 출장 시각
        v_end = tk.StringVar(value=norm_hm(last.get("end") or "") or work_end)
        v_place = tk.StringVar(value=last.get("place", ""))
        v_purpose = tk.StringVar(value=last.get("purpose", ""))
        v_contact = tk.StringVar(value=c.get("contact", ""))
        lab(0, "종류")
        kf = tk.Frame(g, bg=PANEL)
        kf.grid(row=0, column=1, sticky="w", padx=(px(10), 0))
        for i, k in enumerate(kinds):
            tk.Radiobutton(kf, text=k, variable=kind, value=k, bg=PANEL, activebackground=PANEL, font=F(9),
                           anchor="w").grid(row=i // 2, column=i % 2, sticky="w", padx=(0, px(8)))
        lab(1, "날짜")
        df = tk.Frame(g, bg=PANEL)
        df.grid(row=1, column=1, sticky="w", padx=(px(10), 0), pady=px(3))
        end_btn = None

        def start_picked(iso):                     # 시작을 고르면 끝 날짜도 같은 날로 (하루짜리가 대부분)
            if v_end_date.get() < iso:
                v_end_date.set(iso)
                end_btn.refresh()
        self.date_button(df, v_date, start_picked).pack(side="left", anchor="n")
        tk.Label(df, text=" ~ ", bg=PANEL, fg=WHITE, font=F(9)).pack(side="left", anchor="n")
        end_btn = self.date_button(df, v_end_date)
        end_btn.pack(side="left", anchor="n")
        lab(2, "시각")
        self.time_row(g, 2, v_start, v_end)
        lab(3, "출장지")
        e_place = entry(3, v_place, 30)
        lab(4, "출장목적")
        entry(4, v_purpose, 30)
        lab(5, "연락처")
        entry(5, v_contact, 16)
        tk.Label(g, text="같은 시도교육청 안이면 관내, 밖이면 관외 · 연수 출장은 학교 관행에 따라 «출장(연수)»\n"
                         "하루 안의 몇 시간짜리는 «0일 ○시간»으로 맞춰 넣어요 (나이스가 «1일»로 셈하는 것을 고침)",
                 bg=PANEL, fg=panel_ink("#8a8a8a"), font=F(8), justify="left").grid(row=6, column=0, columnspan=2, sticky="w", pady=(px(2), 0))
        self.fill_buttons(top, lambda: self.trip_fill(top, kind.get(), v_date.get(), v_end_date.get(), v_start.get(), v_end.get(),
                                                      v_place.get().strip(), v_purpose.get().strip(), v_contact.get().strip()))
        e_place.focus_set()

    def trip_fill(self, top, kind, d, d2, start, end, place, purpose, contact):
        ok = self.fill_ready(top, d, start, end)
        if not ok:
            return
        start, end = ok
        if d2 < d:
            return self.fill_bad(top, "끝 날짜가 시작보다 빨라요")
        if d2 == d and end <= start:
            return self.fill_bad(top, "끝나는 시각이 시작보다 늦어야 해요")
        if not place or not purpose:
            return self.fill_bad(top, "출장지와 출장목적을 적어 주세요")
        if contact and not re.fullmatch(r"[\d()\- ]{9,16}", contact):
            return self.fill_bad(top, "연락처는 010-1234-5678 처럼 적어 주세요")
        self.remember_contact(contact)
        K.save_state(trip_last={"kind": kind, "place": place, "purpose": purpose, "start": start, "end": end})
        args = ["--kind", kind, "--date", d, "--end-date", d2, "--start", start, "--end", end, "--place", place, "--purpose", purpose]
        if contact:
            args += ["--contact", contact]
        top.destroy()
        self.click(("fill_trip.py", tuple(args), "출장신청 칸을 채웠습니다",
                    "✅ 출장 %s %s~%s 칸을 채웠어요 — 일수 확인 뒤 [승인요청]은 직접" % (d[5:], start, end)))

    # ── 초과근무 신청 — 나이스 초과근무신청 창의 칸만 채운다 ──
    def ot_form(self):
        made = self.fill_window("ot_win", "초과근무 신청", "고르고 [나이스에 채우기]를 누르면 나이스 초과근무신청 창에 칸을 채워 둡니다.\n"
                                                         "시간 합을 확인하고 [승인요청]은 나이스에서 직접 눌러 주세요.")
        if not made:
            return
        top, g, lab, entry = made
        st = K.load_state()
        c = K.cfg() or {}
        kinds = ["시간외 근무", "야간 근무"]       # 종별 «휴일 근무»는 휴일근무가 제도화된 공무원만 — 주말 근무는 «시간외 근무 + 휴일»
        kind = tk.StringVar(value="시간외 근무")
        days = {datetime.now().strftime("%Y-%m-%d")}     # 고른 날들 — 날마다 나이스에 한 줄 ([행추가])
        ot_t = st.get("ot_times") if isinstance(st.get("ot_times"), dict) else {}   # 지난번 초과근무 시각 (없으면 퇴근 ~ 21:00)
        v_start = tk.StringVar(value=norm_hm(ot_t.get("start") or "") or self.work_times()[1])
        v_end = tk.StringVar(value=norm_hm(ot_t.get("end") or "") or "21:00")
        v_task = tk.StringVar(value=st.get("ot_task", ""))
        v_holiday = tk.BooleanVar(value=False)
        lab(0, "종별")
        kf = tk.Frame(g, bg=PANEL)
        kf.grid(row=0, column=1, sticky="w", padx=(px(10), 0))
        for i, k in enumerate(kinds):
            tk.Radiobutton(kf, text=k, variable=kind, value=k, bg=PANEL, activebackground=PANEL, font=F(9),
                           anchor="w").grid(row=0, column=i, sticky="w", padx=(0, px(8)))
        lab(1, "날짜")
        df = tk.Frame(g, bg=PANEL)
        df.grid(row=1, column=1, sticky="w", padx=(px(10), 0), pady=px(3))
        shown = tk.Label(df, bg=PANEL, fg=WHITE, font=F(9, True), justify="left", anchor="w")

        def refresh():
            shown.config(text=ot_days_text(days))
        refresh()
        cal = {"box": None}

        def toggle():
            if cal["box"]:
                cal["box"].destroy()
                cal["box"] = None
                pick_btn.config(text="📅 날짜 고르기 (여러 날 가능)")
            else:
                cal["box"] = self.multi_date_picker(df, days, refresh)
                cal["box"].pack(anchor="w", pady=(px(4), px(2)), after=pick_btn)     # 단추 바로 밑에 펼친다
                pick_btn.config(text="✔ 다 골랐어요 (달력 접기)")
        pick_btn = tk.Button(df, text="📅 날짜 고르기 (여러 날 가능)", font=F(9), relief="groove", bg=TILE_BG, fg=WHITE, cursor="hand2", command=toggle)
        pick_btn.pack(anchor="w")
        shown.pack(anchor="w", pady=(px(3), 0))
        tk.Checkbutton(df, text="고른 날 모두 휴일 (공휴일·방학 중 휴일 등 — 토·일은 저절로 휴일)", variable=v_holiday,
                       bg=PANEL, activebackground=PANEL, font=F(8)).pack(anchor="w")
        lab(2, "시각")
        self.time_row(g, 2, v_start, v_end, "")
        lab(3, "할 일")
        e_task = entry(3, v_task, 30)
        tk.Label(g, text="«초과근무시간 합»은 나이스가 셈해요 (평일은 1시간 빠질 수 있어요)\n"
                         "휴일 초과근무는 전날 18시 전에 올려야 사전신청으로 인정돼요",
                 bg=PANEL, fg=panel_ink("#8a8a8a"), font=F(8), justify="left").grid(row=4, column=0, columnspan=2, sticky="w", pady=(px(2), 0))
        self.fill_buttons(top, lambda: self.ot_fill(top, kind.get(), sorted(days), v_start.get(), v_end.get(),
                                                    v_task.get().strip(), v_holiday.get()))
        e_task.focus_set()

    def multi_date_picker(self, parent, days, on_change):
        """여러 날을 고르는 작은 달력 — 누르면 고르고, 다시 누르면 뺀다 (days 집합을 바로 고친다)."""
        import calendar
        from datetime import date
        f, fb = F(8), F(9, True)
        first = min(days) if days else date.today().isoformat()
        d0 = date.fromisoformat(first)
        shown = [d0.year, d0.month]
        box = tk.Frame(parent, bg=PANEL)
        head = tk.Frame(box, bg=PANEL)
        head.pack(fill="x")
        title = tk.Label(head, bg=PANEL, fg=WHITE, font=fb)
        grid = tk.Frame(box, bg=PANEL)
        grid.pack()

        def move(step):
            y, m = shown[0], shown[1] + step
            if m < 1:
                y, m = y - 1, 12
            elif m > 12:
                y, m = y + 1, 1
            shown[:] = [y, m]
            draw()

        def flip(iso):
            if iso in days:
                if len(days) > 1:                  # 적어도 하루는 남긴다
                    days.discard(iso)
            elif len(days) < 31:
                days.add(iso)
            draw()
            on_change()

        def draw():
            for w in grid.winfo_children():
                w.destroy()
            y, m = shown
            title.config(text="%d년 %d월" % (y, m))
            for i, dn in enumerate("일월화수목금토"):
                tk.Label(grid, text=dn, bg=PANEL, font=f, width=3,
                         fg=STYLE.muted if DARK else "#c0392b" if i == 0 else "#1b6fb5" if i == 6 else "#8a7a68").grid(row=0, column=i)
            today = date.today().isoformat()
            for r, week in enumerate(calendar.Calendar(firstweekday=6).monthdayscalendar(y, m), start=1):
                for c, dd in enumerate(week):
                    if not dd:
                        continue
                    iso = "%04d-%02d-%02d" % (y, m, dd)
                    on = iso in days
                    tk.Button(grid, text=str(dd), width=3, relief="flat", bd=0, font=f, cursor="hand2",
                              bg=FILL_TONE[0] if on else FILL_TONE[2] if iso == today else "white",
                              fg=ACTION_INK if on else FILL_INK if DARK and iso == today else "#c0392b" if c == 0 else "#1b6fb5" if c == 6 else "#3b2f25",
                              activebackground=FILL_TONE[1], command=lambda iso=iso: flip(iso)).grid(row=r, column=c, padx=1, pady=1)
        tk.Button(head, text="◀", relief="flat", bd=0, bg=PANEL, fg=WHITE, font=f, cursor="hand2", command=lambda: move(-1)).pack(side="left", padx=4)
        tk.Button(head, text="▶", relief="flat", bd=0, bg=PANEL, fg=WHITE, font=f, cursor="hand2", command=lambda: move(1)).pack(side="right", padx=4)
        title.pack(side="left", expand=True)
        draw()
        return box

    def ot_fill(self, top, kind, days, start, end, task, all_holiday):
        from datetime import date
        days = sorted(d for d in days if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d))
        if not days:
            return self.fill_bad(top, "날짜를 달력에서 골라 주세요")
        ok = self.fill_ready(top, days[0], start, end, step5=False)
        if not ok:
            return
        start, end = ok
        if end <= start:
            return self.fill_bad(top, "끝나는 시각이 시작보다 늦어야 해요")
        if not task:
            return self.fill_bad(top, "하여야 할 일을 적어 주세요")
        K.save_state(ot_task=task, ot_times={"start": start, "end": end})
        weekend = [d for d in days if date.fromisoformat(d).weekday() >= 5]     # 토·일은 저절로 «휴일» 체크
        args = ["--kind", kind, "--date", ",".join(days), "--start", start, "--end", end, "--task", task]
        if all_holiday:
            args += ["--holiday"]
        elif weekend:
            args += ["--holiday-dates", ",".join(weekend)]
        top.destroy()
        what = days[0][5:] + (" 외 %d일" % (len(days) - 1) if len(days) > 1 else "")
        self.click(("fill_ot.py", tuple(args), "초과근무신청 칸을 채웠습니다",
                    "✅ 초과근무 %s %s~%s 칸을 채웠어요 — 시간 합 확인 뒤 [승인요청]은 직접" % (what, start, end)))

    def bokmu_fill(self, top, kind, d, start, end, reason, contact, child, d2=""):
        def bad(msg):
            self.fill_bad(top, msg)
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            return bad("날짜를 달력에서 골라 주세요")
        d2 = d2 if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d2 or "") else d
        if d2 < d:
            return bad("끝 날짜가 시작보다 빨라요")
        start, end = norm_hm(start), norm_hm(end)
        if not start or not end:
            return bad("시각은 13:00 처럼 적어 주세요 (1300 도 돼요)")
        start, end = K.round5(start), K.round5(end)
        if end <= start:
            return bad("끝나는 시각이 시작보다 늦어야 해요")
        if not reason:
            return bad("사유를 적어 주세요")
        if contact and not re.fullmatch(r"[\d()\- ]{9,16}", contact):
            return bad("연락처는 010-1234-5678 처럼 적어 주세요")
        if self.busy or self.sanctn_busy or self.jeopsu_busy:
            return bad("다른 작업이 끝난 뒤 다시 눌러 주세요")
        self.remember_contact(contact, child)
        if kind in ("조퇴", "병조퇴", "육아시간"):          # 조퇴 끝 = 퇴근 시각 → 다음 조퇴·육아시간·출장·초과근무의 처음 값
            self.remember_work_time("end", end)
        elif kind in ("지각", "병지각"):                     # 지각 시작 = 출근 시각
            self.remember_work_time("start", start)
        args = ["--type", kind, "--date", d, "--start", start, "--end", end, "--reason", reason]
        if d2 != d:                                          # 여러 날 — 매일 같은 시각 (나이스 «일반복»)
            args += ["--end-date", d2]
        if contact:
            args += ["--contact", contact]
        if kind == "육아시간" and child:
            args += ["--child", child]
        top.destroy()
        days = d[5:] + ("~" + d2[5:] + " 매일" if d2 != d else "")
        self.click(("fill_bokmu.py", tuple(args), "근무상황신청 칸을 채웠습니다",
                    "✅ %s %s %s~%s 칸을 채웠어요 — 나이스에서 확인하고 [승인요청]은 직접" % (kind, days, start, end)))

    def open_mine(self, target, name):
        """«내 프로그램» 칸 — 탐색기에서 두 번 누른 것처럼 윈도우에게 열어 달라고 한다 (웹 주소는 기본 브라우저)."""
        if not open_target_ok(target):
            self.say("⚠️ «%s» 칸에 저장된 경로가 이상해요 — ⚙ → 펼침 메뉴에서 다시 넣어 주세요" % name, "#c82014")
            return
        is_url = bool(re.match(r"(?i)https?://", target))
        if not is_url and not is_store_app(target) and not os.path.exists(target):
            self.say("⚠️ «%s» 파일이 없어요 — 옮겼거나 지웠다면 다시 넣어 주세요" % name, "#c82014")
            return
        try:
            os.startfile(target)
        except OSError as e:
            K.log_line("업무위젯 내 프로그램 열기 실패: %s (%s)" % (name, type(e).__name__))
            self.say("⚠️ «%s» 를 열지 못했어요" % name, "#c82014")
            return
        self.say("✅ «%s» 열었어요" % name, "#00754A")

    def count_info(self, key):
        last = self.count_times.get(key, "아직 없음")
        if getattr(self, key + "_busy"):
            status = "조회 중"
        else:
            status = self.count_errors.get(key, "오른쪽 클릭으로 새로고침")
        extra = ""
        if key == "jeopsu" and self.jeopsu_wait is not None:
            extra = "기관접수대기 %d건 · 내 접수 %d건%s\n" % (self.jeopsu_wait, self.jeopsu_mine, (" · 제출 " + self.jeopsu_due) if self.jeopsu_mine and self.jeopsu_due else "")
        return extra + "마지막 성공 " + last + "\n" + status

    def show_tip(self, anchor=None, text=CREDIT):
        anchor = anchor or self.title_lb
        self.hide_tip()
        t = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        tk.Label(t, text=text, bg="#fffdf7", fg="#6b6b6b", font=F(8), padx=px(6), pady=px(2),
                 highlightthickness=1, highlightbackground="#d6d1c6").pack()
        t.update_idletasks()
        x = anchor.winfo_rootx()
        y = anchor.winfo_rooty() - t.winfo_reqheight() - px(4)
        if y < 0:
            y = anchor.winfo_rooty() + anchor.winfo_height() + px(4)
        x, y = K.fit_on_screen(x, y, t.winfo_reqwidth(), t.winfo_reqheight())
        t.geometry("+%d+%d" % (x, y))
        self.tip = t

    def hide_tip(self):
        if self.tip is not None:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None

    # ── 펼침 메뉴 고르기 창 (⚙ 메뉴) ──
    @staticmethod
    def menus_file():
        return KIT / MENUS_FILE_NAME

    def load_catalog(self):
        try:
            d = json.loads(self.menus_file().read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else None
        except Exception:
            return None

    def read_menus(self):
        self.click(("work_widget_menu.py", ("read",), "✅  메뉴를 읽었습니다", "✅ 내 메뉴를 읽었어요 — 고르는 창에 목록이 나와요"))

    def _menus_mtime(self):
        try:
            return self.menus_file().stat().st_mtime
        except Exception:
            return None

    # ── 타일 ──
    def make_tile(self, parent, r, c, hand=False):
        cv = tk.Canvas(parent, width=TILE, height=TILE, bg=PANEL, highlightthickness=0, cursor="hand2" if hand else "")
        cv.grid(row=r, column=c, padx=GAP // 2, pady=GAP // 2)
        radius = px({"toss": 12, "apple": 20, "dark": 14}.get(THEME, 12))
        if THEME in ("apple", "paper"):
            round_rect(cv, px(2), px(4), TILE - px(2), TILE, radius, fill=EDGE, outline="")
        round_rect(cv, px(2), px(2), TILE - px(2), TILE - px(2), radius, fill=TILE_BG, outline=EDGE, width=1, tags="edge")
        if not hand:
            self.bind_drag(cv)
        self.tiles.append(cv)
        return cv

    # ── 끌기·위치 기억 ──
    def bind_drag(self, w):
        w.bind("<ButtonPress-1>", self.press, add="+")
        w.bind("<B1-Motion>", self.drag, add="+")
        w.bind("<ButtonRelease-1>", self.release, add="+")

    def press(self, e):
        if self.arranging and e.widget in self.tiles:     # 카드를 끄는 중이면 위젯이 따라 움직이지 않게
            return
        try:
            if str(e.widget.cget("cursor")) == "hand2":      # ✕ – ⚙ 📍 · 단추 칸을 누른 것은 끌기가 아니다 (위로 번져 올라온 누름)
                return
        except Exception:
            pass
        self.date_click = not self.arranging and any(
            key in ("md", "dd", "mo") and e.widget is tile[0] for key, tile in self.clock.items())
        self.dragging = True
        self.sx, self.sy = e.x_root, e.y_root
        self.wx, self.wy = self.root.winfo_x(), self.root.winfo_y()

    def drag(self, e):
        if self.dragging:
            if abs(e.x_root - self.sx) + abs(e.y_root - self.sy) > px(4):
                self.date_click = False
            self.root.geometry("+%d+%d" % (self.wx + e.x_root - self.sx, self.wy + e.y_root - self.sy))

    def release(self, e):
        if not self.dragging:
            return
        self.dragging = False
        if (self.root.winfo_x(), self.root.winfo_y()) != (self.wx, self.wy):     # 손으로 옮겼으면 그 자리가 새 제자리
            self.cal_lift = 0
        self.keep_visible()
        self.save_pos()
        if getattr(self, "date_click", False) and not self.arranging and hasattr(self, "open_today"):
            self.date_click = False
            self.hide_tip()
            self.open_today()

    def save_pos(self):
        """제자리를 적는다 — 달력 때문에 올려 둔 만큼(cal_lift)은 빼고 원래 자리로"""
        try:
            K.save_state(x=self.root.winfo_x(), y=self.root.winfo_y() + (self.sub_extra if self.sub_up else 0) + self.cal_lift)
        except Exception:
            pass

    # ── 투명도 ──
    def on_opacity(self, v):
        self.opacity = min(1.0, max(0.3, float(v) / 100))
        self.root.attributes("-alpha", self.opacity)
        if self.folded and self.bubble is not None:
            self.bubble.attributes("-alpha", self.opacity)
        if hasattr(self, "_opa_save"):
            self.root.after_cancel(self._opa_save)
        self._opa_save = self.root.after(400, lambda: K.save_state(opacity=self.opacity))

    # ── 단추 ──
    def say(self, text, color="#c82014"):
        self.status.configure(text=text, fg=panel_ink(color))

    def click(self, kind):
        if self.arranging:                          # 카드 자리 바꾸는 동안은 눌러도 열리지 않는다
            return
        is_dje = (kind == "dje")
        if self.busy == "업데이트 중":
            self.say("업데이트가 끝난 뒤 다시 눌러 주세요")
            return
        if is_dje:
            # DJE 메신저는 크롬(포털 탭)을 쓰지 않으니 포털·건수 작업과 따로 돈다. DJE끼리만 겹치지 않게 한다.
            if self.dje_busy:
                self.say("DJE 메신저 로그인이 이미 진행 중입니다", "#c82014")
                return
        else:
            if self.sanctn_busy or self.jeopsu_busy:        # 건수 자동 조회가 같은 포털 탭을 쓰는 중이면 끝난 뒤에
                self.say("건수를 읽는 중이에요 — 잠시 뒤 다시 눌러 주세요", "#c82014")
                return
            if self.busy:
                self.say("지금 다른 작업이 진행 중입니다 (%s)" % self.busy, "#c82014")
                return
        if kind == "jeopsu" and self.jeopsu_mine > 0:       # 내 접수가 있으면 카드가 «내접수» — 내담당 탭을 연다
            kind = ("open_jeopsu.py", ("--mine",), "내담당 화면을 열었습니다", "✅ 내담당 화면을 열었습니다 (접수·제출은 안 함)")
        if isinstance(kind, tuple):               # 펼침 칸: (스크립트, 인자, 끝 표시, 끝 안내)
            script, args, done, done_msg = kind
        else:
            script, done, done_msg = JOBS[kind]
            args = ()
        if not (KIT / ".venv" / "Scripts" / "python.exe").exists() or not (KIT / script).exists():
            self.say("키트 파일을 찾지 못했습니다 (%s) — 업무위젯 설치를 다시 실행하세요" % script)
            return
        if not K.configured():
            self.say("먼저 ⚙ → 환경설정 (지역·인증서·암호)", "#c82014")
            return
        if is_dje:
            self.dje_busy = True
        else:
            self.busy = "로그인 중"
        self.say("⏳ DJE 메신저 로그인 중… (다른 단추는 그대로 쓸 수 있어요)" if is_dje else "⏳ 로그인 중… (%s 창이 뜹니다)" % ("엣지" if browser_now() == "edge" else "크롬"), "#5c5c5c")
        threading.Thread(target=self.run_job, args=(script, done, done_msg, is_dje, args), daemon=True).start()

    def run_job(self, script, done, done_msg, is_dje=False, args=()):
        t0 = time.time()
        last = ""
        summary = ""                 # 채우기 스크립트가 끝 줄에 알려 준 값 (예: 신청시간 0일 2시간 0분)
        ok = False
        timer = None
        killed = {"yes": False}
        try:
            # DJE 로그인은 크롬 잠금(self.lock)을 쓰지 않는다. 멈춘 창에 걸려도 DJE 는 150초, 나머지는 6분 뒤엔 스스로 끊는다
            # (안 끊으면 잠금·«진행 중» 표시가 위젯을 다시 켤 때까지 안 풀려 모든 단추가 막힌다).
            with (contextlib.nullcontext() if is_dje else self.lock):
                p = subprocess.Popen([str(K.PY), "-X", "utf8", str(KIT / script), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, encoding="utf-8", errors="replace", env=K.ENV, cwd=str(KIT), creationflags=K.NO_WINDOW)
                limit = DJE_TIMEOUT_S if is_dje else JOB_TIMEOUT_S

                def stop():
                    killed["yes"] = True
                    p.kill()
                timer = threading.Timer(limit, stop)
                timer.daemon = True
                timer.start()
                tail = []
                for line in p.stdout:
                    line = line.strip()
                    tail.append(line)
                    if line.startswith("DIAG "):                # 화면 판별 근거 — 화면에는 안 띄우고 문제 해결용 기록에만
                        K.log_line("업무위젯 DJE화면 " + line[5:])
                        continue
                    if line.startswith("JEOPSU "):                                    # 화면을 열며 읽은 건수
                        try:
                            self.root.after(0, self.show_jeopsu, json.loads(line[7:]), "", False)
                        except ValueError:
                            pass
                    if done in line:
                        ok = True
                        m = re.search(r"\(([^()]*)\)\s*$", line)       # 채우기 스크립트 끝 줄의 «(신청시간 0일 2시간 0분)»
                        summary = m.group(1) if m else ""
                        msg = "✅ 이미 로그인되어 있습니다" if (is_dje and "이미 로그인" in line) else done_msg
                        self.root.after(0, self.say, msg, "#00754A")
                    elif line.startswith(("⏸", "❌")):
                        # 작은따옴표 안(인증서 이름 등)은 가린다
                        last = re.sub(r"'[^']*'", "'***'", re.sub(r"^[⏸❌]\s*", "", line))[:110]
                        self.root.after(0, self.say, "⚠️ " + last, "#c82014")
                p.wait()
                p.stdout.close()
            if killed["yes"] and not ok:
                last = ("응답이 없어 중단했습니다 (DJE Talk 창이 멈췄는지 확인하세요)" if is_dje
                        else "%d분이 지나도 끝나지 않아 중단했습니다 — 브라우저 창을 확인하고 다시 눌러 주세요" % (JOB_TIMEOUT_S // 60))
            if p.returncode != 0 and not ok:
                self.root.after(0, self.say, "❌ 열지 못했습니다: " + (last or "원인 출력 없음"), "#c82014")
        except Exception as e:
            self.root.after(0, self.say, "❌ 실행하지 못했습니다: " + type(e).__name__, "#c82014")
        finally:
            if timer:
                timer.cancel()
            if is_dje:
                self.dje_busy = False
            else:
                self.busy = None
            K.log_line("업무위젯 %s %.1fs %s" % (" ".join([script, *args[:1]]), time.time() - t0, "ok" if ok else "FAIL " + last))
            if ok and script == "open_sanctn.py":       # 결재대기함을 연 김에 숫자도 새로 읽는다 (조용히)
                self.root.after(4000, self.refresh_sanctn)
            if script.startswith("fill_"):              # 나이스 칸 채우기는 끝나면 팝업으로 알린다 (나이스 창에 가려 상태 줄을 못 보므로)
                self.root.after(0, self.fill_popup, ok, done_msg, summary, last)

    def fill_popup(self, ok, done_msg, summary, err):
        """칸 채우기 결과 알림 — 모든 창 위, 화면 가운데. [확인]을 누를 때까지 떠 있다."""
        old = getattr(self, "fill_pop", None)
        if old is not None and old.winfo_exists():
            old.destroy()
        acc = GREEN if ok else POPUP["danger"]
        top, inner, is_card = self.card("업무위젯 — 나이스 칸 채우기", accent=acc, warn=not ok)
        self.fill_pop = top
        if not is_card:
            try:
                top.iconbitmap(str(HERE0 / "업무위젯.ico"))
            except Exception:
                pass
        body = tk.Frame(inner, bg=POPUP["bg"])
        body.pack(padx=px(22), pady=(px(14), px(6)))
        head = "✎  나이스에 칸을 다 채웠어요" if ok else "⚠️  칸을 다 채우지 못했어요"
        tk.Label(body, text=head, bg=POPUP["bg"], fg=acc, font=F(13, True)).pack(anchor="w")
        what = re.sub(r"^✅\s*", "", done_msg).split(" — ")[0]
        if not ok:
            what = re.sub(r"\s*칸을 채웠어요.*$", "", what)      # «출장 12-01 15:00~17:00» 만
        lines = [what] + ([summary] if ok and summary else [])
        tk.Label(body, text="\n".join(lines), bg=POPUP["bg"], fg=WHITE, font=F(10, True), justify="left").pack(anchor="w", pady=(px(8), 0))
        if ok:
            steps = ("나이스 창에서 이렇게 마무리해 주세요\n"
                     "  ① 날짜·시간·일수(시간 합)가 맞는지 보기\n"
                     "  ② 결재선 고르기\n"
                     "  ③ [승인요청]은 직접 누르기  (위젯은 누르지 않았어요)")
        else:
            steps = ("멈춘 까닭: %s\n\n나이스 창에 채워진 데까지 남아 있으면 거기서 마저 채우거나, 창을 닫고 다시 해 보세요."
                     % (err or "알 수 없음 — ⚙ → 도움말·업데이트 → 문제 해결용 기록 복사"))
        tk.Label(body, text=steps, bg=POPUP["bg"], fg=STYLE.muted, font=F(9), justify="left", wraplength=px(380)).pack(anchor="w", pady=(px(10), 0))
        b = tk.Button(inner, text="확인", font=F(10, True), padx=px(24), command=top.destroy, **themes.popup_button(POPUP, warning=not ok))
        b.pack(pady=(px(6), px(16)))
        top.bind("<Return>", lambda e: top.destroy())
        top.bind("<Escape>", lambda e: top.destroy())
        self.card_show(top, is_card, 3)
        top.focus_force()
        b.focus_set()
        top.bell()

    # ── 에듀파인 결재대기 건수 (check_sanctn.py 가 업무포털 메인 숫자만 읽는다 · 30분마다 + 칸을 누르면 바로) ──
    def refresh_sanctn(self, manual=False):
        if self.sanctn_busy or self.jeopsu_busy or self.busy:     # 로그인·화면 열기·접수 건수 읽기 중에는 포털 탭을 건드리지 않는다
            if manual:
                self.say("다른 작업이 끝난 뒤 다시 눌러 주세요", "#c82014")
            return
        script = KIT / "check_sanctn.py"
        if not (KIT / ".venv" / "Scripts" / "python.exe").exists() or not script.exists():
            if manual:
                self.say("키트에 check_sanctn.py 가 없습니다 — 업무위젯 설치를 다시 실행하세요")
            return
        if not K.configured():
            if manual:
                self.say("⚙ → 환경설정 (지역·인증서·암호)부터 해 주세요")
            return
        self.sanctn_busy = True
        self.sanctn_cv.itemconfigure(self.sanctn_num, fill="#a8a49b")
        threading.Thread(target=self.run_sanctn, args=(script, manual), daemon=True).start()

    def run_sanctn(self, script, manual):
        reason, res = "", None
        try:
            p = subprocess.run([str(K.PY), "-X", "utf8", str(script)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=K.ENV, cwd=str(KIT), creationflags=K.NO_WINDOW, timeout=120)
            lines = [l.strip() for l in p.stdout.splitlines() if l.strip()]
            hit = next((l for l in lines if l.startswith("SANCTN ")), "")
            if p.returncode == 0 and hit:
                import json
                v = json.loads(hit[7:])
                res = (int(v["wait"]), int(v["urgent"]))
            else:
                bad = [l for l in lines if l.startswith("❌")]
                reason = re.sub(r"'[^']*'", "'***'", re.sub(r"^❌\s*", "", bad[-1] if bad else "원인 출력 없음"))[:100]
        except Exception as e:
            reason = "실행하지 못했습니다: " + type(e).__name__
        self.root.after(0, self.show_sanctn, res, reason, manual)

    def show_sanctn(self, res, reason, manual):
        self.sanctn_busy = False
        hm = datetime.now().strftime("%H:%M")
        self.record_count("sanctn", res, reason)
        if res:
            wait, urgent = res
            color = "#c82014" if urgent else ("#b7791f" if wait else GREEN)
            if DARK:
                color = "#ffaaa2" if urgent else ("#ffdb80" if wait else GREEN)
            if CUSTOM and not urgent:
                color = GREEN
            self.sanctn_cv.itemconfigure(self.sanctn_num, text=str(wait), fill=color, **count_font(wait))
            self.sanctn_cv.itemconfigure(self.sanctn_lab, text=("" if CUSTOM else "에듀파인\n") + ("긴급 %d" % urgent if urgent else "결재대기"))
            # 결재대기가 있으면 칸 바탕·테두리에 색을 넣는다 (긴급 = 붉은 음영, 일반 = 노란 음영)
            if urgent:
                self.sanctn_look = ("#512933" if DARK else "#fde3df", "#ff8479" if DARK else "#c82014", 2, True)
            elif wait:
                self.sanctn_look = ("#403423" if DARK else "#fff0c2", "#e0a526", 2, True)
            else:
                self.sanctn_look = (TILE_BG, EDGE, 1, False)
            self.paint_sanctn()
            self.sanctn_badge = (wait, urgent)
            self.paint_bubble()
            if manual:
                self.say("✅ 결재대기 %d건 (%s)" % (wait, hm), "#00754A")
            self.notify_sanctn(wait, urgent)
        else:
            self.sanctn_look = (TILE_BG, EDGE, 1, False)           # 못 읽었을 땐 색을 빼서 «0건» 으로 오해하지 않게
            self.paint_sanctn()
            self.sanctn_badge = None
            self.paint_bubble()
            self.sanctn_cv.itemconfigure(self.sanctn_num, text="--", fill="#a8a49b")
            self.sanctn_cv.itemconfigure(self.sanctn_lab, text="결재대기" if CUSTOM else "에듀파인\n결재대기")
            if manual:
                self.say("⚠️ " + reason, "#c82014")

    # 반짝임 색: (옅은 바탕, 진한 바탕, 옅은 테두리, 진한 테두리) — 이 사이를 숨 쉬듯 오간다
    GLOW = {"#512933": ("#44232c", "#69333b", "#da7872", "#ff958a"),
            "#403423": ("#362d22", "#554428", "#b88538", "#ffcf69"),
            "#fde3df": ("#fff3f1", "#fbcfc8", "#efb0a7", "#c82014"),
            "#fff0c2": ("#fff9e6", "#ffe597", "#f1d48a", "#e0a526")}
    GLOW_PERIOD = 2.4            # 한 번 숨 쉬는 데 걸리는 초
    GLOW_TICK = 150              # 색을 바꾸는 간격 (ms) — 50ms 였을 때 이 반짝임만으로 CPU 약 2.7% (2026-11-24 실측) · 2.4초 숨쉬기엔 150ms 로 충분

    def paint_sanctn(self, hover=None):
        """결재대기 칸 색칠. 평소엔 sanctn_look · 마우스를 올리면 알림 중엔 같은 색을 조금 진하게, 아니면 기존 초록.
        결재대기가 있고 반짝임이 켜져 있으면 glow_tick 이 바탕·테두리를 은은하게 오가게 한다 (마우스를 올리면 멈춤)."""
        if hover is not None:
            self.sanctn_hover = hover
        fill, outline, width, alert = self.sanctn_look
        if self.sanctn_hover:
            if DARK:
                fill, outline, width = (self.GLOW[fill][1], outline, 3) if alert else (STYLE.hover, GREEN, 1)
            else:
                fill, outline, width = (("#fbd2cc" if fill == "#fde3df" else "#ffe69a"), outline, 3) if alert else (STYLE.hover, GREEN, 1)
        if CUSTOM and hasattr(self.sanctn_cv, "card_surface"):
            fill = ""
            outline = GREEN if self.sanctn_hover else outline if alert and self.sanctn_look[0] in ("#fde3df", "#512933") else ""
        self.sanctn_cv.itemconfigure("edge", fill=fill, outline=outline, width=width)
        glowing = alert and self.glow_on and not LITE and self.sanctn_look[0] in self.GLOW
        if glowing and self.glow_id is None:
            self.glow_t0 = time.monotonic()
            self.glow_id = self.root.after(self.GLOW_TICK, self.glow_tick)
        elif not glowing and self.glow_id is not None:
            self.root.after_cancel(self.glow_id)
            self.glow_id = None

    @staticmethod
    def _mix(a, b, k):
        a, b = int(a[1:], 16), int(b[1:], 16)
        return "#%02x%02x%02x" % tuple(round(((a >> s) & 255) * (1 - k) + ((b >> s) & 255) * k) for s in (16, 8, 0))

    def glow_tick(self):
        self.glow_id = None
        fill, outline, width, alert = self.sanctn_look
        g = self.GLOW.get(fill)
        if not (alert and self.glow_on and g) or self.sanctn_hover:
            return                                  # 결재대기가 없어졌거나 꺼졌으면 멈춘다 (마우스가 떠나면 paint_sanctn 이 다시 켠다)
        if self.mini is not None or self.root.state() != "normal":     # 트레이에 내려 둔 동안은 색을 바꾸지 않고 1초마다 돌아왔나만 본다
            self.glow_id = self.root.after(1000, self.glow_tick)
            return
        k = (1 - math.cos(2 * math.pi * (time.monotonic() - self.glow_t0) / self.GLOW_PERIOD)) / 2
        if CUSTOM and hasattr(self.sanctn_cv, "card_surface"):
            color = g[3] if fill in ("#fde3df", "#512933") else GREEN
            self.sanctn_cv.itemconfigure("edge", outline=self._mix(EDGE, color, k), width=width)
        else:
            self.sanctn_cv.itemconfigure("edge", fill=self._mix(g[0], g[1], k), outline=self._mix(g[2], g[3], k), width=width)
        self.glow_id = self.root.after(self.GLOW_TICK, self.glow_tick)

    def toggle_glow(self):
        self.glow_on = self.glow_var.get()
        K.save_state(glow_sanctn=self.glow_on)
        self.paint_sanctn()
        self.say("결재대기 반짝임을 켰어요" if self.glow_on else "결재대기 반짝임을 껐어요", "#00754A" if self.glow_on else "#5c5c5c")

    CARD_P = POPUP

    def card(self, title, accent=None, warn=False, master=None):
        """작은 알림·확인 창의 바탕 — 둥근 카드(postit.card_window). → (창, 안쪽 틀, 카드인가). 모듈이 없으면 보통 창."""
        master = master or self.root
        if MEMO is not None:
            try:
                p = dict(self.CARD_P)
                if accent:
                    p["edge"] = accent
                d, inner = MEMO.card_window(master, px, F, title, p, warn)
                return d, inner, True
            except Exception as e:
                K.log_line("업무위젯 카드 창 오류 %r — 보통 창으로 대신" % e)
        d = tk.Toplevel(master)
        d.title(title)
        d.configure(bg=PANEL)
        d.attributes("-topmost", True)
        d.resizable(False, False)
        return d, d, False

    def card_show(self, d, is_card, y_div=2):
        """카드는 화면 가운데(위에서 1/y_div)에 둥근 모서리로, 보통 창이면 같은 자리에 그냥 띄운다"""
        if is_card:
            MEMO.card_show(d, px, y_div=y_div)
            return
        d.update_idletasks()
        w, h = d.winfo_reqwidth(), d.winfo_reqheight()
        d.geometry("+%d+%d" % ((d.winfo_screenwidth() - w) // 2, (d.winfo_screenheight() - h) // y_div))
        d.lift()

    def ask(self, title, message, parent=None, yes="예", no="아니오"):
        """예/아니오 확인 — 둥근 카드 확인 창 (윈도우 기본 확인창 대신). 예 → True"""
        parent = parent or self.root
        if MEMO is not None:
            try:
                return MEMO.ask_yesno(parent, px, F, title, message, yes=yes, no=no, p=self.CARD_P)
            except Exception as e:
                K.log_line("업무위젯 확인 창 오류 %r — 기본 확인창으로 대신" % e)
        from tkinter import messagebox
        return messagebox.askyesno(title, message, parent=parent)

    def show_notice(self, title, text="", warn=False):
        """위젯의 모든 알림은 여기로: 화면 가운데에 «업무위젯 알림» 창을 띄운다 (윈도우 풍선 알림은 앱 이름이 Python 으로 나온다).
        알림 창을 못 띄울 때만 트레이 풍선으로 대신한다. 띄웠으면 True."""
        try:
            if MEMO is None:
                raise RuntimeError("알림 창 모듈이 없음")
            MEMO.notice_popup(self.root, px, F, title, "", [text] if text else [], warn=warn)
            return True
        except Exception as e:
            K.log_line("업무위젯 알림 창 오류 %r — 트레이 알림으로 대신" % e)
            try:
                self.tray.balloon(title, text, warn)
                return True
            except Exception as e2:
                K.log_line("업무위젯 알림 오류 %r" % e2)
                return False

    def notify_sanctn(self, wait, urgent):
        """결재대기·긴급이 지난번보다 «늘었을 때만» 윈도우 알림을 띄운다 (처음 읽을 때는 기준만 저장 · 줄거나 같으면 조용히)."""
        prev = self.sanctn_last
        self.sanctn_last = [wait, urgent]
        try:
            K.save_state(sanctn_last=self.sanctn_last)
        except Exception:
            pass
        if not self.notify_on or not isinstance(prev, list) or len(prev) != 2:
            return
        new_wait, new_urgent = wait - int(prev[0]), urgent - int(prev[1])
        if new_urgent > 0:
            title, text, warn = "긴급 결재가 도착했어요", "긴급 결재 %d건 · 결재대기 모두 %d건" % (urgent, wait), True
        elif new_wait > 0:
            title, text, warn = "결재대기가 새로 왔어요", "새로 %d건 · 결재대기 모두 %d건" % (new_wait, wait), False
        else:
            return
        if not self.show_notice(title, text, warn):
            return
        K.log_line("업무위젯 결재대기 알림: %s" % text)
        # 트레이 아이콘은 항상 달려 있으므로 알림 뒤에 떼지 않는다

    def on_size(self):
        """작게/보통/크게 — 모든 칸의 크기가 바뀌므로 저장한 뒤 위젯을 다시 켠다."""
        v = self.size_var.get()
        if v == UI_PCT:
            return
        if self.busy or self.dje_busy or self.sanctn_busy or self.jeopsu_busy or self.upd_busy:
            self.size_var.set(UI_PCT)
            self.say("하던 작업이 끝난 뒤 크기를 바꿔 주세요", "#c82014")
            return
        K.save_state(ui_scale=v)
        self.say("크기를 바꾸려고 위젯을 다시 켜요…", "#5c5c5c")
        self.save_pos()
        self.root.after(300, self.relaunch)

    def open_guide(self):
        """사용설명서 — 위젯 폴더의 사용설명서.html (설치·업데이트 때 같이 들어온다). 없으면 인터넷 안내서."""
        p = HERE0 / GUIDE_FILE
        try:
            if p.exists():
                os.startfile(str(p))
            else:
                import webbrowser
                webbrowser.open(GUIDE_URL)
        except OSError as e:
            K.log_line("업무위젯 사용설명서 열기 실패: %s" % type(e).__name__)
            self.say("⚠️ 사용설명서를 열지 못했어요", "#c82014")

    def on_mine(self):
        """업무전용 칸 쓰기/끄기 — 칸 배치가 바뀌므로 저장한 뒤 위젯을 다시 켠다 (넣어 둔 업무전용 목록은 지우지 않는다)."""
        v = self.mine_var.get()
        if v == MINE_ON:
            return
        if self.busy or self.dje_busy or self.sanctn_busy or self.jeopsu_busy or self.upd_busy:
            self.mine_var.set(MINE_ON)
            self.say("하던 작업이 끝난 뒤 바꿔 주세요", "#c82014")
            return
        K.save_state(mine_tile=v)
        self.say("칸 배치를 바꾸려고 위젯을 다시 켜요…", "#5c5c5c")
        self.save_pos()
        self.root.after(300, self.relaunch)

    def on_lite(self):
        """가벼운 모드 켜기/끄기 — 시계 그림·타이머가 처음부터 달라지므로 저장한 뒤 위젯을 다시 켠다."""
        v = self.lite_var.get()
        if v == LITE:
            return
        if self.busy or self.dje_busy or self.sanctn_busy or self.jeopsu_busy or self.upd_busy:
            self.lite_var.set(LITE)
            self.say("하던 작업이 끝난 뒤 바꿔 주세요", "#c82014")
            return
        self.set_lite(v)

    def set_lite(self, v):
        K.save_state(lite=v, lite_asked=True)
        self.say("가벼운 모드로 바꾸려고 위젯을 다시 켜요…" if v else "보통 모드로 바꾸려고 위젯을 다시 켜요…", "#5c5c5c")
        self.save_pos()
        self.root.after(300, self.relaunch)

    def ask_lite(self):
        """사양이 낮은 PC에서 처음 한 번만 가벼운 모드를 권한다 (답은 기억 — ⚙ → 화면 에서 언제든 바꿀 수 있다)."""
        if self.busy or self.dje_busy or self.sanctn_busy or self.jeopsu_busy or self.upd_busy or self.folded or self.mini is not None:
            self.root.after(60_000, self.ask_lite)
            return
        yes = self.ask(
            "업무위젯 — 가벼운 모드",
            "이 PC는 메모리나 CPU가 넉넉하지 않아 보여요.\n\n"
            "가벼운 모드로 바꿀까요?\n"
            " · 시계는 넘김 그림 없이 숫자로\n"
            " · 결재대기 반짝임, 서서히 사라지기 끔\n"
            " · 결재대기·기관접수 숫자는 자동으로 읽지 않고\n"
            "   칸을 오른쪽 클릭할 때만 읽어요\n\n"
            "나중에 ⚙ → 화면 → 가벼운 모드 에서 언제든 바꿀 수 있어요.", parent=self.root, yes="가벼운 모드로", no="그대로 쓸게요")
        if yes:
            self.set_lite(True)
        else:
            K.save_state(lite_asked=True)

    @staticmethod
    def mask_private(text):
        """기록에 섞일 수 있는 개인 정보를 가린다 — 작은따옴표 안(인증서 이름 등) · 윈도우 사용자 폴더 이름 · 메일 주소 · 6자리 이상 숫자."""
        text = re.sub(r"'[^']*'", "'***'", text)
        text = re.sub(r"(?i)([A-Za-z]:\\Users\\)[^\\/\s]+", r"\1***", text)
        text = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "***@***", text)
        return re.sub(r"\d{6,}", "******", text)

    def support_text(self):
        import platform
        try:
            lines = K.LOG.read_text(encoding="utf-8").splitlines()[-30:] if K.LOG.exists() else []
        except Exception:
            lines = []
        head = [
            "[업무위젯 문제 해결용 기록]",
            "위젯 버전: v%s" % (UPD.local_version(KIT) if UPD else "?"),
            "윈도우: %s · 파이썬 %s" % (platform.platform(), platform.python_version()),
            "화면 배율: %d%% · 위젯 크기: %d%%" % (round(DPI * 100), UI_PCT),
            "설정(지역·인증서): %s" % ("있음" if K.configured() else "없음"),
            "브라우저: %s 사용 · 크롬 %s · 엣지 %s" % ("엣지" if browser_now() == "edge" else "크롬",
                                                 "있음" if browser_installed("chrome") else "없음",
                                                 "있음" if browser_installed("edge") else "없음"),
            "결재대기 알림: %s · 항상 위: %s" % ("켜짐" if self.notify_on else "꺼짐", "켜짐" if self.pinned else "꺼짐"),
            "--- 최근 기록 %d줄 (개인 정보는 *** 로 가렸어요) ---" % len(lines),
        ]
        return self.mask_private("\n".join(head + lines))

    def copy_support(self):
        try:
            txt = self.support_text()
            self.root.clipboard_clear()
            self.root.clipboard_append(txt)
            self.root.update()                                  # 창이 닫혀도 클립보드가 남도록 바로 넘긴다
            self.say("✅ 기록을 복사했어요 — 메신저에 붙여넣기(Ctrl+V) 하세요", "#00754A")
        except Exception as e:
            K.log_line("업무위젯 기록 복사 오류 %r" % e)
            self.say("기록을 복사하지 못했어요", "#c82014")

    def toggle_dje_auto(self):
        self.dje_auto = self.dje_auto_var.get()
        K.save_state(dje_autostart=self.dje_auto)
        self.say("다음부터 위젯을 켜면 DJE 메신저에 자동 로그인해요" if self.dje_auto else "DJE 메신저 자동 로그인을 껐어요",
                 "#00754A" if self.dje_auto else "#5c5c5c")

    def dje_watch(self, until):
        """DJE 메신저 창이 나타나기를 지켜보다가, 보이는 순간 로그인을 시작한다 (직접 켜지는 않는다 — 윈도우 시작 때 스스로 켜지는 경우용).
        지켜보기는 가벼운 창 확인뿐이라 다른 단추를 막지 않는다. 최대 10분만 지켜보고 그만둔다."""
        if not (self.dje_auto and is_daejeon()):
            return
        try:
            _user32.FindWindowW.restype = _wt.HWND
            _user32.IsWindowVisible.argtypes = [_wt.HWND]
            hwnd = _user32.FindWindowW("TFM_ucware_main.UnicodeClass", None)
            seen = bool(hwnd) and bool(_user32.IsWindowVisible(hwnd))
        except Exception:
            return
        if seen:
            if not self.dje_busy and self.busy != "업데이트 중":
                self.click("dje")               # 켜져 있으면 바로 로그인 (이미 로그인돼 있으면 스크립트가 알아서 건너뜀)
                return
        if time.time() < until:
            self.root.after(300, lambda: self.dje_watch(until))


    def on_browser(self):
        kind = self.browser_var.get()
        before = browser_now()
        K.save_state(browser=kind)
        name = "엣지" if kind == "edge" else "크롬"
        if kind == before:
            self.say("지금도 %s로 열고 있어요" % name, "#5c5c5c")
        else:
            self.say("✅ 이제 %s로 열어요 — 다음 단추부터 (처음 한 번은 다시 로그인)" % name, "#00754A")

    def toggle_notify(self):
        self.notify_on = self.notify_var.get()
        K.save_state(notify_sanctn=self.notify_on)
        self.say("결재대기 알림을 켰어요" if self.notify_on else "결재대기 알림을 껐어요", "#00754A" if self.notify_on else "#5c5c5c")

    def counts_loop(self):
        """켠 지 5분 뒤 1차, 10분 뒤 2차, 그 뒤로 30분마다 결재대기·기관접수대기를 한 번에 읽는다 (check_counts.py · 파이썬·크롬 연결을 한 번만 띄운다).
        다른 작업 중이라 못 읽었으면 1분 뒤 다시 본다(그 차례는 세지 않는다)."""
        if not self.refresh_counts():
            self.root.after(60_000, self.counts_loop)
            return
        n = getattr(self, "counts_n", 0)
        self.counts_n = n + 1
        self.root.after(COUNTS_SECOND_GAP_MS if n == 0 else SANCTN_EVERY_MS, self.counts_loop)

    def refresh_counts_now(self):
        self.refresh_counts(manual=True)

    def refresh_counts(self, manual=False):
        """다른 작업과 겹친 경우에만 자동 조회를 1분 미룬다."""
        if self.sanctn_busy or self.jeopsu_busy or self.busy:
            if manual:
                self.say("다른 작업이 끝난 뒤 다시 눌러 주세요")
            return False
        script = KIT / "check_counts.py"
        if not K.configured():
            if manual:
                self.say("⚙ → 환경설정 (지역·인증서·암호)부터 해 주세요")
            return True
        if not (KIT / ".venv" / "Scripts" / "python.exe").is_file() or not script.is_file():
            if manual:
                self.say("조회 파일이 없어요 · 위젯을 다시 설치해 주세요")
            return True
        if manual:
            self.say("결재대기·기관접수 숫자를 읽고 있어요…", "#5c5c5c")
        self.count_manual = manual
        self.sanctn_busy = self.jeopsu_busy = True
        self.sanctn_cv.itemconfigure(self.sanctn_num, fill="#a8a49b")
        self.jeopsu_cv.itemconfigure(self.jeopsu_num, fill="#a8a49b")
        threading.Thread(target=self.run_counts, args=(script,), daemon=True).start()
        return True

    def run_counts(self, script):
        got = {"SANCTN": None, "JEOPSU": None}
        why = {"SANCTN": "원인 출력 없음", "JEOPSU": "원인 출력 없음"}
        try:
            if not chrome_up():
                raise _ChromeOff
            p = subprocess.run([str(K.PY), "-X", "utf8", str(script)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=K.ENV, cwd=str(KIT), creationflags=K.NO_WINDOW, timeout=150)
            for l in (l.strip() for l in p.stdout.splitlines()):
                for tag in got:
                    if l.startswith(tag + " "):
                        try:
                            got[tag] = json.loads(l[len(tag) + 1:])
                        except ValueError:
                            pass
                    elif l.startswith("❌" + tag + " "):
                        why[tag] = re.sub(r"'[^']*'", "'***'", l[len(tag) + 2:])[:100]     # 작은따옴표 안(인증서 이름 등)은 가린다
        except _ChromeOff:
            why = dict.fromkeys(why, CHROME_OFF)
        except Exception as e:
            why = dict.fromkeys(why, "실행하지 못했습니다: " + type(e).__name__)
        s, j = got["SANCTN"], got["JEOPSU"]
        try:
            s = (int(s["wait"]), int(s["urgent"])) if s else None
        except (KeyError, TypeError, ValueError):
            s = None
        try:
            j = {"wait": int(j["wait"]), "mine": int(j.get("mine") or 0), "due": j.get("due")} if j else None
        except (KeyError, TypeError, ValueError, AttributeError):
            j = None
        self.root.after(0, self.show_sanctn, s, why["SANCTN"], False)
        self.root.after(0, self.show_jeopsu, j, why["JEOPSU"], True)

    def record_count(self, key, result, reason):
        if result is not None:
            self.count_times[key] = datetime.now().strftime("%m/%d %H:%M")
            self.count_errors.pop(key, None)
        else:
            # 포털이 반환한 원문에는 개인 정보가 있을 수 있다.
            self.count_errors[key] = CHROME_OFF if reason == CHROME_OFF else "조회 실패 · 로그인 상태를 확인해 주세요"

    @staticmethod
    def due_color(due, today=None):
        """제출시기(종료일)가 다가올수록 검정 → 빨강. 6일 이상 남으면 검정, 5일 전부터 하루씩 줄 때마다 빨강 쪽으로, 당일·지난 뒤엔 완전한 빨강."""
        try:
            d = datetime.strptime(due[:10], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return WHITE if DARK else "#1a1a1a"
        left = (d - (today or datetime.now().date())).days
        if left > 5:
            return WHITE if DARK else "#1a1a1a"
        t = (6 - max(0, left)) / 6.0               # 5일 전 1/6 → 하루마다 조금씩 → 당일 1(완전한 빨강)
        a, b = (0x1a, 0x1a, 0x1a), (0xe0, 0x14, 0x14)
        if DARK:
            return themes.mix(WHITE, "#ff8375", t)
        return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))

    def paint_jeopsu(self):
        """내 접수(내담당)가 있으면 «내접수» 카드(내 건수 · 제출시기에 따라 검정→빨강), 없으면 «기관접수» 카드(기관접수대기 건수)."""
        if self.jeopsu_wait is None:
            return
        if self.jeopsu_mine > 0:
            self.jeopsu_cv.itemconfigure(self.jeopsu_lab, text="내접수" if CUSTOM else "교데통\n내접수")
            self.jeopsu_cv.itemconfigure(self.jeopsu_num, text=str(self.jeopsu_mine), **count_font(self.jeopsu_mine), fill=self.due_color(self.jeopsu_due))
        else:
            self.jeopsu_cv.itemconfigure(self.jeopsu_lab, text="기관접수" if CUSTOM else "교데통\n기관접수")
            self.jeopsu_cv.itemconfigure(self.jeopsu_num, text=str(self.jeopsu_wait), **count_font(self.jeopsu_wait), fill="#2b5148" if self.jeopsu_wait and not CUSTOM else GREEN)

    def show_jeopsu(self, res, reason, from_check):
        if from_check or res is not None:
            self.record_count("jeopsu", res, reason)
        if from_check and getattr(self, "count_manual", False):
            self.count_manual = False
            failed = [name for k, name in (("sanctn", "결재대기"), ("jeopsu", "기관접수")) if k in self.count_errors]
            if failed:
                self.say("·".join(failed) + " 조회 실패 · 카드에 마우스를 올려 확인하세요")
            else:
                self.say("결재대기·기관접수 조회 완료", "#00754A")
        if from_check:
            self.jeopsu_busy = False
        if isinstance(res, int):                         # 숫자만 온 경우(예전 형식) = 기관접수대기 건수
            res = {"wait": res, "mine": 0, "due": None}
        if res is not None:
            old = (self.jeopsu_mine, self.jeopsu_due)
            self.jeopsu_wait, self.jeopsu_mine = res["wait"], res["mine"]
            if res.get("due") or not res["mine"] or res["mine"] != old[0]:      # 화면을 열며 읽은 값엔 종료일이 없다 → 건수가 그대로면 아는 종료일을 유지
                self.jeopsu_due = res.get("due") if res["mine"] else None
            self.paint_jeopsu()
            self.jeopsu_why = None
        elif from_check:
            self.jeopsu_wait, self.jeopsu_mine, self.jeopsu_due = None, 0, None
            self.jeopsu_cv.itemconfigure(self.jeopsu_lab, text="기관접수" if CUSTOM else "교데통\n기관접수")
            self.jeopsu_cv.itemconfigure(self.jeopsu_num, text="--", fill="#a8a49b")
            if reason != getattr(self, "jeopsu_why", None):      # 같은 까닭은 한 번만 남긴다 (30분마다 쌓여 기록 300줄을 덮지 않게)
                K.log_line("업무위젯 기관접수대기 못 읽음: " + reason)
            self.jeopsu_why = reason

    # ── 자동 업데이트 (work_widget_update.py: 서명 확인 → 받기 → 덮어쓰기 → 위젯 다시 켜기) ──
    def check_update(self, manual=False):
        if UPD is None or self.upd_busy:
            if manual:
                self.say("업데이트 기능이 없는 버전이에요 — 설치 파일로 한 번 다시 설치해 주세요" if UPD is None else "업데이트 확인 중이에요")
            return
        self.upd_busy = True
        if manual:
            self.upd_popup("🔄 업데이트 확인 중", "잠시만 기다려 주세요…", "#00754A")

        def work():
            try:
                m = UPD.check(KIT)
                self.root.after(0, self.got_update, m, "", manual)
            except Exception as e:
                self.root.after(0, self.got_update, None, (str(e).splitlines() or [type(e).__name__])[0][:80], manual)
        threading.Thread(target=work, daemon=True).start()

    def got_update(self, m, err, manual):
        self.upd_busy = False
        if err:
            K.log_line("업무위젯 업데이트 확인 실패: " + err)
            if manual:
                self.upd_popup("⚠ 업데이트 확인 실패", "인터넷 연결을 확인해 주세요", "#c82014", 5000)
            return
        self.upd_start_pending = False
        try:
            K.save_state(update_checked=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        except Exception as e:                              # 확인한 시각을 못 적어도 업데이트는 이어서 한다
            K.log_line("업무위젯 업데이트 확인 시각 저장 오류 %s" % type(e).__name__)
        if not m:
            if manual:
                self.upd_popup("✅ 최신 버전", "지금 v%s 를 쓰고 있어요" % UPD.local_version(KIT), "#00754A", 3000)
            return
        self.apply_update(m, manual)

    def apply_update(self, m, manual=False):
        if self.busy or self.dje_busy or self.sanctn_busy or self.jeopsu_busy:     # 로그인·화면 열기·건수 읽기 중이면 잠깐 뒤에 다시 (직접 눌렀으면 15초, 자동이면 1분)
            if manual:
                self.upd_popup("⏳ 업데이트 대기", "하던 작업이 끝나면 v%s 로 바로 업데이트할게요" % m["version"], "#5c5c5c")
            self.upd_busy = True                      # 기다리는 동안 다른 확인이 또 시작되지 않게
            self.root.after(15_000 if manual else 60_000, self.apply_update, m, manual)
            return
        self.busy = "업데이트 중"
        self.upd_busy = True
        for preload in LAZY_PRELOAD:              # 교체 도중·직후에 새 파일을 섞어 읽지 않게 미리 읽어 둔다
            preload()
        self.upd_popup("⬇ 업데이트 중", "v%s 로 바꾸고 있어요 · 끝나면 위젯이 다시 켜져요" % m["version"], "#00754A")

        stage = "새 버전 받는 중"

        def progress(message):
            nonlocal stage
            stage = message
            self.say("⏳ " + message + "…", "#5c5c5c")

        def watchdog():
            self.upd_popup("⏳ " + stage, "업데이트가 끝날 때까지 업무 실행은 잠시 기다려 주세요", "#b7791f", 8000)

        timer = self.root.after(180_000, watchdog)

        def finish(success):
            self.root.after_cancel(timer)
            self.busy = None
            self.upd_busy = False
            if success:
                self.close_upd_popup()
                self.say("업데이트 완료 · 다시 시작합니다", "#00754A")
                self.relaunch_after_update()
            else:
                self.say("업데이트를 완료하지 못했어요")
                self.upd_popup("⚠ 업데이트 실패", "문제 해결용 기록을 확인해 주세요", "#c82014", 6000)

        def work():
            try:
                UPD.apply(KIT, m, lambda s: self.root.after(0, progress, s))
            except Exception as e:
                msg = (str(e).splitlines() or [type(e).__name__])[0][:80]
                K.log_line("업무위젯 업데이트 실패: " + msg)
                self.root.after(0, finish, False)
            else:
                self.root.after(0, finish, True)
        threading.Thread(target=work, daemon=True).start()

    def relaunch_after_update(self):
        try:
            self.relaunch()
        except OSError as exc:
            K.log_line("업무위젯 재시작 실패 " + type(exc).__name__)
            self.say("업데이트 적용 완료 · 위젯을 다시 켜 주세요")
            self.upd_popup("자동 재시작 실패", "위젯을 종료한 뒤 바로가기로 다시 켜 주세요", "#b7791f")

    def retry_relaunch(self):
        # 저장 재시도는 메모 줄에서 처리한다. 편집 중이거나 다른 작업 중이면 기다린다.
        if self.memo_strip.dirty or self.busy or self.dje_busy or self.jeopsu_busy or self.sanctn_busy or self.upd_busy:
            self.root.after(5000, self.retry_relaunch)
            return
        self.relaunch_after_update()

    def relaunch(self):
        """저장한 뒤에만 새 프로세스를 예약한다."""
        if not self.prepare_exit():
            if self.memo_strip is not None and self.memo_strip.dirty:
                self.root.after(11000, self.retry_relaunch)
            return
        pyw = str(K.PY.with_name("pythonw.exe"))
        # 위젯이 닫힌 뒤의 실패는 예약한 프로세스에서 직접 알린다.
        code = """import ctypes, subprocess, sys, time
time.sleep(3)
try:
    child = subprocess.Popen([sys.argv[1], sys.argv[2]], cwd=sys.argv[3], creationflags=0x08000000|0x00000200)
    failed = child.wait(timeout=5) != 0
except subprocess.TimeoutExpired:
    failed = False
except OSError:
    failed = True
if failed:
    ctypes.windll.user32.MessageBoxW(None, "자동 재시작에 실패했습니다. 업무위젯 바로가기로 다시 켜 주세요.", "업무위젯", 0x10030)
"""
        args = [pyw, "-c", code, pyw, str(HERE0 / "바로가기위젯.pyw"), str(HERE0)]
        base = 0x08000000 | 0x00000200          # 창 없음 · 새 프로세스 그룹
        try:
            subprocess.Popen(args, cwd=str(HERE0), creationflags=base | 0x01000000, close_fds=True)
        except OSError:
            subprocess.Popen(args, cwd=str(HERE0), creationflags=base, close_fds=True)
        self.finish_exit()

    def upd_popup(self, title, sub="", color="#00754A", close_ms=None):
        """위젯 위에 작은 업데이트 알림 창을 띄운다 (같은 창을 계속 바꿔 쓴다 · 누르면 닫힘)."""
        try:
            pop = getattr(self, "_upd_pop", None)
            if pop is None or not pop.winfo_exists():
                pop = tk.Toplevel(self.root)
                pop.overrideredirect(True)
                pop.attributes("-topmost", True)
                inner = tk.Frame(pop, bg=POPUP["bg"])
                inner.pack(padx=2, pady=2)
                pop._t = tk.Label(inner, font=F(12, True), padx=px(22), pady=px(10))
                pop._t.pack(fill="x", pady=(0, px(9)))
                pop._s = tk.Label(inner, bg=POPUP["bg"], fg=STYLE.muted, font=F(9), wraplength=px(390))
                pop._s.pack(padx=px(22), pady=(0, px(14)))
                for w in (pop, inner, pop._t, pop._s):
                    w.bind("<Button-1>", lambda e: self.close_upd_popup())
                self._upd_pop = pop
                if MEMO is not None:
                    try:
                        MEMO.make_round(pop, px(12))
                    except Exception:
                        pass
            tone = {"#c82014": POPUP["danger"], "#b7791f": POPUP["warning"],
                    "#5c5c5c": STYLE.muted}.get(color, GREEN)
            pop.configure(bg=tone)
            pop._t.configure(text=title, fg=tone, bg=POPUP["warning_bg"] if color == "#c82014" else POPUP["head"])
            pop._s.configure(text=sub)
            pop.update_idletasks()
            w, h = pop.winfo_reqwidth(), pop.winfo_reqheight()
            x = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
            y = self.root.winfo_rooty() + (self.root.winfo_height() - h) // 2
            x, y = K.fit_on_screen(x, y, w, h)
            pop.geometry("+%d+%d" % (x, y))
            pop.deiconify()
            pop.lift()
            if getattr(self, "_upd_pop_after", None):
                self.root.after_cancel(self._upd_pop_after)
                self._upd_pop_after = None
            if close_ms:
                self._upd_pop_after = self.root.after(close_ms, self.close_upd_popup)
        except Exception:
            self.say(title + (" — " + sub if sub else ""), color)

    def close_upd_popup(self):
        # 클릭으로 먼저 닫았을 때 남은 예약이 다음 알림을 닫지 않도록 한다.
        pending = getattr(self, "_upd_pop_after", None)
        if pending:
            self.root.after_cancel(pending)
        self._upd_pop_after = None
        pop = getattr(self, "_upd_pop", None)
        if pop is not None:
            try:
                pop.destroy()
            except Exception:
                pass
        self._upd_pop = None

    def update_due(self, now=None):
        """켠 뒤 아직 확인에 성공하지 못했거나, 정오가 지났는데 오늘 정오 이후로 확인한 적이 없으면 True."""
        if getattr(self, "upd_start_pending", True):
            return True
        now = now or datetime.now()
        if now.hour < UPDATE_HOUR:
            return False
        noon = now.strftime("%Y-%m-%d ") + "%02d:00:00" % UPDATE_HOUR
        return str(K.load_state().get("update_checked") or "") < noon      # 예전 형식("YYYY-MM-DD")도 정오 전으로 친다

    def update_loop(self):
        try:
            if self.update_due() and not self.upd_busy:
                self.check_update()               # 날짜는 확인에 성공했을 때(got_update)만 기록 → 실패하면 다음 점검 때 다시 시도
        finally:
            self.root.after(UPDATE_POLL_MS, self.update_loop)

    # ── 보이기·종료 ──
    def hwnd(self):
        try:
            return int(self.root.wm_frame(), 16)
        except Exception:
            return 0

    def keep_visible(self, raise_=False):
        if self.mini is not None:
            return
        if self.folded:                          # 접힌 동안은 본 창을 되살리지 않고 단추만 화면 안에 둔다
            self.keep_bubble_visible()
            return
        try:
            self.root.update_idletasks()
            if self.root.state() != "normal":
                self.root.deiconify()
            x, y = self.root.winfo_x(), self.root.winfo_y()
            nx, ny = K.fit_on_screen(x, y, self.root.winfo_width(), self.root.winfo_height())
            if (nx, ny) != (x, y):
                self.root.geometry("+%d+%d" % (nx, ny))
                self.cal_lift = 0                # 화면 안으로 옮긴 자리가 새 제자리
            if raise_:
                self.root.attributes("-topmost", True)
                self.root.lift()
                if not self.pinned:
                    self.root.attributes("-topmost", False)      # 한 번 앞으로만 꺼내고 항상 위는 다시 끈다
        except Exception as e:
            K.log_line("업무위젯 keep_visible 오류 %r" % e)

    def toggle_pin(self):
        self.pinned = not self.pinned
        self.root.attributes("-topmost", self.pinned)
        self.pin_label.configure(fg=STYLE.muted if self.pinned else "#b5b0a5")
        K.save_state(pinned=self.pinned)

    def open_setup(self):
        subprocess.Popen([str(K.PY.with_name("pythonw.exe")), str(K.HERE / "바로가기_설정창.pyw")], cwd=str(K.HERE), env=K.ENV)
        self.say("설정 창에서 마쳐 주세요", "#5c5c5c")

    # ── 시스템 트레이로 내리기 / 되살리기 ──
    def minimize(self):
        """위젯을 숨기고 시스템 트레이(작업표시줄 오른쪽 아래)에 아이콘을 둔다. 아이콘을 누르면 되살아난다."""
        if self.mini is not None:
            return
        if self.cal is not None:
            self.cal.close_popup()
        if self.folded:                          # 접힌 단추에서 «닫기»: 단추를 거두고, 되살릴 때 단추 자리에 맞춰 펼쳐지게 둔다
            if not self.tray.add():
                return
            b = self.bubble
            x, y = K.fit_on_screen(b.winfo_x() + BUB - SIZE_W, b.winfo_y(), SIZE_W, self.root.winfo_height())
            fid = self.fade_ids.pop(str(b), None)
            if fid is not None:
                self.root.after_cancel(fid)
            b.withdraw()
            self.folded = False
            self.root.attributes("-alpha", self.opacity)      # 접을 때 0 으로 내린 투명도를 되돌려 둔다
            self.root.geometry("+%d+%d" % (x, y))
            self.mini = True
            try:
                K.save_state(x=x, y=y + self.cal_lift)    # 숨긴 창의 winfo_x 는 바로 안 바뀌므로 계산한 자리를 그대로 적는다 (달력으로 올린 만큼은 빼고)
            except Exception:
                pass
            return
        self.close_sub()
        self.save_pos()
        if not self.tray.add():
            self.say("트레이 아이콘을 만들지 못했어요", "#c82014")
            return
        self.mini = True
        self.root.withdraw()

    def restore(self):
        if self.folded:                          # 트레이 아이콘·바로가기를 누르면 접힌 위젯도 펼친다
            self.unfold()
        if self.mini is None:
            return
        self.mini = None
        self.root.deiconify()
        self.keep_visible(raise_=True)

    # ── 자동 접기: 안 쓰는 동안 작은 둥근 단추로 · 단추를 누르면 펼치기 (둘 다 투명도로 서서히) ──
    def fold_custom_label(self):
        m = int(self.fold_after)
        return ("직접: %d분 동안 안 쓰면 (바꾸기…)" % m) if m and m not in FOLD_CHOICES else "직접 정하기…"

    def on_fold_custom(self):
        """자동 접기 시간을 분 단위로 직접 적는다 (1~600분). 취소하면 그대로."""
        from tkinter import simpledialog
        now = int(self.fold_after)
        v = simpledialog.askinteger("자동 접기", "몇 분 동안 안 쓰면 접을까요? (1~600)", parent=self.root,
                                    initialvalue=now if now else 15, minvalue=1, maxvalue=600)
        if v is None:                                    # 취소 → 원래 고른 칸으로
            self.fold_var.set(now if now in FOLD_CHOICES else -1)
            return
        self.fold_var.set(v if v in FOLD_CHOICES else -1)
        self.set_fold(v)

    def on_fold(self):
        self.set_fold(max(0, self.fold_var.get()))

    def set_fold(self, mins):
        self.fold_after = float(mins)
        try:
            if self.fold_custom_btn is not None and self.fold_custom_btn.winfo_exists():
                self.fold_custom_btn.configure(text=self.fold_custom_label())
        except tk.TclError:
            pass
        K.save_state(fold_after=int(self.fold_after))
        self.last_active = time.monotonic()
        self.say("자동 접기를 껐어요" if not self.fold_after else
                 "%d분 동안 안 쓰면 작은 단추로 접혀요" % self.fold_after, "#5c5c5c")

    def fold_blocked(self):
        """지금 접으면 안 되는 때 — 쓰는 중으로 본다."""
        if self.dragging or self.arranging or self.sub_open or self.busy or self.dje_busy or self.menu_open or self.bdrag:
            return True
        if self.root.state() != "normal":
            return True
        mx, my = self.root.winfo_pointerxy()      # 마우스가 위젯 위에 있으면 쓰는 중
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if x <= mx < x + self.root.winfo_width() and y <= my < y + self.root.winfo_height():
            return True
        for w in self.root.winfo_children():      # 신청 창·메뉴 고르기·결과 창 같은 작은 창이 떠 있으면 접지 않는다
            if isinstance(w, tk.Toplevel) and w is not self.bubble and w is not self.tip and w.winfo_ismapped() \
                    and w is not getattr(self, "_connect_pop", None):
                return True
        return False

    def fold_watch(self):
        """poll(0.4초마다)에서 부른다."""
        if self.folded or self.mini is not None:
            return
        now = time.monotonic()
        if self.fold_after <= 0 or self.fold_blocked():
            self.last_active = now
        elif now - self.last_active >= self.fold_after * 60:
            self.fold()

    def fade(self, win, a0, a1, ms, done=None):
        """win 의 투명도를 a0 → a1 로 ms 동안 바꾼다. 같은 창에 새 페이드가 오면 앞의 것(과 그 done)은 취소."""
        key = str(win)
        old = self.fade_ids.pop(key, None)
        if old is not None:
            self.root.after_cancel(old)
        steps = 0 if LITE else max(1, ms // FADE_STEP_MS)     # 가벼운 모드: 한 번에 바꾼다

        def step(i):
            t = i / steps if steps else 1.0
            t = t * t * (3 - 2 * t)                # 처음·끝을 부드럽게
            try:
                win.attributes("-alpha", a0 + (a1 - a0) * t)
            except tk.TclError:
                self.fade_ids.pop(key, None)
                return
            if i < steps:
                self.fade_ids[key] = self.root.after(FADE_STEP_MS, step, i + 1)
            else:
                self.fade_ids.pop(key, None)
                if done:
                    done()
        step(0)

    def make_bubble(self):
        b = tk.Toplevel(self.root)
        b.withdraw()
        b.overrideredirect(True)
        b.configure(bg=KEY)
        b.attributes("-transparentcolor", KEY)
        c = tk.Canvas(b, width=BUB, height=BUB, bg=KEY, highlightthickness=0, cursor="hand2")
        c.pack()
        c.bind("<ButtonPress-1>", self.bub_press)
        c.bind("<B1-Motion>", self.bub_motion)
        c.bind("<ButtonRelease-1>", self.bub_release)
        c.bind("<Button-3>", lambda e: self.bubble_popup(e.x_root, e.y_root))
        self.bubble, self.bubble_cv = b, c
        self.bm = tk.Menu(b, tearoff=0, font=F(10))     # 접힌 단추 오른쪽 클릭: 펼치기 / 닫기(트레이) / 종료
        self.bm.add_command(label="펼치기", command=self.unfold)
        self.bm.add_command(label="닫기 (트레이로 내리기)", command=self.minimize)
        self.bm.add_separator()
        self.bm.add_command(label="종료 (위젯 완전 종료)", command=self.quit_from_menu)

    def bubble_popup(self, x, y):
        self._pop_t = time.monotonic()
        try:
            self.bm.tk_popup(x, y)
        finally:
            self.bm.grab_release()
        self.paint_bubble()

    def paint_bubble(self):
        """접힌 단추: 결재대기가 있으면 그 수를 (긴급 = 붉게, 일반 = 노랗게), 없으면 «업무»."""
        if self.bubble is None:
            return
        c, s = self.bubble_cv, BUB
        c.delete("all")
        c.create_oval(1, 1, s - 2, s - 2, fill=PANEL, outline=BORDER, width=1)
        wait, urgent = self.sanctn_badge or (0, 0)
        if wait:
            fill, edge, color = ("#fde3df", "#c82014", "#c82014") if urgent else ("#fff0c2", "#e0a526", "#b7791f")
            c.create_oval(px(5), px(5), s - px(6), s - px(6), fill=fill, outline=edge, width=2)
            c.create_text(s // 2, s // 2, text=str(wait) if wait < 100 else "99+", fill=color, font=F(13 if wait < 100 else 10, True))
        else:
            c.create_oval(px(5), px(5), s - px(6), s - px(6), fill=SECOND_BG, outline=SECOND_EDGE, width=1)
            c.create_text(s // 2, s // 2, text="업무", fill=GREEN, font=F(9, True))

    def keep_bubble_visible(self):
        try:
            b = self.bubble
            if b is None or not b.winfo_exists():
                return
            if b.state() != "normal":
                b.deiconify()
            x, y = b.winfo_x(), b.winfo_y()
            nx, ny = K.fit_on_screen(x, y, BUB, BUB)
            if (nx, ny) != (x, y):
                b.geometry("+%d+%d" % (nx, ny))
        except Exception as e:
            K.log_line("업무위젯 접힌 단추 오류 %r" % e)

    def fold(self):
        if self.folded or self.mini is not None or self.root.state() != "normal":
            return
        self.close_sub()
        self.hide_tip()
        if self.cal is not None:
            self.cal.close_popup()
        self.save_pos()
        if self.bubble is None or not self.bubble.winfo_exists():
            self.make_bubble()
        self.paint_bubble()
        self.folded = True
        # 단추는 사용자가 마지막으로 끌어 둔 자리에 뜬다. 끌어 둔 적이 없으면 위젯의 오른쪽 위 모서리 자리 (펼칠 때는 단추 모서리에 맞춰 펼친다)
        if self.bub_pos is not None:
            bx, by = self.bub_pos
        else:
            bx, by = self.root.winfo_x() + self.root.winfo_width() - BUB, self.root.winfo_y()
        x, y = K.fit_on_screen(bx, by, BUB, BUB)

        def hidden():
            self.root.withdraw()
            b = self.bubble
            b.attributes("-alpha", 0.0)
            b.attributes("-topmost", self.pinned)
            b.geometry("+%d+%d" % (x, y))
            b.deiconify()
            b.lift()
            self.fade(b, 0.0, self.opacity, FADE_IN_MS)
        self.fade(self.root, self.opacity, 0.0, FADE_OUT_MS, hidden)

    def bubble_home(self):
        """접힌 단추의 오른쪽 위 모서리에 맞춘 위젯 자리 (펼칠 때 · 종료할 때 · 단추를 옮겼을 때)"""
        b = self.bubble
        return K.fit_on_screen(b.winfo_x() + BUB - SIZE_W, b.winfo_y(), SIZE_W, self.root.winfo_height())

    def unfold(self):
        if not self.folded:
            return
        self.folded = False
        self.last_active = time.monotonic()
        b = self.bubble
        x, y = self.bubble_home()
        try:
            a = float(b.attributes("-alpha"))
        except Exception:
            a = self.opacity
        self.fade(b, a, 0.0, FADE_OUT_MS // 2 + 25, b.withdraw)
        self.root.attributes("-alpha", 0.0)
        self.root.geometry("+%d+%d" % (x, y))
        self.root.deiconify()
        self.root.attributes("-topmost", True)          # 단추 창이 사라지며 포커스가 아래 창으로 넘어가도 위젯이 뒤로 밀리지 않게, 한 번 맨 앞으로 올린다
        self.root.lift()
        if not self.pinned:
            self.root.after(300, lambda: self.root.attributes("-topmost", self.pinned))     # 항상 위는 원래대로
        self.tick_now()
        self.fade(self.root, 0.0, self.opacity, FADE_IN_MS, self.save_pos)

    def bub_press(self, e):
        self.bdrag = (e.x_root, e.y_root, self.bubble.winfo_x(), self.bubble.winfo_y(), False)

    def bub_motion(self, e):
        if not self.bdrag:
            return
        sx, sy, wx, wy, moved = self.bdrag
        dx, dy = e.x_root - sx, e.y_root - sy
        if not moved and abs(dx) + abs(dy) < px(4):     # 조금 흔들린 것은 누름으로 본다
            return
        self.bdrag = (sx, sy, wx, wy, True)
        self.bubble.geometry("+%d+%d" % (wx + dx, wy + dy))

    def bub_release(self, e):
        if self.bdrag is None:                   # 단추 위에서 누르지 않은 떼기 (✕ 를 누른 채 있다가 단추가 그 자리에 뜬 경우) — 펼치지 않는다
            return
        moved = self.bdrag[4]
        self.bdrag = None
        if moved:
            self.cal_lift = 0                    # 단추를 옮겼으면 펼칠 자리가 새 제자리
            self.keep_bubble_visible()
            try:
                hx, hy = self.bubble_home()
                bx, by = self.bubble.winfo_x(), self.bubble.winfo_y()
                self.bub_pos = (bx, by)
                K.save_state(x=hx, y=hy, bub_x=bx, bub_y=by)   # 위젯을 다시 켜도 단추를 둔 자리 · 그 자리에서 펼쳐지는 위젯 자리
            except Exception:
                pass
        else:
            self.unfold()

    def drain_tray(self):
        try:
            while True:
                ev = self.tray.q.get_nowait()
                if ev == "show":
                    self.restore()
                    self.keep_visible(raise_=True)
                elif ev == "auto":
                    self.auto_var.set(not self.auto_var.get())
                    self.toggle_autostart()
                elif ev == "quit":
                    if self.quit():
                        return
        except queue.Empty:
            pass
        except Exception as e:
            K.log_line("업무위젯 트레이 오류 %r" % e)
        self.root.after(150, self.drain_tray)

    # ── 환경설정 메뉴 · 윈도우 시작 시 자동 실행 ──
    def popup(self, x, y):
        self.auto_var.set(self.autostart_on())
        self.auto_cache = self.auto_var.get()
        self._pop_t = time.monotonic()
        self.menu_open = True                    # 메뉴가 떠 있는 동안은 접지 않는다 (윈도우에서 tk_popup 은 메뉴가 닫힐 때 돌아온다)
        try:
            self.m.tk_popup(x, y)
        finally:
            self.menu_open = False
            self.last_active = time.monotonic()

    def quit_from_menu(self):
        """메뉴에서 «위젯 완전 종료»: 메뉴가 뜬 직후(0.4초 안)의 눌림은 실수로 보고 무시하고, 그 뒤에도 한 번 묻는다."""
        if time.monotonic() - getattr(self, "_pop_t", 0) < 0.4:
            return
        try:
            parent = self.bubble if self.folded else self.root     # 접힌 동안 본 창은 숨어 있으니 단추 위에 묻는다
            if not self.ask("업무위젯", "위젯을 완전히 끝낼까요?\n(작게 접으려면 ✕, 트레이로 내리려면 – 를 누르세요)", parent=parent, yes="끝내기", no="취소"):
                return
        except Exception:
            pass
        self.quit()

    # 바로가기 이름·아이콘 (이름은 «업무위젯», 예전 이름이 있으면 새 이름으로 바꿔 준다)
    LNK_NAME = "업무위젯.lnk"
    OLD_LNK = "나이스 에듀파인 바로가기.lnk"

    _folder_cache = {}

    @staticmethod
    def special_folder(kind):
        """kind: 'Startup' | 'Desktop' — 윈도우가 실제로 쓰는 폴더(OneDrive로 옮겨진 바탕화면 포함)."""
        d = Widget._folder_cache.get(kind)
        if d is None:
            d = ""
            try:                                     # 윈도우 API 로 바로 묻는다 (PowerShell 을 띄우지 않아 메뉴가 늦게 열리지 않는다)
                buf = K.ctypes.create_unicode_buffer(520)
                csidl = {"Startup": 0x0007, "Desktop": 0x0010}[kind]
                if K.ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf) == 0:
                    d = buf.value.strip()
            except Exception:
                d = ""
            if d:
                Widget._folder_cache[kind] = d
        if d:
            return Path(d)
        if kind == "Startup":
            return Path(K.os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        return Path(K.os.environ["USERPROFILE"]) / "Desktop"

    def make_lnk(self, lnk):
        pyw = K.PY.with_name("pythonw.exe")
        target = HERE0 / "바로가기위젯.pyw"
        ico = HERE0 / "업무위젯.ico"
        icon = ico if ico.exists() else pyw
        ps = ('$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:WW_LNK); $s.TargetPath=$env:WW_PYW; '
              "$s.Arguments='\"' + $env:WW_TARGET + '\"'; $s.WorkingDirectory=$env:WW_DIR; $s.IconLocation=$env:WW_ICON + ',0'; "
              '$s.Description="업무위젯"; $s.Save()')
        env = dict(K.ENV, WW_LNK=str(lnk), WW_PYW=str(pyw), WW_TARGET=str(target), WW_DIR=str(HERE0), WW_ICON=str(icon))
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True, creationflags=0x08000000, timeout=20, env=env)

    def startup_lnk(self):
        return self.special_folder("Startup") / self.LNK_NAME

    def autostart_on(self):
        try:
            d = self.special_folder("Startup")
            return (d / self.LNK_NAME).exists() or (d / self.OLD_LNK).exists()
        except Exception:
            return False

    def migrate_shortcuts(self):
        """예전 이름(나이스 에듀파인 바로가기)의 바로가기를 «업무위젯» 이름·새 아이콘으로 바꾼다 (한 번이면 충분, 실패해도 무시)."""
        try:
            for kind in ("Desktop", "Startup"):
                d = self.special_folder(kind)
                old = d / self.OLD_LNK
                if old.exists():
                    self.make_lnk(d / self.LNK_NAME)
                    old.unlink(missing_ok=True)
        except Exception as e:
            K.log_line("업무위젯 바로가기 이름 바꾸기 오류 %r" % e)

    def toggle_autostart(self):
        try:
            d = self.special_folder("Startup")
            if self.auto_var.get():
                self.make_lnk(d / self.LNK_NAME)
                (d / self.OLD_LNK).unlink(missing_ok=True)
                self.say("윈도우를 켜면 위젯이 자동으로 떠요", "#00754A")
            else:
                (d / self.LNK_NAME).unlink(missing_ok=True)
                (d / self.OLD_LNK).unlink(missing_ok=True)
                self.say("자동 실행을 껐어요", "#5c5c5c")
        except Exception as e:
            K.log_line("업무위젯 자동실행 설정 오류 %r" % e)
            self.auto_var.set(self.autostart_on())
            self.say("자동 실행을 바꾸지 못했어요", "#c82014")
        self.auto_cache = self.auto_var.get()

    def prepare_exit(self):
        if self.busy == "업데이트 중":
            self.upd_popup("업데이트 중", "끝난 뒤 종료해 주세요", "#b7791f", 5000)
            return False
        if self.memo_strip is not None and not self.memo_strip.flush():
            self.say("메모 저장 대기 중 · 잠시 후 다시 시도합니다")
            return False
        return True

    def quit(self):
        if not self.prepare_exit():
            return False
        self.finish_exit()
        return True

    def finish_exit(self):
        if self.folded and self.bubble is not None:     # 접힌 채 끝내면 숨은 본 창의 옛 자리가 아니라 단추 자리를 적는다
            try:
                hx, hy = self.bubble_home()
                K.save_state(x=hx, y=hy)
            except Exception:
                self.save_pos()
        else:
            self.save_pos()
        try:
            self.tray.remove()
        except Exception:
            pass
        self.root.destroy()

    def tick(self):
        self.root.after(1000 - datetime.now().microsecond // 1000, self.tick)
        if self.mini is not None or self.folded:     # 트레이에 내려 두거나 접은 동안은 시계 카드를 넘기지 않는다 (되살리면 다음 초에 맞춰진다)
            return
        self.tick_now()

    def tick_now(self):
        d = datetime.now()
        vals = {"md": "%d/%d" % (d.month, d.day), "mo": "%02d" % d.month, "dd": "%02d" % d.day, "wk": "월화수목금토일"[d.weekday()],
                "hh": "%02d" % d.hour, "mi": "%02d" % d.minute, "ss": "%02d" % d.second}
        for key, (cv, item) in self.clock.items():
            if not self.clock_vars[key].get():
                continue
            if key in self.cards:
                try:
                    self.cards[key].flip(vals[key])
                except Exception as e:             # Pillow 도 없고 조각 파일도 깨졌으면 그냥 숫자로
                    card = self.cards.pop(key)
                    K.log_line("업무위젯 시계 카드 %s 글자로 전환 %r" % (key, e))
                    try:
                        cv.itemconfigure(card.item, state="hidden")
                    except Exception:
                        pass
                    wide = key == "md"
                    item = cv.create_text(TILE // 2, px(24 if CUSTOM else 26), text=vals[key], fill=themes.digit_color(THEME, key),
                                          font=F(13 if wide else 18, True))
                    self.clock[key] = (cv, item)
            else:
                cv.itemconfigure(item, text=vals[key])
        if self.cal_on():                        # 자정이 지나면 오늘 표시를 옮긴다
            self.cal.tick(d.date())

    def poll(self):
        """바로가기를 또 눌렀는지(앞으로 나오기) · 2초마다 화면 밖·숨김 확인."""
        k = K.ctypes.windll.kernel32
        if self.ev_show and k.WaitForSingleObject(K.wt.HANDLE(self.ev_show), 0) == 0:
            self.restore()
            self.keep_visible(raise_=True)
            self.say("여기 있어요!", "#00754A")
            k.SetEvent(K.wt.HANDLE(self.ev_ack))
        self.ticks += 1
        if self.ticks % K.GUARD_EVERY == 0 and not self.dragging:
            self.keep_visible()
        try:
            self.fold_watch()
        except Exception as e:
            K.log_line("업무위젯 자동 접기 오류 %r" % e)
        self.root.after(1000 if LITE else 400, self.poll)      # 가벼운 모드: 1초마다 (화면 밖 확인은 5초마다)

    def mainloop(self):
        threading.Thread(target=self.migrate_shortcuts, daemon=True).start()
        self.tray.add()                                      # 위젯이 떠 있는 동안에도 트레이 아이콘을 항상 보인다
        self.drain_tray()
        self.root.after(200, self.keep_visible)
        if hasattr(self, "backup_loop"):
            self.root.after(30000, self.backup_loop)
        self.tick()
        self.poll()
        if self.dje_auto and is_daejeon() and K.configured():
            self.root.after(1_000, lambda: self.dje_watch(time.time() + 600))  # 켠 지 1초 뒤부터 DJE 메신저를 지켜보다 뜨면 자동 로그인 (체크했을 때만)
        if hasattr(self, "connect_loop"):
            self.root.after(3_000, self.connect_loop)       # DJE 메신저 접속 알림 (⚙ 에서 켰을 때만)
        if not LITE:                                         # 가벼운 모드는 자동으로 읽지 않는다 (칸 오른쪽 클릭 · 화면을 열 때만)
            self.root.after(COUNTS_FIRST_MS, self.counts_loop)   # 켠 지 5분 뒤 1차 읽기 → 10분 뒤 2차 → 이후 30분마다 — 결재대기·기관접수 한 번에
        elif K.configured():
            self.root.after(2_000, lambda: self.say("가벼운 모드 · 결재대기·기관접수 숫자는 칸을 오른쪽 클릭하면 읽어요", "#5c5c5c"))
        if not LITE and not K.load_state().get("lite_asked") and low_spec():
            self.root.after(5_000, self.ask_lite)            # 느린 PC면 처음 한 번만 가벼운 모드를 권한다
        if UPD is not None:
            self.root.after(120_000, self.update_loop)
            v = UPD.just_updated(KIT)
            if hasattr(self, "whatsnew_check"):
                self.root.after(1500, lambda: self.whatsnew_check(v))
            back = KIT / ".work_widget_recovered"         # 켤 때 끊긴 업데이트를 되돌렸으면 한 번 알린다
            try:
                msg = back.read_text(encoding="utf-8").strip()
                back.unlink()
            except OSError:
                msg = ""
            if msg:
                K.log_line("업무위젯 " + msg)
                self.root.after(1500, lambda: self.upd_popup("↩ 업데이트를 되돌렸어요", "지난 업데이트가 도중에 끊겨 이전 버전으로 돌아왔어요 · 곧 다시 받아요", "#b7791f", 6000))
        if not K.configured():
            self.root.after(800, lambda: self.say("⚙ → 환경설정 (지역·인증서·암호)부터 해 주세요", "#c82014"))
        self.root.mainloop()


def breakaway():
    """클로드(코드 화면)가 띄운 명령은 «잡(job)»으로 묶여 클로드가 끝나면 같이 죽는다 → 잡 밖으로 이 «업무위젯 파일»을 다시 띄우고 끝낸다.
    (원본의 breakaway 는 원본 파일을 다시 띄우므로 쓰지 않는다)"""
    if "--unjobbed" in sys.argv:
        return False
    try:
        k = K.ctypes.windll.kernel32
        injob = K.ctypes.c_int(0)
        if not k.IsProcessInJob(k.GetCurrentProcess(), None, K.ctypes.byref(injob)) or not injob.value:
            return False
        flags = 0x01000000 | 0x00000008 | 0x00000200          # CREATE_BREAKAWAY_FROM_JOB | DETACHED | NEW_PROCESS_GROUP
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--unjobbed"], cwd=str(HERE0), creationflags=flags,
                         close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


if __name__ == "__main__":
    if breakaway():
        sys.exit(0)
    if K.single_instance():      # 이미 떠 있다 → 그 위젯을 앞으로 꺼내고 나는 끝
        sys.exit(0)
    Widget().mainloop()
