"""위젯 설정의 백업과 복원. load_part로 불러온다."""
import widget_archive as archive


class BackupMixin:
    @property
    def backup_dir(self):
        return K.BASE / "backups"

    def snapshot(self):
        if self.memo_strip is not None and not self.memo_strip.flush():
            raise OSError("메모 저장 대기")
        state, broken = K._read_state()
        if broken or not state:
            raise ValueError("상태 파일을 읽을 수 없습니다.")
        # 원본에 아직 기록되지 않은 기본 설정도 다른 PC에서 동일하게 복원한다.
        defaults = dict(memos=[], events=[], memo="", memo_on=False, cal_on=False, cal_fold=0,
                        theme="classic", pinned=True, opacity=1.0, ui_scale=100, fold_after=0, lite=False,
                        mine_tile=True, notify_sanctn=True, glow_sanctn=True, tiles_hidden=[],
                        clock_cards=list(CLOCK_KEYS), tile_pos=self.tile_order_snapshot())
        return {**defaults, **state}

    def backup_status(self):
        label = getattr(self, "backup_label", None)
        if label is not None and label.winfo_exists():
            last = K.load_state().get("last_backup") or "아직 없음"
            label.configure(text="마지막 백업   " + str(last))

    def backup_done(self, path):
        stamp = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        K.save_state(last_backup=stamp)
        self.backup_status()

    def auto_backup(self):
        if not K.load_state().get("auto_backup", True):
            return
        try:
            day = datetime.now().date()
            if getattr(self, "_backed_day", None) == day:
                return
            path = archive.daily(self.backup_dir, day, self.snapshot, sub_job_ok)
            stamp = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            if stamp > str(K.load_state().get("last_backup", "")):
                self.backup_done(path)
            self._backed_day = day
            self._backup_failed = False
        except Exception as exc:
            if not getattr(self, "_backup_failed", False):
                self._backup_failed = True
                K.log_line("업무위젯 자동 백업 오류 " + type(exc).__name__)
                self.say("자동 백업 실패 · 잠시 뒤 다시 시도합니다")

    def backup_loop(self):
        self.root.after(5 * 60_000, self.backup_loop)
        self.auto_backup()

    def toggle_backup(self):
        enabled = self.backup_var.get()
        try:
            K.save_state(auto_backup=enabled)
        except OSError:
            self.backup_var.set(not enabled)
            self.settings_note("백업 설정을 저장하지 못했어요", "#c82014")
            return
        self.settings_note("자동 백업을 켰어요" if enabled else "자동 백업을 껐어요")
        if enabled:
            self.auto_backup()

    def open_backups(self):
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.backup_dir))
        except OSError:
            self.settings_note("백업 폴더를 열지 못했어요", "#c82014")

    def export_backup(self):
        folder = K.BASE.parent / "work-widget-backups"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            path = filedialog.asksaveasfilename(parent=self.settings_win, title="업무위젯 백업 저장",
                    initialdir=str(folder), initialfile=datetime.now().strftime("widget-%Y%m%d-%H%M%S.json"),
                    defaultextension=".json", filetypes=[("업무위젯 백업", "*.json")])
            if not path:
                return
            dest = Path(path).resolve()
            if dest.is_relative_to(K.BASE.resolve()) or dest.is_relative_to(KIT.resolve()):
                self.settings_note("삭제 후에도 남도록 위젯 설치·설정 폴더 밖에 저장해 주세요", "#c82014")
                return
            archive.write_backup(dest, self.snapshot(), sub_job_ok)
            self.backup_done(dest)
            self.settings_note("백업 완료 · " + dest.name)
        except Exception as exc:
            K.log_line("업무위젯 백업 오류 " + type(exc).__name__)
            self.settings_note("백업 실패 · 저장 위치와 메모 저장 상태를 확인하세요", "#c82014")

    def restore_backup(self):
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            path = filedialog.askopenfilename(parent=self.settings_win, initialdir=str(self.backup_dir),
                    title="가져올 백업 선택", filetypes=[("업무위젯 백업", "*.json")])
            if not path:
                return
            data = archive.read_backup(path, sub_job_ok)
            legacy = data.pop("memo", "")
            if legacy and not data.get("memos"):
                data["memos"] = [MEMO.new_memo(text=legacy)]
            if not data:
                raise ValueError
            self.apply_backup(data, self.merge_var.get())
        except Exception as exc:
            K.log_line("업무위젯 복원 오류 " + type(exc).__name__)
            self.settings_note("복원 실패 · 백업 파일 형식과 저장 공간을 확인하세요", "#c82014")

    def apply_backup(self, data, merge):
        if self.busy or self.dje_busy or self.sanctn_busy or self.jeopsu_busy or self.upd_busy:
            self.settings_note("다른 작업이 끝난 뒤 다시 시도해 주세요", "#c82014")
            return
        current = self.snapshot()
        try:
            changes, dup = archive.combine(current, data, merge, CAL.DAY_MAX)
        except ValueError as exc:
            self.settings_note(str(exc), "#c82014")
            return
        if not changes or all(current.get(k) == v for k, v in changes.items()):
            self.settings_note("바뀔 내용이 없어요 · 중복 %d건" % dup)
            return
        lines = ["메모 %d개 → %d개   ·   일정 %d개 → %d개" % tuple(
            n for k in ("memos", "events") for n in (len(current[k]), len(changes.get(k, current[k]))))]
        if merge:
            lines.append("같은 ID %d건은 현재 내용을 유지합니다. 설정은 바꾸지 않습니다." % dup)
        else:
            lines.append("파일에 들어 있는 항목을 교체합니다. 중복 ID %d건도 백업 내용으로 바뀝니다." % dup)
            if "submenus" in changes:
                count = sum(len(group) for group in changes["submenus"].values())
                lines.append("펼침 메뉴 %d개와 화면 설정도 바뀝니다. 직접 만든 백업만 사용하세요." % count)
        lines.append("현재 자료를 먼저 백업한 뒤 위젯을 다시 시작합니다.")
        if not self.ask("백업 미리보기", "\n\n".join(lines), parent=self.settings_win, yes="병합" if merge else "교체", no="취소"):
            return
        if (self.busy or self.dje_busy or self.sanctn_busy or self.jeopsu_busy or self.upd_busy
                or self.snapshot() != current):
            self.settings_note("확인 중 상태가 바뀌었어요. 다시 시도해 주세요", "#c82014")
            return
        before = self.backup_dir / datetime.now().strftime("before-%Y%m%d-%H%M%S-%f.json")
        archive.write_backup(before, current, sub_job_ok)
        if "submenus" in changes:
            changes["fill_added"] = list(FILL_JOBS)
        K.save_state(**changes)
        try:
            self.relaunch()
        except OSError:
            K.save_state(**{k: current.get(k) for k in changes})
            self.settings_note("재시작 실패 · 기존 자료로 되돌렸어요", "#c82014")
