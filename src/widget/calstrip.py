# -*- coding: utf-8 -*-
"""업무위젯 달력 — 날짜·일정 계산 함수와 달력 칸.

stdlib 의 calendar 를 쓰므로 이 파일 이름을 calendar.py 로 바꾸지 말 것.
일정 한 건: {"id", "date": "YYYY-MM-DD", "text"}
"""
import calendar
import tkinter as tk
import uuid
from datetime import date

from postit import alarm_dt, memo_name

# 100% 크기 기준 높이 (그릴 때 px() 를 거친다)
HEAD_H, DOW_H, ROW_H, FOOT_H = 22, 16, 24, 6     # 머리줄 · 요일 줄 · 주 한 줄 · 아래 여백
TEXT_MAX = 60          # 일정 한 건의 글자 수
DAY_MAX = 10           # 하루에 일정 몇 건까지
FIRST_MONTH, LAST_MONTH = date(1900, 1, 1), date(2100, 12, 1)
SIDE, ARROW_W = 4, 32  # 날짜 칸 좌우 여백 · ◀ ▶ 를 누를 수 있는 너비

CARD, EDGE = "#ffffff", "#e4e0d8"                                # 위젯 타일과 같은 바탕·테두리
SUN, SAT, DAY, GREEN = "#c82014", "#1f5fbf", "#212121", "#00754A"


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
        if resized:
            self._on_resize()

    # 누르기
    def _click(self, e):
        px = self.px
        if e.y >= px(HEAD_H):
            day = self.day_at(e.x, e.y)
            if day:
                self.open_day(day)
        elif e.x < px(ARROW_W):
            self.go(-1)
        elif e.x >= self.cal_w - px(ARROW_W):
            self.go(1)
        else:
            x1, _, x2, _ = self.canvas.bbox("title")
            if x1 <= e.x <= x2:
                self.go_today()

    def open_day(self, day):
        """날짜 창 열기 (아직 없음)"""
