# -*- coding: utf-8 -*-
"""새 버전이 된 뒤 처음 켤 때 «무엇이 바뀌었나» 창 — Widget 메서드 묶음.

바로가기위젯.pyw 가 load_part() 로 자기 이름들(px · F · K · PANEL …)과 함께 읽어 WhatsNewMixin 을 만들고, Widget 이 물려받는다.
build.py 도 WHATSNEW 를 읽는다: VERSION 의 버전이 여기 없으면 배포하지 않는다. 그러니 버전을 올릴 때 맨 위에 한 칸을 더할 것.
선생님들이 읽는 글이다 — 학생·교직원 정보는 적지 않는다.
"""

WHATSNEW = [       # (버전, [바뀐 점]) — 최신이 위
    ("0.25.0", [
        "인증서 암호 자동 입력이 선택 기능이 됐어요. 새로 설치하면 꺼져 있고, 로그인 창에서 암호를 직접 넣어요.",
        "이미 암호를 저장해 쓰던 분은 켠 상태 그대로예요. 다만 켜 두면 나이스 정보보안 공지(자동 입력·저장 금지)에 어긋나요.",
        "끄려면 ⚙ 설정 → 환경설정에서 «암호 자동 입력» 체크를 풀고 저장하세요. 저장된 암호가 지워져요.",
    ]),
    ("0.24.3", [
        "달력과 일정 입력창, 오늘 할 일에 위젯 테마가 적용돼요. 오늘 날짜는 배경과 테두리로 표시해요.",
        "메모와 체크리스트, 알림 설정창도 테마에 맞춰 바뀌어요. 메모마다 고른 색은 그대로 기억해요.",
    ]),
    ("0.24.2", [
        "설정창 전체에 위젯에서 고른 테마가 적용돼요. 오른쪽 위 테마 이름을 눌러 다른 디자인도 미리 볼 수 있어요.",
        "선택한 탭과 위젯 크기, 투명도를 테마 색으로 표시해요.",
        "화면이 작을 때는 설정 내용만 위아래로 움직이고 닫기 버튼은 그대로 보여요.",
    ]),
    ("0.24.1", [
        "접속·결재·메모 알림과 나이스 작업 결과, 업데이트 안내, 확인창에 선택한 테마가 적용돼요.",
        "긴급 결재와 오류는 붉은색으로 표시하고, 접속 알림은 이름과 시각을 나눠 보여 드려요.",
        "업데이트 알림을 먼저 닫아도 다음 알림이 너무 일찍 사라지지 않도록 고쳤어요.",
    ]),
    ("0.24.0", [
        "새 버전으로 바뀌면 무엇이 달라졌는지 이 창으로 알려 드려요.",
        "⚙ 설정 → 도움말·업데이트 → «새로워진 점»에서 다시 볼 수 있어요.",
    ]),
]


class WhatsNewMixin:
    def whatsnew_check(self, updated=None):
        """켠 뒤 한 번: 지난번에 본 버전보다 새 버전이면 그 사이의 바뀐 점을 보여 준다. updated = 방금 자동 업데이트된 버전."""
        current = UPD.local_version(KIT) if UPD else "0.0.0"
        if UPD is None or current == "0.0.0":
            return
        now = UPD.vtuple(current)
        seen = K.load_state().get("whatsnew_seen")
        if seen is None and self.fresh_install and not updated:      # 처음 설치한 분에게는 띄우지 않는다
            self.whatsnew_mark(current)
            return
        notes = [(v, lines) for v, lines in WHATSNEW if UPD.vtuple(v) <= now]
        if seen is None:
            notes = notes[:1]                                          # 이 기능이 처음인 분은 이번 것만
        else:
            notes = [(v, lines) for v, lines in notes if UPD.vtuple(v) > UPD.vtuple(seen)]
        if notes:
            self.show_whatsnew(notes, current)
            return
        if seen != current:
            self.whatsnew_mark(current)
        if updated:
            self.upd_popup("🎉 업데이트 완료", "새 버전 v%s 로 바뀌었어요" % updated, "#00754A", 5000)

    def whatsnew_mark(self, version):
        try:
            K.save_state(whatsnew_seen=version)
        except Exception as e:                                         # 못 적으면 다음에 한 번 더 뜰 뿐
            K.log_line("업무위젯 새 소식 확인 저장 오류 %s" % type(e).__name__)

    def show_whatsnew(self, notes=None, current=None):
        """notes 가 없으면 (설정 창의 «새로워진 점») 최근 다섯 버전."""
        win = getattr(self, "whatsnew_win", None)
        if win is not None and win.winfo_exists():
            win.deiconify()
            win.lift()
            return
        current = current or (UPD.local_version(KIT) if UPD else WHATSNEW[0][0])
        notes = notes or WHATSNEW[:5]
        top = tk.Toplevel(self.root)
        self.whatsnew_win = top
        top.withdraw()
        top.title("업무위젯 새 소식")
        top.configure(bg=PANEL)
        top.resizable(False, False)
        top.attributes("-topmost", True)
        try:
            top.iconbitmap(str(HERE0 / "업무위젯.ico"))
        except Exception:
            pass
        head = tk.Frame(top, bg=POPUP["head"])
        head.pack(fill="x")
        tk.Label(head, text="🎉 업무위젯 v%s" % current, bg=POPUP["head"], fg=GREEN, font=F(13, True)).pack(padx=px(22), pady=(px(14), 0))
        tk.Label(head, text="이런 점이 새로워졌어요", bg=POPUP["head"], fg=STYLE.muted, font=F(9)).pack(padx=px(22), pady=(px(2), px(10)))

        def close():
            self.whatsnew_mark(current)
            self.whatsnew_win = None
            top.destroy()

        tk.Button(top, text="확인", font=F(9, True), command=close, padx=px(28),
                  **themes.popup_button(POPUP)).pack(side="bottom", pady=(px(12), px(14)))

        text = tk.Text(top, bg=TILE_BG, fg=WHITE, font=F(9), relief="flat", highlightthickness=0, wrap="word",
                       width=46, height=1, padx=px(18), pady=px(4), cursor="arrow")
        text.tag_configure("ver", foreground=GREEN, font=F(10, True), spacing1=px(8), spacing3=px(2))
        text.tag_configure("item", lmargin1=0, lmargin2=px(12), spacing3=px(3))
        for i, (version, lines) in enumerate(notes):
            if len(notes) > 1:
                text.insert("end", ("\n" if i else "") + "v%s\n" % version, "ver")
            elif i:
                text.insert("end", "\n")
            text.insert("end", "\n".join("• " + line for line in lines), "item")
        text.pack(fill="both", expand=True, padx=px(4))
        top.update_idletasks()
        try:                                                           # 줄 바꿈까지 센 높이, 길면 16줄에서 마우스 휠로 넘긴다
            rows = text.count("1.0", "end", "displaylines")
            rows = rows[0] if isinstance(rows, tuple) else rows
        except tk.TclError:
            rows = None
        text.configure(height=max(3, min(16, (rows or 8) + 1)), state="disabled")
        top.protocol("WM_DELETE_WINDOW", close)
        top.bind("<Escape>", lambda e: close())
        top.update_idletasks()
        w, h = top.winfo_reqwidth(), top.winfo_reqheight()
        if self.root.winfo_ismapped():
            x = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
            y = self.root.winfo_rooty() + px(30)
        else:                                                          # 접혀 있으면 화면 가운데
            x, y = (top.winfo_screenwidth() - w) // 2, (top.winfo_screenheight() - h) // 3
        x, y = K.fit_on_screen(x, y, w, h)
        top.geometry("+%d+%d" % (x, y))
        top.deiconify()
        top.lift()
