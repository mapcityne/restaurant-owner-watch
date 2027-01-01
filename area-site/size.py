# -*- coding: utf-8 -*-
"""
음식점 크기(시설총규모 ㎡)를 행정안전부 인허가 자료에서 받아 size_cache/size.db에 둠. export.py가 근처 가게 목록에 붙임.
 1) 전국을 한 파일로 주는 곳(file.localdata.go.kr, data.go.kr 15045016·15045017)을 먼저 써 봄
 2) 안 되면 조회서비스(15154916 일반음식점, 15154921 휴게음식점)를 시·군·구마다 나눠 받음. 하루 3,000번 한도라 며칠에 걸쳐 채움
환경변수: DATA_GO_KR_KEY, SIZE_BUDGET_S(이번에 쓸 시간)
"""
import concurrent.futures as cf
import csv
import datetime as dt
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import near  # noqa: E402
import owner_watch as ow  # noqa: E402

DB = os.path.join(HERE, "size_cache", "size.db")
SVC = ("general_restaurants", "rest_cafes")
AGAIN = 90            # 한 번 다 받은 시·군·구를 다시 받는 간격(날)
DAY_CALLS = 2300      # 하루에 자료마다 부르는 수(한도 3,000번, 다른 작업 몫을 남김)
WORKERS = 6
AREAS = tuple((
    "3410000 3420000 3430000 3440000 3450000 3460000 3470000 3480000 5141000 "  # 대구
    "3740000 3780000 3820000 3830000 3860000 3900000 3910000 3920000 3930000 3940000 3970000 3980000 3990000 4000000 "  # 경기
    "4010000 4020000 4030000 4040000 4050000 4060000 4070000 4080000 4090000 4140000 4160000 4170000 5530000 5540000 "
    "5590000 5600000 5700000 "
    "3000000 3010000 3020000 3030000 3040000 3050000 3060000 3070000 3080000 3090000 3100000 3110000 3120000 3130000 "  # 서울
    "3140000 3150000 3160000 3170000 3180000 3190000 3200000 3210000 3220000 3230000 3240000 "
    "5670000 5310000 5330000 5340000 5350000 5360000 5370000 5380000 5390000 5400000 5410000 5420000 5430000 5440000 "  # 경남
    "5450000 5460000 5470000 5480000 "
    "5780000 5785000 5790000 5795000 5800000 5805000 5810000 5815000 5820000 5825000 5830000 5835000 5840000 5845000 "  # 광주·전남
    "5850000 5855000 5860000 5865000 5870000 5875000 5880000 5885000 5890000 5895000 5900000 5905000 5910000 "
    "3250000 3260000 3270000 3280000 3290000 3300000 3310000 3320000 3330000 3340000 3350000 3360000 3370000 3380000 "  # 부산
    "3390000 3400000 "
    "5020000 5050000 5060000 5070000 5080000 5090000 5100000 5110000 5120000 5130000 5150000 5160000 5170000 5180000 "  # 경북
    "5190000 5200000 5210000 5220000 5230000 5240000 5250000 5260000 "
    "3491000 3501000 3510500 3520000 3530000 3540000 3550000 3561000 3565000 3570000 3580000 "  # 인천
    "4181000 4191000 4201000 4211000 4221000 4231000 4241000 4251000 4261000 4271000 4281000 4291000 4301000 4311000 "  # 강원
    "4321000 4331000 4341000 4351000 "
    "4641000 4671000 4681000 4691000 4701000 4711000 4721000 4731000 4741000 4751000 4761000 4771000 4781000 4791000 "  # 전북
    "4490000 4500000 4510000 4520000 4530000 4540000 4550000 4570000 4580000 4590000 4600000 4610000 4620000 5580000 "  # 충남
    "5680000 "
    "5710000 4390000 4400000 4420000 4430000 4440000 4450000 4460000 4470000 4480000 5570000 "  # 충북
    "6510000 6520000 "  # 제주
    "3640000 3650000 3660000 3670000 3680000 "  # 대전
    "3690000 3700000 3710000 3720000 3730000 "  # 울산
    "5690000 "  # 세종
).split())


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    con = sqlite3.connect(DB)
    con.executescript("""
      CREATE TABLE IF NOT EXISTS size(id TEXT PRIMARY KEY, rk INTEGER, lk INTEGER, name TEXT, m2 REAL) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS page(svc TEXT, area TEXT, page INTEGER, PRIMARY KEY(svc, area, page)) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS done(svc TEXT, area TEXT, at TEXT, total INTEGER, PRIMARY KEY(svc, area)) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS calls(day TEXT, svc TEXT, n INTEGER, PRIMARY KEY(day, svc)) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS bulk(svc TEXT PRIMARY KEY, at TEXT) WITHOUT ROWID;
    """)
    return con


def row(i, name, road, lot, m2):
    try:
        m2 = float(str(m2 or "").replace(",", ""))
    except ValueError:
        return None
    if not (i and name and 3 <= m2 <= 5000):  # 0이나 터무니없이 큰 값은 잘못 적힌 것
        return None
    return i, near.addr_key(road), near.addr_key(lot), name.strip(), round(m2, 1)


def bulk(con, svc):
    """전국 파일 하나. → 담은 수, 안 되면 0"""
    p = os.path.join(os.path.dirname(DB), svc + ".csv")
    t = time.time()
    r = subprocess.run(["curl", "-sS", "-m", "150", "--retry", "2", "--retry-all-errors", "-A", "Mozilla/5.0", "-o", p, "https://file.localdata.go.kr/file/%s/info" % svc], capture_output=True, text=True)
    n = os.path.getsize(p) if os.path.exists(p) else 0
    print("%s 전국 파일: %s, %dMB, %d초 %s" % (svc, r.returncode, n >> 20, time.time() - t, r.stderr.strip()[:120]))
    try:
        if r.returncode or n < 1 << 20:
            return 0
        with open(p, encoding="cp949", errors="replace", newline="") as f:
            rd = csv.DictReader(f)
            H = {re.sub(r"\s", "", h): h for h in rd.fieldnames or []}
            g = lambda *w: next((H[x] for x in w if x in H), None)
            c = [g("관리번호"), g("사업장명"), g("도로명주소", "도로명전체주소"), g("지번주소", "소재지전체주소"), g("시설총규모"), g("영업상태명", "영업상태구분코드", "영업상태코드")]
            print("칸:", ", ".join(H)[:400])
            if None in c:
                return 0
            out = [x for r in rd if (r[c[5]] or "").startswith(("영업", "01", "1")) for x in [row(r[c[0]], r[c[1]], r[c[2]], r[c[3]], r[c[4]])] if x]
        if len(out) < 50000:
            print("담을 것이 너무 적음:", len(out))
            return 0
        con.executemany("INSERT OR REPLACE INTO size VALUES(?,?,?,?,?)", out)
        con.execute("INSERT OR REPLACE INTO bulk VALUES(?,?)", (svc, dt.date.today().isoformat()))
        con.commit()
        return len(out)
    finally:
        if os.path.exists(p):
            os.remove(p)


class Stop(Exception):
    pass


def call(key, svc, area, page):
    u = "https://apis.data.go.kr/1741000/%s_v2/info_v2?serviceKey=%s&pageNo=%d&numOfRows=100&returnType=json&cond%%5BOPN_ATMY_GRP_CD%%3A%%3AEQ%%5D=%s&cond%%5BSALS_STTS_CD%%3A%%3AEQ%%5D=01" % (
        svc, key, page, area)
    why, n = "", 0
    for wait in (1, 3, 0):
        n += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ow.UA}), timeout=25) as r:
                d = json.loads(r.read().decode("utf-8")).get("response") or {}
            if str((d.get("header") or {}).get("resultCode")) in ("0", "00"):
                b = d.get("body") or {}
                it = b.get("items") or []
                it = it.get("item") or [] if isinstance(it, dict) else it
                return area, page, it if isinstance(it, list) else [it], int(b.get("totalCount") or 0), n
            why = "답 %s" % (d.get("header") or {}).get("resultCode")
        except urllib.error.HTTPError as ex:
            why = "HTTP %s" % ex.code
            if ex.code in (401, 403, 429):
                raise Stop(why)
        except Exception as ex:
            why = type(ex).__name__
        time.sleep(wait)
    return area, page, None, why, n


def api(con, key, svc, until):
    today = dt.date.today()
    day, old = today.isoformat(), (today - dt.timedelta(days=AGAIN)).isoformat()
    used = (con.execute("SELECT n FROM calls WHERE day=? AND svc=?", (day, svc)).fetchone() or [0])[0]
    fin = {a for a, at in con.execute("SELECT area, at FROM done WHERE svc=? AND at>?", (svc, old))}
    got, bad, why = 0, 0, ""

    def jobs():
        for a in AREAS:
            if a in fin:
                continue
            have = {p for p, in con.execute("SELECT page FROM page WHERE svc=? AND area=?", (svc, a))}
            if not have:
                yield a, 1
                have = {p for p, in con.execute("SELECT page FROM page WHERE svc=? AND area=?", (svc, a))}
            t = con.execute("SELECT total FROM done WHERE svc=? AND area=?", (svc, a)).fetchone()
            for p in range(1, -(-(t[0] if t else 0) // 100) + 1):
                if p not in have:
                    yield a, p
    J = jobs()
    with cf.ThreadPoolExecutor(WORKERS) as pool:
        run, first = set(), None
        while True:
            while len(run) < WORKERS and not first and used < DAY_CALLS and time.time() < until and bad < 12:
                x = next(J, None)
                if not x:
                    break
                f = pool.submit(call, key, svc, *x)
                run.add(f)
                if x[1] == 1:  # 첫 쪽에서 전체 수를 알아야 다음 쪽을 부를 수 있음
                    first = f
            if not run:
                break
            for f in cf.wait(run, return_when=cf.FIRST_COMPLETED)[0]:
                run.discard(f)
                first = None if f is first else first
                try:
                    a, p, L, n, k = f.result()
                except Stop as ex:
                    bad, why = 99, str(ex)
                    continue
                used += k
                if L is None:
                    bad, why = bad + 1, n
                    continue
                bad = 0
                out = [x for r in L for x in [row(r.get("MNG_NO"), r.get("BPLC_NM") or "", r.get("ROAD_NM_ADDR"), r.get("LOTNO_ADDR"), r.get("FCLT_TOTAL_SCL"))] if x]
                con.executemany("INSERT OR REPLACE INTO size VALUES(?,?,?,?,?)", out)
                con.execute("INSERT OR REPLACE INTO page VALUES(?,?,?)", (svc, a, p))
                con.execute("INSERT OR REPLACE INTO done VALUES(?,?,?,?)", (svc, a, "", n))
                got += len(out)
                if con.execute("SELECT COUNT(*) FROM page WHERE svc=? AND area=?", (svc, a)).fetchone()[0] >= max(1, -(-n // 100)):
                    con.execute("UPDATE done SET at=? WHERE svc=? AND area=?", (day, svc, a))
                    con.execute("DELETE FROM page WHERE svc=? AND area=?", (svc, a))
                con.execute("INSERT OR REPLACE INTO calls VALUES(?,?,?)", (day, svc, used))
                con.commit()
    left = len(AREAS) - con.execute("SELECT COUNT(*) FROM done WHERE svc=? AND at>?", (svc, old)).fetchone()[0]
    print("%s 조회: 이번에 %d곳, 오늘 %d번 부름, 남은 시·군·구 %d %s" % (svc, got, used, left, why))


def main():
    con = db()
    until = time.time() + int(os.environ.get("SIZE_BUDGET_S") or 240)
    week = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    key = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
    key = key if "%" in key else urllib.parse.quote(key, safe="")
    for i, svc in enumerate(SVC):
        r = con.execute("SELECT at FROM bulk WHERE svc=?", (svc,)).fetchone()
        if r and r[0] > week:
            continue
        if not bulk(con, svc) and key:
            api(con, key, svc, time.time() + (until - time.time()) / (len(SVC) - i))
    print("크기를 아는 가게 %d곳" % con.execute("SELECT COUNT(*) FROM size").fetchone()[0])
    con.close()


if __name__ == "__main__":
    main()
