# -*- coding: utf-8 -*-
"""
국토교통부 상업업무용 부동산 매매 실거래가(15126463)를 층과 함께 다섯 해 치 받아 size_cache/size.db의 fl 표에 둠. rentcheck.py가 씀.
자료 받는 지역 순서대로 시·군·구마다 나눠 며칠에 걸쳐 받음. 신고가 늦게 들어오므로 최근 넉 달은 AGAIN날마다 다시 받음.
근린생활·판매시설만, 지분 거래와 취소된 거래는 뺌(deals.py와 같은 기준)
환경변수: DATA_GO_KR_KEY, FLOOR_BUDGET_S(이번에 쓸 시간)
"""
import concurrent.futures as cf
import datetime as dt
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import size as Z  # 같은 저장소
import deals
import living
import near
import owner_watch as ow

YEARS, AGAIN, RECENT = 5, 7, 4
FIRST = ("27230",)   # 대구 북구. 가장 먼저 보는 곳이라 맨 앞에서 받음
DAY_CALLS = 1500      # 하루에 부르는 수(지금 사이트의 상가 매매가와 같은 자료라 몫을 남김)


def db():
    con = Z.db()
    con.executescript("""
      CREATE TABLE IF NOT EXISTS fl(sgg TEXT, ym TEXT, umd TEXT, kind TEXT, flr INTEGER, amt INTEGER, area REAL);
      CREATE INDEX IF NOT EXISTS fl_sgg ON fl(sgg, ym);
      CREATE TABLE IF NOT EXISTS fl_got(sgg TEXT, ym TEXT, at TEXT, PRIMARY KEY(sgg, ym)) WITHOUT ROWID;
    """)
    return con


def parse(xml):
    """→ ([(동, 집합/일반, 층(없으면 None), 만원, ㎡)], 전체 건수)"""
    root = ET.fromstring(xml)
    code = root.findtext(".//resultCode") or root.findtext(".//returnReasonCode") or ""
    if code.strip("0"):
        raise RuntimeError("답 " + code)
    out = []
    for x in root.iter("item"):
        g = lambda k: (x.findtext(k) or "").strip()
        try:
            amt, ar = int(g("dealAmount").replace(",", "")), float(g("buildingAr"))
        except ValueError:
            continue
        if amt > 0 and ar > 0 and not g("shareDealingType") and not g("cdealType") and re.search("근린생활|판매", g("buildingUse")):
            out.append((g("umdNm"), g("buildingType"), int(g("floor")) if re.fullmatch(r"-?\d+", g("floor")) else None, amt, ar))
    return out, int(root.findtext(".//totalCount") or 0)


def call(key, sgg, ym):
    """→ (거래 목록 또는 None, 부른 수, 까닭)"""
    k, out, page, n, why = key if "%" in key else urllib.parse.quote(key, safe=""), [], 1, 0, ""
    for wait in (2, 0):
        try:
            while True:
                n += 1
                u = "%s?serviceKey=%s&LAWD_CD=%s&DEAL_YMD=%s&numOfRows=1000&pageNo=%d" % (deals.API, k, sgg, ym, page)
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ow.UA}), timeout=15) as r:
                    rows, total = parse(r.read())
                out += rows
                if page * 1000 >= total:
                    return out, n, ""
                page += 1
        except urllib.error.HTTPError as ex:
            why = "HTTP %s" % ex.code
            if ex.code in (401, 403, 429):
                return None, n, "멈춤 " + why
        except RuntimeError as ex:
            why = str(ex)
        except Exception as ex:  # 오류 글에 인증키가 섞이지 않게 종류만 남김
            why = type(ex).__name__
        time.sleep(wait)
    return None, n, why


def sggs():
    nc = living.db()
    L = [str(r[0]) for r in nc.execute("SELECT DISTINCT pnu/100000000000000 FROM shop WHERE pnu IS NOT NULL")]
    nc.close()
    o = {c: i for i, c in enumerate(near.SIDO)}
    return sorted(L, key=lambda s: (s not in FIRST, o.get(s[:2], 99), s))


def todo(con, areas, today):
    got = {(a, b): c for a, b, c in con.execute("SELECT sgg, ym, at FROM fl_got")}
    old, M = (today - dt.timedelta(days=AGAIN)).isoformat(), deals.months(today, YEARS * 12 + 1)
    return [(s, m) for s in areas for i, m in enumerate(M) if (s, m) not in got or (i < RECENT and got[s, m] <= old)]


def main():
    key = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
    if not key:
        return print("자료 키가 없어 층별 실거래를 안 받음")
    con, today, until = db(), dt.date.today(), time.time() + float(os.environ.get("FLOOR_BUDGET_S") or 120)
    day, areas = today.isoformat(), sggs()
    used = (con.execute("SELECT n FROM calls WHERE day=? AND svc='floors'", (day,)).fetchone() or [0])[0]
    left, n, bad, why = todo(con, areas, today), 0, 0, ""
    with cf.ThreadPoolExecutor(6) as pool:
        while left and bad < 3 and used < DAY_CALLS and time.time() < until:
            part, left, miss = left[:18], left[18:], []
            for (s, m), (rows, k, w) in zip(part, pool.map(lambda x: call(key, *x), part)):
                used += k
                if rows is None:
                    why, miss = w, miss + [(s, m)]
                    continue
                con.execute("DELETE FROM fl WHERE sgg=? AND ym=?", (s, m))
                con.executemany("INSERT INTO fl VALUES(?,?,?,?,?,?,?)", [(s, m) + r for r in rows])
                con.execute("INSERT OR REPLACE INTO fl_got VALUES(?,?,?)", (s, m, day))
                n += 1
            con.execute("INSERT OR REPLACE INTO calls VALUES(?,?,?)", (day, "floors", used))
            con.commit()
            left = miss + left  # 끊긴 달은 바로 다시. 한 묶음이 거의 다 끊기기를 세 번 이어 하면 그만둠
            bad = 99 if why.startswith("멈춤") else bad + 1 if len(miss) > len(part) * .8 else 0
            if miss:
                time.sleep(5)
    done = len(full(con, today))
    print("층별 실거래: 이번에 %d칸, 오늘 %d번 부름, 다섯 해를 다 받은 시·군·구 %d / %d, 거래 %d건 %s" % (n, used, done, len(areas), con.execute("SELECT COUNT(*) FROM fl").fetchone()[0], why), flush=True)
    con.close()


def full(con, today):
    """다섯 해를 모두 받은 시·군·구"""
    M = set(deals.months(today, YEARS * 12 + 1)[1:])  # 막 시작한 달은 없어도 됨
    got = {}
    for s, m in con.execute("SELECT sgg, ym FROM fl_got"):
        got.setdefault(s, set()).add(m)
    return {s for s, x in got.items() if len(M - x) == 0}


if __name__ == "__main__":
    main()
