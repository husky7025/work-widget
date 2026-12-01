# -*- coding: utf-8 -*-
"""업무위젯 달력 — 날짜·일정 계산 함수와 달력 칸.

stdlib 의 calendar 를 쓰므로 이 파일 이름을 calendar.py 로 바꾸지 말 것.
일정 한 건: {"id", "date": "YYYY-MM-DD", "text"}
"""
import calendar
import tkinter as tk
import uuid
from datetime import date

from postit import INK, NEUTRAL, alarm_dt, ask_yesno, card_show, card_window, date_label, memo_name, screen_area

# 100% 크기 기준 높이 (그릴 때 px() 를 거친다)
HEAD_H, DOW_H, ROW_H, FOOT_H = 22, 16, 24, 6     # 머리줄 · 요일 줄 · 주 한 줄 · 아래 여백
TEXT_MAX = 60          # 일정 한 건의 글자 수
DAY_MAX = 10           # 하루에 일정 몇 건까지
FIRST_MONTH, LAST_MONTH = date(1900, 1, 1), date(2100, 12, 1)
SIDE, ARROW_W = 4, 32  # 날짜 칸 좌우 여백 · ◀ ▶ 를 누를 수 있는 너비
RECHECK_MS = (50, 200, 500)     # 날짜 창을 올린 뒤 몇 ms 에 자리를 다시 확인할지

CARD, EDGE = "#ffffff", "#e4e0d8"                                # 위젯 타일과 같은 바탕·테두리
SUN, SAT, DAY, GREEN = "#c82014", "#1f5fbf", "#212121", "#00754A"

# 날짜 창 안내 글
ENTRY_HINT = "일정 적고 Enter"
MSG_FULL = "하루에 %d개까지 넣을 수 있어요" % DAY_MAX
MSG_SAVE = "일정을 저장하지 못했어요. 다시 Enter 를 눌러 주세요"
MSG_DELETE = "지운 결과를 저장하지 못했어요. 다시 ✕ 를 눌러 주세요"


# ── 달·크기 ──
def month_weeks(first):
    """first 가 든 달을 일요일 시작 주들로. 그 달이 아닌 칸은 None."""
    weeks = calendar.Calendar(firstweekday=6).monthdayscalendar(first.year, first.month)
    return [[date(first.year, first.month, d) if d else None for d in w] for w in weeks]


def shift_month(first, n):
    """first 에서 n 달 옮긴 달의 1일 (1900-01 ~ 2100-12 를 벗어나지 않는다)"""
    lo, hi = (d.year * 12 + d.month - 1 for d in (FIRST_MONTH, LAST_MONTH))
    y, m = divmod(max(lo, min(hi, first.year * 12 + first.month - 1 + n)), 12)
    return date(y, m + 1, 1)


def cal_height(weeks, px):
    return px(HEAD_H) + px(DOW_H) + weeks * px(ROW_H) + px(FOOT_H)


# ── 일정 ──
def _good_event(e):
    if not isinstance(e, dict) or not all(isinstance(e.get(k), str) and e[k].strip() for k in ("id", "date", "text")):
        return False
    try:
        return date.fromisoformat(e["date"]).isoformat() == e["date"]     # «YYYY-MM-DD» 모양만
    except ValueError:
        return False


def load_events(raw):
    """저장된 값에서 온전한 일정만 (저장 순서 그대로)"""
    return [e for e in raw if _good_event(e)] if isinstance(raw, list) else []


def new_event(day, text):
    """한 줄로 다듬은 새 일정. 남는 글자가 없으면 None."""
    text = text.encode("utf-8", "replace").decode("utf-8")                # 저장할 수 없는 글자(짝 없는 대리 코드)를 바꾼다
    text = " ".join(text.split())[:TEXT_MAX]
    return {"id": uuid.uuid4().hex[:10], "date": day.isoformat(), "text": text} if text else None


def events_on(events, day):
    return [e for e in events if e["date"] == day.isoformat()]


# ── 메모 알림 ──
def memo_marks(memos):
    """알림이 있는 메모를 날짜별로: {date: [(메모 id, «HH:MM», 이름), ...]} — 시각 순, 이미 울린 것도 넣는다."""
    found = []
    for m in memos:
        dt = alarm_dt(m) if isinstance(m, dict) and m.get("id") else None
        if dt:
            found.append((dt.date(), dt.strftime("%H:%M"), m))
    marks = {}
    for day, at, m in sorted(found, key=lambda f: f[:2]):
        marks.setdefault(day, []).append((m["id"], at, memo_name(m, 20)))
    return marks


# ── 위젯 자리 ──
def fit_home(y, lift, height, fit):
    """달력 때문에 키가 바뀐 위젯의 새 y. 화면 밖으로 안 나가게 올린 만큼(lift)은 따로 기억해, 키가 줄면 제자리로 돌아온다.
    fit(y, height) 는 화면 안에 들어오는 y. 반환 (새 y, 새 lift)."""
    home = y + lift
    new_y = fit(home, height)
    return new_y, home - new_y


# ── 위젯 제목 줄 아래 달력 ──
def _day_color(col):
    return SUN if col == 0 else SAT if col == 6 else DAY


class CalStrip(tk.Frame):
    """한 달 달력. width: 화면 픽셀 너비, memos: 점으로 표시할 메모 목록을 돌려주는 함수,
    on_resize: 주 수가 바뀌어 키가 달라졌을 때 부른다."""

    def __init__(self, master, bg, px, font, width, events, save, memos, open_memo, on_resize, today=None):
        super().__init__(master, bg=bg)
        self.px, self.font, self.cal_w = px, font, width
        self.events = events
        self._save, self._memos, self._open_memo, self._on_resize = save, memos, open_memo, on_resize
        self.today = today or date.today()
        self.month = self.today.replace(day=1)                    # 보는 달의 1일
        self.popup = None                                         # 열려 있는 날짜 창 (한 번에 하나)
        self.canvas = tk.Canvas(self, width=width, height=self.need_height(), bg=CARD, bd=0, highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<MouseWheel>", lambda e: self.go(-1 if e.delta > 0 else 1))
        self.redraw()

    # 달 넘기기
    def show_month(self, first):
        self.month = shift_month(first, 0)
        self.redraw()

    def go(self, n):
        self.show_month(shift_month(self.month, n))

    def go_today(self):
        self.show_month(self.today)

    def tick(self, today):
        """날짜가 바뀌면 오늘 표시를 옮긴다. 이번 달을 보고 있었으면 새 달로 따라간다."""
        if today == self.today:
            return
        follow = self.month == self.today.replace(day=1)
        self.today = today
        self.show_month(today if follow else self.month)

    # 자리 계산
    def need_height(self):
        return cal_height(len(month_weeks(self.month)), self.px)

    def _col_w(self):
        return (self.cal_w - 2 * self.px(SIDE)) / 7

    def _col_x(self, col):
        return int(self.px(SIDE) + (col + 0.5) * self._col_w())

    def _row_y(self, row):
        """날짜 줄의 가운데 높이"""
        px = self.px
        return px(HEAD_H) + px(DOW_H) + row * px(ROW_H) + px(ROW_H) // 2

    def cell_center(self, day):
        """day 칸의 가운데 (x, y). 보는 달이 아니면 None."""
        for row, week in enumerate(month_weeks(self.month)):
            if day in week:
                return self._col_x(week.index(day)), self._row_y(row)
        return None

    def day_at(self, x, y):
        """(x, y) 에 있는 날짜. 날짜 칸이 아니면 None."""
        px = self.px
        col = int((x - px(SIDE)) // self._col_w())
        row = (y - px(HEAD_H) - px(DOW_H)) // px(ROW_H)
        weeks = month_weeks(self.month)
        return weeks[row][col] if 0 <= row < len(weeks) and 0 <= col < 7 else None

    # 그리기
    def redraw(self):
        px, c, h = self.px, self.canvas, self.need_height()
        resized = int(c.cget("height")) != h
        if resized:
            c.configure(height=h)
        c.delete("all")
        c.create_rectangle(0, 0, self.cal_w - 1, h - 1, fill=CARD, outline=EDGE)
        y = px(HEAD_H) // 2
        c.create_text(px(ARROW_W) // 2, y, text="◀", fill=DAY, font=self.font(9))
        c.create_text(self.cal_w - px(ARROW_W) // 2, y, text="▶", fill=DAY, font=self.font(9))
        c.create_text(self.cal_w // 2, y, text="%d년 %d월" % (self.month.year, self.month.month), fill=DAY,
                      font=self.font(9, True), tags="title")
        for col, name in enumerate("일월화수목금토"):
            c.create_text(self._col_x(col), px(HEAD_H) + px(DOW_H) // 2, text=name, fill=_day_color(col), font=self.font(8))
        marked = {e["date"] for e in self.events} | {d.isoformat() for d in memo_marks(self._memos())}
        for row, week in enumerate(month_weeks(self.month)):
            for col, day in enumerate(week):
                if day is None:
                    continue
                x, y = self._col_x(col), self._row_y(row)
                today = day == self.today
                if today:                                          # 오늘은 초록 테두리
                    half_w, half_h = px(13), px(ROW_H) // 2 - 1
                    c.create_rectangle(x - half_w, y - half_h, x + half_w, y + half_h, outline=GREEN,
                                       width=max(1, px(1)), tags="today")
                c.create_text(x, y - px(3), text=str(day.day), fill=_day_color(col), font=self.font(9, today))
                key = day.isoformat()
                if key in marked:                                  # 몇 건이든 점은 하나
                    r, dy = max(1, px(2)), y + px(7)
                    c.create_oval(x - r, dy - r, x + r, dy + r, fill=GREEN, outline="", tags=("dot", "dot-" + key))
        if self.popup is not None:
            self._fill_popup()
            self._keep_on_screen()
        if resized:
            self._on_resize()

    # 누르기
    def _click(self, e):
        px = self.px
        if e.y >= px(HEAD_H):
            day = self.day_at(e.x, e.y)
            if day:
                self.open_day(day, at=(e.x_root, e.y_root + px(12)))      # 누른 곳 바로 아래
        elif e.x < px(ARROW_W):
            self.go(-1)
        elif e.x >= self.cal_w - px(ARROW_W):
            self.go(1)
        else:
            x1, _, x2, _ = self.canvas.bbox("title")
            if x1 <= e.x <= x2:
                self.go_today()

    # 일정 바꾸기
    def _find(self, eid):
        return next((e for e in self.events if e["id"] == eid), None)

    def _commit(self, events):
        """저장에 성공한 뒤에만 목록을 바꾸고 다시 그린다. 저장에 실패하면 False."""
        try:
            self._save(events)
        except Exception:                                  # 기록은 save 쪽에서 한다 (일정 내용은 남기지 않는다)
            return False
        self.events = events
        self.redraw()
        return True

    def add_event(self, day, text):
        new = new_event(day, text)
        if not new or len(events_on(self.events, day)) >= DAY_MAX:
            return False
        return self._commit(self.events + [new])

    def edit_event(self, eid, text):
        old = self._find(eid)
        new = old and new_event(date.fromisoformat(old["date"]), text)    # 새 일정과 같은 방식으로 글을 다듬는다
        if not new:
            return False
        return self._commit([dict(e, text=new["text"]) if e["id"] == eid else e for e in self.events])

    def remove_event(self, eid):
        if not self._find(eid):
            return False
        return self._commit([e for e in self.events if e["id"] != eid])

    # 날짜 창
    def open_day(self, day, at=None):
        """day 의 일정·메모 알림 창. at: 띄울 화면 좌표. 같은 날짜가 열려 있으면 앞으로 가져온다."""
        d = self.popup
        if d is not None and d.day == day:
            d.lift()
        else:
            self.close_popup()
            d = self._make_popup(day)
            if at:                                         # card_show 는 모든 모니터를 합친 아래 끝만 보므로 작업 영역은 여기서 맞춘다
                d.update_idletasks()
                at = (at[0], min(at[1], screen_area(self)[3] - d.winfo_reqheight()))
            card_show(d, self.px, at=at)
        d.focus_force()
        d.entry.focus_set()

    def _make_popup(self, day):
        px, bg = self.px, NEUTRAL["bg"]
        # 위젯 창의 직속 창이어야 떠 있는 동안 위젯이 자동으로 접히지 않는다
        d, inner = card_window(self.winfo_toplevel(), px, self.font, date_label(day), NEUTRAL)
        d.day, d.editing = day, None                       # editing: 고치는 중인 일정 id
        d.by_hand, d.rechecks = False, []                  # 손으로 끌었는지 · 올린 뒤 자리 확인 예약
        head = inner.winfo_children()[0]                   # card_window 의 머리줄 (이때는 머리줄만 있다)
        for w in (head, head.winfo_children()[0]):         # 머리줄과 제목을 잡으면 손으로 옮기는 것 (✕ 는 뺀다)
            w.bind("<ButtonPress-1>", lambda e: setattr(d, "by_hand", True), add="+")
        d.box = tk.Frame(inner, bg=bg)                     # 일정·메모 줄이 들어가는 자리
        d.box.pack(fill="x", padx=px(10), pady=(px(6), 0))
        d.entry = tk.Entry(inner, font=self.font(10), width=28)
        d.entry.pack(fill="x", padx=px(10), pady=(px(6), 0))
        d.wrap = d.entry.winfo_reqwidth() - px(10)         # 줄과 안내 글은 입력 칸 너비 안에서 접어 창 너비를 지킨다
        d.msg = tk.Label(inner, bg=bg, font=self.font(8), wraplength=d.wrap, justify="left")
        d.msg.pack(anchor="w", padx=px(10), pady=(px(2), px(8)))
        d.entry.bind("<Button-1>", lambda e: (d.focus_force(), d.entry.focus_set()), add="+")   # 테두리 없는 창: 누를 때 키보드를 가져온다
        d.entry.bind("<Return>", lambda e: self.submit())
        d.bind("<Escape>", lambda e: self.close_popup())
        d.bind("<Destroy>", lambda e: self._popup_gone(e.widget))          # 머리줄 ✕ 는 창을 바로 없앤다
        self.popup = d
        self._say()
        self._fill_popup()
        return d

    def _fill_popup(self):
        """날짜 창의 목록만 다시 만든다 (입력 칸의 글은 그대로)"""
        d, px, bg = self.popup, self.px, NEUTRAL["bg"]
        for w in d.box.winfo_children():
            w.destroy()
        d.box.configure(height=1)                          # 줄이 하나도 없으면 Tk 가 높이를 스스로 줄이지 않는다

        def line(master, text, click, side="top", fg=INK, wrap=d.wrap):
            lb = tk.Label(master, text=text, bg=bg, fg=fg, font=self.font(9), cursor="hand2", justify="left",
                          anchor="nw", wraplength=wrap, pady=px(1))
            lb.pack(side=side, fill="x", anchor="n", expand=side == "left")
            lb.bind("<Button-1>", lambda e: click())
            return lb

        for ev in events_on(self.events, d.day):
            row = tk.Frame(d.box, bg=bg)
            row.pack(fill="x")
            # ✕ 를 먼저 붙여야 긴 글에 밀리지 않는다
            x = line(row, "✕", lambda k=ev["id"]: self.ask_delete(k), side="right", fg="#5c5c5c")
            line(row, "· " + ev["text"], lambda k=ev["id"]: self.begin_edit(k), side="left",
                 wrap=d.wrap - x.winfo_reqwidth())
        for mid, at, name in memo_marks(self._memos()).get(d.day, []):
            line(d.box, "⏰ %s 메모 «%s»" % (at, name), lambda k=mid: self.pick_memo(k))

    def _keep_on_screen(self, again=False):
        """창이 자라 모니터 작업 영역 아래로 넘치면 넘친 만큼만 올린다. 화면보다 큰 창도 아래(입력 칸)가 보이게.
        올린 뒤에는 밀린 창 신호 때문에 옛 자리로 미끄러지는 일이 있어 잠깐 동안 다시 본다(again). 손으로 끈 창은 다시 보지 않는다."""
        d = self.popup
        if d is None or not d.winfo_ismapped() or (again and d.by_hand):   # 처음 띄울 때의 자리는 card_show 가 정한다
            return
        d.update_idletasks()
        y = d.winfo_y()
        top_y = screen_area(d)[3] - d.winfo_reqheight()    # 아래 끝이 딱 맞는 자리
        if top_y < y:
            d._dragged = True                              # 손으로 옮긴 창처럼: keep_place 가 처음 자리로 되돌리지 않는다
            d.geometry("+%d+%d" % (d.winfo_x(), top_y))
            d.update_idletasks()
            if not again:
                self._cancel_rechecks(d)
                d.by_hand = False
                d.rechecks = [self.after(ms, self._keep_on_screen, True) for ms in RECHECK_MS]

    def _cancel_rechecks(self, d):
        for job in d.rechecks:
            self.after_cancel(job)
        d.rechecks = []

    def _popup_gone(self, widget):
        if widget is self.popup:                           # 머리줄 ✕ 로 닫힌 경우
            self._cancel_rechecks(widget)
            self.popup = None

    def close_popup(self):
        d, self.popup = self.popup, None
        if d is not None:
            self._cancel_rechecks(d)
            d.destroy()

    def _say(self, error=None):
        """입력 칸 아래 글: 오류가 없으면 쓰는 법"""
        self.popup.msg.configure(text=error or ENTRY_HINT, fg=SUN if error else "#6b6b6b")
        self._keep_on_screen()                             # 오류 안내는 두 줄이라 창이 자란다

    def _put_entry(self, text="", editing=None):
        d = self.popup
        d.editing = editing
        d.entry.delete(0, "end")
        d.entry.insert(0, text)
        self._say()

    def submit(self):
        """입력 칸 Enter: 새 일정 넣기 또는 고치던 일정 바꾸기. 안 되면 글을 남기고 까닭을 알린다."""
        d = self.popup
        if d is None or not d.entry.get().strip():
            return
        text = d.entry.get()
        if d.editing is None and len(events_on(self.events, d.day)) >= DAY_MAX:
            self._say(MSG_FULL)
        elif self.edit_event(d.editing, text) if d.editing else self.add_event(d.day, text):
            self._put_entry()
        else:
            self._say(MSG_SAVE)

    def begin_edit(self, eid):
        """일정 글을 입력 칸으로 불러온다"""
        old = self._find(eid)
        if self.popup is None or old is None:
            return
        self._put_entry(old["text"], eid)
        self.popup.focus_force()
        self.popup.entry.focus_set()

    def confirm(self, parent, message):
        return ask_yesno(parent, self.px, self.font, "🗑 일정 지우기", message, yes="지우기", no="취소", warn=True)

    def ask_delete(self, eid):
        old = self._find(eid)
        if self.popup is None or old is None:
            return
        if not self.confirm(self.popup, "«%s» 일정을 지울까요?" % old["text"]):
            return
        try:                                               # 묻는 동안 달력이 없어졌으면 아무것도 하지 않는다
            if not self.winfo_exists():
                return
        except tk.TclError:                                # 프로그램이 끝나는 중
            return
        done = self.remove_event(eid)
        d = self.popup                                     # 묻는 동안 창이 닫혔거나 다른 날짜로 바뀌었을 수 있다
        if d is None:
            return
        if not done and self._find(eid):
            self._say(MSG_DELETE)
        elif d.editing == eid:                             # 고치던 일정을 지웠으면 입력 칸도 비운다
            self._put_entry()
        else:
            self._say()

    def pick_memo(self, mid):
        self.close_popup()
        self._open_memo(mid)
