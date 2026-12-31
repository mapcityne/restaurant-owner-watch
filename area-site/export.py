# -*- coding: utf-8 -*-
"""
가게자리(창업용 상권분석)의 동네별 숫자를 만듦 → area-site/public/data/daegu.json
지금 사이트가 모아 둔 기록(state)을 읽기만 함. 대표자 이름, 사장이 바뀐 가게 목록, 가게별 처분은 넣지 않고 동마다 센 수만 넣음.
임대료·공실률은 한국부동산원에서 새로 받음(REB_KEY).
"""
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

        off = [str(r[0]) for r in nc.execute("SELECT DISTINCT o.id FROM off o JOIN shop s ON s.id=o.id WHERE s.sido=?", (SIDO,))]
        la = [v["xy"][0] for v in out.values()]
        lo = [v["xy"][1] for v in out.values()]
        box = [min(la) - .02, max(la) + .02, min(lo) - .02, max(lo) + .02]
        school = [[n, round(a, 5), round(b, 5)] for n, a, b in nc.execute(
            "SELECT name, lat, lon FROM school WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?", box)]
    finally:
        con.close()
        nc.close()
    v = {"made": now.strftime("%Y-%m-%d %H:%M"), "open_at": op["at"], "since": since, "chg_from": o_from,
         "reb": R, "dong": out, "off": off, "school": school}
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, "daegu.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
    n = lambda k: sum(k in x for x in out.values())
    print("동 %d곳(버틴 기간 %d, 인구 %d, 임대료 %d, 매매가 %d), 문 닫아 뺄 가게 %d, 학교 %d, 임대료 상권 %d, 지수 %d, %dKB" % (
        len(out), n("life"), n("ppl"), n("rent"), n("sell"), len(off), len(school), len(R["area"]), len(R["idx"]), os.path.getsize(p) // 1024))
    if len(out) < 50:
        raise SystemExit("동이 너무 적어 올리지 않음")


if __name__ == "__main__":
    main()
