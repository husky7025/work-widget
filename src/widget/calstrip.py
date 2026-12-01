# -*- coding: utf-8 -*-
"""업무위젯 달력 — 날짜·일정 계산 함수.

stdlib 의 calendar 를 쓰므로 이 파일 이름을 calendar.py 로 바꾸지 말 것.
일정 한 건: {"id", "date": "YYYY-MM-DD", "text"}
"""
import calendar
import uuid
from datetime import date

from postit import alarm_dt, memo_name

# 100% 크기 기준 높이 (그릴 때 px() 를 거친다)
HEAD_H, DOW_H, ROW_H, FOOT_H = 22, 16, 24, 6     # 머리줄 · 요일 줄 · 주 한 줄 · 아래 여백
TEXT_MAX = 60          # 일정 한 건의 글자 수
DAY_MAX = 10           # 하루에 일정 몇 건까지
FIRST_MONTH, LAST_MONTH = date(1900, 1, 1), date(2100, 12, 1)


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
