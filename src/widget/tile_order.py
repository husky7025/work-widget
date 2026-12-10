# -*- coding: utf-8 -*-
"""업무위젯 카드 자리 바꾸기 — 바로가기위젯.pyw 에서 떼어 낸 Widget 메서드 묶음 (v0.19).

바로가기위젯.pyw 가 load_part() 로 자기 이름들(px · K · EDGE · TILE_BG …)과 함께 읽어 TileOrderMixin 을 만들고, Widget 이 물려받는다.
그래서 이 파일은 import 를 따로 하지 않는다. 혼자 실행하는 파일이 아니다.

두 무리 안에서 카드를 끌어다 다른 카드 위에 놓으면 둘의 자리가 바뀐다.
  · 시계 카드 (날짜·요일·시·분·초) — 시계 줄 안에서
  · 단추 카드 (업무포털·나이스·에듀파인·DJE·업무전용·결재대기·기관접수) — 단추 줄과 기관접수 자리 사이에서
자리는 widget_state.json 의 tile_pos 에 적는다 (이 PC에만).
"""


class TileOrderMixin:
    ARR_COLOR = "#d9822b"

    # ── 시작할 때: 카드 이름표를 만들고, 저장된 자리를 되살린다 ──
    def tile_order_init(self, st):
        self.arranging = False
        self.arr_src = None
        self.arr_over = None
        self.arr_orig = {}
        self.clock_tiles = {k: self.clock[k][0] for k in CLOCK_KEYS}
        self.tile_group = {}
        for cv in self.clock_tiles.values():
            self.tile_group[cv] = "clock"
        for cv in self.slot_tiles.values():
            self.tile_group[cv] = "slot"
        for cv in self.tile_group:
            self.tile_cell(cv)                      # 지금 자리를 먼저 기억해 둔다
        self.slot_default = {n: self.tile_cell(cv) for n, cv in self.slot_tiles.items()}
        for cv in self.tile_group:
            cv.bind("<ButtonPress-1>", self.arr_press, add="+")
            cv.bind("<B1-Motion>", self.arr_move, add="+")
            cv.bind("<ButtonRelease-1>", self.arr_release, add="+")
        self.status.bind("<Button-1>", lambda e: self.arrange_stop() if self.arranging else None, add="+")
        try:
            self.tile_order_apply(st.get("tile_pos"))
        except Exception as e:
            K.log_line("업무위젯 카드 자리 복원 오류 %r — 처음 배치로" % e)
            self.tile_order_apply(None)

    @staticmethod
    def tile_cell(cv):
        gi = cv.grid_info()
        if gi:                                      # 꺼 둔(grid_remove) 카드는 빈 값이 와서, 마지막으로 본 자리를 기억해 둔다
            cv._cell = (int(gi["row"]), int(gi["column"]))
        return cv._cell

    def tile_order_apply(self, saved):
        """저장된 자리를 적용한다. 지금 칸 구성(이름·자리)과 맞지 않으면 처음 배치 그대로 둔다."""
        slots, clock = None, None
        if isinstance(saved, dict):
            raw = saved.get("slots")
            if isinstance(raw, dict):
                try:
                    cand = {n: (int(v[0]), int(v[1])) for n, v in raw.items()}
                except (TypeError, ValueError, IndexError):
                    cand = None
                if cand and set(cand) == set(self.slot_default) and sorted(cand.values()) == sorted(self.slot_default.values()):
                    slots = cand
            order = saved.get("clock")
            if isinstance(order, list) and sorted(order) == sorted(CLOCK_KEYS):
                clock = order
        for n, cv in self.slot_tiles.items():
            r, c = (slots or self.slot_default)[n]
            cv.grid(row=r, column=c)
        for i, k in enumerate(clock or CLOCK_KEYS):
            self.clock_tiles[k].grid(column=i)

    def tile_order_snapshot(self):
        return {"slots": {n: list(self.tile_cell(cv)) for n, cv in self.slot_tiles.items()},
                "clock": [k for k, _ in sorted(self.clock_tiles.items(), key=lambda kv: self.tile_cell(kv[1])[1])]}

    def tile_order_save(self):
        try:
            K.save_state(tile_pos=self.tile_order_snapshot())
        except Exception as e:
            K.log_line("업무위젯 카드 자리 저장 오류 %r" % e)

    def tile_order_reset(self):
        """처음 배치로 되돌린다."""
        self.arr_clear()
        self.tile_order_apply(None)
        self.apply_clock(save=False)                # 자리를 다시 놓으면 꺼 둔 카드도 나타나서, 끈 카드를 다시 뺀다
        try:
            K.save_state(tile_pos={})
        except Exception as e:
            K.log_line("업무위젯 카드 자리 저장 오류 %r" % e)

    # ── 자리 바꾸기 모드 ──
    def arrange_start(self):
        if self.arranging:
            return
        self.close_sub()
        self.arranging = True
        for cv in self.tile_group:
            cv.configure(cursor="fleur")
        self.say("카드를 끌어 다른 카드 위에 놓으면 자리가 바뀌어요 — 끝나면 이 글을 누르세요", self.ARR_COLOR)
        self.arr_btn_text()

    def arrange_stop(self):
        if not self.arranging:
            return
        self.arr_clear()
        self.arranging = False
        for cv in self.tile_group:
            cv.configure(cursor="hand2" if cv in self.slot_tiles.values() else "")
        self.say("카드 자리를 저장했어요", "#00754A")
        self.arr_btn_text()

    def arr_btn_text(self):
        try:
            self.arr_btn.configure(text="끝내기" if self.arranging else "자리 바꾸기")
        except (AttributeError, tk.TclError):
            pass

    def arr_mark(self, cv, on):
        """끄는 카드·놓을 자리를 주황 테두리로 (끝나면 원래 색으로)"""
        try:
            if on:
                self.arr_orig.setdefault(cv, (cv.itemcget("edge", "fill"), cv.itemcget("edge", "outline"), cv.itemcget("edge", "width")))
                cv.itemconfigure("edge", outline=self.ARR_COLOR, width=2)
            else:
                o = self.arr_orig.pop(cv, None)
                if o:
                    cv.itemconfigure("edge", fill=o[0], outline=o[1], width=o[2])
        except Exception:
            pass

    def arr_clear(self):
        for cv in list(self.arr_orig):
            self.arr_mark(cv, False)
        self.arr_src = self.arr_over = None

    def arr_target(self, e):
        w = self.root.winfo_containing(e.x_root, e.y_root)
        src = self.arr_src
        if w is not None and w is not src and self.tile_group.get(w) == self.tile_group.get(src):
            return w
        return None

    def arr_press(self, e):
        if not self.arranging:
            return
        self.arr_clear()
        self.arr_src = e.widget
        self.arr_mark(e.widget, True)

    def arr_move(self, e):
        if not self.arranging or self.arr_src is None:
            return
        tgt = self.arr_target(e)
        if tgt is not self.arr_over:
            if self.arr_over is not None:
                self.arr_mark(self.arr_over, False)
            self.arr_over = tgt
            if tgt is not None:
                self.arr_mark(tgt, True)

    def arr_release(self, e):
        if not self.arranging or self.arr_src is None:
            return
        src, tgt = self.arr_src, self.arr_target(e)
        self.arr_clear()
        if tgt is None:
            return
        a, b = self.tile_cell(src), self.tile_cell(tgt)
        src.grid(row=b[0], column=b[1])
        tgt.grid(row=a[0], column=a[1])
        self.tile_order_save()
        self.say("자리를 바꿨어요", self.ARR_COLOR)
