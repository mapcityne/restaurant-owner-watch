# -*- coding: utf-8 -*-
"""
식약처 폐업 기록에 주소가 빠진 가게의 주소를 행정안전부 인허가 자료(15154916 일반음식점, 15154921 휴게음식점)에서 받아
size_cache/size.db의 gone 표에 둠. dongview.py가 상호와 닫은 날로 맞춰 동네를 채움.
하루 부르는 수는 가게 크기(size.py)와 함께 세고, 시·군·구마다 나눠 며칠에 걸쳐 받음. 한 번 받은 곳은 AGAIN날 뒤에 그 사이 닫은 것만 다시 받음.
환경변수: DATA_GO_KR_KEY, FILL_BUDGET_S(이번에 쓸 시간), FILL_AREAS(몇 곳만 해 볼 때)
"""
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import size as Z  # 같은 저장소, 같은 시·군·구 차례
import near
import owner_watch as ow

SINCE = "2021-01-01"
AGAIN = 7
# size.AREAS의 지역 차례와 시·군·구 수. 시·군·구를 다 받은 지역만 채워, 같은 지역 안에서 견줄 때 한쪽만 높아 보이지 않게 함
REG_N = (("대구", 9), ("경기", 31), ("서울", 25), ("경남", 18), ("광주·전남", 27), ("부산", 16), ("경북", 22), ("인천", 11), ("강원", 18), ("전북", 14), ("충남", 15), ("충북", 11), ("제주", 2), ("대전", 5), ("울산", 5), ("세종", 1))


def db():
    con = Z.db()
    con.executescript("""
      CREATE TABLE IF NOT EXISTS gone(nm TEXT, dt TEXT, addr TEXT, lot TEXT, PRIMARY KEY(nm, dt, addr)) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS gdone(svc TEXT, area TEXT, at TEXT, PRIMARY KEY(svc, area)) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS gpage(svc TEXT, area TEXT, since TEXT, page INTEGER, total INTEGER, PRIMARY KEY(svc, area, since, page)) WITHOUT ROWID;
    """)
    return con


def call(key, svc, area, since, page):
    c = (("OPN_ATMY_GRP_CD", "EQ", area), ("SALS_STTS_CD", "EQ", "03"), ("CLSBIZ_YMD", "GTE", since))
    u = "https://apis.data.go.kr/1741000/%s_v2/info_v2?serviceKey=%s&pageNo=%d&numOfRows=100&returnType=json" % (svc, key, page)
    u += "".join("&cond%%5B%s%%3A%%3A%s%%5D=%s" % x for x in c)
    why, n = "", 0
    for wait in (1, 3, 0):
        n += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ow.UA}), timeout=40) as r:
                d = json.loads(r.read().decode("utf-8")).get("response") or {}
            if str((d.get("header") or {}).get("resultCode")) in ("0", "00"):
                b = d.get("body") or {}
                it = b.get("items") or []
                it = it.get("item") or [] if isinstance(it, dict) else it
                return area, since, page, it if isinstance(it, list) else [it], int(b.get("totalCount") or 0), n
            why = "답 %s" % (d.get("header") or {}).get("resultCode")
        except urllib.error.HTTPError as ex:
            why = "HTTP %s" % ex.code
            if ex.code in (401, 403, 429):
                raise Z.Stop(why)
        except Exception as ex:
            why = type(ex).__name__
        time.sleep(wait)
    return area, since, page, None, why, n


def row(r):
    d, nm = re.sub(r"\D", "", str(r.get("CLSBIZ_YMD") or "")), near.norm(r.get("BPLC_NM") or "")
    a, b = (r.get("ROAD_NM_ADDR") or "").strip(), (r.get("LOTNO_ADDR") or "").strip()
    return (nm, d, a or b, b) if nm and len(d) == 8 and (a or b) else None


def run(con, key, svc, until, areas):
    today = dt.date.today()
    day, old = today.isoformat(), (today - dt.timedelta(days=AGAIN)).isoformat()
    used = (con.execute("SELECT n FROM calls WHERE day=? AND svc=?", (day, svc)).fetchone() or [0])[0]
    fin = dict(con.execute("SELECT area, at FROM gdone WHERE svc=?", (svc,)))
    got, bad, why = 0, 0, ""
    with cf.ThreadPoolExecutor(Z.WORKERS) as pool:
        for a in areas:
            if fin.get(a, "") > old:
                continue
            # 전에 다 받은 곳은 그 열흘 앞부터 닫은 것만
            since = (dt.date.fromisoformat(fin[a]) - dt.timedelta(days=10)).isoformat() if a in fin else SINCE
            have = {p: t for p, t in con.execute("SELECT page, total FROM gpage WHERE svc=? AND area=? AND since=?", (svc, a, since))}
            todo = [1] if not have else [p for p in range(1, -(-max(have.values()) // 100) + 1) if p not in have]
            while todo and bad < 12 and used < Z.DAY_CALLS and time.time() < until:
                part, todo = todo[:Z.WORKERS * 2], todo[Z.WORKERS * 2:]
                part, todo = part[:Z.DAY_CALLS - used], part[Z.DAY_CALLS - used:] + todo
                first = part == [1] and not have
                for f in cf.as_completed([pool.submit(call, key, svc, a, since, p) for p in part]):
                    try:
                        _, _, p, L, n, k = f.result()
                    except Z.Stop as ex:
                        bad, why = 99, str(ex)
                        continue
                    used += k
                    if L is None:
                        bad, why = bad + 1, n
                        continue
                    bad = 0 if bad < 12 else bad
                    out = [x for x in map(row, L) if x]
                    con.executemany("INSERT OR REPLACE INTO gone VALUES(?,?,?,?)", out)
                    con.execute("INSERT OR REPLACE INTO gpage VALUES(?,?,?,?,?)", (svc, a, since, p, n))
                    have[p] = n
                    got += len(out)
                con.execute("INSERT OR REPLACE INTO calls VALUES(?,?,?)", (day, svc, used))
                con.commit()
                if first and have:
                    todo = list(range(2, -(-have[1] // 100) + 1))
            if have and len(have) >= max(1, -(-max(have.values()) // 100)):
                con.execute("INSERT OR REPLACE INTO gdone VALUES(?,?,?)", (svc, a, day))
                con.execute("DELETE FROM gpage WHERE svc=? AND area=?", (svc, a))
                con.commit()
            if bad >= 12 or used >= Z.DAY_CALLS or time.time() >= until:
                break
    left = len([a for a in areas if not con.execute("SELECT 1 FROM gdone WHERE svc=? AND area=?", (svc, a)).fetchone()])
    print("%s 폐업 주소: 이번에 %d곳, 오늘 %d번 부름, 한 번도 다 못 받은 시·군·구 %d %s" % (svc, got, used, left, why), flush=True)


def ready():
    """폐업 주소를 다 받은 지역 이름들"""
    if not os.path.exists(Z.DB):
        return set()
    con, out, i = db(), set(), 0
    fin = set(con.execute("SELECT svc, area FROM gdone"))
    con.close()
    for nm, n in REG_N:
        if all((svc, a) in fin for svc in Z.SVC for a in Z.AREAS[i:i + n]):
            out.add(nm)
        i += n
    return out


def table():
    """{(상호, 닫은 날): (도로명 주소, 지번 주소)}. 같은 날 같은 이름이 두 곳이면 어느 곳인지 모르니 뺌."""
    if not os.path.exists(Z.DB):
        return {}
    con, T, two = db(), {}, set()
    for nm, d, a, b in con.execute("SELECT nm, dt, addr, lot FROM gone"):
        if (nm, d) in T:
            two.add((nm, d))
        T[nm, d] = (a, b)
    con.close()
    for k in two:
        del T[k]
    return T


def main():
    con = db()
    key = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
    key = key if "%" in key else urllib.parse.quote(key, safe="")
    areas = (os.environ.get("FILL_AREAS") or "").split() or Z.AREAS
    until = time.time() + int(os.environ.get("FILL_BUDGET_S") or 200)
    if key:
        for i, svc in enumerate(Z.SVC):
            run(con, key, svc, time.time() + (until - time.time()) / (len(Z.SVC) - i), areas)
    print("주소를 받아 둔 폐업 %d곳" % con.execute("SELECT COUNT(*) FROM gone").fetchone()[0])
    con.close()


if __name__ == "__main__":
    main()
