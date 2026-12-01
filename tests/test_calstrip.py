# tests/test_calstrip.py
import re, sys, unittest
import tkinter as tk
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "widget"))
sys.dont_write_bytecode = True
import calstrip as C
import postit as P

px = lambda n: n


class Pure(unittest.TestCase):
    def test_weeks_and_height(self):
        for first, n, h in ((date(2026, 2, 1), 4, 166), (date(2026, 12, 1), 5, 196), (date(2026, 8, 1), 6, 226)):
            w = C.month_weeks(first)
            self.assertEqual((len(w), C.cal_height(len(w), px)), (n, h))
        self.assertEqual(C.month_weeks(date(2026, 12, 1))[0][:3], [None, None, date(2026, 12, 1)])

    def test_shift_month(self):
        self.assertEqual(C.shift_month(date(2026, 12, 1), 1), date(2027, 1, 1))
        self.assertEqual(C.shift_month(date(2027, 1, 1), -1), date(2026, 12, 1))
        self.assertEqual(C.shift_month(date(1900, 1, 1), -1), date(1900, 1, 1))
        self.assertEqual(C.shift_month(date(2100, 12, 1), 1), date(2100, 12, 1))

    def test_load_events_drops_broken(self):
        good = {"id": "a", "date": "2026-12-05", "text": "상담"}
        for raw in (None, "x", {}, 3):
            self.assertEqual(C.load_events(raw), [])
        bad = [None, "x", {}, dict(good, date="2026-13-01"), dict(good, date=5), dict(good, text="  "),
               dict(good, text=7), dict(good, id="")]
        self.assertEqual(C.load_events(bad + [good]), [good])

    def test_new_event_cleans_text(self):
        d = date(2026, 12, 5)
        self.assertIsNone(C.new_event(d, "   \n "))
        e = C.new_event(d, "  학부모\n상담  ")
        self.assertEqual((e["date"], e["text"]), ("2026-12-05", "학부모 상담"))
        self.assertTrue(e["id"])
        self.assertEqual(len(C.new_event(d, "가" * 200)["text"]), C.TEXT_MAX)
        C.new_event(d, "a\udcffb")["text"].encode("utf-8")        # 오류가 나면 안 된다

    def test_memo_marks(self):
        memos = [{"id": "m2", "title": "성적", "alarm": "2026-12-05T15:30", "fired": True},
                 {"id": "m1", "title": "회의", "alarm": "2026-12-05T09:00", "fired": False},
                 {"id": "m3", "alarm": None}, {"id": "m4", "alarm": "깨짐"}]
        self.assertEqual(C.memo_marks(memos), {date(2026, 12, 5): [("m1", "09:00", "회의"), ("m2", "15:30", "성적")]})

    def test_fit_home_does_not_creep(self):
        fit = lambda y, h: min(y, 1000 - h)          # 화면 높이 1000
        y, lift = 700, 0
        for h in (360, 340) * 5:
            y, lift = C.fit_home(y, lift, h, fit)
            self.assertEqual(y + lift, 700)
        self.assertEqual(C.fit_home(y, lift, 190, fit), (700, 0))


class StripBase(unittest.TestCase):
    TODAY = date(2026, 12, 1)

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.saved, self.opened, self.resized, self.memos = [], [], [], []
        self.save_fails = False
        self.cal = self.make([])

    def tearDown(self):
        self.cancel_timers()
        self.root.destroy()

    def cancel_timers(self):
        """카드 창이 걸어 둔 예약을 없앤다 — 남으면 뒤에 이벤트를 돌릴 때 «invalid command name» 이 찍힌다."""
        for i in self.root.tk.splitlist(self.root.tk.call("after", "info")):
            self.root.tk.call("after", "cancel", i)      # after_cancel 은 명령까지 지워 창을 닫을 때 오류가 난다

    def save(self, ev):
        if self.save_fails:
            raise OSError("disk")
        self.saved.append([dict(e) for e in ev])

    def make(self, events):
        return C.CalStrip(self.root, "#f2f0eb", px, lambda s, b=False: ("Malgun Gothic", s), 400, events,
                          self.save, lambda: self.memos, self.opened.append, lambda: self.resized.append(1), today=self.TODAY)

    def dots(self):
        c = self.cal.canvas
        return sorted(t[4:] for i in c.find_withtag("dot") for t in c.gettags(i) if t.startswith("dot-"))


class Drawing(StripBase):
    def test_one_dot_per_marked_day(self):
        self.memos = [{"id": "m", "title": "x", "alarm": "2026-12-05T09:00", "fired": False}]
        self.cal = self.make([{"id": "a", "date": "2026-12-05", "text": "상담"},
                              {"id": "b", "date": "2026-12-09", "text": "회의"},
                              {"id": "c", "date": "2027-01-02", "text": "다음 달"}])
        self.assertEqual(self.dots(), ["2026-12-05", "2026-12-09"])
        self.memos = []
        self.cal.redraw()
        self.assertEqual(self.dots(), ["2026-12-05", "2026-12-09"])      # 단독 일정이 있으면 점은 남는다

    def test_navigation_resizes_only_when_weeks_change(self):
        self.assertEqual(self.cal.need_height(), 196)
        self.cal.go(1)                                                     # 2027-01 은 6주
        self.assertEqual((self.cal.month, self.cal.need_height(), len(self.resized)), (date(2027, 1, 1), 226, 1))
        self.cal.go_today()
        self.assertEqual((self.cal.month, len(self.resized)), (date(2026, 12, 1), 2))
        self.cal.show_month(date(2026, 9, 1))                              # 5주 → 5주
        self.assertEqual(len(self.resized), 2)

    def test_hit_test(self):
        for d in (date(2026, 12, 1), date(2026, 12, 31)):
            self.assertEqual(self.cal.day_at(*self.cal.cell_center(d)), d)
        self.assertIsNone(self.cal.day_at(1, 1))
        self.assertIsNone(self.cal.cell_center(date(2027, 1, 1)))

    def test_tick_follows_current_month_only(self):
        self.cal.tick(date(2027, 1, 1))
        self.assertEqual(self.cal.month, date(2027, 1, 1))
        self.cal.show_month(date(2026, 3, 1))
        self.cal.tick(date(2027, 2, 1))
        self.assertEqual((self.cal.month, self.cal.today), (date(2026, 3, 1), date(2027, 2, 1)))


class Input(StripBase):
    def setUp(self):
        super().setUp()
        self.cal.canvas.winfo_id()                                        # 창을 만들어야 숨긴 채로도 이벤트가 닿는다

    def click(self, x, y):
        self.cal.canvas.event_generate("<Button-1>", x=x, y=y)

    def test_header_clicks(self):
        y = C.HEAD_H // 2
        self.click(390, y)                                                 # ▶
        self.assertEqual(self.cal.month, date(2027, 1, 1))
        self.click(10, y)                                                  # ◀
        self.click(10, y)
        self.assertEqual(self.cal.month, date(2026, 11, 1))
        self.click(100, y)                                                 # 빈 곳은 아무 일도 없다
        self.assertEqual(self.cal.month, date(2026, 11, 1))
        self.click(200, y)                                                 # 제목 → 이번 달
        self.assertEqual(self.cal.month, date(2026, 12, 1))

    def test_day_click_opens_that_day_only(self):
        picked = []
        self.cal.open_day = lambda day, at=None, beside=None: picked.append(day)
        self.click(*self.cal.cell_center(date(2026, 12, 15)))
        self.click(10, C.HEAD_H + C.DOW_H + 5)                             # 12월 첫 주의 빈 칸
        self.click(200, C.HEAD_H + 5)                                      # 요일 줄
        self.assertEqual(picked, [date(2026, 12, 15)])

    def test_day_click_passes_spot_beside_the_click(self):
        spots = []
        self.cal.open_day = lambda day, at=None, beside=None: spots.append(at)
        x, y = self.cal.cell_center(date(2026, 12, 15))
        self.cal.canvas.event_generate("<Button-1>", x=x, y=y, rootx=500, rooty=300)
        self.assertEqual(spots, [(500, 288)])

    def test_wheel_moves_month(self):
        self.cal.canvas.event_generate("<MouseWheel>", delta=-120)
        self.assertEqual(self.cal.month, date(2027, 1, 1))
        self.cal.canvas.event_generate("<MouseWheel>", delta=120)
        self.cal.canvas.event_generate("<MouseWheel>", delta=120)
        self.assertEqual(self.cal.month, date(2026, 11, 1))

    def test_canvas_height_changes_before_on_resize(self):
        seen = []
        self.cal = C.CalStrip(self.root, "#f2f0eb", px, lambda s, b=False: ("Malgun Gothic", s), 400, [],
                              self.save, lambda: self.memos, self.opened.append,
                              lambda: seen.append(int(self.cal.canvas.cget("height"))), today=self.TODAY)
        self.assertEqual((int(self.cal.canvas.cget("height")), seen), (196, []))     # 만들 때는 부르지 않는다
        self.cal.go(1)
        self.assertEqual(seen, [226])


class Events(StripBase):
    D = date(2026, 12, 5)

    def test_add_edit_remove(self):
        self.assertTrue(self.cal.add_event(self.D, "상담"))
        eid = self.cal.events[0]["id"]
        self.assertEqual(self.dots(), ["2026-12-05"])
        self.assertTrue(self.cal.edit_event(eid, "학부모 상담"))
        self.assertEqual(self.saved[-1][0]["text"], "학부모 상담")
        self.assertFalse(self.cal.edit_event(eid, "  "))
        self.assertTrue(self.cal.remove_event(eid))
        self.assertEqual((self.cal.events, self.saved[-1], self.dots()), ([], [], []))

    def test_edit_cleans_text_and_keeps_id_date_order(self):
        self.cal.add_event(self.D, "가")
        self.cal.add_event(self.D, "나")
        first, second = [dict(e) for e in self.cal.events]
        self.assertTrue(self.cal.edit_event(first["id"], "  학부모\n상담  " + "다" * 200))
        text = ("학부모 상담 " + "다" * 200)[:C.TEXT_MAX]
        self.assertEqual(self.cal.events, [dict(first, text=text), second])

    def test_unknown_id_saves_nothing(self):
        self.assertFalse(self.cal.edit_event("없음", "글"))
        self.assertFalse(self.cal.remove_event("없음"))
        self.assertEqual(self.saved, [])

    def test_day_limit(self):
        for i in range(C.DAY_MAX):
            self.assertTrue(self.cal.add_event(self.D, str(i)))
        self.assertFalse(self.cal.add_event(self.D, "하나 더"))
        self.assertTrue(self.cal.add_event(date(2026, 12, 6), "다른 날"))

    def test_save_failure_keeps_text_and_shows_error(self):
        self.cal.open_day(self.D)
        self.save_fails = True
        self.cal.popup.entry.insert(0, "상담")
        self.cal.submit()
        self.assertEqual((self.cal.events, self.dots(), self.cal.popup.entry.get()), ([], [], "상담"))
        self.assertIn("저장하지 못했", self.cal.popup.msg.cget("text"))

    def test_popup_submit_edit_delete(self):
        self.cal.open_day(self.D)
        self.cal.popup.entry.insert(0, "상담")
        self.cal.submit()
        self.assertEqual(self.cal.popup.entry.get(), "")
        eid = self.cal.events[0]["id"]
        self.cal.begin_edit(eid)
        self.assertEqual(self.cal.popup.entry.get(), "상담")
        self.cal.popup.entry.insert("end", " 2")
        self.cal.submit()
        self.assertEqual([e["text"] for e in self.cal.events], ["상담 2"])
        self.cal.confirm = lambda *a: False
        self.cal.ask_delete(eid)
        self.assertEqual(len(self.cal.events), 1)
        self.cal.confirm = lambda *a: True
        self.cal.ask_delete(eid)
        self.assertEqual(self.cal.events, [])

    def test_single_popup_and_memo(self):
        self.cal.open_day(self.D)
        first = self.cal.popup
        self.cal.open_day(date(2026, 12, 6))
        self.assertFalse(first.winfo_exists())
        self.assertIs(self.cal.popup.master, self.root)       # 위젯 창의 직속이어야 자동 접기가 막힌다
        self.cal.pick_memo("m1")
        self.assertEqual((self.opened, self.cal.popup), (["m1"], None))


class Popup(StripBase):
    D = date(2026, 12, 5)
    HINT_TEXT = "일정 적고 Enter"
    FULL = "하루에 10개까지 넣을 수 있어요"
    SAVE_FAIL = "일정을 저장하지 못했어요. 다시 Enter 를 눌러 주세요"

    def setUp(self):
        super().setUp()
        self.cal.confirm = lambda *a: self.fail("확인 창을 부르면 안 된다")      # 시험이 확인 창에서 멈추지 않게

    def type(self, text):
        e = self.cal.popup.entry
        e.delete(0, "end")
        e.insert(0, text)

    def msg(self):
        return self.cal.popup.msg.cget("text")

    def labels(self, w=None):
        for c in (w or self.cal.popup).winfo_children():
            if isinstance(c, tk.Label):
                yield c
            yield from self.labels(c)

    def rows(self):
        return [l.cget("text") for l in self.labels(self.cal.popup.box)]

    def press(self, label):
        label.winfo_id()
        label.event_generate("<Button-1>")

    def add(self, *texts):
        for t in texts:
            self.assertTrue(self.cal.add_event(self.D, t))
        return [e["id"] for e in self.cal.events]

    def test_title_hint_and_rows(self):
        self.memos = [{"id": "m1", "title": "성적 입력", "alarm": "2026-12-05T15:30", "fired": True},
                      {"id": "m2", "title": "다른 날", "alarm": "2026-12-06T09:00"}]
        self.add("학부모 상담")
        self.cal.add_event(date(2026, 12, 6), "회의")
        self.cal.open_day(self.D)
        self.assertEqual(self.cal.popup.day, self.D)
        self.assertIn("12/5(토)", [l.cget("text").split()[-1] for l in self.labels()])
        self.assertEqual(self.rows(), ["✕", "●", "학부모 상담", "⏰ 15:30 메모 «성적 입력»"])
        self.assertEqual(self.msg(), self.HINT_TEXT)

    def test_past_day_can_be_edited(self):
        self.cal.open_day(date(2026, 11, 3))
        self.type("지난 일")
        self.cal.submit()
        self.assertEqual([(e["date"], e["text"]) for e in self.cal.events], [("2026-11-03", "지난 일")])

    def test_row_clicks(self):
        self.add("상담")
        self.memos = [{"id": "m1", "title": "x", "alarm": "2026-12-05T09:00"}]
        self.cal.open_day(self.D)
        find = lambda start: next(l for l in self.labels(self.cal.popup.box) if l.cget("text").startswith(start))
        self.press(find("상담"))
        self.assertEqual(self.cal.popup.entry.get(), "상담")
        asked = []
        self.cal.confirm = lambda parent, message: asked.append((parent, message)) or False
        self.press(find("✕"))
        self.assertEqual((len(asked), len(self.cal.events)), (1, 1))
        self.assertIs(asked[0][0], self.cal.popup)
        self.assertIn("상담", asked[0][1])
        self.press(find("⏰"))
        self.assertEqual((self.opened, self.cal.popup), (["m1"], None))

    def test_blank_is_ignored_without_message(self):
        ids = self.add("상담")
        self.cal.open_day(self.D)
        self.type("   ")
        self.cal.submit()
        self.assertEqual((len(self.saved), self.msg()), (1, self.HINT_TEXT))
        self.cal.begin_edit(ids[0])
        self.type("")
        self.cal.submit()
        self.assertEqual((len(self.saved), self.msg()), (1, "글이나 색을 바꾸고 Enter"))
        self.type("새 글")                                          # 지우고 다시 적어도 고치는 중
        self.cal.submit()
        self.assertEqual([e["text"] for e in self.cal.events], ["새 글"])

    def test_limit_message_and_edit_still_allowed(self):
        ids = self.add(*[str(i) for i in range(C.DAY_MAX)])
        self.cal.open_day(self.D)
        self.type("하나 더")
        self.cal.submit()
        self.assertEqual((self.msg(), self.cal.popup.entry.get(), len(self.cal.events)), (self.FULL, "하나 더", C.DAY_MAX))
        self.cal.begin_edit(ids[0])
        self.type("고침")
        self.cal.submit()
        self.assertEqual((self.cal.events[0]["text"], self.msg()), ("고침", self.HINT_TEXT))

    def test_failed_edit_keeps_text_and_list(self):
        ids = self.add("상담")
        self.cal.open_day(self.D)
        self.cal.begin_edit(ids[0])
        self.type("바꾼 글")
        self.save_fails = True
        self.cal.submit()
        self.assertEqual((self.cal.popup.entry.get(), self.msg()), ("바꾼 글", self.SAVE_FAIL))
        self.assertEqual(([e["text"] for e in self.cal.events], self.rows()), (["상담"], ["✕", "●", "상담"]))
        self.save_fails = False
        self.cal.submit()                                            # 다시 Enter → 새 일정이 아니라 고치기
        self.assertEqual(([e["text"] for e in self.cal.events], self.msg()), (["바꾼 글"], self.HINT_TEXT))

    def test_failed_delete_keeps_text_and_list(self):
        ids = self.add("상담")
        self.cal.open_day(self.D)
        self.type("적던 글")
        self.cal.confirm = lambda *a: True
        self.save_fails = True
        self.cal.ask_delete(ids[0])
        self.assertEqual((self.cal.popup.entry.get(), self.dots(), self.rows()),
                         ("적던 글", ["2026-12-05"], ["✕", "●", "상담"]))
        self.assertIn("저장하지 못했", self.msg())
        self.assertNotEqual(self.msg(), self.FULL)
        self.save_fails = False
        self.cal.ask_delete(ids[0])
        self.assertEqual((self.cal.events, self.rows(), self.msg()), ([], [], self.HINT_TEXT))
        self.assertEqual(self.cal.popup.entry.get(), "적던 글")

    def test_deleting_edited_event_clears_entry(self):
        ids = self.add("상담")
        self.cal.open_day(self.D)
        self.cal.begin_edit(ids[0])
        self.cal.confirm = lambda *a: True
        self.cal.ask_delete(ids[0])
        self.assertEqual(self.cal.popup.entry.get(), "")
        self.type("새 일정")
        self.cal.submit()
        self.assertEqual([e["text"] for e in self.cal.events], ["새 일정"])

    def test_redraw_rebuilds_list_only(self):
        self.cal.open_day(self.D)
        d, entry = self.cal.popup, self.cal.popup.entry
        self.type("적던 글")
        self.memos = [{"id": "m1", "title": "x", "alarm": "2026-12-05T09:00"}]
        self.cal.redraw()
        self.assertEqual(self.rows(), ["⏰ 09:00 메모 «x»"])
        self.cancel_timers()
        d.update_idletasks()
        tall = d.box.winfo_reqheight()
        self.memos = []
        self.cal.redraw()
        self.cal.popup.update_idletasks()
        self.assertEqual(self.rows(), [])
        self.assertLess(self.cal.popup.box.winfo_reqheight(), tall)     # 비면 목록 자리도 줄어든다
        self.assertEqual((self.cal.popup, self.cal.popup.entry, entry.get()), (d, entry, "적던 글"))

    def test_same_day_keeps_popup(self):
        self.cal.open_day(self.D)
        first = self.cal.popup
        self.type("적던 글")
        self.cal.open_day(self.D)
        self.assertIs(self.cal.popup, first)
        self.assertEqual(first.entry.get(), "적던 글")

    def test_close_by_x_escape_and_call(self):
        self.cal.open_day(self.D)
        self.press(next(l for l in self.labels() if l.cget("text") == "✕"))
        self.assertIsNone(self.cal.popup)
        self.cal.open_day(self.D)
        d = self.cal.popup
        self.assertIn(str(d), d.entry.bindtags())                    # 입력 칸에서 누른 Esc 도 창의 바인딩이 받는다
        # 키 이벤트는 윈도우가 초점을 줄 때만 닿아 가끔 실패하므로, 창에 걸린 명령을 직접 부른다
        d.tk.eval(re.sub(r"%.", "0", d.bind("<Escape>")))
        self.assertEqual((self.cal.popup, d.winfo_exists()), (None, 0))
        self.cal.open_day(self.D)
        self.cal.close_popup()
        self.cal.close_popup()                                       # 닫혀 있어도 괜찮다
        self.assertIsNone(self.cal.popup)
        self.cal.submit()
        self.cal.begin_edit("없음")
        self.cal.ask_delete("없음")

    def test_entry_click_takes_keyboard(self):
        self.cal.open_day(self.D)
        d, calls = self.cal.popup, []
        d.focus_force = lambda: calls.append("창")
        d.entry.focus_set = lambda: calls.append("칸")
        self.press(d.entry)
        self.assertEqual(calls, ["창", "칸"])

    def test_popup_closed_while_asking(self):
        ids = self.add("상담")
        self.cal.open_day(self.D)
        self.cal.confirm = lambda *a: self.cal.close_popup() or True
        self.cal.ask_delete(ids[0])
        self.assertEqual((self.cal.events, self.cal.popup), ([], None))

    def test_other_day_opened_while_asking(self):
        ids = self.add("상담")
        self.cal.open_day(self.D)

        def switch(*a):
            self.cal.open_day(date(2026, 12, 6))
            self.type("다른 날 글")
            return True

        self.cal.confirm = switch
        self.cal.ask_delete(ids[0])
        self.assertEqual((self.cal.events, self.cal.popup.entry.get()), ([], "다른 날 글"))

    def test_strip_destroyed_while_asking(self):
        ids = self.add("상담")
        self.cal.open_day(self.D)
        self.cal.confirm = lambda *a: self.cal.destroy() or True
        self.cal.ask_delete(ids[0])
        self.assertEqual(len(self.saved), 1)                          # 없어진 달력은 저장하지 않는다

    # 창이 자랄 때의 자리
    def open_at(self, below):
        """작업 영역 아래 끝에서 below 만큼 위에 창을 연다 → (창, 아래 끝)"""
        left, _, _, bottom = P.screen_area(self.root)
        self.cal.open_day(self.D, at=(left + 100, bottom - below))
        d = self.cal.popup
        d.update_idletasks()
        return d, P.screen_area(d)[3]

    def settle(self, d, y, bottom):
        """넘칠 때만, 넘친 만큼만 올라갔는지 보고 새 y 를 돌려준다"""
        d.update_idletasks()
        self.assertEqual(d.winfo_y(), min(y, bottom - d.winfo_reqheight()))
        return d.winfo_y()

    def wait(self, ms):
        self.root.after(ms, self.root.quit)
        self.root.mainloop()

    def test_stays_on_screen_as_it_grows(self):
        d, bottom = self.open_at(150)
        start = y = d.winfo_y()
        for i in range(C.DAY_MAX):
            self.type("일정 %d" % i)
            self.cal.submit()
            y = self.settle(d, y, bottom)
        self.assertLess(y, start)                                     # 실제로 넘칠 만큼 자랐다
        self.wait(700)                       # 밀린 이벤트와 다시 확인(~500ms)이 끝난 뒤. keep_place 도 되돌리지 않는다
        self.assertEqual(d.winfo_y(), y)
        self.assertAlmostEqual(P.window_xy(d)[1], y, delta=2)         # 윈도우가 알려 주는 실제 자리
        self.cal.confirm = lambda *a: True
        self.cal.ask_delete(self.cal.events[0]["id"])                 # 줄어들 때는 그대로
        self.assertEqual(self.settle(d, y, bottom), y)

    def test_redraw_and_edit_keep_popup_on_screen(self):
        d, bottom = self.open_at(150)
        y = d.winfo_y()
        self.memos = [{"id": "m%d" % i, "title": "x", "alarm": "2026-12-05T09:%02d" % i} for i in range(8)]
        self.cal.redraw()                                             # 메모가 바뀌어 다시 그림
        y = self.settle(d, y, bottom)
        self.assertTrue(self.cal.add_event(self.D, "짧게"))
        y = self.settle(d, y, bottom)
        self.assertTrue(self.cal.edit_event(self.cal.events[0]["id"], "긴 글 " * 20))
        self.settle(d, y, bottom)

    def test_error_message_stays_on_screen(self):
        d, bottom = self.open_at(150)
        y = d.winfo_y()
        for i in range(C.DAY_MAX - 1):
            self.cal.add_event(self.D, str(i))
        y = self.settle(d, y, bottom)
        self.save_fails = True
        self.type("실패할 글")
        self.cal.submit()                                             # 안내 글이 두 줄이 되어 자란다
        self.settle(d, y, bottom)

    def test_popup_that_fits_is_not_moved(self):
        d, bottom = self.open_at(600)
        y = d.winfo_y()
        for i in range(3):
            self.cal.add_event(self.D, str(i))
        d.update_idletasks()
        self.assertLessEqual(y + d.winfo_reqheight(), bottom)
        self.assertEqual(d.winfo_y(), y)
        self.assertFalse(getattr(d, "_dragged", False))               # 자리 확인(keep_place)은 계속 일한다
        self.assertEqual(d.rechecks, [])

    def test_full_day_opens_inside_work_area(self):
        for i in range(C.DAY_MAX):
            self.cal.add_event(self.D, str(i))
        d, bottom = self.open_at(20)
        self.wait(400)
        self.assertLessEqual(d.winfo_y() + d.winfo_reqheight(), bottom)
        self.assertLessEqual(P.window_xy(d)[1] + d.winfo_height(), bottom)
        self.assertFalse(getattr(d, "_dragged", False))               # 처음 자리는 keep_place 가 계속 지킨다

    def test_long_rows_do_not_widen_popup(self):
        right = P.screen_area(self.root)[2]
        self.cal.open_day(self.D, at=(right - 5, 100))
        d = self.cal.popup
        d.update_idletasks()
        x, w = d.winfo_x(), d.winfo_reqwidth()
        self.assertLessEqual(x + w, P.virtual_area(d)[2])
        self.memos = [{"id": "m", "title": "아주긴메모이름" * 5, "alarm": "2026-12-05T09:00"}]
        self.assertTrue(self.cal.add_event(self.D, "가나다라마바사아자차카타파하" * 4))
        self.assertTrue(self.cal.add_event(self.D, "W" * C.TEXT_MAX))
        self.save_fails = True
        self.type("실패할 글")
        self.cal.submit()
        d.update_idletasks()
        self.assertEqual((d.winfo_x(), d.winfo_reqwidth(), d.winfo_width()), (x, w, w))
        for lb in self.labels():                                      # ✕ 와 글이 창 밖으로 잘리지 않는다
            self.assertLessEqual(lb.winfo_rootx() + lb.winfo_reqwidth(), x + w, lb.cget("text"))
            self.assertGreaterEqual(lb.winfo_width(), lb.winfo_reqwidth(), lb.cget("text"))

    def grown_popup(self):
        """아래 끝 근처에서 열고 가득 채워 위로 올라간 창 → (창, 올라간 y, 처음 y)"""
        d, _ = self.open_at(150)
        start = d.winfo_y()
        for i in range(C.DAY_MAX):
            self.cal.add_event(self.D, str(i))
        d.update_idletasks()
        self.assertLess(d.winfo_y(), start)
        return d, d.winfo_y(), start

    def pending(self):
        return set(self.root.tk.splitlist(self.root.tk.call("after", "info")))

    def test_recheck_undoes_a_late_slip(self):
        d, y, start = self.grown_popup()
        self.assertEqual(len(d.rechecks), len(C.RECHECK_MS))         # 거듭 옮겨도 예약은 쌓이지 않는다
        d.geometry("+%d+%d" % (d.winfo_x(), start))                   # 밀린 이벤트 때문에 옛 자리로 미끄러진 상황
        self.wait(700)
        self.assertEqual(d.winfo_y(), y)
        self.assertAlmostEqual(P.window_xy(d)[1], y, delta=2)

    def test_recheck_leaves_hand_moved_popup(self):
        d, y, _ = self.grown_popup()
        title = next(l for l in self.labels() if l.cget("text").endswith("12/5(토)"))
        x = d.winfo_x()
        title.event_generate("<ButtonPress-1>", rootx=x + 20, rooty=y + 10)
        title.event_generate("<Motion>", state=256, rootx=x + 20, rooty=y + 90)      # 머리줄을 끌어 80 아래로
        d.update_idletasks()
        self.assertEqual(d.winfo_y(), y + 80)
        self.wait(700)
        self.assertEqual(d.winfo_y(), y + 80)
        self.assertTrue(self.cal.add_event(date(2026, 12, 6), "다른 날"))            # 다시 그리면 다시 화면 안으로
        d.update_idletasks()
        self.assertEqual(d.winfo_y(), y)
        d.geometry("+%d+%d" % (x, y + 80))
        self.wait(700)                                                # 새로 옮긴 뒤의 확인은 다시 일한다
        self.assertEqual(d.winfo_y(), y)

    def test_closing_cancels_rechecks(self):
        for close in (lambda d: self.cal.close_popup(),
                      lambda d: self.press(next(l for l in self.labels() if l.cget("text") == "✕" and l.master.master.master is d))):
            self.cal.events = []
            d, _, _ = self.grown_popup()
            jobs = set(d.rechecks)
            self.assertTrue(jobs and jobs <= self.pending())
            close(d)
            self.assertIsNone(self.cal.popup)
            self.assertFalse(jobs & self.pending())

    def test_taller_than_screen_keeps_entry_visible(self):
        d, _ = self.open_at(150)
        real = C.screen_area
        C.screen_area = lambda w: (0, 0, 2000, 200)                   # 창보다 낮은 화면
        self.addCleanup(setattr, C, "screen_area", real)
        for i in range(C.DAY_MAX):
            self.cal.add_event(self.D, str(i))
        d.update_idletasks()
        self.assertGreater(d.winfo_reqheight(), 200)
        self.assertEqual(d.winfo_y() + d.winfo_reqheight(), 200)      # 아래(입력 칸)를 보이게 둔다
        self.assertGreaterEqual(d.entry.winfo_rooty(), 0)

    def test_default_confirm_uses_ask_yesno(self):
        del self.cal.confirm
        seen = []
        real = C.ask_yesno
        C.ask_yesno = lambda master, *a, **k: seen.append((master, a[-1])) or True
        self.addCleanup(setattr, C, "ask_yesno", real)
        self.assertTrue(self.cal.confirm(self.root, "지울까요?"))
        self.assertEqual(seen, [(self.root, "지울까요?")])


class Toggle(StripBase):
    D = date(2026, 12, 15)

    def setUp(self):
        super().setUp()
        self.cal.canvas.winfo_id()

    def click(self, day):
        x, y = self.cal.cell_center(day)
        self.cal.canvas.event_generate("<Button-1>", x=x, y=y, rootx=500, rooty=300)

    def test_same_day_click_closes_and_reopens(self):
        self.cal.add_event(self.D, "상담")
        self.click(self.D)
        self.assertEqual(self.cal.popup.day, self.D)
        first = self.cal.popup
        self.click(self.D)
        self.assertIsNone(self.cal.popup)
        self.assertFalse(first.winfo_exists())
        self.click(self.D)
        self.assertEqual(self.cal.popup.day, self.D)

    def test_other_day_click_switches(self):
        self.click(self.D)
        self.click(date(2026, 12, 16))
        self.assertEqual(self.cal.popup.day, date(2026, 12, 16))

    def test_click_after_closing_by_button_reopens(self):
        self.click(self.D)
        self.cal.popup.destroy()                                      # 머리줄 ✕
        self.click(self.D)
        self.assertEqual(self.cal.popup.day, self.D)

    def test_popup_opens_beside_the_widget_not_over_it(self):
        left, top, right, _ = P.screen_area(self.root)
        for wx, side in ((right - 420, "left"), (left + 5, "right")):
            self.cal.close_popup()
            self.cal.open_day(self.D, at=(wx + 100, top + 100), beside=(wx, wx + 400))
            d = self.cal.popup
            d.update_idletasks()
            if side == "left":
                self.assertLessEqual(d.winfo_x() + d.winfo_reqwidth(), wx)
            else:
                self.assertGreaterEqual(d.winfo_x(), wx + 400)


class Importance(StripBase):
    D = date(2026, 12, 5)

    def fill(self, day):
        c = self.cal.canvas
        return c.itemcget(c.find_withtag("dot-" + day.isoformat())[0], "fill")

    def type(self, text):
        e = self.cal.popup.entry
        e.delete(0, "end")
        e.insert(0, text)

    def test_color_is_stored_and_defaults_to_green(self):
        self.assertEqual(C.new_event(self.D, "a")["color"], "green")
        self.assertEqual(C.new_event(self.D, "a", "red")["color"], "red")
        self.assertEqual(C.new_event(self.D, "a", "보라")["color"], "green")

    def test_old_and_broken_colors_draw_green(self):
        self.cal = self.make([{"id": "a", "date": "2026-12-05", "text": "옛 일정"},
                              {"id": "b", "date": "2026-12-06", "text": "x", "color": 7},
                              {"id": "c", "date": "2026-12-07", "text": "x", "color": ["red"]}])
        for d in (5, 6, 7):
            self.assertEqual(self.fill(date(2026, 12, d)), C.GREEN)

    def test_dot_shows_the_most_important_color(self):
        self.memos = [{"id": "m", "title": "x", "alarm": "2026-12-05T09:00"}]
        self.cal.redraw()
        self.assertEqual(self.fill(self.D), C.GREEN)
        self.cal.add_event(self.D, "중간", "orange")
        self.assertEqual(self.fill(self.D), C.ORANGE)
        self.cal.add_event(self.D, "높음", "red")
        self.cal.add_event(self.D, "보통")
        self.assertEqual(self.fill(self.D), C.SUN)
        red = next(e["id"] for e in self.cal.events if e["color"] == "red")
        self.cal.remove_event(red)
        self.assertEqual(self.fill(self.D), C.ORANGE)

    def test_pick_color_then_enter(self):
        self.cal.open_day(self.D)
        self.assertEqual(self.cal.popup.color, "green")
        self.type("마감")
        chip = self.cal.popup.chips["red"]
        chip.winfo_id()
        chip.event_generate("<Button-1>")
        self.assertEqual((self.cal.popup.color, self.cal.popup.entry.get()), ("red", "마감"))
        self.cal.submit()
        self.assertEqual(self.cal.events[0]["color"], "red")
        self.assertEqual(self.cal.popup.color, "green")               # 다음 일정은 다시 보통
        bullet = next(w for w in self.cal.popup.box.winfo_children()[0].winfo_children() if w.cget("text") == "●")
        self.assertEqual(bullet.cget("fg"), C.SUN)

    def test_edit_loads_and_changes_color(self):
        self.cal.add_event(self.D, "마감", "orange")
        eid = self.cal.events[0]["id"]
        self.cal.open_day(self.D)
        self.cal.begin_edit(eid)
        self.assertEqual(self.cal.popup.color, "orange")
        self.cal.pick_color("red")
        self.cal.submit()
        self.assertEqual([(e["id"], e["text"], e["color"]) for e in self.cal.events], [(eid, "마감", "red")])
        self.assertTrue(self.cal.edit_event(eid, "마감 2"))            # 색을 안 주면 그대로
        self.assertEqual(self.cal.events[0]["color"], "red")

    def test_failed_save_keeps_picked_color(self):
        self.cal.open_day(self.D)
        self.cal.pick_color("red")
        self.save_fails = True
        self.type("마감")
        self.cal.submit()
        self.assertEqual((self.cal.popup.color, self.cal.popup.entry.get(), self.cal.events), ("red", "마감", []))


class Fold(StripBase):
    D = date(2026, 12, 3)
    UP = 400 - C.ARROW_W - C.FOLD_X - C.FOLD_GAP          # ▴ 접기 단추의 가운데 x
    DOWN = 400 - C.ARROW_W - C.FOLD_X + C.FOLD_GAP        # ▾ 펼치기 단추

    def setUp(self):
        self.levels = []
        super().setUp()
        self.levels.clear()                                               # 처음 만들 때 부른 것은 세지 않는다
        self.resized.clear()

    def make(self, events, fold=0):
        cal = C.CalStrip(self.root, "#f2f0eb", px, lambda s, b=False: ("Malgun Gothic", s), 400, events,
                         self.save, lambda: self.memos, self.opened.append, lambda: self.resized.append(1),
                         today=self.TODAY, fold=fold, on_fold=self.levels.append)
        cal.canvas.winfo_id()                                             # 창을 만들어야 숨긴 채로도 이벤트가 닿는다
        return cal

    def click(self, x, y):
        self.cal.canvas.event_generate("<Button-1>", x=x, y=y)

    def title(self):
        return self.cal.canvas.itemcget("title", "text")

    def fill(self, tag):
        c = self.cal.canvas
        return c.itemcget(c.find_withtag(tag)[0], "fill")

    # 주 계산
    def test_week_of_starts_on_sunday(self):
        w = C.week_of(date(2026, 12, 1))
        self.assertEqual((w[0], w[6], len(w)), (date(2026, 11, 29), date(2026, 12, 5), 7))
        self.assertEqual(C.week_of(date(2026, 11, 29))[0], date(2026, 11, 29))
        self.assertEqual(C.week_of(date(2026, 12, 5))[0], date(2026, 11, 29))

    # 높이와 단계
    def test_heights_of_the_three_levels(self):
        self.assertEqual(C.cal_height(1, px), 76)
        self.assertEqual([self.make([], fold=n).need_height() for n in (0, 1, 2)], [196, 76, 28])
        self.assertEqual(self.resized, [])                                # 만들 때는 부르지 않는다

    def test_unknown_fold_values_open_fully(self):
        for bad in (3, -1, None, "접힘", [1]):
            self.assertEqual(self.make([], fold=bad).level, 0)

    def test_fold_more_and_less_step_by_step(self):
        self.cal.fold_more()
        self.assertEqual((self.cal.level, self.cal.need_height(), self.levels, len(self.resized)), (1, 76, [1], 1))
        self.cal.fold_more()
        self.assertEqual((self.cal.level, self.cal.need_height(), self.levels, len(self.resized)), (2, 28, [1, 2], 2))
        self.cal.fold_more()                                              # 더는 접을 수 없다
        self.assertEqual((self.cal.level, self.levels, len(self.resized)), (2, [1, 2], 2))
        self.cal.fold_less()
        self.assertEqual((self.cal.level, self.cal.need_height()), (1, 76))
        self.cal.fold_less()
        self.cal.fold_less()
        self.assertEqual((self.cal.level, self.cal.need_height(), self.levels), (0, 196, [1, 2, 1, 0]))

    def test_two_buttons_fold_and_unfold(self):
        y = C.HEAD_H // 2
        self.click(self.DOWN, y)                                          # 펼친 채로는 ▾ 가 눌리지 않는다
        self.assertEqual(self.cal.level, 0)
        self.click(self.UP, y)
        self.assertEqual(self.cal.level, 1)
        self.click(self.UP, y)
        self.assertEqual(self.cal.level, 2)
        self.click(self.UP, y)
        self.assertEqual(self.cal.level, 2)
        self.click(self.DOWN, y)
        self.assertEqual(self.cal.level, 1)
        self.click(self.DOWN, y)
        self.assertEqual((self.cal.level, self.cal.month, self.resized), (0, date(2026, 12, 1), [1, 1, 1, 1]))

    def test_buttons_dim_at_the_limits(self):
        self.assertEqual((self.fill("fold-up"), self.fill("fold-down")), (C.GREEN, C.DIM))
        self.cal.fold_more()
        self.assertEqual((self.fill("fold-up"), self.fill("fold-down")), (C.GREEN, C.GREEN))
        self.cal.fold_more()
        self.assertEqual((self.fill("fold-up"), self.fill("fold-down")), (C.DIM, C.GREEN))

    def test_arrow_and_title_zones_are_unchanged(self):
        y = C.HEAD_H // 2
        self.click(390, y)                                                # ▶
        self.assertEqual(self.cal.month, date(2027, 1, 1))
        self.click(10, y)
        self.click(10, y)
        self.assertEqual(self.cal.month, date(2026, 11, 1))
        self.click(200, y)                                                # 제목 → 이번 달
        self.assertEqual(self.cal.month, date(2026, 12, 1))

    # 첫 단계: 이번 주 한 줄
    def test_week_row_shows_only_this_week_including_other_month(self):
        self.cal = self.make([{"id": "a", "date": "2026-11-29", "text": "지난달 끝", "color": "red"},
                              {"id": "b", "date": "2026-12-03", "text": "이번 주"},
                              {"id": "c", "date": "2026-12-15", "text": "다음 주들"}], fold=1)
        self.assertEqual(self.dots(), ["2026-11-29", "2026-12-03"])
        self.assertEqual(self.fill("dot-2026-11-29"), C.SUN)
        self.assertIsNone(self.cal.cell_center(date(2026, 12, 6)))
        self.assertEqual(self.cal.day_at(*self.cal.cell_center(date(2026, 11, 29))), date(2026, 11, 29))
        self.assertEqual(self.cal.day_at(*self.cal.cell_center(date(2026, 12, 5))), date(2026, 12, 5))

    def test_week_row_arrows_move_by_week(self):
        self.cal = self.make([], fold=1)
        y = C.HEAD_H // 2
        self.click(390, y)                                                # ▶
        self.assertEqual(self.cal.week, date(2026, 12, 6))
        self.click(10, y)
        self.click(10, y)
        self.assertEqual(self.cal.week, date(2026, 11, 22))
        self.click(200, y)                                                # 제목 → 이번 주
        self.assertEqual(self.cal.week, date(2026, 11, 29))
        self.cal.canvas.event_generate("<MouseWheel>", delta=-120)
        self.assertEqual(self.cal.week, date(2026, 12, 6))

    def test_week_row_title_uses_the_middle_of_the_week(self):
        self.cal = self.make([], fold=1)
        self.cal.go(-1)                                                   # 11/22 ~ 11/28
        self.assertEqual(self.title(), "2026년 11월")

    def test_clicking_a_day_works_in_the_week_row(self):
        self.cal = self.make([], fold=1)
        picked = []
        self.cal.open_day = lambda day, at=None, beside=None: picked.append(day)
        self.click(*self.cal.cell_center(self.D))
        self.assertEqual(picked, [self.D])

    def test_week_never_leaves_the_supported_range(self):
        self.cal = self.make([], fold=1)
        for _ in range(5):
            self.cal.go(-100000)
        self.assertGreaterEqual(self.cal.week, date(1899, 12, 31))
        for _ in range(5):
            self.cal.go(100000)
        self.assertLessEqual(self.cal.week, date(2100, 12, 31))

    # 둘째 단계: 머리줄만
    def test_header_only_has_no_days_and_keeps_the_title(self):
        self.cal = self.make([{"id": "a", "date": "2026-12-03", "text": "x"}], fold=2)
        self.assertEqual((self.dots(), self.title()), ([], "2026년 12월"))
        self.assertIsNone(self.cal.cell_center(self.D))
        self.click(100, C.HEAD_H + 3)                                     # 머리줄 아래 여백
        self.assertIsNone(self.cal.popup)

    def test_header_only_arrows_move_months_and_title_returns(self):
        self.cal = self.make([], fold=2)
        y = C.HEAD_H // 2
        self.click(390, y)
        self.assertEqual((self.cal.month, self.title()), (date(2027, 1, 1), "2027년 1월"))
        self.click(200, y)
        self.assertEqual((self.cal.month, self.title()), (date(2026, 12, 1), "2026년 12월"))

    def test_levels_remember_the_right_place(self):
        self.cal.go(3)                                                    # 2027-03 을 보다가
        self.cal.fold_more()
        self.assertEqual(self.cal.week, date(2026, 11, 29))               # 한 줄은 늘 이번 주
        self.cal.go(5)                                                    # 2027-01-03 주
        self.cal.fold_more()
        self.assertEqual((self.cal.month, self.title()), (date(2027, 1, 1), "2027년 1월"))
        self.cal.fold_less()
        self.assertEqual(self.cal.week, date(2026, 11, 29))               # 다시 한 줄이면 이번 주
        self.cal.go(5)
        self.cal.fold_less()
        self.assertEqual(self.cal.month, date(2027, 1, 1))                # 펼치면 보던 주가 든 달

    def test_midnight_follows_only_what_was_current(self):
        self.cal = self.make([], fold=1)
        self.cal.tick(date(2026, 12, 6))
        self.assertEqual((self.cal.week, self.cal.today), (date(2026, 12, 6), date(2026, 12, 6)))
        self.cal.go(-3)
        self.cal.tick(date(2026, 12, 7))
        self.assertEqual(self.cal.week, date(2026, 11, 15))
        self.cal = self.make([], fold=2)                                  # 머리줄만일 때는 달을 따라간다
        self.cal.tick(date(2027, 1, 2))
        self.assertEqual(self.cal.month, date(2027, 1, 1))


if __name__ == "__main__":
    unittest.main()
