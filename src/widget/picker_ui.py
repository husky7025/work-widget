# -*- coding: utf-8 -*-
"""업무위젯 펼침 메뉴 고르기 (⚙ 설정 → «펼침 메뉴» 탭) — 바로가기위젯.pyw 에서 떼어 낸 Widget 메서드 묶음.

바로가기위젯.pyw 가 load_part() 로 자기 이름들(px · F · K · PANEL …)과 함께 읽어 PickerMixin 를 만들고, Widget 이 그것을 물려받는다.
그래서 이 파일 안의 이름은 바로가기위젯.pyw 의 것을 그대로 쓴다 (따로 import 하지 않는다). 혼자 실행하는 파일이 아니다.
"""


class PickerMixin:
    def open_picker(self, tab=None, parent=None):
        """펼침 메뉴 고르기 — 설정 창의 «펼침 메뉴» 탭에 들어간다 (parent: 그 탭의 틀). parent 없이 부르면 설정 창을 그 탭으로 연다."""
        if parent is None:
            self.open_settings("menus", sub=tab)
            return
        if not _STORE_APPS_CACHE and not _STORE_APPS_LOCK.locked():     # «내 프로그램 넣기» 목록의 시작 메뉴 앱을 이 창을 열 때 뒤에서 미리 (위젯 켤 때마다 읽지 않는다)
            threading.Thread(target=store_apps, daemon=True).start()
        top = parent
        self.picker = top
        sty = ttk.Style(top)
        sty.configure("Treeview", font=F(9), rowheight=px(22))
        sty.configure("TNotebook.Tab", font=F(9, True), padding=(px(12), px(4)))
        kinds = ("neis", "edu", "mine") if MINE_ON else ("neis", "edu")      # 업무전용 칸을 끄면 그 탭은 숨기고, 넣어 둔 목록은 그대로 둔다
        chosen = {k: [dict(x) for x in self.submenus.get(k, [])] for k in kinds}
        state = {"cat": self.load_catalog(), "mtime": self._menus_mtime()}

        def key(job):
            return json.dumps(job, ensure_ascii=False)

        def options(kind):
            out = [{"name": n, "job": j, "group": "기본", "crumb": ""} for n, j in SUB_BUILTIN[kind]]
            cat = state["cat"] or {}
            if kind == "mine":
                pass
            elif kind == "neis":
                out += [{"name": m["name"], "job": ["neis", m["path"]], "group": m["group"], "crumb": m.get("crumb", "")}
                        for m in cat.get("neis", []) if isinstance(m, dict) and "path" in m]
            else:
                out += [{"name": m["name"], "job": ["edufine", m["id"]], "group": m["group"], "crumb": m.get("crumb", "")}
                        for m in cat.get("edufine", []) if isinstance(m, dict) and "id" in m]
            have = {key(o["job"]) for o in out}
            out += [{"name": x["name"], "job": x["job"], "crumb": "",
                     "group": "내 프로그램" if x["job"][0] == "open" else "지금 펼침 칸에 있는 메뉴"}
                    for x in chosen[kind] if key(x["job"]) not in have]
            return out

        head = tk.Label(top, bg=PANEL, fg=STYLE.muted, font=F(9), justify="left", anchor="w")
        head.pack(fill="x", padx=px(12), pady=(px(10), px(4)))
        nb = ttk.Notebook(top)
        nb.pack(fill="both", expand=True, padx=px(10))
        views = {}
        self.picker_nb, self.picker_tabs = nb, {}
        titles = {"neis": "  나이스 ▾  ", "edu": "  에듀파인 ▾  ", "mine": "  업무전용 ▾  "}
        for kind, title in ((k, titles[k]) for k in kinds):
            f = tk.Frame(nb, bg=PANEL)
            nb.add(f, text=title)
            self.picker_tabs[kind] = f
            lf = tk.Frame(f, bg=PANEL)
            lf.pack(side="left", fill="both", expand=True, padx=(px(6), px(4)), pady=px(6))
            tk.Label(lf, text="오른쪽 [＋ 내 프로그램 넣기]로 프로그램·사이트·폴더를 넣으세요" if kind == "mine"
                     else "전체 메뉴 — 눌러서 넣기 / 빼기", bg=PANEL, fg=WHITE, font=F(9, True), anchor="w").pack(fill="x")
            tvf = tk.Frame(lf, bg=PANEL)
            tvf.pack(fill="both", expand=True)
            tv = ttk.Treeview(tvf, show="tree", height=16, selectmode="browse")
            sb = ttk.Scrollbar(tvf, orient="vertical", command=tv.yview)
            tv.configure(yscrollcommand=sb.set)
            tv.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            rf = tk.Frame(f, bg=PANEL)
            rf.pack(side="left", fill="y", padx=(px(4), px(6)), pady=px(6))
            tk.Label(rf, text="펼침 칸 (이 순서, 최대 %d개)" % SUB_MAX, bg=PANEL, fg=WHITE, font=F(9, True), anchor="w").pack(fill="x")
            lb = tk.Listbox(rf, height=14, width=22, font=F(9), activestyle="none", exportselection=False)
            lb.pack(fill="y", expand=True)
            bf = tk.Frame(rf, bg=PANEL)
            bf.pack(fill="x", pady=(px(4), 0))
            views[kind] = {"tv": tv, "lb": lb, "map": {}}
            for t, cmd in (("▲ 위로", lambda k=kind: move(k, -1)), ("▼ 아래로", lambda k=kind: move(k, 1)), ("빼기", lambda k=kind: remove(k))):
                tk.Button(bf, text=t, font=F(9), command=cmd, relief="groove", bg=TILE_BG, fg=WHITE).pack(side="left", expand=True, fill="x", padx=1)
            tk.Button(rf, text="＋ 내 프로그램 넣기", font=F(9, True), command=lambda k=kind: add_mine(k), relief="groove",
                      bg=TILE_BG, fg=GREEN).pack(fill="x", pady=(px(4), 0))
            tv.bind("<<TreeviewSelect>>", lambda e, k=kind: toggle(k))

        def mark(kind):
            v = views[kind]
            keys = {key(x["job"]) for x in chosen[kind]}
            for iid, o in v["map"].items():
                v["tv"].item(iid, text=("☑  " if key(o["job"]) in keys else "☐  ") + o["name"])
            v["lb"].delete(0, "end")
            for x in chosen[kind]:
                v["lb"].insert("end", x["name"])

        def fill(kind):
            v = views[kind]
            tv = v["tv"]
            tv.delete(*tv.get_children())
            v["map"] = {}
            nodes = {}
            for o in options(kind):
                g = o["group"]
                if g not in nodes:
                    nodes[g] = tv.insert("", "end", text=g, open=g in ("기본", "지금 펼침 칸에 있는 메뉴", "나의메뉴", "내 프로그램"))
                parent = nodes[g]
                if o["crumb"]:
                    ck = (g, o["crumb"])
                    if ck not in nodes:
                        nodes[ck] = tv.insert(nodes[g], "end", text=o["crumb"])
                    parent = nodes[ck]
                v["map"][tv.insert(parent, "end", text=o["name"])] = o
            mark(kind)

        def toggle(kind):
            v = views[kind]
            sel = v["tv"].selection()
            if not sel or sel[0] not in v["map"]:
                return
            o = v["map"][sel[0]]
            v["tv"].selection_remove(sel[0])
            k = key(o["job"])
            if any(key(x["job"]) == k for x in chosen[kind]):
                chosen[kind] = [x for x in chosen[kind] if key(x["job"]) != k]
            elif len(chosen[kind]) >= SUB_MAX:
                head.configure(text="펼침 칸은 %d개까지예요 — 오른쪽에서 하나를 뺀 뒤 넣어 주세요" % SUB_MAX, fg=panel_ink("#c82014"))
                return
            else:
                chosen[kind].append({"name": o["name"], "job": o["job"]})
            mark(kind)

        def move(kind, d):
            lb = views[kind]["lb"]
            sel = lb.curselection()
            if not sel:
                return
            i, j = sel[0], sel[0] + d
            if 0 <= j < len(chosen[kind]):
                chosen[kind][i], chosen[kind][j] = chosen[kind][j], chosen[kind][i]
                mark(kind)
                lb.selection_set(j)

        def remove(kind):
            sel = views[kind]["lb"].curselection()
            if sel:
                del chosen[kind][sel[0]]
                mark(kind)

        def add_mine(kind):
            """«내 프로그램» 칸 넣기 — 프로그램·파일·폴더를 고르거나 웹 주소를 적고, 칸 이름을 정한다."""
            if len(chosen[kind]) >= SUB_MAX:
                head.configure(text="펼침 칸은 %d개까지예요 — 오른쪽에서 하나를 뺀 뒤 넣어 주세요" % SUB_MAX, fg=panel_ink("#c82014"))
                return
            d = tk.Toplevel(top)
            d.title("내 프로그램 넣기")
            d.configure(bg=PANEL)
            d.attributes("-topmost", True)
            d.transient(top.winfo_toplevel())
            d.resizable(False, False)
            name_v, path_v = tk.StringVar(), tk.StringVar()
            msg = tk.Label(d, text="설치된 프로그램을 고르거나, 웹 주소(https://…)를 붙여 넣거나, 파일·폴더를 고르세요",
                           bg=PANEL, fg=STYLE.muted, font=F(9), anchor="w", justify="left")
            msg.grid(row=0, column=0, columnspan=4, sticky="we", padx=px(12), pady=(px(10), px(6)))
            apps = installed_apps()
            app_path = dict(apps)
            tk.Label(d, text="프로그램", bg=PANEL, fg=WHITE, font=F(9, True)).grid(row=1, column=0, sticky="w", padx=(px(12), px(6)), pady=(0, px(6)))
            app_v = tk.StringVar()
            cb = ttk.Combobox(d, textvariable=app_v, values=[a for a, _ in apps], font=F(9), width=42, height=18)
            cb.grid(row=1, column=1, sticky="we", pady=(0, px(6)))
            tk.Label(d, text="(%d개 · 글자를 치면 좁혀져요)" % len(apps), bg=PANEL, fg="#8a8a8a", font=F(8)
                     ).grid(row=1, column=2, columnspan=2, sticky="w", padx=(px(4), px(12)), pady=(0, px(6)))

            def app_chosen(e=None):
                a = app_v.get()
                if a in app_path:
                    path_v.set(app_path[a])
                    name_v.set(a[:20])

            def app_filter(e=None):
                if e is not None and e.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
                    return
                t = app_v.get().strip().lower()
                cb.configure(values=[a for a, _ in apps if t in a.lower()] if t else [a for a, _ in apps])
                app_chosen()

            cb.bind("<<ComboboxSelected>>", app_chosen)
            cb.bind("<KeyRelease>", app_filter)
            tk.Label(d, text="열 것", bg=PANEL, fg=WHITE, font=F(9, True)).grid(row=2, column=0, sticky="w", padx=(px(12), px(6)))
            pe = tk.Entry(d, textvariable=path_v, font=F(9), width=44)
            pe.grid(row=2, column=1, sticky="we")

            def picked(p):
                if not p:
                    return
                p = os.path.normpath(p)
                path_v.set(p)
                if not name_v.get().strip():
                    base = os.path.basename(p.rstrip("\\")) or p
                    name_v.set(os.path.splitext(base)[0] if os.path.isfile(p) else base)

            tk.Button(d, text="파일…", font=F(9), relief="groove", bg=TILE_BG, fg=WHITE,
                      command=lambda: picked(filedialog.askopenfilename(parent=d, title="열 프로그램이나 파일 고르기"))
                      ).grid(row=2, column=2, padx=(px(4), 0))
            tk.Button(d, text="폴더…", font=F(9), relief="groove", bg=TILE_BG, fg=WHITE,
                      command=lambda: picked(filedialog.askdirectory(parent=d, title="열 폴더 고르기"))
                      ).grid(row=2, column=3, padx=(px(4), px(12)))
            tk.Label(d, text="칸 이름", bg=PANEL, fg=WHITE, font=F(9, True)).grid(row=3, column=0, sticky="w", padx=(px(12), px(6)), pady=px(6))
            ne = tk.Entry(d, textvariable=name_v, font=F(9), width=20)
            ne.grid(row=3, column=1, sticky="w", pady=px(6))

            def ok():
                p, n = path_v.get().strip().strip('"'), name_v.get().strip()[:20]
                if p and not re.match(r"(?i)https?://", p) and not is_store_app(p):
                    p = os.path.normpath(p)               # C:/a/b 처럼 적어도 C:\a\b 로
                if not open_target_ok(p):
                    msg.configure(text="열 것이 비었거나 이상해요 — 프로그램을 고르거나, C:\\… 경로나 https:// 주소를 적어 주세요", fg=panel_ink("#c82014"))
                    return
                if not re.match(r"(?i)https?://", p) and not is_store_app(p) and not os.path.exists(p):
                    msg.configure(text="그 경로에 파일·폴더가 없어요 — 프로그램 목록이나 [파일…]·[폴더…]로 골라 주세요", fg=panel_ink("#c82014"))
                    return
                if not n:
                    msg.configure(text="칸 이름을 적어 주세요 (위젯 칸에 보일 글자)", fg=panel_ink("#c82014"))
                    return
                job = ["open", p]
                if any(key(x["job"]) == key(job) for x in chosen[kind]):
                    msg.configure(text="이미 펼침 칸에 있어요", fg=panel_ink("#c82014"))
                    return
                chosen[kind].append({"name": n, "job": job})
                fill(kind)
                d.destroy()

            bb = tk.Frame(d, bg=PANEL)
            bb.grid(row=4, column=0, columnspan=4, sticky="e", padx=px(12), pady=(px(4), px(10)))
            tk.Button(bb, text="넣기", font=F(9, True), relief="groove", bg=GREEN, fg=ACTION_INK, padx=px(10), command=ok).pack(side="right", padx=px(3))
            tk.Button(bb, text="취소", font=F(9), relief="groove", bg=TILE_BG, fg=WHITE, padx=px(10), command=d.destroy).pack(side="right", padx=px(3))
            d.bind("<Return>", lambda e: ok())
            d.bind("<Escape>", lambda e: d.destroy())
            d.update_idletasks()
            d.geometry("+%d+%d" % (top.winfo_rootx() + px(40), top.winfo_rooty() + px(60)))
            cb.focus_set()

        def show_head():
            cat = state["cat"]
            if cat:
                head.configure(fg=STYLE.muted, text="내 메뉴를 읽은 때: %s   (역할·권한이 바뀌었으면 [내 메뉴 다시 읽기])" % cat.get("read_at", "?"))
            else:
                head.configure(fg=panel_ink("#c82014"), text="아직 내 메뉴를 읽지 않았어요 — 아래 [내 메뉴 읽어오기]를 누르면 나이스·에듀파인에 로그인해서\n"
                                                  "선생님 계정의 메뉴 목록을 읽어 와요 (1분쯤, 화면은 옮기지 않아요)")

        def reset():
            d = sub_defaults()
            for k in chosen:
                chosen[k] = d[k]
                fill(k)

        def save():
            self.submenus = dict(self.submenus, **{k: [dict(x) for x in chosen[k]] for k in chosen})
            K.save_state(submenus=self.submenus)
            self.settings_note("✅ 펼침 메뉴를 저장했어요")

        def close():                      # «되돌리기»: 저장하기 전 상태로
            for k in chosen:
                chosen[k] = [dict(x) for x in self.submenus.get(k, [])]
                fill(k)

        def watch():                      # 메뉴 읽기가 끝나면(파일이 바뀌면) 목록을 새로 채운다
            if self.picker is not top or not top.winfo_exists():
                return
            m = self._menus_mtime()
            if m != state["mtime"]:
                state["mtime"], state["cat"] = m, self.load_catalog()
                for k in chosen:
                    fill(k)
                show_head()
            top.after(1500, watch)

        bot = tk.Frame(top, bg=PANEL)
        bot.pack(fill="x", padx=px(10), pady=px(10))
        for t, cmd, side in (("저장", save, "right"), ("되돌리기", close, "right"), ("기본값으로", reset, "left"),
                             ("내 메뉴 읽어오기" if not state["cat"] else "내 메뉴 다시 읽기", self.read_menus, "left")):
            tk.Button(bot, text=t, font=F(9, t == "저장"), command=cmd, relief="groove", padx=px(10),
                      bg=GREEN if t == "저장" else TILE_BG, fg=ACTION_INK if t == "저장" else WHITE).pack(side=side, padx=px(3))
        for k in chosen:
            fill(k)
        show_head()
        top.after(1500, watch)
        if tab in self.picker_tabs:
            nb.select(self.picker_tabs[tab])
