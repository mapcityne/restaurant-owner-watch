# -*- coding: utf-8 -*-
"""
상권분석 창의 '상가 임대료'. 한국부동산원 부동산통계(R-ONE) '임대동향 지역별 임대료 소규모 상가'(천원/㎡, 분기)를 state/near.db의 rent 표에 둠.
조사 상권 이름에 그 동네가 들어 있으면(예: 상인동 → 상인/월배) 그 상권 값, 없으면 시·도 평균.
환경변수: REB_KEY(R-ONE 인증키). 없으면 이 칸만 빠짐
"""
import datetime as dt
import json
import os
import re
import urllib.parse
import urllib.request

import area
import near
import owner_watch as ow

API = "https://www.reb.or.kr/r-one/openapi/"
CHECK_DAYS = 7
PY = 3.305785
_TBL = re.compile(r"지역별 임대료\((\d{4})년(?:(\d)분기)?~\)_소규모 상가")  # 표본이 바뀔 때마다 새 표가 생겨서 이름으로 찾음
ONLY = {("서울", "신사"): "강남구"}  # 같은 이름의 동이 여러 구에 있는 곳


def _call(key, path, **q):
    """모든 쪽을 이어 받음. 오류 글에 인증키가 섞이지 않게 종류만 남김."""
    name, out, page = path[:-3], [], 1
    while True:
        u = API + path + "?" + urllib.parse.urlencode(dict(q, KEY=key, Type="json", pIndex=page, pSize=1000))
        for left in (2, 1, 0):  # 가끔 답 없이 끊김
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ow.UA}), timeout=40) as r:
                    d = json.loads(r.read().decode("utf-8"))
                break
            except Exception as ex:
                if not left:
                    raise RuntimeError(type(ex).__name__)
        if name not in d:
            raise RuntimeError("답 %s" % (d.get("RESULT") or {}).get("CODE"))
        total = next((h["list_total_count"] for x in d[name] for h in x.get("head", []) if "list_total_count" in h), 0)
        out += [r for x in d[name] for r in x.get("row", [])]
        if page * 1000 >= total:
            return out
        page += 1


def db():
    con = near.db()
    con.execute("CREATE TABLE IF NOT EXISTS rent(cls TEXT PRIMARY KEY, q TEXT, v REAL)")
    return con


def fetch():
    key = (os.environ.get("REB_KEY") or "").strip()
    if not key:
        return ""
    con, today = db(), dt.date.today()
    try:
        r = con.execute("SELECT v FROM meta WHERE k='rent_at'").fetchone()
        if r and r[0] > (today - dt.timedelta(days=CHECK_DAYS)).isoformat():
            return ""
        tb = [(m.group(1) + (m.group(2) or "0"), x["STATBL_ID"]) for x in _call(key, "SttsApiTbl.do") for m in [_TBL.search(x.get("STATBL_NM") or "")] if m]
        rows = _call(key, "SttsApiTblData.do", STATBL_ID=max(tb)[1], DTACYCLE_CD="QY") if tb else []
        rows = [x for x in rows if x.get("ITM_NM") == "임대료" and x.get("DTA_VAL")]
        if not rows:
            raise RuntimeError("빈 자료")
        q = max(x["WRTTIME_IDTFR_ID"] for x in rows)
        con.execute("DELETE FROM rent")
        con.executemany("INSERT OR REPLACE INTO rent VALUES(?,?,?)", [(x["CLS_FULLNM"], q, float(x["DTA_VAL"])) for x in rows if x["WRTTIME_IDTFR_ID"] == q])
        con.execute("INSERT OR REPLACE INTO meta VALUES('rent_at', ?)", (today.isoformat(),))
        con.commit()
        msg = "상가 임대료: %s년 %d분기 %d곳" % (q[:4], int(q[4:]), con.execute("SELECT COUNT(*) FROM rent").fetchone()[0])
    except Exception as ex:
        con.rollback()
        msg = "상가 임대료를 이번엔 못 받음: " + (str(ex) if isinstance(ex, RuntimeError) else type(ex).__name__)
    finally:
        con.close()
    ow.log(msg)
    return msg


def pick(names, region, dong):
    """조사 상권 중 이 동네 것. names: {시·도: [전체 이름]}, dong: '대구광역시 달서구 상인동' 꼴. → 전체 이름 또는 None"""
    top = next((t for t in names if region and region in t), None)
    if not top:
        return None
    d = dong.split()
    if len(d) > 2:
        umd, city = d[-1], re.sub(r"[시군구]$", "", d[1])
        stem = re.sub(r"\d+가$|[동읍면]$", "", re.sub(r"\d*동$", "동", umd))
        do = d[0].endswith("도")  # 도는 '강릉교동'처럼 시 이름이 앞에 붙음
        for full in names[top]:
            for part in re.split("[/,]", full.split(">")[-1]):
                if do:
                    if not part.startswith(city):
                        continue
                    part = part[len(city):]
                if (umd in part or (len(stem) > 1 and stem in part)) and ONLY.get((top, stem), d[1]) == d[1]:
                    return full
    return top


def table():
    """→ {전체 이름: (분기, 천원/㎡)}, {시·도: [조사 상권 전체 이름]}"""
    con = db()
    try:
        val = {c: (q, v) for c, q, v in con.execute("SELECT cls, q, v FROM rent")}
    finally:
        con.close()
    names = {c: [] for c in val if ">" not in c and c != "전국"}
    for c in sorted(val):
        t = c.split(">")[0]
        if ">" in c and t in names and not any(o.startswith(c + ">") for o in val):  # 서울>도심 같은 묶음은 뺌
            names[t].append(c)
    return val, names


def others(regions):
    """시·도마다 [[상권 이름, 평당 월 만원]…] 비싼 순. 첫 칸은 [시·도 평균]."""
    val, names = table()
    out, pw = {}, lambda c: round(val[c][1] * PY / 10, 1)
    for g in regions:
        top = next((t for t in names if g and g in t), None)
        if top and names[top]:
            out[g] = [["평균", pw(top)]] + sorted(([c.split(">")[-1], pw(c)] for c in names[top]), key=lambda x: -x[1])
    return out


def attach(buckets, rows):
    """주변 가게 자료의 가게마다 s2 = [평당 월 만원, 분기, 상권 이름]을 붙임."""
    val, names = table()
    by, n = {r.get("lcns_no"): r for r in rows}, 0
    for b in buckets:
        for lc, v in b.items():
            r = by.get(lc)
            full = v and r and pick(names, r.get("region") or "", area.dong_of(r.get("addr")))
            if full:
                q, x = val[full]
                v["s2"] = [round(x * PY / 10, 1), q, full.split(">")[-1], int(">" in full)]
                n += 1
    return n
