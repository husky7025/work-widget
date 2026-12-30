"""오늘 할 일. 일정과 메모 원본을 참조하고 별도 사본은 저장하지 않는다."""


class TodayMixin:
    def today_rows(self, day):
        events = self.cal.events if self.cal is not None else []
        memos = self.memo_strip.memos if self.memo_strip is not None else []
        groups = {k: [] for k in ("지난 기한", "오늘 일정", "오늘 알림", "미완료")}
        for e in events:
            if e["date"] == day.isoformat():
                color = CAL.level_of(e.get("color"))
                groups["오늘 일정"].append((e["text"], e["id"], None, color))
        for m in memos:
            dt = MEMO.alarm_dt(m)
            if dt and dt.date() == day:
                title = dt.strftime("%H:%M") + "   " + MEMO.memo_name(m, 36)
                groups["오늘 알림"].append((title, m["id"], None, "alarm"))
            if m.get("kind") != "check":
                continue
            for i, item in enumerate(m.get("items") or []):
                if item.get("done"):
                    continue
                title = item.get("t", "")
                if m.get("title"):
                    title += "   ·   " + m["title"]
                late = dt and dt.date() < day
                if late:
                    title = dt.strftime("%Y-%m-%d") + "   " + title
                groups["지난 기한" if late else "미완료"].append((title, m["id"], i, "task"))
        for k in ("지난 기한", "오늘 알림"):
            groups[k].sort(key=lambda row: row[0])
        return groups

    def open_today(self):
        win = getattr(self, "today_win", None)
        if win is not None and win.winfo_exists():
            win.deiconify()
            win.lift()
            win.focus_force()
            return
        win = self.today_win = tk.Toplevel(self.root, bg=PANEL)
        win.title("오늘 할 일")
        win.attributes("-topmost", True)
        win.bind("<Escape>", lambda e: win.destroy())
        head = tk.Frame(win, bg=PANEL)
        head.pack(fill="x", padx=px(14), pady=px(12))
        title = tk.Label(head, font=F(13, True), fg=GREEN, bg=PANEL)
        title.pack(side="left")
        total = tk.Label(head, font=F(9), fg=STYLE.muted, bg=PANEL)
        total.pack(side="right")
        box = tk.Frame(win, bg=PANEL)
        box.pack(fill="both", expand=True, padx=px(14))
        style = ttk.Style(win)
        themes.list_style(style, POPUP, F(9), max(px(23), tkfont.Font(font=F(9)).metrics("linespace")+4), px(12))
        style.configure("Today.WW.Treeview", font=F(10), rowheight=px(29))
        tree = win.tree = ttk.Treeview(box, show="tree", selectmode="browse", style="Today.WW.Treeview", height=12)
        tree.column("#0", width=px(386), minwidth=px(280))
        scroll = ttk.Scrollbar(box, style="WW.Vertical.TScrollbar", orient="vertical", command=tree.yview)
        scroll.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(fill="both", expand=True)
        tree.tag_configure("heading", background=POPUP["head"], foreground=GREEN, font=F(9, True))
        tree.tag_configure("late", foreground=POPUP["danger"])
        tree.tag_configure("empty", foreground=STYLE.muted)
        if CAL:
            for key, color in CAL.COLORS.items():
                tree.tag_configure(key, foreground=color)
        detail = tk.Label(win, bg=PANEL, fg=STYLE.muted, font=F(9), anchor="w", justify="left",
                          wraplength=px(384), height=2)
        detail.pack(fill="x", padx=px(16), pady=px(6))
        actions = tk.Frame(win, bg=PANEL)
        actions.pack(fill="x", padx=px(14), pady=(0, px(12)))
        win.rows = {}
        win.last = None

        def selection():
            return win.rows.get(tree.focus()) if tree.selection() else None

        def selected(_e=None):
            row = selection()
            can_check = row and row[3] is not None
            done.configure(state="normal" if can_check else "disabled", bg=GREEN if can_check else TILE_BG)
            source.configure(state="normal" if row else "disabled")
            detail.configure(text=row[1] if row else "항목을 두 번 누르면 원본이 열립니다.")

        def refresh():
            day = datetime.now().date()
            groups = self.today_rows(day)
            if win.last == (day, groups):
                return
            win.last = day, groups
            title.configure(text=day.strftime("%m.%d") + "  오늘 할 일")
            total.configure(text="일정 %d  ·  알림 %d  ·  미완료 %d" %
                            (len(groups["오늘 일정"]), len(groups["오늘 알림"]), len(groups["지난 기한"]) + len(groups["미완료"])))
            pos = tree.yview()[0]
            tree.delete(*tree.get_children())
            win.rows.clear()
            for name, rows in groups.items():
                if name == "지난 기한" and not rows:
                    continue
                tree.insert("", "end", text="  %s   %d" % (name, len(rows)), tags=("heading",))
                if not rows:
                    tree.insert("", "end", text="    등록된 항목이 없어요", tags=("empty",))
                for text, mid, idx, tag in rows:
                    prefix = "  □  " if idx is not None else "  ●  "
                    iid = tree.insert("", "end", text=prefix + text, tags=("late" if name == "지난 기한" else tag,))
                    win.rows[iid] = name, text, mid, idx
            tree.yview_moveto(pos)
            selected()

        def act(check=False):
            row = selection()
            refresh()
            if not row or row != selection():
                return
            name, text, mid, idx = row
            if name == "오늘 일정":
                self.cal.open_day(win.last[0])
                self.cal.begin_edit(mid)
            elif check and idx is not None:
                self.complete_today_item(mid, idx)
                refresh()
                return
            else:
                if not self.memo_var.get():
                    if not self.ask("메모 보이기", "메모 줄과 알림을 켜고 원본을 열까요?", parent=win):
                        return
                    self.memo_var.set(True)
                    self.apply_memo()
                self.memo_strip.open(mid, flash=True)
            win.destroy()

        def button(text, cmd, primary=False):
            b = tk.Button(actions, text=text, command=cmd, font=F(9, True), **themes.popup_button(POPUP, secondary=not primary),
                          disabledforeground=STYLE.muted, padx=px(10))
            b.pack(side="left", padx=(0, px(5)))
            return b

        done = button("완료 체크", lambda: act(True), True)
        source = button("원본 열기", act)
        if self.cal is not None:
            button("＋ 일정", lambda: (self.cal.open_day(datetime.now().date()), win.destroy()))
        button("닫기", win.destroy)
        tree.bind("<<TreeviewSelect>>", selected)
        tree.bind("<Double-1>", lambda e: act() if tree.identify_row(e.y) == tree.focus() else None)
        tree.bind("<Return>", lambda e: act())

        def poll():
            refresh()
            win.timer = win.after(1500, poll)

        poll()
        win.bind("<Destroy>", lambda e: win.after_cancel(win.timer) if e.widget is win else None)
        win.update_idletasks()
        x, y = K.fit_on_screen(self.root.winfo_rootx(), self.root.winfo_rooty(), win.winfo_reqwidth(), win.winfo_reqheight())
        win.geometry("+%d+%d" % (x, y))
        tree.focus_set()

    def complete_today_item(self, mid, idx):
        strip = self.memo_strip
        memo = strip.find(mid)
        item = memo["items"][idx]
        item["done"] = True
        if not strip.changed(now=True):
            self.say("메모 저장을 다시 시도합니다")

        if mid in strip.wins:
            strip.wins[mid].build_body()
        strip.refresh()
