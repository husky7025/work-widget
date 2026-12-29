# -*- coding: utf-8 -*-
"""DJE 메신저 접속 알림 — 고른 선생님이 접속하면 화면 오른쪽 아래에 알린다. load_part 로 불러온다.

DJE Talk 친구 목록(윈도우 표준 트리)을 읽기만 한다 — 누르거나 고치지 않는다.
선생님 이름은 이 PC의 위젯 상태 파일에만 저장하고, 기록(log)·백업에는 넣지 않는다.
"""
import ctypes
import re
import winsound
from ctypes import wintypes

CONNECT_EVERY_MS = 2_000      # 한 번 읽는 데 0.1초 안쪽 (가벼운 모드는 10초)
CONNECT_OFFLINE = 9          # 친구 목록 아이콘 번호: 2 접속 중 · 3 자리비움 · 9 접속 안 함
CONNECT_AWAY = 3

_cu = ctypes.WinDLL("user32")
_ck = ctypes.WinDLL("kernel32")
_CProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_cu.EnumWindows.argtypes = [_CProc, wintypes.LPARAM]
_cu.EnumChildWindows.argtypes = [wintypes.HWND, _CProc, wintypes.LPARAM]
_cu.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_cu.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_cu.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                                    wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
_cu.SendMessageTimeoutW.restype = ctypes.c_ssize_t
_ck.OpenProcess.restype = wintypes.HANDLE
_ck.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_ck.IsWow64Process.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
_ck.VirtualAllocEx.restype = ctypes.c_void_p
_ck.VirtualAllocEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
_ck.VirtualFreeEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
_ck.WriteProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
_ck.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
_ck.CloseHandle.argtypes = [wintypes.HANDLE]


def connect_clean(text):
    """메신저가 이름 뒤에 붙여 두는 꾸밈 코드(/add_emoticon…, //S_FONT_COLOR=…)와 «(3/7)» 인원수를 뗀다."""
    text = re.sub(r"\s*/+(add_emoticon|S_[A-Z_]+=).*$", "", text, flags=re.S)
    return re.sub(r"\s*[(\[]\s*\d+(\s*/\s*\d+)?\s*[)\]]\s*$", "", text).strip()


def _cn_class(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    _cu.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _cn_send(hwnd, msg, wparam=0, lparam=0):
    res = ctypes.c_size_t(0)
    ok = _cu.SendMessageTimeoutW(hwnd, msg, wparam, lparam, 0x0002, 1500, ctypes.byref(res))   # 멈춘 창은 기다리지 않는다
    return res.value if ok else None


def _cn_tree():
    """DJE Talk 메인 창의 친구 목록(항목이 가장 많은 트리). 탭이 바뀌거나 트레이에 있어도 찾는다."""
    trees = []

    def child(hwnd, _):
        if "treeview" in _cn_class(hwnd).lower():
            trees.append((_cn_send(hwnd, 0x1105) or 0, hwnd))      # TVM_GETCOUNT
        return True

    def top(hwnd, _):
        if _cn_class(hwnd) == "TFM_ucware_main.UnicodeClass":
            _cu.EnumChildWindows(hwnd, _CProc(child), 0)
        return True

    _cu.EnumWindows(_CProc(top), 0)
    best = max(trees, default=(0, None))
    return best[1] if best[0] else None


def connect_read():
    """친구 목록 [(그룹, 이름, 아이콘 번호)]. DJE Talk가 꺼져 있거나 로그인 전이면 None."""
    tree = _cn_tree()
    if not tree:
        return None
    pid = wintypes.DWORD()
    _cu.GetWindowThreadProcessId(tree, ctypes.byref(pid))
    proc = _ck.OpenProcess(0x0008 | 0x0010 | 0x0020 | 0x0400, False, pid.value)
    if not proc:
        return None
    mem, busy = None, False
    try:
        wow = wintypes.BOOL()
        if not _ck.IsWow64Process(proc, ctypes.byref(wow)) or not wow.value:     # 아래 구조는 32비트 메신저 기준
            return None
        mem = _ck.VirtualAllocEx(proc, None, 4096, 0x3000, 0x04)
        if not mem:
            return None
        out, group, seen = [], "", 0
        stack = [(_cn_send(tree, 0x110A, 0, 0), 0)]                  # TVM_GETNEXTITEM: 0 맨 위 · 1 다음 · 4 자식
        while stack and seen < 5000:
            item, depth = stack.pop()
            if not item:
                continue
            seen += 1
            after = _cn_send(tree, 0x110A, 1, item)
            child = _cn_send(tree, 0x110A, 4, item)
            if after is None or child is None:                       # 시간 초과 — 잘린 목록은 쓰지 않는다
                return None
            stack.append((after, depth))
            tv = (ctypes.c_uint32 * 10)(0x1 | 0x2, item, 0, 0, mem + 256, 512, 0, 0, 0, 0)   # 32비트 TVITEMW (글자·아이콘)
            _ck.WriteProcessMemory(proc, mem, tv, 40, None)
            _ck.WriteProcessMemory(proc, mem + 256, b"\0\0", 2, None)
            text = ""
            got = _cn_send(tree, 0x113E, 0, mem)                     # TVM_GETITEMW
            if got is None:
                busy = True                                          # 메신저가 나중에 쓸 수 있으니 이 메모리는 두고 간다
                return None
            if got:
                _ck.ReadProcessMemory(proc, mem, tv, 40, None)
                buf = ctypes.create_string_buffer(1024)
                _ck.ReadProcessMemory(proc, tv[4], buf, 1024, None)
                text = buf.raw.decode("utf-16-le", "ignore").split("\0")[0].strip()
            if depth == 0:
                group = connect_clean(text)
            elif text and not child:
                out.append((group, re.split(r"[\s(]", connect_clean(text) or text)[0], int(tv[6])))     # 뒤의 대화명은 바뀌므로 이름만
            if child:
                stack.append((child, depth + 1))
        return out or None
    finally:
        if mem and not busy:
            _ck.VirtualFreeEx(proc, mem, 0, 0x8000)
        _ck.CloseHandle(proc)


def connect_status(rows):
    """{(그룹, 이름): 아이콘 번호} — 같은 이름이 겹치면 접속한 쪽을 쓴다."""
    out = {}
    for group, name, icon in rows:
        if out.get((group, name), CONNECT_OFFLINE) == CONNECT_OFFLINE:
            out[(group, name)] = icon
    return out


def connect_find(status, group, name):
    """고른 선생님의 아이콘 번호. 그룹을 옮겼어도 같은 이름이 한 명이면 찾는다. 없으면 None."""
    if (group, name) in status:
        return status[(group, name)]
    same = [v for (_g, n), v in status.items() if n == name]
    return same[0] if len(same) == 1 else None


def connect_arrivals(prev, now, people):
    """접속 안 함 → 접속으로 바뀐 선생님 이름 목록. 처음 읽었거나 한꺼번에 다시 접속된 때(메신저 재접속)는 알리지 않는다."""
    if prev is None or now is None:
        return []
    off = CONNECT_OFFLINE
    if all(v == off for v in prev.values()) and sum(v != off for v in now.values()) > 5:
        return []
    names = []
    for group, name in people:
        a, b = connect_find(prev, group, name), connect_find(now, group, name)
        if a == off and b is not None and b != off and name not in names:
            names.append(name)
    return names


class ConnectMixin:
    connect_prev = None
    connect_job = None
    _connect_pop = None
    connect_close_job = None

    def connect_saved(self):
        st = K.load_state()
        people = [(connect_clean(str(p[0])), p[1]) for p in st.get("connect_people") or [] if isinstance(p, list) and len(p) == 2]
        return bool(st.get("connect_alert", False)), people

    def connect_loop(self):
        """몇 초마다 친구 목록을 뒤에서 읽고, 고른 선생님이 접속하면 알린다. 꺼져 있으면 쉰다."""
        if self.connect_job is not None:
            self.root.after_cancel(self.connect_job)
            self.connect_job = None
        on, people = self.connect_saved()
        if not (on and people and is_daejeon()):
            self.connect_prev = None
            return
        box = {}

        def work():
            try:
                box["rows"] = connect_read()
            except Exception as e:
                box["rows"] = None
                K.log_line("업무위젯 접속 알림 오류 " + type(e).__name__)

        th = threading.Thread(target=work, daemon=True)
        th.start()

        def done():
            if th.is_alive():
                self.connect_job = self.root.after(200, done)
                return
            try:
                now = connect_status(box["rows"]) if box.get("rows") else None
                arrived = connect_arrivals(self.connect_prev, now, people)
                self.connect_prev = now
                if arrived:
                    self.connect_popup(arrived)
            finally:
                self.connect_job = self.root.after(10_000 if LITE else CONNECT_EVERY_MS, self.connect_loop)

        self.connect_job = self.root.after(200, done)

    def connect_close_after(self):
        """알림창이 저절로 닫히기까지의 초. 0 이면 «닫기»를 누를 때까지 남는다."""
        try:
            return min(3600, max(0, int(K.load_state().get("connect_close_s", 0))))
        except (TypeError, ValueError):
            return 0

    def connect_arm_close(self, pop):
        """자동 닫기 시계를 (다시) 건다 — 새로 접속한 분이 덧붙으면 처음부터 센다."""
        if self.connect_close_job is not None:
            self.root.after_cancel(self.connect_close_job)
            self.connect_close_job = None
        secs = self.connect_close_after()
        if secs:
            self.connect_close_job = self.root.after(secs * 1000, lambda: pop.winfo_exists() and pop.destroy())

    def connect_popup(self, names):
        """화면 오른쪽 아래 알림 — 닫거나 정한 시간이 지날 때까지 남고, 새로 접속한 분은 아래에 덧붙인다."""
        pop = self._connect_pop
        if pop is None or not pop.winfo_exists():
            pop = self._connect_pop = tk.Toplevel(self.root)
            pop.overrideredirect(True)
            pop.attributes("-topmost", True)
            pop.configure(bg=GREEN)
            inner = tk.Frame(pop, bg="#ffffff")
            inner.pack(padx=2, pady=2)
            tk.Label(inner, text="💬 선생님이 접속했어요", bg="#ffffff", fg=GREEN, font=F(11, True)).pack(padx=px(22), pady=(px(12), px(4)))
            pop._list = tk.Label(inner, bg="#ffffff", font=F(10), justify="left")
            pop._list.pack(padx=px(22))
            tk.Button(inner, text="닫기", font=F(9, True), command=pop.destroy, relief="groove", padx=px(18),
                      bg=GREEN, fg="#ffffff").pack(pady=px(10))
            pop._rows = {}
        stamp = time.strftime("%H:%M")
        for name in names:
            pop._rows.pop(name, None)
            pop._rows[name] = stamp
        pop._list.configure(text="\n".join("%s 선생님   %s" % (n, t) for n, t in list(pop._rows.items())[-10:]))
        pop.update_idletasks()
        w, h = pop.winfo_reqwidth(), pop.winfo_reqheight()
        x, y = K.fit_on_screen(pop.winfo_screenwidth() - w - px(12), pop.winfo_screenheight() - h - px(60), w, h)
        pop.geometry("+%d+%d" % (x, y))
        self.connect_arm_close(pop)
        try:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except RuntimeError:
            pass

    def build_connect_row(self, box):
        """⚙ → 자동 실행·알림 의 «접속 알림» 칸."""
        on, people = self.connect_saved()
        self.connect_var = tk.BooleanVar(value=on)
        tk.Checkbutton(box, text="고른 선생님이 DJE 메신저에 접속하면 알림", variable=self.connect_var, command=self.toggle_connect,
                       bg=PANEL, activebackground=PANEL, fg=WHITE, font=F(9), anchor="w", selectcolor=TILE_BG).pack(fill="x")
        br = tk.Frame(box, bg=PANEL)
        br.pack(fill="x", pady=(px(4), 0))
        tk.Button(br, text="선생님 고르기", font=F(9), command=self.open_connect_picker, relief="groove", padx=px(10),
                  bg=TILE_BG, fg=WHITE).pack(side="left")
        self.connect_count = tk.Label(br, text="  %d명 고름" % len(people), bg=PANEL, fg="#5c5c5c", font=F(9))
        self.connect_count.pack(side="left")
        cr = tk.Frame(box, bg=PANEL)
        cr.pack(fill="x", pady=(px(4), 0))
        self.connect_close_var = tk.StringVar(value=str(self.connect_close_after()))
        tk.Label(cr, text="알림창 자동 닫기", bg=PANEL, fg=WHITE, font=F(9)).pack(side="left")
        tk.Spinbox(cr, from_=0, to=3600, increment=5, width=5, textvariable=self.connect_close_var, font=F(9),
                   relief="solid", bd=1).pack(side="left", padx=px(6))
        self.connect_close_var.set(str(self.connect_close_after()))     # Spinbox 가 처음 값을 덮어쓰지 않게
        tk.Label(cr, text="초  (0 = 계속 떠 있음)", bg=PANEL, fg="#5c5c5c", font=F(9)).pack(side="left")
        self.connect_close_var.trace_add("write", self.save_connect_close)
        tk.Label(box, text="DJE 메신저에 로그인돼 있어야 해요 · 약 %d초마다 확인 · 이름은 이 PC에만 저장" % (10 if LITE else CONNECT_EVERY_MS // 1000),
                 bg=PANEL, fg="#7a756a", font=F(8), anchor="w").pack(fill="x")

    def save_connect_close(self, *_):
        text = self.connect_close_var.get().strip()
        if not text.isdigit():                       # 지우고 다시 쓰는 중
            return
        K.save_state(connect_close_s=min(3600, int(text)))
        pop = self._connect_pop
        if pop is not None and pop.winfo_exists():
            self.connect_arm_close(pop)

    def toggle_connect(self):
        on = bool(self.connect_var.get())
        K.save_state(connect_alert=on)
        self.connect_prev = None
        self.connect_loop()
        if on and not self.connect_saved()[1]:
            self.settings_note("«선생님 고르기»에서 알림 받을 분을 골라 주세요", "#b7791f")
        else:
            self.settings_note("접속 알림을 켰어요" if on else "접속 알림을 껐어요", "#00754A" if on else "#5c5c5c")

    def open_connect_picker(self):
        old = getattr(self, "_connect_picker", None)
        if old is not None and old.winfo_exists():
            old.lift()
            return
        rows = connect_read()
        if not rows:
            self.settings_note("친구 목록을 읽지 못했어요. DJE Talk에 로그인한 뒤 다시 눌러 주세요", "#c82014")
            return
        status = connect_status(rows)
        chosen = set(self.connect_saved()[1])
        for key in chosen - set(status):
            status[key] = None                      # 목록에 없는 저장된 분도 끌 수 있게 보여 준다
        marks = {None: "? 목록에 없음", CONNECT_OFFLINE: "○ 접속 안 함", CONNECT_AWAY: "◐ 자리비움"}
        picked = {key: tk.BooleanVar(value=key in chosen) for key in status}

        top = tk.Toplevel(getattr(self, "settings_win", None) or self.root)
        self._connect_picker = top
        top.title("알림 받을 선생님")
        top.configure(bg=PANEL)
        top.attributes("-topmost", True)
        query = tk.StringVar()
        tk.Label(top, text="이름이나 그룹으로 찾기", bg=PANEL, fg="#5c5c5c", font=F(9)).pack(anchor="w", padx=px(10), pady=(px(8), 0))
        entry = tk.Entry(top, textvariable=query, font=F(10), relief="solid", bd=1)
        entry.pack(fill="x", padx=px(10), pady=px(4))
        try:
            MEMO.ime_bind(top)
        except Exception:
            pass
        bottom = tk.Frame(top, bg=PANEL)
        bottom.pack(side="bottom", fill="x", padx=px(10), pady=px(8))
        mid = tk.Frame(top, bg=PANEL)
        mid.pack(fill="both", expand=True, padx=px(10))
        cv = tk.Canvas(mid, bg=PANEL, highlightthickness=0, width=px(320), height=px(360))
        bar = ttk.Scrollbar(mid, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        body = tk.Frame(cv, bg=PANEL)
        cv.create_window(0, 0, window=body, anchor="nw")
        body.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        top.bind("<MouseWheel>", lambda e: cv.yview_scroll(-1 if e.delta > 0 else 1, "units"))

        shown, heads = {}, {}                        # 지금 보이는 분 {그룹: [열쇠]} · {그룹: 그룹 체크칸 값}

        def sync():
            for group, var in heads.items():
                var.set(all(picked[k].get() for k in shown[group]))

        def set_many(keys, on):
            for k in keys:
                picked[k].set(on)
            sync()

        def set_shown(on):
            set_many([k for keys in shown.values() for k in keys], on)

        def fill(*_):
            for w in body.winfo_children():
                w.destroy()
            shown.clear()
            heads.clear()
            q = query.get().strip()
            for key in status:                      # 친구 목록 순서 그대로
                group, name = key
                if not q or q in name or q in group:
                    shown.setdefault(group, []).append(key)
            for group, keys in shown.items():
                var = heads[group] = tk.BooleanVar()
                tk.Checkbutton(body, text="%s  (%d명)" % (group, len(keys)), variable=var,
                               command=lambda k=keys, v=var: set_many(k, v.get()), bg=PANEL, activebackground=PANEL, fg=GREEN,
                               font=F(9, True), selectcolor=TILE_BG, anchor="w").pack(anchor="w", pady=(px(6), 0))
                for key in keys:
                    tk.Checkbutton(body, text="%s   %s" % (key[1], marks.get(status[key], "● 접속 중")), variable=picked[key],
                                   command=sync, bg=PANEL, activebackground=PANEL, fg=WHITE, font=F(9), selectcolor=TILE_BG,
                                   anchor="w").pack(anchor="w", padx=(px(18), 0))
            sync()
            cv.yview_moveto(0)

        def save():
            people = [list(key) for key, var in picked.items() if var.get()]
            K.save_state(connect_people=people, connect_alert=bool(people))
            self.connect_var.set(bool(people))
            self.connect_count.configure(text="  %d명 고름" % len(people))
            self.connect_prev = None
            self.connect_loop()
            top.destroy()
            self.settings_note("%d명의 접속 알림을 켰어요" % len(people) if people else "접속 알림을 껐어요")

        tk.Button(bottom, text="저장", font=F(9, True), command=save, relief="groove", padx=px(16), bg=GREEN, fg="#ffffff").pack(side="right")
        tk.Button(bottom, text="취소", font=F(9), command=top.destroy, relief="groove", padx=px(10), bg=TILE_BG, fg=WHITE).pack(side="right", padx=(0, px(8)))
        tk.Button(bottom, text="전체 선택", font=F(9), command=lambda: set_shown(True), relief="groove", padx=px(8),
                  bg=TILE_BG, fg=WHITE).pack(side="left")
        tk.Button(bottom, text="전체 해제", font=F(9), command=lambda: set_shown(False), relief="groove", padx=px(8),
                  bg=TILE_BG, fg=WHITE).pack(side="left", padx=(px(6), 0))
        query.trace_add("write", fill)
        fill()
        entry.focus_set()
