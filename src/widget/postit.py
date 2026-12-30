# -*- coding: utf-8 -*-
"""업무위젯 포스트잇 메모.

위젯의 날짜 카드들 위 «메모 줄»에 메모마다 칩이 있고, 칩을 누르면 노란 포스트잇 창이 열리고 다시 누르면 닫힌다 (펼침 칸처럼).
포스트잇 안은 메모장(여러 줄 글) 또는 체크리스트로 고를 수 있고, ⏰ 로 날짜(직접 입력·달력)와 시각을 정하면 그때 알림 창을 띄우고 메모를 연다.
메모는 위젯 상태 파일(이 PC)에만 저장한다.
"""
import calendar
import ctypes
import re
import time
import tkinter as tk
import tkinter.font as tkfont
import uuid
from datetime import datetime, timedelta
from tkinter import messagebox
import widget_themes as themes

POPUP = themes.popup_palette("classic")

ADD_INK, MORE_INK = "#00754A", "#6b6b6b"
YEL = "#fff3c4"       # 포스트잇 바탕
YEL_D = "#f7e39a"     # 머리줄·열린 칩
EDGE = "#e2cd73"
INK = "#2b2b2b"
HINT = "#a39a73"
EMPTY_INK = HINT
DONE = "#a8a49b"
ALARM_EVERY = 1000   # 알림 시각을 몇 ms 마다 볼지 (시각은 분 단위라 1초면 늦어도 1초)
CHIP_MAX = 4          # 메모 줄에 칩을 몇 개까지 (나머지는 «외 N개 ▾»)
FS_MIN, FS_MAX, FS_DEF = 8, 50, 10   # 메모 글씨 크기 (pt)
ALPHA_MIN = 0.3       # 이보다 더 투명하면 글을 읽을 수 없다
WEEK = "월화수목금토일"

# 포스트잇 색: 바탕 · 머리줄(열린 칩) · 테두리 · 입력칸
PALETTE = {
    "yellow": {"name": "노랑", "bg": YEL, "head": YEL_D, "edge": EDGE, "field": "#fff8dc"},
    "pink": {"name": "분홍", "bg": "#ffd9e2", "head": "#f7b9c9", "edge": "#e39bb0", "field": "#ffeaf0"},
    "green": {"name": "연두", "bg": "#d8f2c8", "head": "#b9e2a2", "edge": "#92c97a", "field": "#ebf9e3"},
    "blue": {"name": "하늘", "bg": "#d3e8fb", "head": "#aed0f2", "edge": "#84b3e0", "field": "#e8f3fd"},
    "purple": {"name": "보라", "bg": "#e6dcf8", "head": "#cdbcf0", "edge": "#aa95dc", "field": "#f2ecfc"},
    "orange": {"name": "주황", "bg": "#ffe0bf", "head": "#fbc690", "edge": "#e5a45f", "field": "#fff0de"},
    "white": {"name": "흰색", "bg": "#ffffff", "head": "#ececec", "edge": "#cfcfcf", "field": "#f7f7f7"},
    "gray": {"name": "회색", "bg": "#e3e3e3", "head": "#c9c9c9", "edge": "#a8a8a8", "field": "#f0f0f0"},
}


PAPER_COLORS = {k: dict(v) for k, v in PALETTE.items()}
SATURDAY = "#235db2"


def pal(m):
    return PALETTE.get(m.get("color")) or PALETTE["yellow"]


# ── 한글 입력기(IME) 조합 창 글씨 크기 ──
# Tk 는 «아직 입력 중인 글자»를 칸 안이 아니라 윈도우 입력기의 작은 창에 그린다. 그 창의 글씨를 칸의 글씨 크기에 맞춘다.
class _LOGFONTW(ctypes.Structure):
    _fields_ = [("lfHeight", ctypes.c_long), ("lfWidth", ctypes.c_long), ("lfEscapement", ctypes.c_long),
                ("lfOrientation", ctypes.c_long), ("lfWeight", ctypes.c_long), ("lfItalic", ctypes.c_ubyte),
                ("lfUnderline", ctypes.c_ubyte), ("lfStrikeOut", ctypes.c_ubyte), ("lfCharSet", ctypes.c_ubyte),
                ("lfOutPrecision", ctypes.c_ubyte), ("lfClipPrecision", ctypes.c_ubyte), ("lfQuality", ctypes.c_ubyte),
                ("lfPitchAndFamily", ctypes.c_ubyte), ("lfFaceName", ctypes.c_wchar * 32)]


def ime_font(w):
    """칸 w 의 글꼴·크기를 입력기 조합 창에 알린다. 성공하면 True (안 되는 PC에서는 조용히 넘어간다)"""
    try:
        f = tkfont.Font(root=w, font=str(w.cget("font")) or "TkTextFont").actual()   # ttk 칸은 글꼴이 비어 있을 수 있다
        lf = _LOGFONTW()
        lf.lfHeight = -max(8, int(round(abs(int(f["size"])) * w.winfo_fpixels("1i") / 72.0))) if int(f["size"]) > 0 else int(f["size"])
        lf.lfWeight = 700 if f.get("weight") == "bold" else 400
        lf.lfCharSet = 1                                  # DEFAULT_CHARSET
        lf.lfFaceName = str(f["family"])[:31]
        imm = ctypes.windll.imm32
        imm.ImmGetContext.restype = ctypes.c_void_p
        imm.ImmGetContext.argtypes = [ctypes.c_void_p]
        imm.ImmSetCompositionFontW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_LOGFONTW)]
        imm.ImmReleaseContext.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        hwnd = w.winfo_id()
        himc = imm.ImmGetContext(hwnd)
        if not himc:
            return False
        try:
            return bool(imm.ImmSetCompositionFontW(himc, ctypes.byref(lf)))
        finally:
            imm.ImmReleaseContext(hwnd, himc)
    except Exception:
        return False


def ime_bind(root):
    """root 프로그램의 모든 글칸(신청 창·설정 창·메모)에서 조합 중인 글자를 칸 글씨 크기로 보여 준다."""
    last = [None]

    def apply(e, always):
        try:
            key = (str(e.widget), str(e.widget.cget("font")))
        except Exception:
            return
        if always or last[0] != key:        # 글자를 칠 때는 칸이나 글씨가 바뀐 경우에만 다시 알린다
            last[0] = key
            ime_font(e.widget)

    for cls in ("Entry", "Text", "Spinbox", "TEntry", "TCombobox"):
        root.bind_class(cls, "<FocusIn>", lambda e: apply(e, True), add="+")
        root.bind_class(cls, "<KeyPress>", lambda e: apply(e, False), add="+")


# ── 둥근 모서리: 테두리 없는 창을 둥근 사각형 모양으로 오려 낸다 (윈도우 창 영역) ──
def round_corners(win, radius):
    """win(테두리 없는 Toplevel)의 모서리를 radius(px) 만큼 둥글게. 창 크기가 바뀔 때마다 다시 부른다. 안 되는 PC에서는 조용히 넘어간다."""
    try:
        u, g = ctypes.windll.user32, ctypes.windll.gdi32
        u.GetAncestor.restype = ctypes.c_void_p
        u.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        g.CreateRoundRectRgn.restype = ctypes.c_void_p
        u.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        hwnd = u.GetAncestor(win.winfo_id(), 2)              # GA_ROOT: Tk 가 감싼 바깥 창
        w, h = win.winfo_width(), win.winfo_height()
        if not hwnd or w < 20 or h < 20 or getattr(win, "_rounded", None) == (w, h):     # 같은 크기면 다시 하지 않는다 (신호가 되풀이되지 않게)
            return False
        win._rounded = (w, h)
        rgn = g.CreateRoundRectRgn(0, 0, w + 1, h + 1, 2 * radius, 2 * radius)
        return bool(u.SetWindowRgn(hwnd, rgn, True))         # 영역은 이 뒤로 윈도우가 관리한다
    except Exception:
        return False


def make_round(win, radius):
    """창이 처음 뜰 때와 크기가 바뀔 때 둥근 모양을 입힌다.
    크기 신호(<Configure>) 안에서 바로 입히면 창이 움직이던 도중에 끼어들어 (0,0)으로 되돌아가므로,
    잠깐 미뤘다가 한 번만 입힌다."""
    st = {"job": None}

    def run():
        st["job"] = None
        if win.winfo_exists():
            round_corners(win, radius)

    def later(e=None):
        if e is not None and e.widget is not win:
            return
        if st["job"] is not None:
            try:
                win.after_cancel(st["job"])
            except Exception:
                pass
        st["job"] = win.after(25, run)

    win.bind("<Configure>", later, add="+")
    later()


# ── 모니터가 여럿일 때: 위젯이 있는 모니터의 작업 영역 · 전체(가상) 화면 ──
class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", ctypes.c_long * 4), ("rcWork", ctypes.c_long * 4),
                ("dwFlags", ctypes.c_ulong)]


def virtual_area(widget):
    """모든 모니터를 합친 화면 (left, top, right, bottom). 왼쪽·위쪽 모니터는 좌표가 음수일 수 있다."""
    return (widget.winfo_vrootx(), widget.winfo_vrooty(),
            widget.winfo_vrootx() + widget.winfo_vrootwidth(), widget.winfo_vrooty() + widget.winfo_vrootheight())


def screen_area(widget):
    """widget 이 놓인 모니터의 작업 영역 (left, top, right, bottom) — 작업표시줄은 뺀다. 못 구하면 주 화면 전체."""
    try:
        u = ctypes.windll.user32
        u.GetAncestor.restype = ctypes.c_void_p
        u.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        u.MonitorFromWindow.restype = ctypes.c_void_p
        u.MonitorFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        hwnd = u.GetAncestor(widget.winfo_toplevel().winfo_id(), 2)
        h = u.MonitorFromWindow(hwnd, 2) if hwnd else None          # MONITOR_DEFAULTTONEAREST
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(mi)
        if h and u.GetMonitorInfoW(h, ctypes.byref(mi)):
            r = mi.rcWork
            return r[0], r[1], r[2], r[3]
    except Exception:
        pass
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()


def memo_fs(m):
    try:
        return max(FS_MIN, min(FS_MAX, int(m.get("fs") or FS_DEF)))
    except Exception:
        return FS_DEF


def memo_alpha(m):
    try:
        return max(ALPHA_MIN, min(1.0, float(m.get("alpha", 1.0))))
    except Exception:
        return 1.0


def new_memo(text="", kind="text"):
    return {"id": uuid.uuid4().hex[:10], "title": "", "kind": kind, "text": text, "items": [],
            "alarm": None, "fired": False, "open": False, "x": None, "y": None,
            "color": "yellow", "alpha": 1.0, "w": None, "h": None, "fs": FS_DEF}


# ── 알림 날짜·시각 ──
def parse_date(s, now=None):
    """«12/5» «12.5» «12월 5일» «2027-1-5» «1205» «5일» «오늘» «내일» «모레» (뒤의 «(토)» 는 무시) → date. 못 읽으면 None.
    해를 안 적었는데 그제보다 앞선 날짜면 내년, 일만 적었는데 지났으면 다음 달."""
    today = (now or datetime.now()).date()
    s = re.sub(r"\([월화수목금토일](요일)?\)", "", s or "").strip()
    if s in ("오늘", "내일", "모레"):
        return today + timedelta(days=("오늘", "내일", "모레").index(s))
    try:
        m = (re.fullmatch(r"(\d{4}|\d{2})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})\s*[일.]?", s)
             or re.fullmatch(r"(\d{4})(\d{2})(\d{2})", s))
        if m:
            y, mo, d = map(int, m.groups())
            return today.replace(year=y + 2000 if y < 100 else y, month=mo, day=d)
        m = re.fullmatch(r"(\d{1,2})\s*[-./월]\s*(\d{1,2})\s*[일.]?", s) or re.fullmatch(r"(\d{2})(\d{2})", s)
        if m:
            mo, d = map(int, m.groups())
            day = today.replace(month=mo, day=d)
            return day if day >= today - timedelta(days=1) else day.replace(year=today.year + 1)
        m = re.fullmatch(r"(\d{1,2})\s*일?", s)
        if m:
            d = int(m.group(1))
            if d >= today.day:
                return today.replace(day=d)
            return (today.replace(day=1) + timedelta(days=32)).replace(day=d)
    except ValueError:                                    # 없는 날짜 (2/30 등)
        pass
    return None


def parse_time(s):
    """«15:30» «1530» «9» → (시, 분). 못 읽으면 None."""
    s = (s or "").strip().replace("：", ":")
    try:
        if ":" in s:
            h, mi = s.split(":")
        elif s.isdigit() and len(s) in (3, 4):
            h, mi = s[:-2], s[-2:]
        elif s.isdigit():
            h, mi = s, "0"
        else:
            return None
        h, mi = int(h), int(mi)
    except ValueError:
        return None
    return (h, mi) if 0 <= h < 24 and 0 <= mi < 60 else None


def alarm_dt(m):
    try:
        return datetime.fromisoformat(m["alarm"]) if m.get("alarm") else None
    except Exception:
        return None


def date_label(day, now=None):
    """«12/5(토)» — 올해가 아니면 «2027년 1/5(화)»"""
    year = "" if day.year == (now or datetime.now()).year else "%d년 " % day.year
    return "%s%d/%d(%s)" % (year, day.month, day.day, WEEK[day.weekday()])


def alarm_label(dt, now=None):
    """«오늘 12/1(화) 15:30» «내일 12/2(수) 09:00» «12/5(토) 09:00»"""
    now = now or datetime.now()
    near = {0: "오늘 ", 1: "내일 "}.get((dt.date() - now.date()).days, "")
    return "%s%s %s" % (near, date_label(dt.date(), now), dt.strftime("%H:%M"))


def remain_label(dt, now=None):
    """«N분 후» «1시간 30분 후» «2일 후» — 알림까지 남은 시간 (올림, 1분 안이면 «곧»)"""
    now = now or datetime.now()
    mins = -(-int((dt - now).total_seconds()) // 60)          # 올림
    if mins <= 0:
        return "곧"
    if mins < 60:
        return "%d분 후" % mins
    if mins < 1440:
        h, mi = divmod(mins, 60)
        return "%d시간 %s후" % (h, "%d분 " % mi if mi else "")
    return "%d일 후" % (mins // 1440)


def alarm_text(dt, now=None):
    return "  ⏰ %s · %s ✎" % (alarm_label(dt, now), remain_label(dt, now))


def memo_name(m, n=8):
    t = (m.get("title") or "").strip()
    if not t:
        if m.get("kind") == "check":
            t = next((i["t"] for i in m.get("items") or [] if i.get("t")), "")
        else:
            t = next((l for l in (m.get("text") or "").splitlines() if l.strip()), "")
    t = t.strip() or "새 메모"
    return t if len(t) <= n else t[:n - 1] + "…"


# ── 위젯 날짜 카드들 위 메모 줄 ──
class MemoStrip(tk.Frame):
    def __init__(self, master, bg, px, font, memos, save, notify, topmost):
        super().__init__(master, bg=bg)
        self.bg, self.px, self.font = bg, px, font
        self.memos = [m for m in memos if isinstance(m, dict) and m.get("id")]
        self._save, self.notify, self.topmost = save, notify, topmost
        self.wins = {}
        self.save_job = None
        self.dirty = self.save_failed = False
        self.active = True
        tk.Label(self, text="📝", bg=bg, fg=MORE_INK, font=font(9)).pack(side="left", padx=(px(2), px(2)))
        self.chips = tk.Frame(self, bg=bg)
        self.chips.pack(side="left", fill="x", expand=True)
        add = tk.Label(self, text="＋ 새 메모", bg=bg, fg=ADD_INK, font=font(8, True), cursor="hand2", padx=px(4))
        add.pack(side="right")
        add.bind("<Button-1>", lambda e: self.new())
        self.refresh()
        self.after(ALARM_EVERY, self._alarm_loop)

    # 저장 (글자를 칠 때마다가 아니라 잠깐 멈추면)
    def changed(self, now=False):
        self.dirty = True
        if now:
            return self.flush()
        if self.save_job:
            self.after_cancel(self.save_job)
        self.save_job = self.after(700, self.flush)

    def flush(self):
        if self.save_job:
            self.after_cancel(self.save_job)
            self.save_job = None
        if not self.dirty:
            return True
        try:
            self._save(self.memos)
        except Exception:
            self.save_job = self.after(10000, self.flush)
            if not self.save_failed:
                self.save_failed = True
                self.notify("메모를 저장하지 못했어요", "10초 뒤 다시 시도합니다. 저장될 때까지 위젯을 열어 두세요.")
            return False
        self.dirty = False
        if self.save_failed:
            self.save_failed = False
            self.notify("메모 저장 완료", "저장하지 못했던 변경 사항을 저장했어요.")
        return True

    def find(self, mid):
        return next((m for m in self.memos if m["id"] == mid), None)

    def refresh(self):
        for w in self.chips.winfo_children():
            w.destroy()
        px = self.px
        if not self.memos:
            tk.Label(self.chips, text="메모가 없어요 — ＋ 새 메모", bg=self.bg, fg=EMPTY_INK, font=self.font(8)).pack(side="left")
            return
        for m in self.memos[:CHIP_MAX]:
            self._chip(m)
        rest = self.memos[CHIP_MAX:]
        if rest:
            more = tk.Label(self.chips, text="외 %d개 ▾" % len(rest), bg=self.bg, fg=MORE_INK, font=self.font(8), cursor="hand2", padx=px(3))
            more.pack(side="left", padx=(px(2), 0))
            more.bind("<Button-1>", lambda e: self._more_menu(e, rest))

    def _chip(self, m):
        px = self.px
        t = memo_name(m, 7)
        if m.get("kind") == "check" and m.get("items"):
            t += " %d/%d" % (sum(1 for i in m["items"] if i.get("done")), len(m["items"]))
        if alarm_dt(m) and not m.get("fired"):
            t = "⏰" + t
        opened = m["id"] in self.wins
        p = pal(m)
        c = tk.Label(self.chips, text=t, bg=p["head"] if opened else p["bg"], fg=INK, font=self.font(8, opened), cursor="hand2",
                     padx=px(5), pady=px(1), highlightthickness=1, highlightbackground=ADD_INK if opened else p["edge"])
        c.pack(side="left", padx=(0, px(3)))
        c.bind("<Button-1>", lambda e, k=m["id"]: self.toggle(k))

    def _more_menu(self, e, rest):
        mn = tk.Menu(self, tearoff=0, font=self.font(9))
        for m in rest:
            mn.add_command(label=("⏰ " if alarm_dt(m) and not m.get("fired") else "") + memo_name(m, 20),
                           command=lambda k=m["id"]: self.open(k))
        mn.tk_popup(e.x_root, e.y_root)

    # 열기·닫기·새로·지우기
    def new(self):
        m = new_memo()
        self.memos.insert(0, m)
        self.open(m["id"])
        self.changed(now=True)

    def toggle(self, mid):
        if mid in self.wins:
            self.close(mid)
        else:
            self.open(mid)

    def open(self, mid, flash=False):
        m = self.find(mid)
        if m is None:
            return
        w = self.wins.get(mid)
        if w is None:
            w = self.wins[mid] = PostIt(self, m, len(self.wins))
        else:
            w.lift()
        m["open"] = True
        if flash:
            w.flash()
        self.refresh()
        self.changed()

    def close(self, mid):
        w = self.wins.pop(mid, None)
        if w is not None:
            w.save_pos()
            w.destroy()
        m = self.find(mid)
        if m:
            m["open"] = False
        self.refresh()
        self.changed(now=True)

    def delete(self, mid, parent=None):
        m = self.find(mid)
        if m is None:
            return
        if not ask_yesno(parent or self, self.px, self.font, "🗑 메모 지우기", "«%s» 메모를 지울까요?\n지우면 되살릴 수 없어요." % memo_name(m, 20),
                         yes="지우기", no="취소", p=pal(m), warn=True):
            return
        w = self.wins.pop(mid, None)
        if w is not None:
            w.destroy()
        self.memos = [x for x in self.memos if x["id"] != mid]
        self.refresh()
        self.changed(now=True)

    def reopen(self):
        """위젯을 켤 때: 열어 둔 채로 끈 메모는 다시 연다"""
        for m in self.memos:
            if m.get("open") and m["id"] not in self.wins:
                self.wins[m["id"]] = PostIt(self, m, len(self.wins))
        self.refresh()

    def set_active(self, on):
        """메모 줄을 끄면 포스트잇도 숨기고 알림도 쉰다"""
        self.active = on
        for w in self.wins.values():
            if on:
                w.deiconify()
            else:
                w.withdraw()

    # 알림
    def _alarm_loop(self):
        self.after(ALARM_EVERY, self._alarm_loop)
        if not self.active:
            return
        now = datetime.now()
        hit = False
        for w in list(self.wins.values()):                     # 열린 메모의 «N분 후» 를 맞춘다
            w.tick_alarm_text(now)
        for m in self.memos:
            dt = alarm_dt(m)
            if dt and not m.get("fired") and now >= dt:
                m["fired"] = True
                hit = True
                body = [l.strip() for l in (m.get("text") or "").strip().splitlines() if l.strip()]
                if m.get("kind") == "check":
                    body = ["☐ " + i["t"] for i in m.get("items") or [] if not i.get("done")]
                late = now - dt > timedelta(minutes=10)
                self.open(m["id"], flash=True)
                try:
                    self.alarm_popup(m, dt, late, body)
                except Exception:
                    try:                                    # 알림 창이 안 뜨면 예전처럼 트레이 풍선
                        self.notify("⏰ %s" % memo_name(m, 30), "\n".join(body[:3]) or "%s 메모 알림이에요." % dt.strftime("%H:%M"))
                    except Exception:
                        pass
        if hit:
            self.changed(now=True)

    def alarm_popup(self, m, dt, late, body):
        title = "⏰ " + memo_name(m, 30) + (" (지난 알림)" if late else "")
        notice_popup(self, self.px, self.font, title, "%s 에 맞춘 알림이에요" % alarm_label(dt), body, pal(m))


# ── 둥근 카드 창: 알림·확인·작은 입력 창의 공통 틀 (윈도우 풍선 알림은 앱 이름이 Python 으로 나와서 쓰지 않는다) ──
NEUTRAL = {"name": "기본", "bg": "#f6f6f6", "head": "#e6e6e6", "edge": "#cfcfcf", "field": "#ffffff"}
_LIVE_NOTICES = []
PLACE_CHECKS = (80, 300, 800, 2000, 5000)   # 카드 창을 띄운 뒤 몇 ms 에 자리를 다시 확인할지
log = None                                  # 위젯이 기록 함수를 넣어 준다


def _log(text):
    if log is not None:
        try:
            log(text)
        except Exception:
            pass


def card_window(master, px, font, title, p=None, warn=False):
    """테두리 없는 둥근 카드 창을 만든다 → (창, 안쪽 틀). 머리줄(제목·✕)을 끌면 옮겨진다.
    내용은 안쪽 틀에 붙이고 card_show 로 띄운다."""
    p = p or PALETTE["yellow"]
    d = tk.Toplevel(master)
    d.overrideredirect(True)
    d.attributes("-topmost", True)
    d.configure(bg=p.get("danger", "#c82014") if warn else p["edge"])
    inner = tk.Frame(d, bg=p["bg"])
    inner.pack(fill="both", expand=True, padx=2, pady=2)
    bar = p.get("warning_bg", p["head"]) if warn else p["head"]
    head = tk.Frame(inner, bg=bar, cursor="fleur")
    head.pack(fill="x")
    lb = tk.Label(head, text=title, bg=bar, fg=p.get("danger" if warn else "accent", INK), font=font(9, True), cursor="fleur")
    lb.pack(side="left", padx=px(10), pady=px(6))
    x = tk.Label(head, text="✕", bg=bar, fg=p.get("muted", "#5c5c5c"), font=font(9), cursor="hand2", padx=px(10))
    x.pack(side="right")
    x.bind("<Button-1>", lambda e: d.destroy())
    if "glint" in p:
        tk.Frame(inner, height=1, bg=p["danger"] if warn else p["glint"]).pack(fill="x")
    pos = {}

    def start(e):
        d._dragged = True                            # 손으로 옮긴 창은 제자리로 되돌리지 않는다
        pos["d"] = (e.x_root - d.winfo_x(), e.y_root - d.winfo_y())

    def move(e):
        if "d" in pos:
            d.geometry("+%d+%d" % (e.x_root - pos["d"][0], e.y_root - pos["d"][1]))

    for w in (head, lb):
        w.bind("<ButtonPress-1>", start)
        w.bind("<B1-Motion>", move)
    return d, inner


def card_show(d, px, at=None, y_div=2, off=0, min_w=0):
    """카드 창을 띄운다: at=(x, y) 이면 그 자리에, 아니면 화면 가운데(위에서 1/y_div 높이)에. 둥근 모서리도 여기서 입힌다."""
    d.update_idletasks()
    w, h = max(min_w, d.winfo_reqwidth()), d.winfo_reqheight()
    if at:                                           # 정해 준 자리: 전체 화면 안에서만 (왼쪽 모니터의 음수 좌표도 그대로)
        l, t, r, bt = virtual_area(d)
        x, y = at
    else:                                            # 가운데: 위젯이 있는 모니터의 가운데
        l, t, r, bt = screen_area(d.master)
        if r - l < w or bt - t < h:                  # 화면 크기를 엉뚱하게 알려 줄 때 (모니터가 바뀌는 중 등) → 주 화면 기준
            _log("업무위젯 알림 창: 화면 영역이 이상함 %r — 주 화면 가운데로" % ((l, t, r, bt),))
            l, t, r, bt = 0, 0, d.winfo_screenwidth(), d.winfo_screenheight()
        x, y = l + (r - l - w) // 2 + off, t + (bt - t - h) // y_div + off
    x, y = max(l, min(int(x), r - w)), max(t, min(int(y), bt - h - px(40) if at else bt - h))
    geo = ("%dx%d+%d+%d" % (w, h, x, y)) if min_w else ("+%d+%d" % (x, y))
    d.geometry(geo)
    d.update_idletasks()                             # 자리를 먼저 확정한 뒤에 모서리를 입힌다
    make_round(d, px(12))
    d.lift()
    keep_place(d, x, y, geo)


def window_xy(win):
    """창이 화면에서 실제로 놓인 왼쪽 위 좌표 (x, y). 못 구하면 None."""
    try:
        u = ctypes.windll.user32
        u.GetAncestor.restype = ctypes.c_void_p
        u.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        u.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        hwnd = u.GetAncestor(win.winfo_id(), 2)
        r = (ctypes.c_long * 4)()
        if hwnd and u.GetWindowRect(hwnd, r):
            return r[0], r[1]
    except Exception:
        pass
    return None


def force_xy(win, x, y):
    """윈도우에 직접 부탁해 창을 옮긴다 (크기·앞뒤 순서·초점은 그대로)."""
    try:
        u = ctypes.windll.user32
        u.GetAncestor.restype = ctypes.c_void_p
        u.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_uint]
        hwnd = u.GetAncestor(win.winfo_id(), 2)
        if hwnd:
            u.SetWindowPos(hwnd, None, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010)   # NOSIZE · NOZORDER · NOACTIVATE
    except Exception:
        pass


def keep_place(d, x, y, geo):
    """띄운 카드 창이 정한 자리에 있는지 잠깐 동안 다시 보고, 벗어났으면(왼쪽 위로 튀는 일) 되돌리고 기록한다."""
    def check(ms):
        try:
            if not d.winfo_exists() or getattr(d, "_dragged", False):
                return
            now = window_xy(d)
            if now is None or (abs(now[0] - x) <= 2 and abs(now[1] - y) <= 2):
                return
            _log("업무위젯 알림 창 위치 바로잡음 %dms: %r → %r" % (ms, now, (x, y)))
            d.geometry(geo)
            d.update_idletasks()
            if window_xy(d) != (x, y):
                force_xy(d, x, y)
        except Exception as e:
            _log("업무위젯 알림 창 위치 확인 오류 %r" % e)

    for ms in PLACE_CHECKS:                          # 창이 먼저 닫혀도 안전하도록 바탕 창의 시계에 건다
        d.master.after(ms, check, ms)


def notice_popup(master, px, font, title, sub="", body=(), p=None, warn=False):
    memo_color = p.get("head") if p and "name" in p else None
    p = POPUP
    d, inner = card_window(master, px, font, "🔔 업무위젯 알림", p, warn)
    if memo_color:
        tk.Frame(inner, height=px(4), bg=memo_color).pack(fill="x")
    tk.Label(inner, text=title, bg=p["bg"], fg=p["danger"] if warn else p["ink"], font=font(13, True), wraplength=px(340),
             justify="left").pack(anchor="w", padx=px(16), pady=(px(14), px(2)))
    if sub:
        tk.Label(inner, text=sub, bg=p["bg"], fg=p["warning"], font=font(9)).pack(anchor="w", padx=px(16))
    body = list(body)
    if body:
        more = len(body) - 5
        txt = "\n".join(l if len(l) <= 40 else l[:39] + "…" for l in body[:5]) + ("\n… 외 %d줄" % more if more > 0 else "")
        tk.Label(inner, text=txt, bg=p["bg"], fg=p["ink"], font=font(10), wraplength=px(340), justify="left"
                 ).pack(anchor="w", padx=px(16), pady=(px(8), 0))
    tk.Button(inner, text="확인", font=font(10, True), **themes.popup_button(p), padx=px(22),
              command=d.destroy).pack(pady=(px(14), px(14)))
    live = [q for q in _LIVE_NOTICES if q.winfo_exists()]
    card_show(d, px, off=len(live) * px(28), min_w=px(320))            # 여러 개가 한꺼번에 울리면 조금씩 비껴 쌓는다
    _LIVE_NOTICES[:] = live + [d]
    try:
        d.bell()
    except Exception:
        pass
    return d


def ask_yesno(master, px, font, title, message, yes="예", no="아니오", p=None, warn=False):
    """둥근 카드 확인 창 (윈도우 기본 확인창 대신). 예 → True, 아니오·✕·Esc → False. 답할 때까지 기다린다."""
    p = POPUP if not p or "accent" not in p else p
    d, inner = card_window(master, px, font, title, p, warn)
    ans = [False]

    def done(v):
        ans[0] = v
        d.destroy()

    tk.Label(inner, text=message, bg=p["bg"], fg=p["ink"], font=font(10), justify="left", wraplength=px(380)
             ).pack(anchor="w", padx=px(18), pady=(px(14), px(4)))
    bf = tk.Frame(inner, bg=p["bg"])
    bf.pack(pady=(px(10), px(14)))
    by = tk.Button(bf, text=yes, font=font(10, True), **themes.popup_button(p, warning=warn), padx=px(18),
                   command=lambda: done(True))
    by.pack(side="left", padx=px(4))
    tk.Button(bf, text=no, font=font(10), **themes.popup_button(p, secondary=True), padx=px(14), command=lambda: done(False)
              ).pack(side="left", padx=px(4))
    d.bind("<Return>", lambda e: done(True))
    d.bind("<Escape>", lambda e: done(False))
    card_show(d, px, y_div=3)
    try:
        d.focus_force()
        by.focus_set()
        d.grab_set()
    except Exception:
        pass
    d.wait_window()
    return ans[0]


# ── 알림 창 안의 작은 달력: 날짜를 누르면 on_pick(date). 지난 날짜는 누를 수 없다. 휠·◀▶ 로 달을 넘긴다 ──
class MiniCalendar(tk.Frame):
    def __init__(self, master, px, font, p, on_pick):
        super().__init__(master, bg=p["field"], highlightthickness=1, highlightbackground=p["edge"])
        self.font, self.p, self.on_pick = font, p, on_pick
        self.sel, self.days = None, []
        self.month = datetime.now().date().replace(day=1)  # 지금 보여 주는 달
        bg = p["field"]
        top = tk.Frame(self, bg=bg)
        top.pack(fill="x", pady=(px(2), 0))
        self.prev = tk.Label(top, text="◀", bg=bg, font=font(9), cursor="hand2", padx=px(8))
        self.prev.pack(side="left")
        self.prev.bind("<Button-1>", lambda e: self.move(-1))
        self.next = tk.Label(top, text="▶", bg=bg, fg=INK, font=font(9), cursor="hand2", padx=px(8))
        self.next.pack(side="right")
        self.next.bind("<Button-1>", lambda e: self.move(1))
        self.title = tk.Label(top, bg=bg, fg=INK, font=font(9, True))
        self.title.pack(side="left", expand=True)
        grid = tk.Frame(self, bg=bg)
        grid.pack(padx=px(4), pady=(0, px(4)))
        for i, name in enumerate("일월화수목금토"):
            tk.Label(grid, text=name, bg=bg, fg=self._color(i), font=font(8), width=3).grid(row=0, column=i)
        self.cells = []
        for r in range(6):                                 # 늘 6주 칸을 두어 창 높이가 달마다 바뀌지 않게
            for i in range(7):
                c = tk.Label(grid, bg=bg, font=font(9), width=3, bd=0, highlightthickness=1)
                c.grid(row=r + 1, column=i, padx=1, pady=1)
                c.bind("<Button-1>", lambda e, k=r * 7 + i: self.pick(k))
                self.cells.append(c)
        for w in [self, top, grid, self.title, self.prev, self.next] + grid.winfo_children():
            w.bind("<MouseWheel>", lambda e: self.move(-1 if e.delta > 0 else 1))
        self.draw()

    @staticmethod
    def _color(col):
        return POPUP["danger"] if col == 0 else SATURDAY if col == 6 else INK

    def show(self, day):
        """day 를 고른 날로 표시하고 그 달을 보여 준다"""
        self.sel = day
        if day:
            self.month = max(day, datetime.now().date()).replace(day=1)
        self.draw()

    def move(self, n):
        try:
            m = (self.month + timedelta(days=32 if n > 0 else -1)).replace(day=1)
        except OverflowError:
            return
        if m >= datetime.now().date().replace(day=1):
            self.month = m
            self.draw()

    def pick(self, k):
        day = self.days[k]
        if day and day >= datetime.now().date():
            self.show(day)
            self.on_pick(day)

    def draw(self):
        today = datetime.now().date()
        y, mo = self.month.year, self.month.month
        nums = [n for w in calendar.Calendar(firstweekday=6).monthdayscalendar(y, mo) for n in w]   # 일요일부터
        nums += [0] * (len(self.cells) - len(nums))
        self.days = [self.month.replace(day=n) if n else None for n in nums]
        self.title.configure(text="%d년 %d월" % (y, mo))
        self.prev.configure(fg=INK if self.month > today.replace(day=1) else self.p["edge"])
        bg = self.p["field"]
        for k, (c, day) in enumerate(zip(self.cells, self.days)):
            past = day is not None and day < today
            sel = day is not None and day == self.sel
            mark = sel or day == today                     # 오늘은 초록 테두리, 고른 날은 초록 바탕
            c.configure(text=str(day.day) if day else "", bg=POPUP["accent"] if sel else bg,
                        fg=POPUP["button_ink"] if sel else DONE if past else self._color(k % 7), font=self.font(9, mark),
                        cursor="hand2" if day and not past else "arrow",
                        highlightbackground=POPUP["accent"] if mark else bg)


# ── 포스트잇 창 ──
class PostIt(tk.Toplevel):
    def __init__(self, strip, m, nth):
        super().__init__(strip)
        self.strip, self.m, self.px, self.font = strip, m, strip.px, strip.font
        px = self.px
        self.c = c = pal(m)
        self.min_w, self.min_h = px(190), px(120)
        self.overrideredirect(True)
        try:
            self.attributes("-topmost", bool(strip.topmost()))
        except Exception:
            pass
        try:
            self.attributes("-alpha", memo_alpha(m))
        except Exception:
            pass
        self.configure(bg=c["edge"])
        vl, vt, vr, vb = virtual_area(self)
        sw, sh = vr - vl, vb - vt
        try:
            W, H = int(m.get("w") or px(250)), int(m.get("h") or px(230))
        except Exception:
            W, H = px(250), px(230)
        W, H = max(self.min_w, min(W, sw)), max(self.min_h, min(H, sh - px(40)))
        root = strip.winfo_toplevel()
        x, y = m.get("x"), m.get("y")
        if x is None or y is None:
            step = W + px(8)                                   # 여러 개면 위젯 왼쪽으로 나란히
            x = root.winfo_rootx() - (nth + 1) * step
            if x < vl:
                x = root.winfo_rootx() + root.winfo_width() + px(8) + nth * step
            y = root.winfo_rooty()
        x, y = max(vl, min(int(x), vr - W)), max(vt, min(int(y), vb - H - px(40)))
        self.geometry("%dx%d+%d+%d" % (W, H, x, y))
        make_round(self, px(12))
        self.inner = inner = tk.Frame(self, bg=c["bg"])
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        # 머리줄: 제목 · 메모장/체크 · 🎨 · ⏰ · 🗑 · ✕  (머리줄을 끌어 옮긴다)
        # 맨 위 빈 줄은 «잡는 곳»: 제목칸을 누르지 않고 여기를 끌어 옮긴다
        self.handle = tk.Frame(inner, bg=c["head"], height=px(12), cursor="fleur")
        self.handle.pack(fill="x")
        self.stripe = tk.Frame(self.handle, height=max(2, px(3)), bg=c["edge"], cursor="fleur")
        self.stripe.place(relwidth=1)
        self.head = head = tk.Frame(inner, bg=c["head"])
        head.pack(fill="x")
        self.title_e = tk.Entry(head, relief="flat", bd=0, bg=c["head"], fg=INK, font=self.font(9, True), width=6,
                                insertbackground=INK)
        self.title_e.pack(side="left", fill="x", expand=True, padx=(px(6), px(2)), pady=px(4))
        self.title_e.insert(0, m.get("title") or "")
        self._hint(self.title_e, "제목", lambda t: self._set("title", t))
        self.btns = []
        for text, cmd, tip in (("✕", self.close, "닫기"), ("🗑", self.delete, "지우기"),
                               ("⏰", self.alarm_dialog, "알림 시각"), ("🎨", self.style_dialog, "색·투명도"),
                               ("", self.switch, "")):
            b = tk.Label(head, text=text, bg=c["head"], fg=POPUP["muted"], font=self.font(9), cursor="hand2", padx=px(3))
            b.pack(side="right", padx=(0, px(5)) if text == "✕" else 0)    # ✕ 는 오른쪽 크기 조절 띠와 떨어뜨린다
            b.bind("<Button-1>", lambda e, c=cmd: c())
            self.btns.append(b)
        self.mode_b = self.btns[-1]
        self.mode_b.configure(font=self.font(8, True), fg=POPUP["accent"])
        for w in (self.handle, self.stripe, head):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag)
            w.bind("<ButtonRelease-1>", lambda e: self.save_pos())

        self.alarm_lb = tk.Label(inner, bg=c["bg"], fg=POPUP["warning"], font=self.font(8), anchor="w", cursor="hand2")
        self.alarm_lb.bind("<Button-1>", lambda e: self.alarm_dialog())
        self.body = tk.Frame(inner, bg=c["bg"])
        self.body.pack(fill="both", expand=True)
        self.show_alarm()
        self.build_body()

        # 크기 조절: 네 가장자리와 네 모서리를 끈다 (n 위 · s 아래 · w 왼쪽 · e 오른쪽, 위·왼쪽은 창 위치도 같이 옮긴다)
        k, t, s = px(10), px(4), px(5)               # 모서리 한 변 · 위쪽 띠 두께 · 옆·아래 띠 두께
        g = px(14)                                     # 오른쪽 아래 손잡이
        self.edges, self.edges_head = [], []
        specs = (                                      # (방향, 커서, 머리줄 색인가, place 인자)
            ("n", "size_ns", True, dict(x=k, y=0, height=t, relwidth=1.0, width=-2 * k)),
            ("s", "size_ns", False, dict(x=k, rely=1.0, anchor="sw", height=s, relwidth=1.0, width=-(k + g))),
            ("w", "size_we", False, dict(x=0, y=k, width=s, relheight=1.0, height=-(k + k))),
            ("e", "size_we", False, dict(relx=1.0, y=k, anchor="ne", width=s, relheight=1.0, height=-(k + g))),
            ("nw", "size_nw_se", True, dict(x=0, y=0, width=k, height=k)),
            ("ne", "size_ne_sw", True, dict(relx=1.0, y=0, anchor="ne", width=k, height=k)),
            ("sw", "size_ne_sw", False, dict(x=0, rely=1.0, anchor="sw", width=k, height=k)),
        )
        for mode, cur, on_head, kw in specs:
            f = tk.Frame(self, bg=c["head"] if on_head else c["bg"], cursor=cur)
            f.place(**kw)
            (self.edges_head if on_head else self.edges).append(f)
            self._rs_bind(f, mode)
        self.grip = gr = tk.Label(self, text="◢", bg=c["bg"], fg=c["edge"], font=self.font(8), cursor="size_nw_se",
                                  bd=0, padx=0, pady=0, anchor="se")
        gr.place(relx=1.0, rely=1.0, x=-px(5), y=-px(5), anchor="se", width=g, height=g)     # 둥근 모서리에 잘리지 않게 안쪽으로
        self._rs_bind(gr, "se")

    # 글자 받기: 테두리 없는 창은 누를 때 한 번 앞으로 가져와야 키보드가 들어온다 (포커스 이벤트 안에서는 옮기지 않는다)
    def _grab(self, w):
        w.bind("<Button-1>", lambda e: self._focus(w), add="+")
        w.bind("<FocusIn>", lambda e: ime_font(w), add="+")             # 입력 중인 글자 창 크기를 칸 글씨에 맞춘다
        w.bind("<KeyPress>", lambda e: self._ime_once(w), add="+")

    def _ime_once(self, w):
        try:
            key = (w.winfo_id(), str(w.cget("font")))
        except Exception:
            return
        if getattr(self, "_ime_key", None) != key:                       # 같은 칸·같은 글씨면 한 번만
            self._ime_key = key
            ime_font(w)

    def _focus(self, w):
        if self.focus_get() is not w:
            try:
                self.focus_force()
                w.focus_set()
            except Exception:
                pass

    def _hint(self, e, hint, on_change):
        """빈 칸이면 흐린 안내 글자"""
        def show():
            if not e.get():
                e.insert(0, hint)
                e.configure(fg=HINT)

        def fin(ev):
            if e.cget("fg") == HINT:
                e.delete(0, "end")
                e.configure(fg=INK)

        def fout(ev):
            if e.cget("fg") != HINT:
                on_change(e.get().strip())
            show()

        e.bind("<FocusIn>", fin)
        e.bind("<FocusOut>", fout)
        e.bind("<KeyRelease>", lambda ev: on_change(e.get().strip()) if e.cget("fg") != HINT else None)
        e.bind("<Return>", lambda ev: self.focus_set())
        self._grab(e)
        show()

    def _set(self, key, val):
        if self.m.get(key) != val:
            self.m[key] = val
            self.strip.changed()
            if key in ("title",):
                self.strip.refresh()

    # 본문: 메모장 / 체크리스트
    def build_body(self):
        for w in self.body.winfo_children():
            w.destroy()
        px = self.px
        c = self.c
        self.__dict__.pop("text_w", None)      # 부서진 글칸을 가리키지 않게
        if self.m.get("kind") == "check":
            self.mode_b.configure(text="메모장")
            box = tk.Text(self.body, bg=c["bg"], fg=INK, selectbackground=ADD_INK, selectforeground=POPUP["button_ink"], relief="flat", bd=0, cursor="arrow", wrap="none", height=1,
                          highlightthickness=0, padx=px(4), pady=px(2))
            box.pack(fill="both", expand=True)
            box.bind("<MouseWheel>", lambda e: box.yview_scroll(-1 if e.delta > 0 else 1, "units"))
            box.bind("<Control-MouseWheel>", self._fs_wheel)
            for i, it in enumerate(self.m.get("items") or []):
                box.window_create("end", window=self._row(box, i, it))
                box.insert("end", "\n")
            box.configure(state="disabled")
            self.add_e = e = tk.Entry(self.body, relief="flat", bd=0, bg=c["field"], fg=INK, font=self.font(memo_fs(self.m)), insertbackground=INK)
            e.pack(fill="x", padx=px(6), pady=(0, px(8)), ipady=px(3))
            self._hint(e, "＋ 항목 추가 (적고 Enter)", lambda t: None)
            e.bind("<Return>", lambda ev: self.add_item())
            self.after(50, lambda: box.winfo_exists() and box.see("end"))
        else:
            self.mode_b.configure(text="체크리스트")
            t = tk.Text(self.body, bg=c["bg"], fg=INK, selectbackground=ADD_INK, selectforeground=POPUP["button_ink"], relief="flat", bd=0, wrap="word", font=self.font(memo_fs(self.m)), undo=True,
                        highlightthickness=0, padx=px(7), pady=px(5), insertbackground=INK)
            t.pack(fill="both", expand=True)
            t.insert("1.0", self.m.get("text") or "")
            t.edit_reset()
            t.bind("<KeyRelease>", lambda ev: self._set("text", t.get("1.0", "end-1c")))
            t.bind("<FocusOut>", lambda ev: (self._set("text", t.get("1.0", "end-1c")), self.strip.changed(now=True)))
            t.bind("<Control-MouseWheel>", self._fs_wheel)
            self._grab(t)
            self.text_w = t

    # 글씨 크기: 🎨 창의 슬라이더 · 글 위에서 Ctrl+마우스 휠
    def _wrap(self):
        w = self.winfo_width()
        if w < 100:
            w = int(self.m.get("w") or self.px(250))
        return max(self.px(100), w - self.px(90))

    def _fs_wheel(self, e):
        self.set_fs(memo_fs(self.m) + (1 if e.delta > 0 else -1))
        return "break"

    def set_fs(self, v):
        v = max(FS_MIN, min(FS_MAX, int(v)))
        if v == memo_fs(self.m) and self.m.get("fs") == v:
            return
        self.m["fs"] = v
        self.strip.changed()
        if self.m.get("kind") != "check" and hasattr(self, "text_w"):
            self.text_w.configure(font=self.font(v))            # 글칸은 다시 만들지 않는다 (커서·되돌리기 유지)
            ime_font(self.text_w)
        else:
            self.build_body()
        sc = getattr(self, "_fs_scale", None)
        try:
            if sc is not None and sc.winfo_exists() and int(sc.get()) != v:
                sc.set(v)
        except Exception:
            pass

    def _row(self, box, i, it):
        px = self.px
        bg = self.c["bg"]
        f = tk.Frame(box, bg=bg)
        v = tk.BooleanVar(value=bool(it.get("done")))
        cb = tk.Checkbutton(f, variable=v, bg=bg, activebackground=bg, bd=0, highlightthickness=0, cursor="hand2",
                            command=lambda: self.check(i, v.get()))
        cb.pack(side="left")
        lb = tk.Label(f, text=it.get("t", ""), bg=bg, fg=DONE if it.get("done") else INK, font=self.font(memo_fs(self.m)), anchor="w",
                      cursor="hand2", wraplength=self._wrap(), justify="left")
        lb.pack(side="left")
        lb.bind("<Button-1>", lambda e: (v.set(not v.get()), self.check(i, v.get())))
        x = tk.Label(f, text="✕", bg=bg, fg=MORE_INK, font=self.font(7), cursor="hand2", padx=px(3))
        x.pack(side="left", padx=(px(4), 0))
        x.bind("<Button-1>", lambda e: self.del_item(i))
        return f

    def check(self, i, done):
        self.m["items"][i]["done"] = bool(done)
        self.strip.changed()
        self.strip.refresh()
        self.build_body()

    def add_item(self):
        e = self.add_e
        t = e.get().strip() if e.cget("fg") != HINT else ""
        if not t:
            return "break"
        self.m.setdefault("items", []).append({"t": t, "done": False})
        self.strip.changed()
        self.strip.refresh()
        self.build_body()
        self.after(30, lambda: self._focus(self.add_e) or self.add_e.delete(0, "end") or self.add_e.configure(fg=INK))
        return "break"

    def del_item(self, i):
        del self.m["items"][i]
        self.strip.changed()
        self.strip.refresh()
        self.build_body()

    def switch(self):
        """메모장 ↔ 체크리스트 (줄 → 항목, 항목 → 줄)"""
        if self.m.get("kind") == "check":
            self.m["text"] = "\n".join(("✓ " if i.get("done") else "") + i["t"] for i in self.m.get("items") or [])
            self.m["items"], self.m["kind"] = [], "text"
        else:
            if hasattr(self, "text_w"):
                self.m["text"] = self.text_w.get("1.0", "end-1c")
            self.m["items"] = [{"t": l.strip(), "done": False} for l in (self.m.get("text") or "").splitlines() if l.strip()]
            self.m["text"], self.m["kind"] = "", "check"
        self.strip.changed(now=True)
        self.strip.refresh()
        self.build_body()

    # 알림
    def tick_alarm_text(self, now):
        dt = alarm_dt(self.m)
        if dt and not self.m.get("fired") and self.alarm_lb.winfo_manager():
            t = alarm_text(dt, now)
            if self.alarm_lb.cget("text") != t:
                self.alarm_lb.configure(text=t)

    def show_alarm(self):
        dt = alarm_dt(self.m)
        if dt and not self.m.get("fired"):
            self.alarm_lb.configure(text=alarm_text(dt))
            self.alarm_lb.pack(fill="x", before=self.body)
        else:
            self.alarm_lb.pack_forget()
        self.btns[2].configure(fg=POPUP["warning"] if dt and not self.m.get("fired") else POPUP["muted"])

    def alarm_dialog(self):
        old = getattr(self, "_alarm_d", None)
        if old is not None and old.winfo_exists():
            old.lift()
            return
        px = self.px
        c = POPUP
        d, d_in = card_window(self, px, self.font, "⏰ 메모 알림", c)
        self._alarm_d = d
        dt = alarm_dt(self.m)
        on = bool(dt and not self.m.get("fired"))
        tk.Label(d_in, text="언제 알려 드릴까요?", bg=c["bg"], fg=INK, font=self.font(10, True)).pack(anchor="w", padx=px(12), pady=(px(10), px(4)))

        def field(label):
            row = tk.Frame(d_in, bg=c["bg"])
            row.pack(padx=px(12), pady=px(3))
            tk.Label(row, text=label, bg=c["bg"], fg=INK, font=self.font(9, True)).pack(side="left", padx=(0, px(6)))
            e = tk.Entry(row, font=self.font(11), width=16, justify="center", bg=c["field"], fg=INK,
                         insertbackground=INK, relief="flat", highlightthickness=1,
                         highlightbackground=c["edge"], highlightcolor=ADD_INK)
            e.pack(side="left")
            e.bind("<Button-1>", lambda ev: (d.focus_force(), e.focus_set()), add="+")   # 테두리 없는 창: 누를 때 키보드를 가져온다
            return e

        def put(e, text):
            e.delete(0, "end")
            e.insert(0, text)

        def picked(day):
            put(de, date_label(day))
            preview()

        de = field("날짜")
        tk.Label(d_in, text="직접 적거나(12/5 · 내일) 달력에서 누르세요", bg=c["bg"], fg=MORE_INK, font=self.font(8)).pack(padx=px(12))
        cal = MiniCalendar(d_in, px, self.font, c, picked)
        cal.pack(padx=px(12), pady=(px(2), px(4)))
        te = field("시각")
        quick = tk.Frame(d_in, bg=c["bg"])
        quick.pack(padx=px(12))
        info = tk.Label(d_in, text="", bg=c["bg"], font=self.font(8), wraplength=px(260))

        def read():
            """적은 날짜·시각 → (datetime, None) 또는 (None, 안내 글)"""
            day, hm = parse_date(de.get()), parse_time(te.get())
            if day is None:
                return None, "날짜를 못 읽었어요. 12/5 처럼 적어 주세요."
            if hm is None:
                return None, "시각을 못 읽었어요. 15:30 처럼 적어 주세요."
            t = datetime(day.year, day.month, day.day, *hm)
            if t <= datetime.now():
                return None, "이미 지난 시각이에요. 날짜나 시각을 바꿔 주세요."
            return t, None

        def preview():
            t, msg = read()
            info.configure(text=msg or "→ %s · %s" % (alarm_label(t), remain_label(t)), fg=c["danger"] if msg else ADD_INK)

        def set_to(t):
            put(de, date_label(t.date()))
            put(te, t.strftime("%H:%M"))
            cal.show(t.date())
            preview()

        for lab, mins in (("10분 뒤", 10), ("30분 뒤", 30), ("1시간 뒤", 60)):
            tk.Button(quick, text=lab, font=self.font(8), **themes.popup_button(c, secondary=True),
                      command=lambda n=mins: set_to(datetime.now() + timedelta(minutes=n))).pack(side="left", padx=px(2))
        info.pack(pady=(px(4), 0))

        def typed_date(ev):
            day = parse_date(de.get())
            if day != cal.sel:
                cal.show(day)
            preview()

        def tidy_date(ev):                               # 칸을 벗어나면 «12/5(토)» 모양으로 다듬는다
            day = parse_date(de.get())
            if day:
                put(de, date_label(day))

        de.bind("<KeyRelease>", typed_date)
        de.bind("<FocusOut>", tidy_date)
        te.bind("<KeyRelease>", lambda ev: preview())

        def done():
            self.strip.changed(now=True)
            self.strip.refresh()
            self.show_alarm()
            d.destroy()

        def ok(ev=None):
            t, msg = read()
            if t is None:
                info.configure(text=msg, fg=c["danger"])
                return
            self.m["alarm"], self.m["fired"] = t.isoformat(timespec="minutes"), False
            done()

        def off():
            self.m["alarm"], self.m["fired"] = None, False
            done()

        bf = tk.Frame(d_in, bg=c["bg"])
        bf.pack(pady=(px(4), px(10)))
        tk.Button(bf, text="알림 맞추기", font=self.font(9, True), **themes.popup_button(c), padx=px(8), command=ok).pack(side="left", padx=px(3))
        if on:
            tk.Button(bf, text="알림 끄기", font=self.font(9), **themes.popup_button(c, secondary=True), padx=px(6), command=off).pack(side="left", padx=px(3))
        tk.Button(bf, text="취소", font=self.font(9), **themes.popup_button(c, secondary=True), padx=px(6), command=d.destroy).pack(side="left", padx=px(3))
        for e in (de, te):
            e.bind("<Return>", ok)
        d.bind("<Escape>", lambda ev: d.destroy())
        set_to(dt if on else datetime.now() + timedelta(minutes=30))
        d.update_idletasks()                             # 달력까지 넣은 창은 커서, 메모가 있는 모니터 안에 다 보이게 자리를 잡는다
        l, t, r, b = screen_area(self)
        x = max(l, min(self.winfo_rootx() + px(10), r - d.winfo_reqwidth()))
        y = max(t, min(self.winfo_rooty() + px(30), b - d.winfo_reqheight()))
        card_show(d, px, at=(x, y))
        d.focus_force()
        te.focus_set()
        te.select_range(0, "end")

    def flash(self, n=8):
        if not self.winfo_exists():
            return
        c = themes.mix(self.c["head"], POPUP["warning"], .42) if n > 0 and n % 2 else self.c["head"]
        self.head.configure(bg=c)
        self.handle.configure(bg=c)
        for w in [self.title_e] + self.btns:
            w.configure(bg=c)
        if n > 0:
            self.after(350, lambda: self.flash(n - 1))

    # 크기 조절
    def _rs_bind(self, w, mode):
        w.bind("<ButtonPress-1>", lambda e: self._rs_start(e, mode))
        w.bind("<B1-Motion>", self._rs_move)
        w.bind("<ButtonRelease-1>", lambda e: self._rs_end())

    def _rs_start(self, e, mode):
        self._rs = (e.x_root, e.y_root, self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height(), mode)

    def _rs_move(self, e):
        px0, py0, x0, y0, w0, h0, mode = self._rs
        vl, vt, vr, vb = virtual_area(self)
        dx, dy = e.x_root - px0, e.y_root - py0
        x, y, w, h = x0, y0, w0, h0
        if "e" in mode:
            w = max(self.min_w, min(w0 + dx, vr - x0))
        if "w" in mode:                                  # 왼쪽 끝을 끈다: 오른쪽 끝은 그대로
            w = max(self.min_w, min(w0 - dx, x0 + w0 - vl))
            x = x0 + w0 - w
        if "s" in mode:
            h = max(self.min_h, min(h0 + dy, vb - y0))
        if "n" in mode:                                  # 위쪽 끝을 끈다: 아래 끝은 그대로
            h = max(self.min_h, min(h0 - dy, y0 + h0 - vt))
            y = y0 + h0 - h
        self.geometry("%dx%d+%d+%d" % (w, h, x, y))

    def _rs_end(self):
        self.m["w"], self.m["h"] = self.winfo_width(), self.winfo_height()
        self.save_pos()
        if self.m.get("kind") == "check":
            self.build_body()

    # 색·투명도
    def apply_theme(self):
        c = self.c = pal(self.m)
        self.configure(bg=c["edge"])
        self.inner.configure(bg=c["bg"])
        self.head.configure(bg=c["head"])
        self.handle.configure(bg=c["head"])
        self.stripe.configure(bg=c["edge"])
        self.title_e.configure(bg=c["head"])
        for b in self.btns:
            b.configure(bg=c["head"])
        self.alarm_lb.configure(bg=c["bg"])
        self.body.configure(bg=c["bg"])
        for w in self.edges:
            w.configure(bg=c["bg"])
        for w in self.edges_head:
            w.configure(bg=c["head"])
        self.grip.configure(bg=c["bg"], fg=c["edge"])
        if hasattr(self, "text_w"):
            self.m["text"] = self.text_w.get("1.0", "end-1c")
        self.build_body()
        self.strip.refresh()

    def style_dialog(self):
        old = getattr(self, "_style_d", None)
        if old is not None and old.winfo_exists():
            old.lift()
            return
        px = self.px
        NB = POPUP["bg"]
        d, d_in = card_window(self, px, self.font, "🎨 메모 꾸미기", NEUTRAL)
        self._style_d = d
        tk.Label(d_in, text="배경색", bg=NB, fg=INK, font=self.font(9, True)).pack(anchor="w", padx=px(12), pady=(px(10), px(4)))
        row = tk.Frame(d_in, bg=NB)
        row.pack(padx=px(10))
        sw = {}

        def mark():
            for k, w in sw.items():
                w.configure(highlightbackground=INK if k == (self.m.get("color") or "yellow") else NB)

        def pick(k):
            self.m["color"] = k
            self.strip.changed(now=True)
            self.apply_theme()
            mark()

        for k, p in PAPER_COLORS.items():
            w = tk.Label(row, text="", bg=p["bg"], width=3, height=1, cursor="hand2", relief="solid", bd=1,
                         highlightthickness=2, highlightbackground=NB)
            w.pack(side="left", padx=px(2), pady=px(2))
            w.bind("<Button-1>", lambda e, kk=k: pick(kk))
            sw[k] = w
        mark()
        tk.Label(d_in, text="투명도  (오른쪽일수록 비쳐 보여요)", bg=NB, fg=INK, font=self.font(9, True)).pack(anchor="w", padx=px(12), pady=(px(8), 0))
        sc = tk.Scale(d_in, from_=0, to=int(round((1 - ALPHA_MIN) * 100)), orient="horizontal", length=px(220), bg=NB,
                      highlightthickness=0, fg=INK, activebackground=POPUP["head"], troughcolor=POPUP["edge"], showvalue=True, resolution=5, font=self.font(8))
        sc.set(int(round((1 - memo_alpha(self.m)) * 100)))
        sc.pack(padx=px(12))

        def set_alpha(v):
            a = round(1 - float(v) / 100, 2)
            self.m["alpha"] = a
            try:
                self.attributes("-alpha", a)
            except Exception:
                pass
            self.strip.changed()

        sc.configure(command=set_alpha)
        tk.Label(d_in, text="글씨 크기  (글 위에서 Ctrl+마우스 휠로도 바꿔요)", bg=NB, fg=INK, font=self.font(9, True)).pack(anchor="w", padx=px(12), pady=(px(8), 0))
        fs = self._fs_scale = tk.Scale(d_in, from_=FS_MIN, to=FS_MAX, orient="horizontal", length=px(220), bg=NB, highlightthickness=0,
                                       fg=INK, activebackground=POPUP["head"], troughcolor=POPUP["edge"], showvalue=True, resolution=1, font=self.font(8))
        fs.set(memo_fs(self.m))
        fs.pack(padx=px(12))
        fs.configure(command=lambda v: self.set_fs(int(float(v))))
        tk.Button(d_in, text="닫기", font=self.font(9), **themes.popup_button(POPUP), padx=px(10), command=d.destroy).pack(pady=(px(4), px(10)))
        card_show(d, px, at=(self.winfo_rootx() + px(10), self.winfo_rooty() + px(30)))

    # 옮기기·닫기·지우기
    def _drag_start(self, e):
        self._dx, self._dy = e.x_root - self.winfo_x(), e.y_root - self.winfo_y()

    def _drag(self, e):
        self.geometry("+%d+%d" % (e.x_root - self._dx, e.y_root - self._dy))

    def save_pos(self):
        try:
            self.m["x"], self.m["y"] = self.winfo_x(), self.winfo_y()
            self.strip.changed()
        except Exception:
            pass

    def close(self):
        if hasattr(self, "text_w"):
            self._set("text", self.text_w.get("1.0", "end-1c"))
        self.strip.close(self.m["id"])

    def delete(self):
        self.strip.delete(self.m["id"], parent=self)
