# -*- coding: utf-8 -*-
"""
상권분석 창에 쓸 옛 폐업 기록(식품안전나라 I2819를 폐업일 조건으로). 우리 폐업 기록은 2026-12-16부터라 그 전 것을 한 번 받아 둠.
 1) 2026-09-01 이후(약 45쪽): '최근 3개월 문 닫은 곳'과, 주변 가게 동그라미에서 문 닫은 곳을 뺄 때
 2) 2016-01-01 이후(약 1,020쪽): '이 자리의 이력'에서 전에 있던 가게
폐업 가게 메뉴(closures 표)와 섞이지 않게 state/past.db에 따로 둠. 언제든 다시 받을 수 있어 기록 백업에는 안 들어감.
다 받은 뒤 새 폐업은 owner_watch.closures_once가 이어서 쌓음.
"""
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import time
import urllib.parse

import area  # noqa: E402  (서로 부르므로 이름만 가져오지 않음)
import near
import owner_watch as ow

STEPS = ("20260901", "20160101")
KINDS = ("일반음식점", "휴게음식점", "제과점영업")
PAGES_DAY, PAGES_NIGHT = 6, 40  # 정부 한도: 06~19시에는 자료마다 300번
BUDGET_S = 100


def pkey(addr):
    """층·호까지 같은 자리인지 견주는 숫자."""
    p = area.place_of(addr)
    return int.from_bytes(hashlib.sha256(p.encode()).digest()[:8], "big", signed=True) if p else None


def db():
    con = sqlite3.connect(os.path.join(ow.DATA_DIR, "past.db"))
    con.executescript("""
      CREATE TABLE IF NOT EXISTS gone(lcns TEXT PRIMARY KEY, name TEXT, place INTEGER, bldg INTEGER, dt TEXT, prms TEXT, dong TEXT) WITHOUT ROWID;
      CREATE INDEX IF NOT EXISTS gone_place ON gone(place);
      CREATE INDEX IF NOT EXISTS gone_recent ON gone(dt) WHERE dong<>'';
      CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
    """)
    return con


def state(con):
    r = con.execute("SELECT v FROM meta WHERE k='st'").fetchone()
    return json.loads(r[0]) if r else {"i": 0, "page": 1}


def save(con, rows):
    out = []
    for r in rows:
        d, lc = r.get("CLSBIZ_DT") or "", r.get("LCNS_NO")
        if lc and re.fullmatch(r"\d{8}", d) and (r.get("INDUTY_NM") or "").strip() in KINDS:
            a = r.get("LOCP_ADDR") or ""
            out.append((lc, r.get("BSSH_NM") or "", pkey(a), near.addr_key(a), d, area.digits(r.get("PRMS_DT")),
                        (area.dong_of(a) or "?") if d >= STEPS[0] else ""))
    con.executemany("INSERT OR REPLACE INTO gone VALUES(?,?,?,?,?,?,?)", out)
    return len(out)


def fetch(cfg, pages=None):
    key = (cfg.get("api_key") or "").strip()
    if not key:
        return ""
    con = db()
    try:
        st = state(con)
        if st["i"] >= len(STEPS):
            return ""
        t0, got, kept = time.time(), 0, 0
        for _ in range(pages or (PAGES_DAY if 6 <= dt.datetime.now().hour < 19 else PAGES_NIGHT)):
            if st["i"] >= len(STEPS) or time.time() - t0 > BUDGET_S:
                break
            p = st["page"]
            res = ow.http_get_json("%s/%s/I2819/json/%d/%d/CLSBIZ_DT=%s" % (
                ow.API_BASE, urllib.parse.quote(key), (p - 1) * 1000 + 1, p * 1000, STEPS[st["i"]]))
            data = res.get("I2819") or res
            code = (data.get("RESULT") or {}).get("CODE", "")
            if code not in ("INFO-000", "INFO-200"):
                raise RuntimeError("API 답 %s" % (code or "없음"))
            st.setdefault("t0", dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            if data.get("total_count"):
                st["total"] = int(data["total_count"])
            part = (data.get("row") or []) if code == "INFO-000" else []
            kept += save(con, part)
            got += len(part)
            st["page"] += 1
            if len(part) < 1000:
                st.update(i=st["i"] + 1, page=1, total=0)
                st.pop("t0")
            con.execute("INSERT OR REPLACE INTO meta VALUES('st', ?)", (json.dumps(st),))
            con.commit()
            time.sleep(0.3)
    except Exception as ex:
        con.rollback()
        ow.log("옛 폐업 기록을 이번엔 못 받음(다음 회차에 이어서):", type(ex).__name__, str(ex)[:60] if isinstance(ex, RuntimeError) else "")
        return ""
    finally:
        con.close()
    msg = "옛 폐업 기록: 이번 %d건 중 음식점 %d곳 쌓음(%s)" % (
        got, kept, "완료" if st["i"] >= len(STEPS) else "%s년부터, 다음 %d쪽" % (STEPS[st["i"]][:4], st["page"]))
    ow.log(msg)
    return msg


def have():
    """얼마나 받았나: 0=아직, 1=2026-09 이후, 2=2016년 이후까지."""
    if not os.path.exists(os.path.join(ow.DATA_DIR, "past.db")):
        return 0
    con = db()
    try:
        return state(con)["i"]
    finally:
        con.close()


def progress():
    """받는 중이면 {got, total, t0, from}, 아니면 None."""
    if not os.path.exists(os.path.join(ow.DATA_DIR, "past.db")):
        return None
    con = db()
    try:
        st = state(con)
    finally:
        con.close()
    if st["i"] >= len(STEPS) or not st.get("total"):
        return None
    return {"got": min((st["page"] - 1) * 1000, st["total"]), "total": st["total"], "t0": st.get("t0"), "from": STEPS[st["i"]]}


def recent(since):
    """since 이후 문 닫은 곳 [(인허가번호, 상호, 건물, 폐업일, 동)]."""
    if not have():
        return []
    con = db()
    try:
        return con.execute("SELECT lcns, name, bldg, dt, dong FROM gone WHERE dong<>'' AND dt>=?", (since,)).fetchall()
    finally:
        con.close()


def at_places(keys):
    """자리 → [(인허가번호, 상호, 허가일, 폐업일)]"""
    if not os.path.exists(os.path.join(ow.DATA_DIR, "past.db")):
        return {}
    con, out = db(), {}
    try:
        for k in keys:
            r = con.execute("SELECT lcns, name, prms, dt FROM gone WHERE place=?", (k,)).fetchall()
            if r:
                out[k] = r
        return out
    finally:
        con.close()
