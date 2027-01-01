# -*- coding: utf-8 -*-
"""
자리값(창업용 상권분석)의 자료를 만듦 → area-site/public/data/
  daegu.json  동네별 숫자, food.json  음식점 위치 [업종, 위도, 경도], b/00~ff.json  건물마다 음식점이 열고 닫은 날짜
지금 사이트가 모아 둔 기록(state)을 읽기만 함. 대표자 이름, 상호, 가게별 처분은 넣지 않음(건물 자료는 날짜와 수만).
임대료·공실률은 한국부동산원에서 새로 받음(REB_KEY).
"""
import collections
import datetime as dt
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import area  # noqa: E402
import deals  # noqa: E402
import living  # noqa: E402
import near  # noqa: E402
import owner_watch as ow  # noqa: E402
import past  # noqa: E402
import rent  # noqa: E402

REGION, SIDO, TOP = "대구", "27", "대구"
OUT = os.path.join(HERE, "public", "data")
KINDS = ("한식", "중식", "일식", "분식", "치킨", "피자", "카페")  # 화면에서 고르는 업종(app.js KS와 같은 순서)
ROW_MIN = 150  # 음식 가게가 이만큼은 있어야 후보 동네로 씀


def write(name, v):
    p = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
    return os.path.getsize(p) // 1024


def buildings(con, nc, by, want, off, today):
    """건물 번호(near.addr_key) → [위도, 경도, 동, [[연 날, 닫은 날]], [사장 바뀐 날], [지금 가게의 허가 연도], 음식 가게 수]와 음식점 위치 목록."""
    B, same, food, cnt = {}, {}, [], collections.defaultdict(collections.Counter)
    new = lambda: {"p": None, "d": "", "h": {}, "o": set(), "y": [], "n": 0}
    for i, cat, rk, lk, lat, lon, pnu in nc.execute("SELECT id, cat, rk, lk, lat, lon, pnu FROM shop WHERE sido=?", (SIDO,)):
        c = str(pnu)[:10] if pnu else ""
        d = by.get(c) or by.get(c[:8] + "00") or ""
        k = rk or lk
        if k:
            b = B.setdefault(k, new())
            b["p"], b["d"] = b["p"] or [round(lat, 5), round(lon, 5)], b["d"] or d
            if lk:
                same.setdefault(lk, k)
            b["n"] += i not in off
        if i not in off:
            food.append([cat, round(lat, 5), round(lon, 5)])
            if d:
                cnt[d][near.CATS[cat]] += 1

    def at(k, d):
        k = same.get(k, k)
        if k and (k in B or d in want):
            b = B.setdefault(k, new())
            b["d"] = b["d"] or (d if d in want else "")
            return b
    pc = past.db()
    try:
        gone = pc.execute("SELECT lcns, prms, dt, bldg, dong FROM gone WHERE bldg IS NOT NULL").fetchall()
    finally:
        pc.close()
    gone += [(c["lcns_no"], area.digits(c["prms_dt"]), c["closed_dt"], near.addr_key(c["addr"]), area.dong_of(c["addr"]))
             for c in con.execute("SELECT lcns_no, closed_dt, induty, addr, prms_dt FROM closures") if (c["induty"] or "").strip() in past.KINDS]
    shut = set()
    for lc, a, z, k, d in gone:
        if z and z <= today:
            shut.add(lc)
            b = at(k, d)
            if b and a and a <= z:
                b["h"][lc] = [a, z]
    last = {}
    for lc, ad, ind, seen in con.execute("SELECT lcns_no, addr, induty, last_seen FROM shop_hist"):
        if lc not in shut and ow.region_of(ad) == REGION and (ind or "").strip() in past.KINDS and (lc not in last or seen >= last[lc][0]):
            last[lc] = (seen, ad)
    for lc, (_, ad) in last.items():
        b = at(near.addr_key(ad), area.dong_of(ad))
        if b and "1950" <= lc[:4] <= today[:4]:
            b["y"].append(int(lc[:4]))
    for d_, ad in con.execute("SELECT DISTINCT chng_dt, addr FROM events WHERE chng_dt BETWEEN ? AND ?", (area.OWNER_FROM, today)):
        if ow.region_of(ad) == REGION:
            b = at(near.addr_key(ad), area.dong_of(ad))
            if b:
                b["o"].add(d_)
    name = lambda d: d.split(" ", 1)[-1]
    hx = lambda k: "%016x" % (k & (1 << 64) - 1)
    sh, n = collections.defaultdict(dict), 0
    for k, b in B.items():
        h = hx(k)
        sh[h[:2]][h] = (b["p"] or [0, 0]) + [name(b["d"]), sorted(b["h"].values(), key=lambda x: (x[1], x[0])), sorted(b["o"]), sorted(b["y"]), b["n"]]
        n += bool(b["h"])
    for a, k in same.items():  # 지번 주소로 찾아도 같은 건물로
        if a not in B:
            sh[hx(a)[:2]][hx(a)] = hx(k)
    kb = sum(write("b/%02x.json" % i, sh.get("%02x" % i, {})) for i in range(256))
    print("건물 %d곳(문 닫은 기록 %d, 위치 모름 %d), 지번 %d, 건물 자료 %dKB, 음식점 위치 %d, 영업 신고 %d" % (
        len(B), n, sum(not b["p"] for b in B.values()), len(same), kb, len(food), len(last)))
    return food, cnt


def day(d):
    return d.strftime("%Y%m%d")


def reb():
    """작은 상가의 1층 임대료(평당 만원)와 공실률, 임대료 지수. 못 받으면 있는 것만."""
    key, out = (os.environ.get("REB_KEY") or "").strip(), {"area": {}, "idx": {}, "q": ""}
    if not key:
        return out
    tb = [(x.get("STATBL_NM") or "", x["STATBL_ID"]) for x in rent._call(key, "SttsApiTbl.do")]

    def rows(pat, itm):
        hit = sorted((m.group(1) + (m.group(2) or "0"), i) for n, i in tb for m in [re.search(pat, n)] if m)
        if not hit:
            print("표를 못 찾음:", pat)
            return []
        return [x for x in rent._call(key, "SttsApiTblData.do", STATBL_ID=hit[-1][1], DTACYCLE_CD="QY")
                if x.get("ITM_NM") == itm and x.get("DTA_VAL") is not None and x["CLS_FULLNM"].split(">")[0] == TOP]
    span = r"\((\d{4})년(?:(\d)분기)?~\)_소규모 상가"
    for k, pat, itm in (("r", "지역별 임대료" + span, "임대료"), ("v", "지역별 공실률" + span, "공실률")):
        got = rows(pat, itm)
        if got:
            q = max(x["WRTTIME_IDTFR_ID"] for x in got)
            out["q"] = max(out["q"], q)
            for x in got:
                if x["WRTTIME_IDTFR_ID"] == q:
                    v = float(x["DTA_VAL"])
                    out["area"].setdefault(x["CLS_FULLNM"], {})[k] = round(v * rent.PY / 10, 2) if k == "r" else round(v, 1)
    ts = [i for n, i in tb if "임대가격지수(시계열)_소규모 상가" in n]
    if ts:
        for x in rent._call(key, "SttsApiTblData.do", STATBL_ID=ts[0], DTACYCLE_CD="QY"):
            if x.get("ITM_NM") == "지수" and x.get("DTA_VAL") is not None and x["CLS_FULLNM"].split(">")[0] == TOP and x["WRTTIME_IDTFR_ID"] >= "202101":
                out["idx"].setdefault(x["CLS_FULLNM"], {})[x["WRTTIME_IDTFR_ID"]] = round(float(x["DTA_VAL"]), 1)
    return out


def main():
    now, today = dt.datetime.now(), dt.date.today()
    t, since = day(today), day(today - dt.timedelta(days=area.DAYS))
    mine = lambda d: ow.region_of(d) == REGION
    con, nc = ow.db(), living.db()
    try:
        with open(os.path.join(ow.DATA_DIR, "area_open.json"), encoding="utf-8") as f:
            op = json.load(f)
        want = {d: living.dkey(d) for d in op["n"] if mine(d)}

        # 문 닫은 곳과 버틴 기간(음식점만)
        closed, extra = {}, []
        for c in con.execute("SELECT lcns_no, closed_dt, induty, addr, prms_dt FROM closures WHERE closed_dt<=?", (t,)):
            d = area.dong_of(c["addr"])
            if d in want and (c["induty"] or "").strip() in past.KINDS:
                extra.append((c["lcns_no"], area.digits(c["prms_dt"]), c["closed_dt"], d))
                if c["closed_dt"] >= since:
                    closed.setdefault(d, set()).add(c["lcns_no"])
        for lc, _, _, d, dg in past.recent(since):
            if d <= t and dg in want:
                closed.setdefault(dg, set()).add(lc)
        life = past.life(want, living.dkey, extra, t)

        # 사장이 바뀐 곳은 수만 셈
        changed, o_from = {}, max(since, area.OWNER_FROM)
        for lc, addr in con.execute("SELECT DISTINCT lcns_no, addr FROM events WHERE chng_dt BETWEEN ? AND ?", (o_from, t)):
            d = area.dong_of(addr)
            if d in want:
                changed.setdefault(d, set()).add(lc)

        ppl = living.people(want)
        codes = living.bjd_of(nc, set(want.values()))

        # 상가 매매가: 동에 1년 거래가 적으면 구 전체
        start, sell = "%s" % day(today - dt.timedelta(days=365)), {}
        for sgg, ym, umd, dd, amt, ar in nc.execute("SELECT sgg, ym, umd, day, amt, area FROM deal WHERE sgg LIKE ?", (SIDO + "%",)):
            if ar and "%s%02d" % (ym, dd or 1) >= start:
                p = amt / ar * deals.PY
                sell.setdefault((sgg, umd), []).append(p)
                sell.setdefault((sgg, ""), []).append(p)

        R = reb()
        names = {TOP: [c for c in R["area"] if c != TOP]}
        out = {}
        for d, k in want.items():
            cs = [str(c) for c in codes.get(k, [])]
            w = d.split()
            o = {"open": op["n"][d], "closed": len(closed.get(d, ())), "chg": len(changed.get(d, ()))}
            # 찾기에서 지도를 옮길 자리(동의 가운데)
            pt = [nc.execute("SELECT lat, lon FROM shop WHERE pnu BETWEEN ? AND ?", (int(c) * 10 ** 9, (int(c) + 1) * 10 ** 9 - 1)).fetchall() for c in cs]
            pt = [x for p in pt for x in p]
            if pt:
                o["xy"] = [round(statistics.median(x[0] for x in pt), 5), round(statistics.median(x[1] for x in pt), 5)]
            L = life.get(d)
            if L and L[1] is not None:
                o["life"] = L
            if d in ppl:
                o["ppl"] = ppl[d]
            a = rent.pick(names, REGION, d) if R["area"] else None
            if a in R["area"]:
                o["rent"] = a
            sg = cs[0][:5] if cs else ""
            for key in ((sg, w[-1]), (sg, "")):
                if len(sell.get(key, ())) >= deals.MIN_N:
                    o["sell"] = [round(statistics.median(sell[key])), len(sell[key]), key[1] or w[1]]
                    break
            if o.get("xy"):
                out[d] = o

        off = {r[0] for r in nc.execute("SELECT DISTINCT o.id FROM off o JOIN shop s ON s.id=o.id WHERE s.sido=?", (SIDO,))}
        gen = near._state(nc).get("ready", {}).get(SIDO, "")  # 상가정보 기준 달
        by = {str(c): d for d, k in want.items() for c in codes.get(k, [])}
        food, cnt = buildings(con, nc, by, want, off, t)
        la = [v["xy"][0] for v in out.values()]
        lo = [v["xy"][1] for v in out.values()]
        box = [min(la) - .02, max(la) + .02, min(lo) - .02, max(lo) + .02]
        school = [[n, round(a, 5), round(b, 5)] for n, a, b in nc.execute(
            "SELECT name, lat, lon FROM school WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?", box)]
    finally:
        con.close()
        nc.close()
    # 후보로 보여 줄 동네: [동, 음식 가게 수, 주민, 영업 중인 음식점, 석 달 동안 닫은 곳, 임대 상권, 1층 평당 월세(만원), 공실률, 업종마다 가게 수]
    avg, rows = R["area"].get(TOP, {}), []
    for d, c in cnt.items():
        o, n = out.get(d), sum(c.values())
        if o and n >= ROW_MIN and "ppl" in o and o["open"]:
            r = R["area"].get(o.get("rent"), {})
            full = "r" in r and "v" in r
            rows.append([d.split(" ", 1)[-1], n, sum(o["ppl"][1]), o["open"], o["closed"], o["rent"].split(">")[-1] if full else TOP,
                         (r if full else avg).get("r"), (r if full else avg).get("v"), [c[k] for k in KINDS]])
    rows.sort(key=lambda r: -r[1])
    v = {"made": now.strftime("%Y-%m-%d %H:%M"), "open_at": op["at"], "since": since, "chg_from": o_from, "gen": gen,
         "reb": R, "rows": rows, "dong": {d.split(" ", 1)[-1]: o for d, o in out.items()}, "school": school}
    kb = write("daegu.json", v), write("food.json", food)
    n = lambda k: sum(k in x for x in out.values())
    print("동 %d곳(버틴 기간 %d, 인구 %d, 임대료 %d, 매매가 %d), 후보 동네 %d, 학교 %d, 임대료 상권 %d, 지수 %d, %s KB, 상가정보 %s" % (
        len(out), n("life"), n("ppl"), n("rent"), n("sell"), len(rows), len(school), len(R["area"]), len(R["idx"]), kb, gen))
    if len(out) < 50 or len(rows) < 30 or not avg.get("r") or len(food) < 10000:
        raise SystemExit("자료가 너무 적어 올리지 않음")


if __name__ == "__main__":
    main()
