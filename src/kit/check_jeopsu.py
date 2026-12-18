# -*- coding: utf-8 -*-
"""교육행정데이터통합관리 «데이터취합(기관접수대기 N · 내담당 M)» 의 기관접수대기 숫자를 읽어 한 줄로 찍는다. 읽기 전용.

위젯 전용 크롬(포트 9324)에서
  - 통합관리 탭이 있으면 그 탭을 새로고침해서 읽고 (새로고침이 접속 시간 60분도 늘려 준다)
  - 없으면 업무포털 메인 탭이 있을 때만 «데이터취합» 링크 주소로 뒤쪽(앞으로 꺼내지 않음) 새 탭을 열어 읽는다.
새 로그인·접수·제출·클릭은 하지 않는다. 읽지 못하면 숫자를 지어내지 않고 이유만 찍는다 (종료 코드 1).
내담당(내 접수)이 1건 이상이면 «내담당» 탭을 뒤쪽 새 탭으로 열어 읽고(닫는다) 가장 이른 종료일자를 함께 알린다.
출력(마지막 줄): JEOPSU {"wait": N, "mine": M, "due": "2026-12-21 15:00" 또는 null}
"""
import json
import re
import sys
import urllib.request

PORT = 9324
SCREEN = "in/dam/apm/wm/in_dam_apmwm01_m01&agrtChcGbn=1"
SCREEN_MINE = "in/dam/apm/wm/in_dam_apmwm01_m01&agrtChcGbn=2"
# 윗줄 «데이터취합(기관접수대기 N 내담당 M)» 에서 두 숫자를 함께 읽는다 → "N,M"
COUNT_JS = r"""() => { const t = (document.body && document.body.innerText || ''); const w = t.match(/기관접수대기\s*\(?\s*(\d+)/); const m = t.match(/내담당\s*\(?\s*(\d+)/); return w ? w[1] + "," + (m ? m[1] : "0") : null }"""
# 내담당 목록: «총 M건이 검색되었습니다» 와 «시작 종료» 날짜 쌍(2026-12-16 09시00분 / 2026-12-21 15시00분)
LIST_JS = r"""() => { const t = (document.body && document.body.innerText || ''); const n = t.match(/총\s*(\d+)\s*건이 검색/); const d = t.match(/\d{4}-\d{2}-\d{2}\s+\d{1,2}시\d{1,2}분/g) || []; return n ? [Number(n[1]), d] : null }"""


def stable_count(page, tries=40):
    """화면이 뜰 때 잠깐 «기관접수대기 0» 이 보였다가 진짜 숫자로 바뀐다 (0.1초쯤, 2026-11-17 실측)
    → 같은 숫자가 0.5초 간격으로 세 번 연달아 나와야 믿는다. 최대 약 20초."""
    last, same = None, 0
    for _ in range(tries):
        page.wait_for_timeout(500)
        try:
            v = page.evaluate(COUNT_JS)
        except Exception:
            v = None
        if v is not None and v == last:
            same += 1
            if same >= 2:
                return v
        else:
            same = 0
        last = v
    return None


class Fail(Exception):
    """숫자를 못 읽은 이유 (지어내지 않고 이유만 알린다)."""


def fail(msg):
    print("❌  " + msg, flush=True)
    sys.exit(1)


def chrome_up():
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/json/version" % PORT, timeout=3).read()
        return True
    except Exception:
        return False


def earliest_end(dates):
    """날짜 목록은 (시작, 종료) 쌍이 줄마다 이어진다 → 종료만 골라 가장 이른 것을 "YYYY-MM-DD HH:MM" 로. 없으면 None."""
    ends = []
    for d in dates[1::2]:
        m = re.match(r"(\d{4}-\d{2}-\d{2})\s+(\d{1,2})시(\d{1,2})분", d)
        if m:
            ends.append("%s %02d:%02d" % (m.group(1), int(m.group(2)), int(m.group(3))))
    return min(ends) if ends else None


def read_due(browser, ctx, base, mine):
    """내담당 탭을 뒤쪽 새 탭으로 열어 가장 이른 종료일자를 읽는다. 못 읽으면 None (건수는 그대로 쓴다)."""
    page = None
    try:
        with ctx.expect_page(timeout=20_000) as info:
            browser.new_browser_cdp_session().send("Target.createTarget", {"url": "%s/taskPotl?edmgrUrl=%s" % (base, SCREEN_MINE), "background": True})
        page = info.value
        page.set_default_timeout(20_000)
        for _ in range(30):                                  # 목록이 다 뜰 때까지 (최대 약 15초)
            page.wait_for_timeout(500)
            try:
                r = page.evaluate(LIST_JS)
            except Exception:
                r = None
            if r and r[0] == mine and len(r[1]) >= 2 * mine:
                return earliest_end(r[1])
        return None
    except Exception:
        return None
    finally:
        if page is not None:
            try:
                page.close()
            except Exception:
                pass


def read(browser):
    """이미 연결한 위젯 크롬에서 기관접수대기·내담당 숫자를 읽는다 → {"wait": N, "mine": M, "due": 가장 이른 종료일자|None}. 못 읽으면 Fail."""
    pages = [pg for ctx in browser.contexts for pg in ctx.pages]
    page = next((pg for pg in pages if re.search(r"edmgr\.kr/taskPotlMain", pg.url)), None) \
        or next((pg for pg in pages if "edmgr.kr" in pg.url), None)
    portal = next((pg for pg in pages if "bpm_man_mn00_001" in pg.url), None)
    if page is not None:
        page.set_default_timeout(20_000)
        try:
            page.reload(wait_until="domcontentloaded")
        except Exception:
            raise Fail("통합관리 화면 새로고침에 실패했습니다")
    elif portal is not None:
        m = re.match(r"https://([a-z]+)\.eduptl\.kr", portal.url)
        if not m:
            raise Fail("업무포털 주소에서 지역을 알아내지 못했습니다")
        # 뒤쪽 탭으로 연다 (background=True — 선생님이 보던 탭·창을 빼앗지 않는다)
        url = "https://%s.edmgr.kr/taskPotl?edmgrUrl=%s" % (m.group(1), SCREEN)
        ctx = portal.context
        with ctx.expect_page(timeout=20_000) as info:
            browser.new_browser_cdp_session().send("Target.createTarget", {"url": url, "background": True})
        page = info.value
        page.set_default_timeout(20_000)
        try:
            page.wait_for_load_state("domcontentloaded")
        except Exception:
            pass
    else:
        raise Fail("업무포털이 열려 있지 않습니다 — 업무포털 버튼으로 로그인하세요")
    n = stable_count(page)
    if n is None:
        raise Fail("기관접수대기 숫자를 찾지 못했습니다 (통합관리 로그인이 풀렸을 수 있습니다)")
    wait, mine = (int(x) for x in n.split(","))
    due = None
    if mine > 0:
        bm = re.match(r"(https://[a-z]+\.edmgr\.kr)/", page.url)
        if bm:
            due = read_due(browser, page.context, bm.group(1), mine)
    return {"wait": wait, "mine": mine, "due": due}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    except Exception:
        pass
    if not chrome_up():
        fail("위젯 크롬이 꺼져 있습니다 — 업무포털 버튼으로 로그인하세요")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:%d" % PORT)
        try:
            v = read(browser)
        except Fail as e:
            fail(str(e))
    print("JEOPSU " + json.dumps(v), flush=True)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:
        fail((str(e).splitlines() or [type(e).__name__])[0][:140])
