# -*- coding: utf-8 -*-
"""업무위젯 ⚙ 설정 창 (탭: 화면·알림·브라우저·환경설정·펼침 메뉴·도움말) — 바로가기위젯.pyw 에서 떼어 낸 Widget 메서드 묶음.

바로가기위젯.pyw 가 load_part() 로 자기 이름들(px · F · K · PANEL …)과 함께 읽어 SettingsMixin 를 만들고, Widget 이 그것을 물려받는다.
그래서 이 파일 안의 이름은 바로가기위젯.pyw 의 것을 그대로 쓴다 (따로 import 하지 않는다). 혼자 실행하는 파일이 아니다.
"""


def settings_style(top):
    """이 설정 창에서만 쓰는 ttk 스타일. 다른 창의 기본 테마는 그대로 둔다."""
    sty = ttk.Style(top)
    edge = themes.mix(PANEL, WHITE, .19)
    for element in ("Notebook.client", "Notebook.tab", "Combobox.field", "Combobox.downarrow"):
        if "WW." + element not in sty.element_names():
            sty.element_create("WW." + element, "from", "clam", element)
    sty.layout("WW.TNotebook", [("WW.Notebook.client", {"sticky": "nswe"})])
    sty.layout("WW.TNotebook.Tab", [("WW.Notebook.tab", {"sticky": "nswe", "children": [
        ("Notebook.padding", {"sticky": "nswe", "children": [
            ("Notebook.focus", {"sticky": "nswe", "children": [("Notebook.label", {"sticky": ""})]})]})]})])
    sty.configure("WW.TNotebook", background=PANEL, borderwidth=0, tabmargins=0,
                  lightcolor=PANEL, darkcolor=PANEL, bordercolor=PANEL)
    tab = "WW.TNotebook.Tab"
    sty.configure(tab, font=F(9, True), padding=(px(10), px(7)), background=TILE_BG, foreground=STYLE.muted,
                  bordercolor=PANEL, lightcolor=TILE_BG, darkcolor=TILE_BG, focuscolor=STYLE.muted)
    shades = [("selected", GREEN), ("active", STYLE.hover)]
    sty.map(tab, background=shades, lightcolor=shades, darkcolor=shades,
            foreground=[("selected", ACTION_INK), ("active", WHITE)])
    sty.layout("WW.TCombobox", [("WW.Combobox.field", {"sticky": "nswe", "children": [
        ("WW.Combobox.downarrow", {"side": "right", "sticky": "ns"}),
        ("Combobox.padding", {"sticky": "nswe", "children": [("Combobox.textarea", {"sticky": "nswe"})]})]})])
    sty.configure("WW.TCombobox", padding=px(4), foreground=WHITE, fieldbackground=PANEL,
                  background=POPUP["head"], arrowcolor=GREEN, arrowsize=px(15), insertcolor=WHITE,
                  bordercolor=edge, lightcolor=PANEL, darkcolor=PANEL)
    sty.map("WW.TCombobox", foreground=[("readonly", WHITE)], fieldbackground=[("readonly", PANEL)],
            bordercolor=[("focus", GREEN)], selectbackground=[("focus", GREEN)], selectforeground=[("focus", ACTION_INK)])
    themes.list_style(sty, POPUP, F(9), max(px(23), tkfont.Font(font=F(9)).metrics("linespace")+4), px(12))


def settings_section(parent, label):
    card = tk.Frame(parent, bg=TILE_BG)
    card.pack(fill="x", pady=(px(5), 0))
    title = tk.Label(card, text=label, bg=TILE_BG, fg=GREEN, font=F(9, True), anchor="w",
                     width=14, padx=px(12))
    title.pack(side="left", anchor="n", pady=px(8))
    box = tk.Frame(card, bg=TILE_BG)
    box.pack(side="left", fill="x", expand=True, padx=(0, px(10)), pady=px(6))
    return box


def style_settings_controls(parent):
    """탭이 처음 만들어질 때 표시 속성만 설정한다."""
    for w in parent.winfo_children():
        if isinstance(w, tk.Toplevel):
            continue
        if isinstance(w, tk.Button):
            primary = w["bg"] == GREEN
            danger = w["text"] in ("명단 삭제", "위젯 완전 종료")
            w.configure(**themes.popup_button(POPUP, secondary=not primary))
            if danger:
                w.configure(fg=POPUP["danger"], activebackground=POPUP["warning_bg"])
            elif not primary and w["text"].endswith("미리보기 및 변경"):
                w.configure(bg=POPUP["head"], fg=GREEN)
        elif isinstance(w, ttk.Combobox):
            w.configure(style="WW.TCombobox")
        elif isinstance(w, (tk.Entry, tk.Spinbox, tk.Listbox)):
            w.configure(bg=PANEL, fg=WHITE, relief="flat", bd=2, highlightthickness=1,
                        highlightcolor=GREEN, highlightbackground=themes.mix(PANEL, WHITE, .25),
                        selectbackground=GREEN, selectforeground=ACTION_INK)
            if isinstance(w, tk.Spinbox):
                w.configure(buttonbackground=POPUP["head"], insertbackground=WHITE)
            elif isinstance(w, tk.Entry):
                w.configure(insertbackground=WHITE)
        elif isinstance(w, tk.Radiobutton) and not int(w["indicatoron"]):
            w.configure(bg=PANEL, selectcolor=GREEN, activeforeground=WHITE)
        elif isinstance(w, (tk.Checkbutton, tk.Radiobutton)):
            w.configure(bg=TILE_BG, activebackground=STYLE.hover, activeforeground=WHITE, cursor="hand2",
                        selectcolor=PANEL, disabledforeground=STYLE.muted, highlightthickness=0)
        elif isinstance(w, (tk.Label, tk.Frame)) and w["bg"] == PANEL:
            w.configure(bg=TILE_BG)
        style_settings_controls(w)


def settings_page(frame):
    """스크롤은 각 탭 안에서만 움직인다."""
    canvas = tk.Canvas(frame, bg=PANEL, bd=0, highlightthickness=0, width=1, height=1, yscrollincrement=max(1, px(12)))
    scroll = ttk.Scrollbar(frame, command=canvas.yview, style="WW.Vertical.TScrollbar", orient="vertical")
    body = tk.Frame(canvas, bg=PANEL)
    item = canvas.create_window(0, 0, window=body, anchor="nw")
    canvas.configure(yscrollcommand=scroll.set)
    canvas.pack(side="left", fill="both", expand=True)
    frame.viewport = canvas
    frame.body = body

    def layout(event=None):
        width = max(1, canvas.winfo_width())
        height = body.winfo_reqheight() + px(6)
        canvas.itemconfigure(item, width=width)
        canvas.configure(scrollregion=(0, 0, width, height))
        if height > canvas.winfo_height() + 1:
            if not scroll.winfo_manager():
                scroll.pack(side="right", fill="y")
        elif scroll.winfo_manager():
            scroll.pack_forget()
            canvas.yview_moveto(0)

    canvas.bind("<Configure>", layout)
    body.bind("<Configure>", layout)
    return body



class SettingsMixin:
    def show_options(self):
        self.open_settings()

    # ── 설정 창 (⚙) — 한 창에 탭으로: 화면 / 자동 실행·알림 / 브라우저 / 환경설정 / 펼침 메뉴 / 도움말 ──
    def settings_note(self, text, color="#00754A"):
        """설정 창 맨 아래 한 줄 + 위젯 상태줄에 같이 알린다."""
        try:
            lb = getattr(self, "settings_msg", None)
            if lb is not None and lb.winfo_exists():
                lb.configure(text=text, fg=panel_ink(color))
        except tk.TclError:
            pass
        self.say(text.split("\n")[0], color)

    def open_settings(self, tab=None, sub=None):
        win = getattr(self, "settings_win", None)
        if win is not None and win.winfo_exists():
            win.deiconify()
            win.lift()
            if tab in self.settings_tabs:
                self.settings_nb.select(self.settings_tabs[tab])
            if tab == "menus" and sub in getattr(self, "picker_tabs", {}):
                self.picker_nb.select(self.picker_tabs[sub])
            return
        self.close_sub()
        top = tk.Toplevel(self.root)
        self.settings_win = top
        top.title("업무위젯 설정")
        top.configure(bg=PANEL)
        top.attributes("-topmost", True)
        try:
            top.iconbitmap(str(HERE0 / "업무위젯.ico"))
        except Exception:
            pass
        top.withdraw()
        settings_style(top)
        banner = tk.Frame(top, bg=PANEL)
        banner.pack(fill="x", padx=px(15), pady=(px(12), px(10)))
        logo = tk.Canvas(banner, width=px(26), height=px(26), bg=PANEL, highlightthickness=0)
        logo.pack(side="left", padx=(0, px(8)))
        for i, color in enumerate((GREEN, STYLE.icons[2], STYLE.icons[3], GREEN)):
            x, y = px(1+13*(i%2)), px(1+13*(i//2))
            round_rect(logo, x, y, x+px(10), y+px(10), px(5), fill=color, outline="")
        tk.Label(banner, text="업무위젯 설정", bg=PANEL, fg=WHITE, font=F(14, True)).pack(side="left")
        theme_link = tk.Button(banner, text=POPUP["mark"]+"  "+STYLE.name+"   ▾", command=lambda: choose_theme(),
                               font=F(9, True), bg=TILE_BG, fg=GREEN, relief="flat", bd=0, cursor="hand2",
                               activebackground=STYLE.hover, activeforeground=WHITE, padx=px(12), pady=px(5))
        theme_link.pack(side="right")
        nb = ttk.Notebook(top, style="WW.TNotebook", height=px(230), width=px(660))
        self.settings_nb, self.settings_tabs = nb, {}
        built = set()
        row = settings_section

        def hint(parent, text):
            tk.Label(parent, text=text, bg=PANEL, fg=STYLE.muted, font=F(9), justify="left", anchor="w", wraplength=px(500)).pack(fill="x")

        def check(parent, text, var, cmd=None, state="normal", note=None):
            tk.Checkbutton(parent, text=text, variable=var, command=cmd, state=state, bg=PANEL, activebackground=PANEL, activeforeground=WHITE,
                           fg=WHITE, font=F(9), anchor="w", selectcolor=TILE_BG).pack(fill="x", anchor="w")
            if note:
                hint(parent, "      " + note)

        def radio(parent, text, var, value, cmd, side="left", state="normal"):
            b = tk.Radiobutton(parent, text=text, variable=var, value=value, command=cmd, state=state, bg=PANEL, activebackground=PANEL, activeforeground=WHITE,
                               fg=WHITE, font=F(9), selectcolor=TILE_BG, anchor="w")
            if side == "left":
                b.configure(indicatoron=False, relief="flat", offrelief="flat", padx=px(7), pady=px(4),
                            bd=0, highlightthickness=0, cursor="hand2", activebackground=STYLE.hover,
                            activeforeground=WHITE, bg=PANEL, selectcolor=GREEN)
                def reflect(*_):
                    b.configure(fg=ACTION_INK if var.get() == value else WHITE)
                reflect()
                trace = var.trace_add("write", reflect)
                b.bind("<Destroy>", lambda e: var.trace_remove("write", trace), add="+")
            b.pack(side=side, padx=(0, px(4)), anchor="w")
            return b

        def button(parent, text, cmd, side="left", primary=False):
            b = tk.Button(parent, text=text, font=F(9, primary), command=cmd, relief="groove", padx=px(10),
                          bg=GREEN if primary else TILE_BG, fg=ACTION_INK if primary else WHITE)
            b.pack(side=side, padx=(0, px(6)))
            return b

        def add_tab(key, title, builder):
            f = tk.Frame(nb, bg=PANEL)
            nb.add(f, text=title.strip())
            self.settings_tabs[key] = f
            f._build = builder
            return f

        # ── 화면 ──
        def choose_theme():
            dialog = tk.Toplevel(top)
            dialog.withdraw()
            dialog.transient(top)
            dialog.title("디자인 테마")
            dialog.configure(bg=PANEL)
            dialog.resizable(False, False)
            choice = tk.StringVar(dialog, value=THEME)
            tk.Label(dialog, text="디자인 테마", font=F(13, True), bg=PANEL, fg=WHITE).pack(anchor="w", padx=px(16), pady=(px(14), 0))
            options = tk.Frame(dialog, bg=PANEL)
            options.pack(pady=px(12), padx=px(16))
            border = tk.Frame(dialog, bg=POPUP["edge"], padx=2, pady=2)
            border.pack(padx=px(20))
            preview = tk.Frame(border, bg=PANEL, padx=px(7), pady=px(5))
            preview.pack()

            def render():
                for child in preview.winfo_children():
                    child.destroy()
                picked = choice.get()
                border.configure(bg=themes.popup_palette(picked)["edge"])
                draw_theme_preview(preview, picked)

            for key, style in themes.THEMES.items():
                radio(options, style.name, choice, key, render)
            render()
            tk.Label(dialog, text="미리보기 예시입니다. 적용하면 위젯이 한 번 다시 켜집니다.",
                     bg=PANEL, fg=STYLE.muted, font=F(9)).pack(pady=px(10))
            actions = tk.Frame(dialog, bg=PANEL)
            actions.pack(pady=(0, px(12)))

            def apply():
                key = choice.get()
                dialog.destroy()
                self.apply_restart(theme=key)

            button(actions, "적용하고 위젯 다시 켜기", apply, primary=True)
            button(actions, "취소", dialog.destroy)
            style_settings_controls(actions)
            actions.configure(bg=TILE_BG)
            dialog.bind("<Escape>", lambda e: dialog.destroy())
            dialog.update_idletasks()
            width, height = dialog.winfo_reqwidth(), dialog.winfo_reqheight()
            x = top.winfo_rootx() + (top.winfo_width()-width)//2
            y = top.winfo_rooty() + (top.winfo_height()-height)//2
            dialog.geometry("+%d+%d" % (max(0,x), max(0,y)))
            dialog.deiconify()
            dialog.grab_set()
            dialog.focus_set()

        def build_view(f):
            c = row(f, "디자인 테마")
            button(c, STYLE.name + "  ·  미리보기 및 변경", choose_theme)

            c = row(f, "시계 카드")
            cr = tk.Frame(c, bg=PANEL)
            cr.pack(fill="x")
            for key in CLOCK_KEYS:
                tk.Checkbutton(cr, text=CLOCK_LABEL[key], variable=self.clock_vars[key], command=self.apply_clock, bg=PANEL,
                               activebackground=PANEL, activeforeground=WHITE, fg=WHITE, font=F(9), selectcolor=TILE_BG).pack(side="left", padx=(0, px(6)))
            br = tk.Frame(c, bg=PANEL)
            br.pack(fill="x", pady=(px(4), 0))
            button(br, "모두 켜기", lambda: self.set_all_clock(True))
            button(br, "모두 끄기", lambda: self.set_all_clock(False))
            if not MINE_ON:
                hint(c, "모두 끄면 위젯이 작아져요")
            c = row(f, "단추 카드")
            kinds = list(self.slot_tiles)
            for i in range(0, len(kinds), 4):
                tr = tk.Frame(c, bg=PANEL)
                tr.pack(fill="x")
                for k in kinds[i:i + 4]:
                    tk.Checkbutton(tr, text=self.tile_label.get(k, k), variable=self.tile_vars[k], command=self.apply_tiles, bg=PANEL,
                                   activebackground=PANEL, activeforeground=WHITE, fg=WHITE, font=F(9), selectcolor=TILE_BG).pack(side="left", padx=(0, px(6)))
            br = tk.Frame(c, bg=PANEL)
            br.pack(fill="x", pady=(px(4), 0))
            button(br, "모두 켜기", lambda: self.set_all_tiles(True))
            button(br, "모두 끄기", lambda: self.set_all_tiles(False))
            hint(c, "카드를 다시 켜면 원래 자리로 돌아와요.")
            c = row(f, "카드 자리")
            br = tk.Frame(c, bg=PANEL)
            br.pack(fill="x")
            self.arr_btn = button(br, "끝내기" if self.arranging else "자리 바꾸기", self.toggle_arrange, primary=True)
            button(br, "처음 배치로", self.on_tile_reset)
            hint(c, "시계끼리, 단추끼리 서로 끌어 놓으면 자리가 바뀌어요.")
            c = row(f, "투명도")
            rr = tk.Frame(c, bg=PANEL)
            rr.pack(fill="x")
            for pct in range(100, 20, -10):
                radio(rr, "%d%%" % pct, self.opa_var, pct, lambda: self.on_opacity(self.opa_var.get()))
            hint(c, "숫자가 낮을수록 위젯이 투명해져요.")
            c = row(f, "위젯 크기")
            rr = tk.Frame(c, bg=PANEL)
            rr.pack(fill="x")
            for pct, name in SIZE_CHOICES:
                radio(rr, name, self.size_var, pct, self.on_size)
            c = row(f, "자동 접기")
            rr = tk.Frame(c, bg=PANEL)
            rr.pack(fill="x")
            for mins in FOLD_CHOICES:
                radio(rr, "끄기" if mins == 0 else "%d분" % mins, self.fold_var, mins, self.on_fold)
            self.fold_custom_btn = radio(rr, self.fold_custom_label(), self.fold_var, -1, self.on_fold_custom)
            br = tk.Frame(c, bg=PANEL)
            br.pack(fill="x", pady=(px(4), 0))
            hint(br, "선택한 시간 동안 사용하지 않으면 작은 단추로 접혀요.")
            button(br, "지금 접기", lambda: self.root.after(150, self.fold))
            c = row(f, "보이기")
            if self.cal is not None:
                check(c, "달력 보이기", self.cal_var, self.apply_cal, note="일정 점 표시 · 이 PC에만 저장")
            if self.memo_strip is not None:
                check(c, "메모 보이기", self.memo_var, self.apply_memo, note="포스트잇·체크리스트·알림 · 이 PC에만 저장")
            c = row(f, "다시 켜야 바뀜")
            check(c, "업무전용 칸 쓰기", self.mine_var, note="끄면 예전 배치 (월·일 따로, 아랫줄에 결재대기·기관접수)")
            check(c, "가벼운 모드", self.lite_var, note="느린 PC용 — 넘김 시계·반짝임·서서히 사라지기·건수 자동 읽기를 꺼요")
            br = tk.Frame(c, bg=PANEL)
            br.pack(fill="x", pady=(px(4), px(8)))
            button(br, "적용하고 위젯 다시 켜기", self.apply_restart, primary=True)

        # ── 자동 실행·알림 ──
        def build_auto(f):
            c = row(f, "자동 실행")
            check(c, "윈도우 시작할 때 자동 실행", self.auto_var, self.toggle_autostart)
            if is_daejeon():                      # DJE 메신저는 대전교육청용
                check(c, "위젯을 켤 때 DJE 메신저 자동 로그인", self.dje_auto_var, self.toggle_dje_auto)
            if is_daejeon() and hasattr(self, "build_connect_row"):
                self.build_connect_row(row(f, "접속 알림"))
            c = row(f, "결재대기")
            check(c, "결재대기 알림", self.notify_var, self.toggle_notify, note="새로 오면 알려줘요")
            check(c, "결재대기 반짝임", self.glow_var, self.toggle_glow, state="disabled" if LITE else "normal",
                  note="있으면 칸이 은은하게 깜빡여요" + ("  · 가벼운 모드에선 꺼짐" if LITE else ""))

        # ── 브라우저 ──
        def build_browser(f):
            c = row(f, "위젯이 띄우는 창")
            for kind, name, _ in BROWSERS:
                ok = browser_installed(kind)
                tk.Radiobutton(c, text=name + ("" if ok else "  (설치 안 됨)"), variable=self.browser_var, value=kind,
                               command=self.on_browser, state="normal" if ok else "disabled", bg=PANEL, activebackground=PANEL, activeforeground=WHITE,
                               fg=WHITE, font=F(9), selectcolor=TILE_BG, anchor="w").pack(fill="x", anchor="w")

        # ── 환경설정 (지역·인증서·암호) ──
        def build_setup(f):
            self.build_setup_tab(f)

        # ── 펼침 메뉴 ──
        def build_menus(f):
            self.open_picker(parent=f)

        def build_backup(f):
            self.backup_var = tk.BooleanVar(value=bool(K.load_state().get("auto_backup", True)))
            self.merge_var = tk.BooleanVar(value=True)
            c = row(f, "자동 백업")
            check(c, "하루 한 번 백업 · 최근 7일 보관", self.backup_var, self.toggle_backup)
            self.backup_label = tk.Label(c, bg=PANEL, fg=GREEN, font=F(9), anchor="w")
            self.backup_label.pack(fill="x", pady=px(4))
            self.backup_status()
            button(c, "자동 백업 폴더 열기", self.open_backups)
            c = row(f, "내보내기")
            hint(c, "메모·일정·바로가기·카드 배치·화면 설정을 JSON 파일로 저장합니다.")
            hint(c, "인증서 암호는 제외됩니다. 내용은 암호화되지 않으니 안전하게 보관하세요.")
            button(c, "지금 백업하기", self.export_backup, primary=True)
            c = row(f, "복원 방법")
            radio(c, "병합   ·   새 메모와 일정만 추가", self.merge_var, True, None, side="top")
            radio(c, "교체   ·   파일에 포함된 자료와 설정 덮어쓰기", self.merge_var, False, None, side="top")
            hint(c, "복원 전 자료는 자동 백업 폴더에 따로 보관됩니다. 복원 후 위젯이 다시 시작됩니다.")
            hint(c, "자동 백업과 복원 전 파일은 위젯을 삭제하면 지워집니다.")
            button(c, "백업 파일 불러오기", self.restore_backup)

        # ── 도움말·업데이트 ──
        def build_help(f):
            c = row(f, "도움말")
            br = tk.Frame(c, bg=PANEL)
            br.pack(fill="x", pady=(0, px(4)))
            button(br, "사용설명서", self.open_guide)
            if hasattr(self, "show_whatsnew"):
                button(br, "새로워진 점", self.show_whatsnew)
            c = row(f, "업데이트")
            br = tk.Frame(c, bg=PANEL)
            br.pack(fill="x")
            button(br, "업데이트 확인", lambda: self.check_update(manual=True))
            hint(br, "지금 v%s" % (UPD.local_version(KIT) if UPD else "?"))
            c = row(f, "문제가 생겼을 때")
            br = tk.Frame(c, bg=PANEL)
            br.pack(fill="x", pady=(0, px(8)))
            button(br, "문제 해결용 기록 복사", self.copy_support)
            hint(c, "복사한 글을 붙여넣어 보내 주세요")

        add_tab("view", "  화면  ", build_view)
        add_tab("auto", "  자동 실행·알림  ", build_auto)
        add_tab("browser", "  브라우저  ", build_browser)
        add_tab("setup", "  환경설정  ", build_setup)
        add_tab("menus", "  펼침 메뉴  ", build_menus)
        if hasattr(self, "backup_loop"):
            add_tab("backup", " 백업·복원 ", build_backup)
        add_tab("help", "  도움말·업데이트  ", build_help)

        def on_tab(_e=None):
            f = nb.nametowidget(nb.select())
            if f not in built:
                built.add(f)
                body = settings_page(f)
                try:
                    f._build(body)
                    style_settings_controls(body)
                except Exception as e:
                    K.log_line("업무위젯 설정 탭 오류 %s" % type(e).__name__)
                    tk.Label(body, text="이 탭을 열지 못했어요 (%s)" % type(e).__name__,
                             bg=PANEL, fg=POPUP["danger"], font=F(9)).pack(padx=px(14), pady=px(14))
            top.update_idletasks()
            max_h = max(px(170), top.winfo_screenheight()-px(165)-90)
            nb.configure(height=min(max_h, max(px(115), f.body.winfo_reqheight()+px(10))),
                         width=max(px(660), f.body.winfo_reqwidth()+px(18)))
            top.update_idletasks()
            if top.winfo_ismapped():
                w, h = top.winfo_reqwidth(), top.winfo_reqheight()
                x, y = K.fit_on_screen(top.winfo_x(), top.winfo_y(), w, h)
                top.geometry("%dx%d+%d+%d" % (w, h, x, y))

        def wheel(event):
            if isinstance(event.widget, (tk.Listbox, tk.Spinbox, ttk.Combobox, ttk.Treeview)):
                return
            canvas = nb.nametowidget(nb.select()).viewport
            if canvas.yview() != (0., 1.):
                canvas.yview_scroll(-3 if event.delta > 0 else 3, "units")

        top.bind("<MouseWheel>", wheel, add="+")
        nb.bind("<<NotebookTabChanged>>", on_tab)
        bot = tk.Frame(top, bg=PANEL)
        bot.pack(side="bottom", fill="x", padx=px(14), pady=px(9))
        nb.pack(fill="both", expand=True, padx=px(12))
        self.settings_msg = tk.Label(bot, text="테마와 크기는 위젯을 다시 켜면 적용돼요", bg=PANEL, fg=STYLE.muted, font=F(9), anchor="w", justify="left", wraplength=px(480))
        self.settings_msg.pack(side="left", fill="x", expand=True)
        tk.Button(bot, text="닫기", font=F(9, True), command=lambda: self.close_settings(), relief="groove", padx=px(14),
                  bg=GREEN, fg=ACTION_INK).pack(side="right")
        tk.Button(bot, text="위젯 완전 종료", font=F(9), command=self.quit_from_menu_settings, relief="groove", padx=px(10),
                  bg=TILE_BG, fg=WHITE).pack(side="right", padx=(0, px(8)))
        style_settings_controls(bot)
        self.settings_msg.configure(bg=PANEL)
        top.protocol("WM_DELETE_WINDOW", self.close_settings)
        top.bind("<Escape>", lambda e: self.close_settings())
        top.minsize(px(640), 0)
        first = tab if tab in self.settings_tabs else "view"
        nb.select(self.settings_tabs[first])
        on_tab()                                       # 처음 보일 탭을 먼저 만든다 (창 크기를 정하려고)
        top.update_idletasks()
        w, h = max(top.winfo_reqwidth(), px(640)), top.winfo_reqheight()
        x, y = self.root.winfo_rootx(), self.root.winfo_rooty() + self.root.winfo_height() + px(8)
        if y + h > top.winfo_screenheight() - px(48):
            y = max(0, top.winfo_screenheight() - px(48) - h)
        x = max(0, min(x, top.winfo_screenwidth() - w))
        top.geometry("+%d+%d" % (x, y))
        top.deiconify()
        if tab == "menus" and sub:
            top.after(200, lambda: self.picker_nb.select(self.picker_tabs[sub]) if sub in getattr(self, "picker_tabs", {}) else None)

    def toggle_arrange(self):
        if self.arranging:
            self.arrange_stop()
        else:
            self.arrange_start()

    def on_tile_reset(self):
        self.tile_order_reset()
        self.settings_note("카드 자리를 처음 배치로 되돌렸어요")

    def close_settings(self):
        self.arrange_stop()
        top = getattr(self, "settings_win", None)
        self.settings_win = None
        self.picker = None
        self.fold_custom_btn = None
        self.mine_var.set(MINE_ON)                     # «적용» 하지 않고 닫으면 다시 켜야 바뀌는 칸은 원래대로
        self.lite_var.set(LITE)
        if top is not None:
            try:
                top.destroy()
            except tk.TclError:
                pass
        self.last_active = time.monotonic()

    def quit_from_menu_settings(self):
        self._pop_t = 0
        self.quit_from_menu()

    def apply_restart(self, theme=None):
        """«다시 켜야 바뀌는 것» (업무전용 칸·가벼운 모드) — 한꺼번에 저장하고 위젯을 한 번만 다시 켠다."""
        m, l = self.mine_var.get(), self.lite_var.get()
        if (theme == THEME if theme is not None else m == MINE_ON and l == LITE):
            self.settings_note("바뀐 게 없어요", "#5c5c5c")
            return
        if self.busy or self.dje_busy or self.sanctn_busy or self.jeopsu_busy or self.upd_busy:
            self.settings_note("하던 작업이 끝난 뒤 바꿔 주세요", "#c82014")
            return
        try:
            if theme is None:
                K.save_state(mine_tile=m, lite=l, lite_asked=True)
            else:
                K.save_state(theme=theme)
        except OSError:
            self.settings_note("설정을 저장하지 못했어요. 잠시 후 다시 시도해 주세요.", "#c82014")
            return
        self.settings_note("바뀐 설정을 적용하려고 위젯을 다시 켜요…", "#5c5c5c")
        self.save_pos()
        self.root.after(300, self.relaunch)

    def build_setup_tab(self, f):
        """환경설정 탭 — 지역·인증서·암호·연락처 (예전 «바로가기_설정창» 과 같은 일을 위젯 안에서)."""
        for p in (str(K.HERE.parent), str(K.HERE)):
            if p not in sys.path:
                sys.path.insert(0, p)
        import teacher_config
        from setup_wizard import REGION_CODES, gpki_names
        import 바로가기_설정 as S
        old = S.load_old()
        names = gpki_names()
        saved = {"pw": False, "read": None}          # read: None 확인 중 · True 읽음 · False 못 읽음
        warn = "켜면 나이스 정보보안 공지(인증 정보 자동 입력·저장 금지)에 어긋납니다."
        tk.Label(f, text="🔒 암호 자동 입력은 선택 기능이에요. 켠 경우에만 이 PC의 «Windows 자격 증명 관리자»에 저장하고, 다른 서버로 보내지 않아요.",
                 bg=PANEL, fg=panel_ink("#166534"), font=F(9), anchor="w", justify="left", wraplength=px(560)).pack(fill="x", padx=px(14), pady=(px(10), 0))

        def line(label):
            return settings_section(f, label)

        def sub_hint(box, text):
            lb = tk.Label(box, text=text, bg=PANEL, fg=STYLE.muted, font=F(8), anchor="w", justify="left", wraplength=px(420))
            lb.pack(fill="x")
            return lb

        region_now = old.get("region") if old.get("region") in REGION_CODES else "대전"
        for name, code in REGION_CODES.items():
            if "//%s.neis" % code in (old.get("neis_url") or ""):
                region_now = name
        box = line("지역 (교육청)")
        region = ttk.Combobox(box, values=list(REGION_CODES), state="readonly", width=22, font=F(10), height=len(REGION_CODES))
        region.set(region_now)
        region.pack(anchor="w")
        sub_hint(box, "나이스에 접속하는 교육청이에요")
        box = line("인증서 이름")
        cert = ttk.Combobox(box, values=names, width=22, font=F(10))
        cert.set(old.get("cert_name") or (names[0] if names else ""))
        cert.pack(anchor="w")
        sub_hint(box, "이 PC에서 찾은 인증서예요" if names else "⚠ 이 PC에서 교육행정 인증서를 못 찾았어요 (C:\\GPKI)")
        box = line("암호 자동 입력")
        auto = tk.BooleanVar(f, value=False)

        def on_auto():
            if auto.get() and not self.ask("암호 자동 입력 켜기", warn + "\n\n그래도 켤까요?",
                                           parent=self.settings_win, yes="켜기", no="취소"):
                auto.set(False)
            pw.configure(state="normal" if auto.get() else "disabled")

        auto_box = tk.Checkbutton(box, text="켜기 (선택 · 기본은 끔)", variable=auto, command=on_auto, font=F(10), state="disabled",
                                  bg=PANEL, fg=panel_ink("#1f2937"), activebackground=PANEL, selectcolor=PANEL)
        auto_box.pack(anchor="w")
        sub_hint(box, "끄면 로그인 창까지만 열어 드리고, 암호는 직접 넣어요. ⚠ " + warn)
        pw = tk.Entry(box, show="●", width=24, font=F(10), relief="solid", bd=1, state="disabled")
        pw.pack(anchor="w")
        pw_hint = sub_hint(box, "자동 입력을 켤 때만 넣으세요")
        box = line("연락처 (선택)")
        phone = tk.Entry(box, width=20, font=F(10), relief="solid", bd=1)
        phone.insert(0, old.get("contact", ""))
        phone.pack(anchor="w")
        sub_hint(box, "복무·출장 신청서에 적히는 번호. 비워 둬도 돼요")
        try:
            MEMO.ime_bind(self.settings_win)
        except Exception:
            pass

        def bg_check():                                    # 저장된 암호가 있는지는 뒤에서 확인한다 (읽는 데 1초쯤)
            try:
                import keyring
                saved["pw"] = bool(old.get("cert_name") and keyring.get_password(teacher_config.KEYRING_SERVICE, old["cert_name"]))
                saved["read"] = True
            except Exception:
                saved["read"] = False

        def show_saved():                                  # 화면은 주 스레드에서만 바꾼다
            if not auto_box.winfo_exists():
                return
            if saved["read"] is None:
                return f.after(60, show_saved)
            auto_box.configure(state="normal")
            if saved["pw"]:                                # 이미 저장해 쓰던 분은 켠 상태 그대로
                auto.set(True)
                pw.configure(state="normal")
                pw_hint.configure(text="이미 저장돼 있어요 — 바꿀 때만 넣으세요")

        threading.Thread(target=bg_check, daemon=True).start()
        f.after(60, show_saved)

        def keep(v, d):
            return v if re.fullmatch(r"\d{1,2}:\d{2}", str(v or "")) else d

        def save():
            name, p = cert.get().strip(), pw.get()
            if not name:
                return self.settings_note("인증서 이름을 넣어 주세요. 나이스 로그인 창에 뜨는 이름이에요.", "#c82014")
            if saved["read"] is None:
                return self.settings_note("저장된 설정을 확인하는 중이에요. 잠깐 뒤에 다시 눌러 주세요.", "#c82014")
            if not auto.get():
                p = ""
            elif not p and not (saved["pw"] and name == old.get("cert_name")):
                return self.settings_note("자동 입력을 켜려면 인증서 암호를 넣어 주세요.", "#c82014")
            url = "https://%s.neis.go.kr/jsp/main.jsp" % REGION_CODES[region.get()]
            try:
                import keyring  # noqa: F401  (set_password 를 쓰기 전에 읽어 둔다)
                if saved["read"] and not auto.get():        # 끄면 저장해 둔 암호를 바로 지운다 (못 읽었을 땐 건드리지 않는다)
                    S.forget_password(old.get("cert_name"), name)
                    saved["pw"] = False
                    pw_hint.configure(text="자동 입력을 켤 때만 넣으세요")
                elif p:
                    saved["pw"] = True
                S.save_settings(url, name, p, keep(old.get("work_start"), "08:00"), keep(old.get("work_end"), "16:00"), phone.get().strip())
                if auto.get() and old.get("cert_name") not in (None, "", name):
                    S.forget_password(old["cert_name"])      # 인증서를 바꾸면 예전 암호는 남기지 않는다
                S.make_shortcuts()
            except Exception as e:
                return self.settings_note("저장하지 못했어요: %s" % str(e)[:120], "#c82014")
            old["cert_name"] = name
            if pw.cget("state") == "normal":
                pw.delete(0, "end")
            changed = region.get() != region_now
            if changed:
                self.settings_note("✅ 저장했어요. 지역이 바뀌어 위젯을 다시 켜요…")
                self.save_pos()
                self.root.after(600, self.relaunch)
            else:
                self.settings_note("✅ 저장했어요. 다음 로그인부터 바로 쓰여요.")

        br = tk.Frame(f, bg=PANEL)
        br.pack(fill="x", padx=px(14), pady=(px(14), px(10)))
        tk.Button(br, text="저장", font=F(9, True), command=save, relief="groove", padx=px(14), bg=GREEN, fg=ACTION_INK).pack(side="left")

def draw_theme_preview(parent, key):
    """예시 데이터만 표시하며 실제 위젯이나 저장 상태는 건드리지 않는다."""
    t = themes.THEMES[key]
    sheet = themes.CardSheet(tk, parent, HERE0, key, TILE)
    parent.configure(bg=t.panel)
    head = tk.Frame(parent, bg=t.panel)
    head.grid(row=0, column=0, columnspan=6, sticky="ew", padx=px(10), pady=px(6))
    title = tk.Label(head, text="업무위젯", bg=t.panel, fg=t.ink, font=F(9, True))
    sheet.title(title)
    title.pack(side="left")
    if key == "paper" and sheet.sheet:
        tape = tk.Label(head, bg=t.panel, bd=0)
        tape.pattern = sheet.part(8, 100, 15)
        tape.configure(image=tape.pattern)
        tape.place(relx=.5, rely=.5, anchor="center")
    tk.Label(head, text="⚙    –    ✕", bg=t.panel, fg=t.muted, font=F(10)).pack(side="right")
    values = ("11/21", "토", "20", "49", "55", "1", "🏫", "🗂", "📁", "💬", "⭐", "3")
    labels = ("날짜", "요일", "시", "분", "초", "기관접수", "업무포털", "나이스", "에듀파인", "DJE Talk", "업무전용", "결재대기")
    for i, (value, label) in enumerate(zip(values, labels)):
        c = tk.Canvas(parent, width=TILE, height=TILE, bg=t.panel, highlightthickness=0)
        c.grid(row=i//6+1, column=i%6, padx=px(3), pady=px(3))
        round_rect(c, px(2), px(2), TILE-px(2), TILE-px(2), px(12),
                   fill=t.hover if i == 4 else t.tile, outline=t.edge)
        if i in (5,11):
            themes.count_surface(c, sheet, px, TILE, round_rect)
        if i < 5:
            if i != 4:
                sheet.tile(c)
            clock = ("md", "wk", "hh", "mi", "ss")[i]
            if key == "paper":
                round_rect(c, px(13), px(41), TILE-px(13), px(54), px(8),
                           fill="#e4ebca" if i%2 == 0 else "#fce0c5", outline="")
            if HAVE_FLIP:
                card = make_clock_card(c, clock, key)
                card.flip(value)
                c.preview_photo = card.photo
            sheet.clock_face(c, clock, px, round_rect, HAVE_FLIP)
            if not HAVE_FLIP:
                c.create_text(TILE//2, px(26 if key == "classic" else 24), text=value, font=F(13 if not i else 18, True),
                              fill=themes.digit_color(key, clock))
            c.create_text(TILE//2, px(47), text=label, font=F(7 if key == "classic" else 8, True),
                          fill=themes.label_color(key, clock))
            continue
        if 6 <= i <= 10:
            if not sheet.tile(c, themes.ICON_KEYS[i-6]):
                c.create_text(TILE//2, px(21), text=value, fill=t.accent, font=("Segoe UI Emoji", FS(14)))
            if i in (7,8,10):
                c.create_polygon(Widget.chev_pts(False), fill=themes.arrow(key, t.icons[i-6]))
            if hasattr(c, "theme_icon"):
                continue
        else:
            c.create_text(TILE//2, px(21), text=value, font=F(17 if key == "classic" else 21, True),
                          fill=t.accent)
        c.create_text(TILE//2, px(47), text=label, font=fit_font(label, TILE-px(8)), fill=t.ink)
