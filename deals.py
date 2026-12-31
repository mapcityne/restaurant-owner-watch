# -*- coding: utf-8 -*-
"""
상권분석 창의 '상가 매매가'. 국토교통부 상업업무용 부동산 매매 실거래가(data.go.kr 15126463)를 시·군·구와 달마다 받아 state/near.db의 deal 표에 둠.
정부 자료가 일반 건물은 지번을 일부 가려서 주므로 길별로는 못 나누고 동(적으면 구) 단위로 가운데 값을 냄.
환경변수: DATA_GO_KR_KEY(상가정보와 같은 키)
"""
import concurrent.futures as cf
import datetime as dt
import os
import re
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import area
import near
import owner_watch as ow

API = "https://apis.data.go.kr/1613000/RTMSDataSvcNrgTrade/getRTMSDataSvcNrgTrade"
MONTHS = 12        # 최근 1년
AGAIN = 3          # 신고 기한이 있어 늦게 들어오므로 최근 석 달은 AGAIN_DAYS마다 다시 받음
AGAIN_DAYS = 7
BUDGET_S = 40
WORKERS = 4
RECENT = 7         # 최근 거래를 보여 주는 수
MIN_N = 3          # 동에 거래가 이보다 적으면 구 전체로 셈
PY = 3.305785      # 한 평(㎡)


def months(today, n):
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append("%d%02d" % (y, m))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out


def db():
    con = near.db()
    con.executescript("""
      CREATE TABLE IF NOT EXISTS deal(sgg TEXT, ym TEXT, umd TEXT, day INTEGER, amt INTEGER, area REAL);
      CREATE INDEX IF NOT EXISTS deal_sgg ON deal(sgg, ym);
      CREATE TABLE IF NOT EXISTS deal_got(sgg TEXT, ym TEXT, at TEXT, PRIMARY KEY(sgg, ym)) WITHOUT ROWID;
    """)
    return con


def parse(xml):
    """→ (담을 거래 목록, 전체 건수). 근린생활·판매시설만, 지분 거래와 취소된 거래는 뺌."""
    root = ET.fromstring(xml)
    code = root.findtext(".//resultCode") or root.findtext(".//returnReasonCode") or ""
    if code.strip("0"):
        raise RuntimeError("답 " + code)
    out = []
    for x in root.iter("item"):
        g = lambda k: (x.findtext(k) or "").strip()
        try:
            amt, ar, day = int(g("dealAmount").replace(",", "")), float(g("buildingAr")), int(g("dealDay") or 0)
        except ValueError:
            continue
        if amt > 0 and ar > 0 and not g("shareDealingType") and not g("cdealType") and re.search("근린생활|판매", g("buildingUse")):
            out.append((g("umdNm"), day, amt, ar))
    return out, int(root.findtext(".//totalCount") or 0)


def call(key, sgg, ym):
    k = key if "%" in key else urllib.parse.quote(key, safe="")
    why = ""
    for wait in (2, 0):  # GitHub 컴퓨터에 따라 접속이 안 될 때가 있어 오래 기다리지 않음
        try:
            out, page = [], 1
            while True:
                req = urllib.request.Request("%s?serviceKey=%s&LAWD_CD=%s&DEAL_YMD=%s&numOfRows=1000&pageNo=%d" % (API, k, sgg, ym, page), headers={"User-Agent": ow.UA})
                with urllib.request.urlopen(req, timeout=12) as r:
                    rows, total = parse(r.read())
                out += rows
                if page * 1000 >= total:
                    return out
                page += 1
        except urllib.error.HTTPError as ex:
            why = "HTTP %s" % ex.code
            if ex.code in (401, 403, 429):
                break
        except RuntimeError as ex:
            why = str(ex)
        except Exception as ex:  # 오류 글에 인증키가 섞이지 않게 종류만 남김
            why = type(ex).__name__
        time.sleep(wait)
    raise RuntimeError(why)


def todo(con, today):
    """받을 (시·군·구, 달) 목록. 자료 받는 지역 순서대로."""
    sgg = [str(r[0]) for r in con.execute("SELECT DISTINCT pnu/100000000000000 FROM shop WHERE pnu IS NOT NULL")]
    order = {c: i for i, c in enumerate(near.SIDO)}
    sgg.sort(key=lambda s: (order.get(s[:2], 99), s))
    got = {(a, b): c for a, b, c in con.execute("SELECT sgg, ym, at FROM deal_got")}
    old = (today - dt.timedelta(days=AGAIN_DAYS)).isoformat()
    M = months(today, MONTHS + 1)
    return [(s, m) for s in sgg for i, m in enumerate(M) if (s, m) not in got or (i < AGAIN and got[(s, m)] <= old)]


def fetch(budget=BUDGET_S):
    key = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
    if not key:
        return ""
    con, t0, n, today = db(), time.time(), 0, dt.date.today()
    try:
        left = todo(con, today)
        if not left:
            return ""
        with cf.ThreadPoolExecutor(WORKERS) as pool:
            while left and time.time() - t0 < budget:
                part, left = left[:WORKERS * 3], left[WORKERS * 3:]
                for (s, m), rows in zip(part, pool.map(lambda x: call(key, *x), part)):
                    con.execute("DELETE FROM deal WHERE sgg=? AND ym=?", (s, m))
                    con.executemany("INSERT INTO deal VALUES(?,?,?,?,?,?)", [(s, m) + r for r in rows])
                    con.execute("INSERT OR REPLACE INTO deal_got VALUES(?,?,?)", (s, m, today.isoformat()))
                    n += 1
                con.commit()
    except Exception as ex:
        con.rollback()
        ow.log("상가 매매가를 이번엔 다 못 받음(다음 회차에 이어서):", str(ex) if isinstance(ex, RuntimeError) else type(ex).__name__)
    finally:
        total = con.execute("SELECT COUNT(*) FROM deal").fetchone()[0]
        con.close()
    msg = "상가 매매가: 이번 %d칸(시·군·구×달), 거래 %s건 모음" % (n, format(total, ","))
    ow.log(msg)
    return msg


def attach(buckets, rows):
    """주변 가게 자료의 가게마다 s1 = [평당 만원, 거래 수, 센 곳 이름], dl = 최근 거래 [[날짜, 평, 만원]…]을 붙임. 1년 치를 다 받은 시·군·구만."""
    con, today = db(), dt.date.today()
    try:
        M = months(today, MONTHS + 1)
        have = {s for s, n in con.execute("SELECT sgg, COUNT(*) FROM deal_got WHERE ym>=? GROUP BY sgg", (M[-1],)) if n > MONTHS}
        start = (today.replace(year=today.year - 1) if (today.month, today.day) != (2, 29) else today - dt.timedelta(days=366)).strftime("%Y%m%d")
        by = {}
        for s, ym, umd, day, amt, ar in con.execute("SELECT sgg, ym, umd, day, amt, area FROM deal"):
            if s in have and ym + "%02d" % day >= start:
                p = amt / ar * PY
                x = (p, ym + "%02d" % day, ar, amt)
                by.setdefault((s, ""), []).append(x)
                by.setdefault((s, (umd.split() or [""])[0]), []).append(x)  # 읍·면은 '논공읍 본리리'처럼 와서 앞만
    finally:
        con.close()
    addr, n = {r.get("lcns_no"): r.get("addr") for r in rows}, 0
    for b in buckets:
        for lc, v in b.items():
            if not v or not v.get("sg"):
                continue
            s = str(v["sg"])
            d = area.dong_of(addr.get(lc)).split()
            for umd in ([d[-1]] if len(d) > 1 else []) + [""]:
                L = by.get((s, umd), [])
                if len(L) >= MIN_N:
                    v["s1"] = [round(statistics.median(x[0] for x in L)), len(L), umd or (d[-2] if len(d) > 2 else "시·군·구")]
                    v["dl"] = [[d8, round(a / PY, 1), m] for _, d8, a, m in sorted(L, key=lambda x: x[1], reverse=True)[:RECENT]]
                    n += 1
                    break
    return n
