# -*- coding: utf-8 -*-
"""업무위젯 달력 — 날짜·일정 계산 함수와 달력 칸.

stdlib 의 calendar 를 쓰므로 이 파일 이름을 calendar.py 로 바꾸지 말 것.
일정 한 건: {"id", "date": "YYYY-MM-DD", "text", "color"} — color 가 없거나 모르는 값이면 초록(보통)
"""
import calendar
import tkinter as tk
import uuid
from datetime import date, timedelta

from postit import NEUTRAL, alarm_dt, ask_yesno, card_show, card_window, date_label, memo_name, screen_area

# 100% 크기 기준 높이 (그릴 때 px() 를 거친다)
HEAD_H, DOW_H, ROW_H, FOOT_H = 22, 18, 30, 6     # 머리줄 · 요일 줄 · 주 한 줄 · 아래 여백
TEXT_MAX = 60          # 일정 한 건의 글자 수
DAY_MAX = 10           # 하루에 일정 몇 건까지
FIRST_MONTH, LAST_MONTH = date(1900, 1, 1), date(2100, 12, 1)
SIDE, ARROW_W = 4, 32  # 날짜 칸 좌우 여백 · ◀ ▶ 를 누를 수 있는 너비
FOLD_X, FOLD_GAP, FOLD_R = 22, 12, 10  # 접기 단추 둘(▴ ▾): ▶ 칸에서 떨어진 거리 · 둘 사이 간격의 절반 · 누를 수 있는 반지름
LEVELS_FOLD = (0, 1, 2)   # 0 펼침 · 1 이번 주 한 줄 · 2 머리줄만
RECHECK_MS = (50, 200, 500)     # 날짜 창을 올린 뒤 몇 ms 에 자리를 다시 확인할지

CARD, EDGE = "#ffffff", "#e4e0d8"                                # 위젯 타일과 같은 바탕·테두리
SUN, SAT, DAY, GREEN = "#c82014", "#1f5fbf", "#212121", "#00754A"
HEAD = "#e0eee6"
ORANGE = "#e8710a"
LEVELS = (("green", "보통", GREEN), ("orange", "중간", ORANGE), ("red", "높음", SUN))   # 중요도: 낮은 것부터
COLORS = {key: color for key, _, color in LEVELS}
RANK = [key for key, _, _ in LEVELS]
NORMAL = RANK[0]
DIM = "#a8a49b"        # 접었을 때 이웃 달의 날짜
GAP_X = 6              # 위젯과 날짜 창 사이

# 날짜 창 안내 글
ENTRY_HINT = "일정 적고 Enter"
EDIT_HINT = "글이나 색을 바꾸고 Enter"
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
    """weeks 줄이 보일 때의 높이. 0 이면 머리줄만."""
    return px(HEAD_H) + (px(DOW_H) + weeks * px(ROW_H) if weeks else 0) + px(FOOT_H)


def week_of(day):
    """day 가 든 주(일요일부터)의 7일"""
    start = day - timedelta(days=(day.weekday() + 1) % 7)
    return [start + timedelta(days=i) for i in range(7)]


def shift_week(start, n):
    """주 시작(일요일) start 에서 n 주 옮긴 주의 시작 (지원하는 달 범위를 벗어나지 않는다)"""
    lo, hi = week_of(FIRST_MONTH)[0], week_of(date(LAST_MONTH.year, 12, 31))[0]
    try:
        return max(lo, min(hi, start + timedelta(weeks=n)))
    except OverflowError:
        return lo if n < 0 else hi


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


def level_of(value):
    """저장된 색 값 → 아는 중요도 이름 (모르면 보통)"""
    return value if isinstance(value, str) and value in COLORS else NORMAL


def new_event(day, text, color=NORMAL):
    """한 줄로 다듬은 새 일정. 남는 글자가 없으면 None."""
    text = text.encode("utf-8", "replace").decode("utf-8")                # 저장할 수 없는 글자(짝 없는 대리 코드)를 바꾼다
    text = " ".join(text.split())[:TEXT_MAX]
    if not text:
        return None
    return {"id": uuid.uuid4().hex[:10], "date": day.isoformat(), "text": text, "color": level_of(color)}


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


def day_levels(events, memos):
    """점을 찍을 날짜 → 중요도. 하루에 여러 건이면 가장 높은 것, 메모 알림만 있으면 보통. {«YYYY-MM-DD»: 이름}"""
    levels = {d.isoformat(): NORMAL for d in memo_marks(memos)}
    for e in events:
        levels[e["date"]] = max(level_of(e.get("color")), levels.get(e["date"], NORMAL), key=RANK.index)
    return levels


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

    def __init__(self, master, bg, px, font, width, events, save, memos, open_memo, on_resize, today=None,
                 fold=0, on_fold=None):
        super().__init__(master, bg=bg)
        self.px, self.font, self.cal_w = px, font, width
        self.events = events
        self._save, self._memos, self._open_memo, self._on_resize = save, memos, open_memo, on_resize
        self.today = today or date.today()
        self.month = self.today.replace(day=1)                    # 보는 달의 1일
        self.level = fold if fold in LEVELS_FOLD else 0           # 0 펼침 · 1 이번 주 한 줄 · 2 머리줄만 (모르는 값은 펼침)
        self.week = week_of(self.today)[0]                        # 접었을 때 보는 주의 일요일
        self._on_fold = on_fold or (lambda level: None)
        self.popup = None                                         # 열려 있는 날짜 창 (한 번에 하나)
        self.canvas = tk.Canvas(self, width=width, height=self.need_height(), bg=CARD, bd=0, highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<MouseWheel>", lambda e: self.go(-1 if e.delta > 0 else 1))
        self.redraw()

    # 달(한 줄일 때는 주) 넘기기
    def show_month(self, first):
        self.month = shift_month(first, 0)
        self.redraw()

    def go(self, n):
        if self.level == 1:
            self.week = shift_week(self.week, n)
            self.redraw()
        else:
            self.show_month(shift_month(self.month, n))

    def go_today(self):
        if self.level == 1:
            self.week = week_of(self.today)[0]
            self.redraw()
        else:
            self.show_month(self.today)

    def fold_more(self):
        """한 단 접기: 펼침 → 이번 주 한 줄 → 머리줄만"""
        self._set_level(self.level + 1)

    def fold_less(self):
        """한 단 펼치기"""
        self._set_level(self.level - 1)

    def _set_level(self, new):
        old = self.level
        if new == old or new not in LEVELS_FOLD:
            return
        if new == 1:                                           # 한 줄은 늘 이번 주
            self.week = week_of(self.today)[0]
        elif old == 1:                                         # 한 줄에서 나오면 보던 주가 든 달
            self.month = shift_month(week_of(self.week)[3].replace(day=1), 0)
        self.level = new
        self._on_fold(new)                                     # 기억은 부른 쪽이 한다
        self.redraw()

    def tick(self, today):
        """날짜가 바뀌면 오늘 표시를 옮긴다. 이번 달(한 줄이면 이번 주)을 보고 있었으면 새 달(주)로 따라간다."""
        if today == self.today:
            return
        if self.level == 1:
            follow = self.week == week_of(self.today)[0]
            self.today = today
            if follow:
                self.week = week_of(today)[0]
            self.redraw()
            return
        follow = self.month == self.today.replace(day=1)
        self.today = today
        self.show_month(today if follow else self.month)

    # 자리 계산
    def _rows(self):
        """지금 보이는 주들 (펼치면 그 달의 모든 주, 한 줄이면 한 주, 머리줄만이면 없다)"""
        return [week_of(self.week)] if self.level == 1 else [] if self.level == 2 else month_weeks(self.month)

    def need_height(self):
        return cal_height(len(self._rows()), self.px)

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
        for row, week in enumerate(self._rows()):
            if day in week:
                return self._col_x(week.index(day)), self._row_y(row)
        return None

    def day_at(self, x, y):
        """(x, y) 에 있는 날짜. 날짜 칸이 아니면 None."""
        px = self.px
        col = int((x - px(SIDE)) // self._col_w())
        row = (y - px(HEAD_H) - px(DOW_H)) // px(ROW_H)
        weeks = self._rows()
        return weeks[row][col] if 0 <= row < len(weeks) and 0 <= col < 7 else None

    # 그리기
    def redraw(self):
        px, c, h = self.px, self.canvas, self.need_height()
        resized = int(c.cget("height")) != h
        if resized:
            c.configure(height=h)
        c.delete("all")
        c.create_rectangle(0, 0, self.cal_w - 1, h - 1, fill=CARD, outline=EDGE)
        bottom = min(h - 2, px(HEAD_H))
        c.create_rectangle(1, 1, self.cal_w - 2, bottom, fill=HEAD, outline="")
        c.create_line(1, bottom, self.cal_w - 2, bottom, fill=EDGE)
        y = px(HEAD_H) // 2
        c.create_text(px(ARROW_W) // 2, y, text="◀", fill=GREEN, font=self.font(9))
        c.create_text(self.cal_w - px(ARROW_W) // 2, y, text="▶", fill=GREEN, font=self.font(9))
        shown = week_of(self.week)[3] if self.level == 1 else self.month  # 한 줄일 때는 그 주 한가운데 날의 달
        c.create_text(self.cal_w // 2, y, text="%d년 %d월" % (shown.year, shown.month), fill=GREEN,
                      font=self.font(9, True), tags="title")
        mid = self.cal_w - px(ARROW_W) - px(FOLD_X)
        for text, x, on, tag in (("▴", mid - px(FOLD_GAP), self.level < 2, "fold-up"),      # 접기 · 펼치기 단추
                                 ("▾", mid + px(FOLD_GAP), self.level > 0, "fold-down")):  # 더 할 수 없으면 흐리게
            c.create_text(x, y, text=text, fill=GREEN if on else DIM, font=self.font(13, True), tags=("fold", tag))
        if self.level == 2:
            return self._finish(resized)
        for col, name in enumerate("일월화수목금토"):
            c.create_text(self._col_x(col), px(HEAD_H) + px(DOW_H) // 2, text=name, fill=_day_color(col), font=self.font(8))
        marked = day_levels(self.events, self._memos())
        for row, week in enumerate(self._rows()):
            for col, day in enumerate(week):
                if day is None:
                    continue
                x, y = self._col_x(col), self._row_y(row)
                today = day == self.today
                if today:
                    half_w, half_h = px(14), px(ROW_H) // 2 - 1
                    c.create_rectangle(x - half_w, y - half_h, x + half_w, y + half_h, fill=HEAD, outline=GREEN,
                                       width=max(1, px(1)), tags="today")
                other = self.level == 1 and day.month != shown.month    # 한 줄일 때 이웃 달의 날짜는 흐리게
                c.create_text(x, y - px(5), text=str(day.day), fill=DIM if other else _day_color(col),
                              font=self.font(9, today))
                key = day.isoformat()
                if key in marked:                                  # 몇 건이든 점은 하나, 색은 가장 높은 중요도
                    r, dy = max(2, px(3)), y + px(8)
                    c.create_oval(x - r, dy - r, x + r, dy + r, fill=COLORS[marked[key]], outline="",
                                  tags=("dot", "dot-" + key))
        self._finish(resized)

    def _finish(self, resized):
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
            if not day:
                return
            if self.popup is not None and self.popup.day == day:          # 열린 날짜를 다시 누르면 닫는다
                self.close_popup()
                return
            top = self.winfo_toplevel()                                   # 달력을 가리지 않게 위젯 옆에 띄운다
            self.open_day(day, at=(e.x_root, e.y_root - px(12)),
                          beside=(top.winfo_rootx(), top.winfo_rootx() + top.winfo_width()))
        elif e.x < px(ARROW_W):
            self.go(-1)
        elif e.x >= self.cal_w - px(ARROW_W):
            self.go(1)
        elif abs(e.x - (self.cal_w - px(ARROW_W) - px(FOLD_X) - px(FOLD_GAP))) <= px(FOLD_R):
            self.fold_more()
        elif abs(e.x - (self.cal_w - px(ARROW_W) - px(FOLD_X) + px(FOLD_GAP))) <= px(FOLD_R):
            self.fold_less()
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

    def add_event(self, day, text, color=NORMAL):
        new = new_event(day, text, color)
        if not new or len(events_on(self.events, day)) >= DAY_MAX:
            return False
        return self._commit(self.events + [new])

    def edit_event(self, eid, text, color=None):
        """color 를 안 주면 색은 그대로 둔다"""
        old = self._find(eid)
        new = old and new_event(date.fromisoformat(old["date"]), text, color)    # 새 일정과 같은 방식으로 다듬는다
        if not new:
            return False
        change = {"text": new["text"]} if color is None else {"text": new["text"], "color": new["color"]}
        return self._commit([dict(e, **change) if e["id"] == eid else e for e in self.events])

    def remove_event(self, eid):
        if not self._find(eid):
            return False
        return self._commit([e for e in self.events if e["id"] != eid])

    # 날짜 창
    def open_day(self, day, at=None, beside=None):
        """day 의 일정·메모 알림 창. at: 띄울 화면 좌표. beside: 가리지 않을 가로 범위 (왼쪽, 오른쪽) — 자리가 있는 쪽 옆에 띄운다.
        같은 날짜가 열려 있으면 앞으로 가져온다."""
        d = self.popup
        if d is not None and d.day == day:
            d.lift()
        else:
            self.close_popup()
            d = self._make_popup(day)
            if at:                                         # card_show 는 모든 모니터를 합친 아래 끝만 보므로 작업 영역은 여기서 맞춘다
                d.update_idletasks()
                left, _, right, bottom = screen_area(self)
                x, w, gap = at[0], d.winfo_reqwidth(), self.px(GAP_X)
                if beside and beside[0] - gap - w >= left:
                    x = beside[0] - gap - w
                elif beside and beside[1] + gap + w <= right:
                    x = beside[1] + gap
                at = (x, min(at[1], bottom - d.winfo_reqheight()))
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
        d.entry = tk.Entry(inner, font=self.font(10), width=28, bg=NEUTRAL["field"], fg=DAY,
                           insertbackground=DAY, relief="flat", highlightthickness=1,
                           highlightbackground=EDGE, highlightcolor=GREEN)
        d.entry.pack(fill="x", ipady=px(3), padx=px(10), pady=(px(6), 0))
        d.wrap = d.entry.winfo_reqwidth() - px(10)         # 줄과 안내 글은 입력 칸 너비 안에서 접어 창 너비를 지킨다
        row = tk.Frame(inner, bg=bg)                       # 중요도 색 고르기
        row.pack(anchor="w", padx=px(10), pady=(px(6), 0))
        tk.Label(row, text="중요도", bg=bg, fg=DAY, font=self.font(8)).pack(side="left", padx=(0, px(4)))
        d.color, d.chips = NORMAL, {}
        for key, name, color in LEVELS:
            chip = tk.Label(row, text="● " + name, bg=bg, fg=color, font=self.font(9), cursor="hand2",
                            padx=px(5), pady=px(1), highlightthickness=1)
            chip.pack(side="left", padx=(0, px(3)))
            chip.bind("<Button-1>", lambda e, k=key: self.pick_color(k))
            d.chips[key] = chip
        d.msg = tk.Label(inner, bg=bg, font=self.font(8), wraplength=d.wrap, justify="left")
        d.msg.pack(anchor="w", padx=px(10), pady=(px(2), px(8)))
        d.entry.bind("<Button-1>", lambda e: (d.focus_force(), d.entry.focus_set()), add="+")   # 테두리 없는 창: 누를 때 키보드를 가져온다
        d.entry.bind("<Return>", lambda e: self.submit())
        d.bind("<Escape>", lambda e: self.close_popup())
        d.bind("<Destroy>", lambda e: self._popup_gone(e.widget))          # 머리줄 ✕ 는 창을 바로 없앤다
        self.popup = d
        self._paint_chips()
        self._say()
        self._fill_popup()
        return d

    def _paint_chips(self):
        """고른 색에만 흰 바탕과 테두리를 준다"""
        d = self.popup
        for key, chip in d.chips.items():
            on = key == d.color
            edge = COLORS[key] if on else NEUTRAL["bg"]
            chip.configure(highlightbackground=edge, highlightcolor=edge, bg=HEAD if on else NEUTRAL["bg"])

    def pick_color(self, key):
        """새로 넣거나 고치는 일정의 색. 저장은 Enter 때."""
        d = self.popup
        if d is None:
            return
        d.color = level_of(key)
        self._paint_chips()
        d.entry.focus_set()

    def _fill_popup(self):
        """날짜 창의 목록만 다시 만든다 (입력 칸의 글은 그대로)"""
        d, px, bg = self.popup, self.px, NEUTRAL["bg"]
        for w in d.box.winfo_children():
            w.destroy()
        d.box.configure(height=1)                          # 줄이 하나도 없으면 Tk 가 높이를 스스로 줄이지 않는다

        def line(master, text, click, side="top", fg=DAY, wrap=d.wrap, expand=True):
            lb = tk.Label(master, text=text, bg=bg, fg=fg, font=self.font(9), cursor="hand2", justify="left",
                          anchor="nw", wraplength=wrap, pady=px(1))
            lb.pack(side=side, fill="x", anchor="n", expand=expand and side == "left")
            lb.bind("<Button-1>", lambda e: click())
            return lb

        for ev in events_on(self.events, d.day):
            row = tk.Frame(d.box, bg=bg)
            row.pack(fill="x")
            # ✕ 를 먼저 붙여야 긴 글에 밀리지 않는다
            x = line(row, "✕", lambda k=ev["id"]: self.ask_delete(k), side="right", fg=DIM)
            dot = line(row, "●", lambda k=ev["id"]: self.begin_edit(k), side="left",
                       fg=COLORS[level_of(ev.get("color"))], expand=False)
            line(row, ev["text"], lambda k=ev["id"]: self.begin_edit(k), side="left",
                 wrap=d.wrap - x.winfo_reqwidth() - dot.winfo_reqwidth())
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
        hint = EDIT_HINT if self.popup.editing else ENTRY_HINT
        self.popup.msg.configure(text=error or hint, fg=SUN if error else DIM)
        self._keep_on_screen()                             # 오류 안내는 두 줄이라 창이 자란다

    def _put_entry(self, text="", editing=None, color=NORMAL):
        d = self.popup
        d.editing, d.color = editing, color
        self._paint_chips()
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
        elif self.edit_event(d.editing, text, d.color) if d.editing else self.add_event(d.day, text, d.color):
            self._put_entry()
        else:
            self._say(MSG_SAVE)

    def begin_edit(self, eid):
        """일정 글을 입력 칸으로 불러온다"""
        old = self._find(eid)
        if self.popup is None or old is None:
            return
        self._put_entry(old["text"], eid, level_of(old.get("color")))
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
