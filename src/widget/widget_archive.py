"""개인 자료 백업. 인증 설정·작업 기록·브라우저 프로필은 읽지 않는다."""
from collections import Counter
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import tempfile

FORMAT = "work-widget/1"
LIMIT = 16 * 1024 * 1024
FLAGS = ("pinned", "memo_on", "cal_on", "mine_tile", "lite", "notify_sanctn", "glow_sanctn")
FIELDS = FLAGS + ("theme", "cal_fold", "fold_after", "ui_scale", "opacity", "tile_pos", "tiles_hidden",
                  "clock_cards", "submenus", "events", "memos", "memo")


def require(ok):
    if not ok:
        raise ValueError("백업 형식이나 항목 값이 올바르지 않습니다.")


def check_data(data, job_ok):
    require(isinstance(data, dict) and data and set(data) <= set(FIELDS))
    for k in FLAGS:
        require(k not in data or isinstance(data[k], bool))
    for k, low, high in (("opacity", .3, 1), ("fold_after", 0, 600)):
        if k in data:
            require(type(data[k]) in (float, int) and low <= data[k] <= high)
    if "theme" in data:
        from widget_themes import selected
        require(selected(data) == data["theme"])
    require(data.get("ui_scale", 100) in (70, 85, 100, 120))
    require(data.get("cal_fold", 0) in (0, 1, 2))
    require(isinstance(data.get("memo", ""), str))
    pos = data.get("tile_pos", {})
    require(isinstance(pos, dict) and isinstance(pos.get("slots", {}), dict))
    for coord in pos.get("slots", {}).values():
        require(isinstance(coord, list) and len(coord) == 2 and all(type(v) is int for v in coord))
    for seq in (pos.get("clock", []), data.get("clock_cards", []), data.get("tiles_hidden", [])):
        require(isinstance(seq, list) and all(isinstance(v, str) for v in seq))
    menus = data.get("submenus", {})
    require(isinstance(menus, dict) and set(menus) <= {"neis", "edu", "mine"})
    for group in menus.values():
        require(isinstance(group, list) and len(group) <= 12)
        for item in group:
            require(isinstance(item, dict) and isinstance(item.get("name"), str)
                    and isinstance(item.get("text", ""), str) and job_ok(item.get("job")))
    for k in ("memos", "events"):
        seq = data.get(k, [])
        require(isinstance(seq, list))
        ids = set()
        for item in seq:
            require(isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"].strip()
                    and item["id"] not in ids)
            ids.add(item["id"])
    for e in data.get("events", []):
        require(isinstance(e.get("text"), str) and e["text"].strip() and isinstance(e.get("date"), str)
                and date.fromisoformat(e["date"]).isoformat() == e["date"])
    for m in data.get("memos", []):
        require(m.get("kind", "text") in ("check", "text"))
        require(all(isinstance(m.get(k, ""), str) for k in ("title", "text", "color")))
        require(isinstance(m.get("items", []), list))
        if m.get("kind") == "check":
            require("items" in m)
        for item in m.get("items", []):
            require(isinstance(item, dict) and isinstance(item.get("t"), str)
                    and isinstance(item.get("done", False), bool))
        if m.get("alarm") is not None:
            require(isinstance(m["alarm"], str) and datetime.fromisoformat(m["alarm"]).tzinfo is None)
        for k in ("x", "y", "w", "h", "fs"):
            v = m.get(k)
            require(v is None or (type(v) is int and -100000 <= v <= 100000))
        for k in ("w", "h"):
            require(m.get(k) is None or 0 < m[k] <= 16384)
        require(type(m.get("alpha", 1)) in (int, float) and 0 <= m.get("alpha", 1) <= 1)
        require(all(isinstance(m.get(k, False), bool) for k in ("open", "fired")))
    return data


def read_backup(path, job_ok):
    with Path(path).open("rb") as f:
        raw = f.read(LIMIT + 1)
    require(len(raw) <= LIMIT)
    obj = json.loads(raw.decode("utf-8-sig"))
    require(isinstance(obj, dict))
    if obj.get("format") == FORMAT:
        return check_data(obj.get("data"), job_ok)
    # v0.20.2 삭제 프로그램이 남긴 메모·일정 파일
    require(set(obj) <= {"memo", "memos", "events"})
    return check_data(obj, job_ok)


def write_backup(path, state, job_ok):
    data = {k: state[k] for k in FIELDS if k in state}
    check_data(data, job_ok)
    obj = {"format": FORMAT, "created": datetime.now().isoformat(timespec="seconds"), "data": data}
    raw = json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2).encode("utf-8")
    require(len(raw) <= LIMIT)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        require(tmp.read_bytes() == raw and read_backup(tmp, job_ok) == data)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def daily(folder, today, snapshot, job_ok):
    path = folder / ("daily-%s.json" % today.isoformat())
    if path.exists():
        try:
            read_backup(path, job_ok)
        except (ValueError, UnicodeError):
            # 같은 날짜 파일이 손상됐다면 원문을 보존한 다음 새로 만든다.
            path.rename(folder / datetime.now().strftime("damaged-%Y%m%d-%H%M%S-%f.json"))
    if not path.exists():
        write_backup(path, snapshot(), job_ok)
    for old in folder.glob("daily-????-??-??.json"):
        try:
            day = date.fromisoformat(old.stem[6:])
        except ValueError:
            continue
        if day < today - timedelta(days=6) and old.is_file():
            old.unlink()
    return path


def combine(current, incoming, merge, day_max):
    """병합은 현재 항목 우선. 같은 ID의 수정본을 자동으로 덮어쓰지 않는다."""
    result = {} if merge else dict(incoming)
    duplicates = 0
    for key in ("events", "memos"):
        if key not in incoming:
            continue
        old = current.get(key, [])
        ids = {x["id"] for x in old}
        new = [x for x in incoming[key] if x["id"] not in ids]
        duplicates += len(incoming[key]) - len(new)
        if merge:
            result[key] = old + new
    if any(n > day_max for n in Counter(e["date"] for e in result.get("events", [])).values()):
        raise ValueError("하루 일정은 %d개까지입니다. 일정 수를 확인해 주세요." % day_max)
    if "memos" in result:
        result["memo"] = ""
    return result, duplicates
