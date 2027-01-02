# -*- coding: utf-8 -*-
"""
상권분석(창업용)의 자료를 만듦 → area-site/public/data/
  rows.json        전국 후보 동네의 숫자(첫 화면과 점수)
  r/<번호>.json    지역 하나의 동네 자료, 임대 상권, 학교(번호는 rows.json의 regs 차례)
  b/<번호>/00~ff.json  건물마다 음식점이 열고 닫은 날짜
  t/<번호>.json    동네마다 [문 닫은 해, 버틴 기간, 자주 바뀐 건물, 오래된 가게가 있는 건물]
  c/<칸>.json      음식 가게 [업종, 위도, 경도, 상호, 허가 연도, 크기(㎡), 동]
지금 사이트가 모아 둔 기록(state)을 읽기만 함. 대표자 이름, 사장이 바뀐 가게 이름, 가게별 처분은 넣지 않음.
임대료·공실률은 한국부동산원에서 새로 받음(REB_KEY).
"""
import collections
import datetime as dt
import functools
import json
import math
import os
import re
import shutil
import sqlite3
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import area  # noqa: E402
import deals  # noqa: E402
import living  # noqa: E402
import near  # noqa: E402
import owner_watch as ow  # noqa: E402
import past  # noqa: E402
import rent  # noqa: E402

OUT = os.path.join(HERE, "public", "data")
SIZE = os.path.join(HERE, "size_cache", "size.db")
KINDS = ("한식", "중식", "일식", "분식", "치킨", "피자", "카페")  # 화면에서 고르는 업종(app.js KS와 같은 순서)
ROW_MIN = 30  # 음식 가게가 이만큼은 있어야 후보 동네로 씀. 100곳이 안 되면 화면이 '숫자가 흔들린다'고 알림
CODE_REG = {c[:2]: r for r, c in ow.SIDO_CODE.items()}
REGS = [CODE_REG[c[:2]] for c in ow.COLLECT_ORDER]  # 보여 주는 지역 순서(사용자가 정한 순서)
CLAT, CLON = .04, .05  # 가게 위치를 나눠 담는 칸(4.4km쯤). app.js cellOf와 같게
GWANGJU = ("동구", "서구", "남구", "북구", "광산구")
DO = ("경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주")
T0 = time.time()


def say(*a):
    print("%4d초" % (time.time() - T0), *a, flush=True)


def write(name, v):
    p = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
    return os.path.getsize(p)


def day(d):
    return d.strftime("%Y%m%d")


def cell(lat, lon):
    return "%d_%d" % (math.floor(lat / CLAT + 1e-9), math.floor(lon / CLON + 1e-9))


key = functools.lru_cache(None)(living.dkey)
hx = lambda k: "%016x" % (k & (1 << 64) - 1)
reg = lambda k: k.split(" ", 1)[0]


def dong(addr):
    """주소 → '대구 중구 삼덕동' 꼴. 시·도 이름이 바뀐 곳도 같은 글이 됨."""
    return key(area.dong_of(addr))


def reb():
    """작은 상가의 1층 임대료(평당 만원)와 공실률, 임대료 지수. 못 받으면 있는 것만."""
    k_, out = (os.environ.get("REB_KEY") or "").strip(), {"area": {}, "idx": {}, "q": ""}
    if not k_:
        return out
    tb = [(x.get("STATBL_NM") or "", x["STATBL_ID"]) for x in rent._call(k_, "SttsApiTbl.do")]

    def rows(pat, itm):
        hit = sorted((m.group(1) + (m.group(2) or "0"), i) for n, i in tb for m in [re.search(pat, n)] if m)
        if not hit:
            say("표를 못 찾음:", pat)
            return []
        return [x for x in rent._call(k_, "SttsApiTblData.do", STATBL_ID=hit[-1][1], DTACYCLE_CD="QY")
                if x.get("ITM_NM") == itm and x.get("DTA_VAL") is not None]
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
        for x in rent._call(k_, "SttsApiTblData.do", STATBL_ID=ts[0], DTACYCLE_CD="QY"):
            if x.get("ITM_NM") == "지수" and x.get("DTA_VAL") is not None and x["WRTTIME_IDTFR_ID"] >= "202101":
                out["idx"].setdefault(x["CLS_FULLNM"], {})[x["WRTTIME_IDTFR_ID"]] = round(float(x["DTA_VAL"]), 1)
    return out


def rent_areas(A):
    """동 → 조사 상권 이름. 그 동네 상권이 없으면 시·도 평균."""
    tops = {a for a in A if ">" not in a and a != "전국"}
    names = {t: [] for t in tops}
    for a in sorted(A):
        if ">" in a and a.split(">")[0] in tops and not any(o.startswith(a + ">") for o in A):  # 서울>도심 같은 묶음은 뺌
            names[a.split(">")[0]].append(a)

    def pick(k):
        r, *w = k.split()
        t = ("광주" if w and w[0] in GWANGJU else "전남") if r == "광주·전남" else r
        if t not in tops:
            t = next((x for x in sorted(tops) if x[:2] in k.split()[0]), None)
        return t and rent.pick({t: names[t]}, t, " ".join([t + ("도" if t in DO else "시")] + w))
    return pick


def tops_of(B, lab, t):
    """지역 → {동('' 이면 지역 전체): [해마다 문 닫은 곳 수, 버틴 기간 다섯 칸, 평균 개월, 자주 바뀐 건물, 오래된 가게가 있는 건물]}.
    여러 가게가 든 큰 건물은 자리 하나의 이력으로 볼 수 없어 건물 목록에서 뺌."""
    yr, out = int(t[:4]), {}
    G = collections.defaultdict(lambda: [collections.Counter(), [0] * 5, [0, 0], [], []])
    for k, b in B.items():
        if b[6] not in REGS or not b[1]:
            continue
        n, L, got = REGS.index(b[6]), sorted(b[2].values(), key=lambda x: x[1]), []
        ms = [(int(z[:4]) - int(a[:4])) * 12 + int(z[4:6]) - int(a[4:6]) for a, z, _ in L]
        if k in lab and max(b[5], len(b[4])) <= 4 and 3 <= len(L) <= 15:
            got.append((3, (-len(L), sum(ms)), [lab[k], len(L), round(sum(ms) / len(ms)), L[-1][1][:6], len(b[4]), L[-1][2]]))
        if k in lab and b[4] and max(b[5], len(b[4])) <= 4 and min(b[4])[0] <= yr - 15:
            got.append((4, (min(b[4])[0], len(L)), [lab[k], min(b[4])[0], len(L), len(b[4]), min(b[4])[1]]))
        for d in ("", b[1].split(" ", 1)[-1]):
            g = G[n, d]
            for (a, z, _), m in zip(L, ms):
                if z >= "2016":
                    g[0][int(z[:4])] += 1
                g[1][sum(m >= x for x in (12, 36, 60, 120))] += 1
                g[2][0] += m
                g[2][1] += 1
            for i, s, x in got:
                g[i].append((s, x))
    for (n, d), g in G.items():
        top = lambda L: [x for _, x in sorted(L, key=lambda x: (x[0], x[1][0]))[:20 if not d else 10]]
        out.setdefault(n, {})[d] = [[g[0][y] for y in range(2016, yr + 1)], g[1], round(g[2][0] / g[2][1]) if g[2][1] else 0, top(g[3]), top(g[4])]
    return out


def main():
    now, today = dt.datetime.now(), dt.date.today()
    t, since = day(today), day(today - dt.timedelta(days=area.DAYS))
    shutil.rmtree(OUT, ignore_errors=True)
    con, nc, pc = ow.db(), living.db(), past.db()
    eats = lambda ind: (ind or "").strip() in past.KINDS
    try:
        with open(os.path.join(ow.DATA_DIR, "area_open.json"), encoding="utf-8") as f:
            op = json.load(f)
        opened = collections.Counter()
        for d, n in op["n"].items():
            opened[key(d)] += n
        want = {k: k for k in opened if reg(k) in REGS}
        codes = living.bjd_of(nc, set(want))
        by = {str(c): k for k, L in codes.items() for c in L}
        st = near._state(nc)
        gen, ready = st.get("ready", {}), area.ready_regions(con)
        say("동", len(want), "인구 자료가 있는 동", len(codes), "상가정보", gen, "명부가 덜 찬 지역", [r for r in REGS if r not in ready], "옛 폐업 기록", past.have())

        # ── 음식점(상가정보와 그 뒤 새로 연 곳)
        B, same, shops, cnt, xy = {}, {}, {}, collections.defaultdict(collections.Counter), collections.defaultdict(list)
        new = lambda: [None, "", {}, set(), [], 0, ""]  # 위치, 동, 문 닫은 가게, 사장 바뀐 날, 지금 가게 [허가 연도, 상호, 업종], 음식 가게 수, 지역
        off = {r[0] for r in nc.execute("SELECT DISTINCT id FROM off WHERE id IS NOT NULL")}
        inb = collections.defaultdict(list)  # 건물 → 그 안 가게 번호
        newest = {}
        for i, g, cat, rk, lk, lat, lon, pnu, sd, name in nc.execute("SELECT id, gen, cat, rk, lk, lat, lon, pnu, sido, name FROM shop"):
            if newest.get(i, -1) >= g:
                continue
            c = str(pnu)[:10] if pnu else ""
            d = by.get(c) or by.get(c[:8] + "00") or ""
            r = reg(d) if d else CODE_REG.get(str(sd)[:2], "")
            k = rk or lk
            if k:
                b = B.setdefault(k, new())
                b[0], b[1], b[6] = b[0] or (round(lat, 5), round(lon, 5)), b[1] or d, b[6] or r
                if lk:
                    same.setdefault(lk, k)
                b[5] += i not in off and i not in newest
                if i not in off:
                    inb[k].append(i)
            newest[i] = g
            if i not in off:
                shops[i] = [cat, round(lat, 5), round(lon, 5), name, 0, 0, d]
        for i, cat, prms, rk, lat, lon, name in nc.execute("SELECT id, cat, prms, rk, lat, lon, name FROM fresh WHERE g IS NOT NULL"):
            b = B.get(rk)
            if b and lat and i not in shops:
                shops[i] = [cat, round(lat, 5), round(lon, 5), name, int(area.digits(prms)[:4] or 0), 0, b[1]]
                b[5] += 1
        for s in shops.values():
            if s[6]:
                cnt[s[6]][near.CATS[s[0]]] += 1
                xy[s[6]].append((s[1], s[2]))
        say("음식 가게", len(shops), "건물", len(B), "새로 연 가게", sum(s[4] > 0 for s in shops.values()))

        lab = {}  # 건물 → 사람이 읽는 도로명 주소(시·도는 뺌)

        def label(k, ad):
            m = near._ROAD.match(" ".join((ad or "").split()))
            if m and k:
                lab.setdefault(same.get(k, k), " ".join(m.group(1).split()[1:]) + " " + m.group(2).replace(" ", ""))

        def at(k, d):
            """건물 칸. 상가정보에 없는 건물은 동을 아는 것만 새로 만듦."""
            k = same.get(k, k)
            if k and (k in B or d in want):
                b = B.setdefault(k, new())
                if d in want:
                    b[1], b[6] = b[1] or d, b[6] or reg(d)
                return b

        # ── 문 닫은 곳(음식점만)
        closed, extra, shut = collections.defaultdict(set), [], set()
        gone = [(lc, a, z, k, key(d) if d and d != "?" else "", nm) for lc, a, z, k, d, nm in pc.execute("SELECT lcns, prms, dt, bldg, dong, name FROM gone")]
        for c in con.execute("SELECT lcns_no, closed_dt, induty, addr, prms_dt, bssh_nm FROM closures WHERE closed_dt<=?", (t,)):
            if eats(c["induty"]):
                d, a = dong(c["addr"]), area.digits(c["prms_dt"])
                extra.append((c["lcns_no"], a, c["closed_dt"], d))
                gone.append((c["lcns_no"], a, c["closed_dt"], near.addr_key(c["addr"]), d, c["bssh_nm"]))
                label(gone[-1][3], c["addr"])
        for lc, a, z, k, d, nm in gone:
            if not z or z > t:
                continue
            shut.add(lc)
            if z >= since and d in want:
                closed[d].add(lc)
            b = at(k, d)
            if b and a and a <= z:
                b[2][lc] = [a, z, (nm or "").strip()]
        life = past.life(want, key, extra, t)
        say("폐업 기록", len(gone), "버틴 기간을 낸 동", sum(x[1] is not None for x in life.values()))

        # ── 지금 영업 신고된 곳(허가 연도를 가게에 붙임)
        last, pre = {}, collections.defaultdict(collections.Counter)
        for lc, ad, ind, seen, nm in con.execute("SELECT lcns_no, addr, induty, last_seen, bssh_nm FROM shop_hist"):
            if lc not in shut and eats(ind) and (lc not in last or seen >= last[lc][0]):
                last[lc] = (seen, ad, nm)
        hit, food = 0, collections.Counter()  # food: 동마다 영업 중인 음식점. area_open.json은 정육점, 건강식품점까지 센 수라 폐업 비율의 밑수로 쓰면 안 됨
        for lc, (_, ad, nm) in last.items():
            food[dong(ad)] += 1
            r = ow.region_of(ad)
            if not r:
                continue
            pre[r][ad.split(None, 1)[0]] += 1
            k = near.addr_key(ad)
            b = at(k, dong(ad))
            label(k, ad)
            if b and "1950" <= lc[:4] <= t[:4]:
                y = int(lc[:4])
                me = [y, (nm or "").strip(), -1]  # 허가받은 해, 상호, 업종(상가정보에서 찾으면)
                b[4].append(me)
                for i in inb.get(same.get(k, k), ()):
                    s = shops[i]
                    if near.same_name(nm, s[3]):
                        me[2] = s[0]
                    if y > s[4] and near.same_name(nm, s[3]):
                        hit += not s[4]
                        s[4] = y
        # ── 크기(size.py가 받아 둔 인허가 자료). 같은 건물·같은 상호에 붙임
        n_sz = 0
        if os.path.exists(SIZE):
            sc = sqlite3.connect(SIZE)
            for rk, lk, nm, m2 in sc.execute("SELECT rk, lk, name, m2 FROM size"):
                for i in inb.get(rk if rk in inb else same.get(lk, lk), ()):
                    s = shops[i]
                    if not s[5] and near.same_name(nm, s[3]):
                        s[5] = m2
                        n_sz += 1
                        break
            sc.close()
        say("크기를 붙인 가게", n_sz)
        chg, o_from = collections.defaultdict(set), max(since, area.OWNER_FROM)
        for lc, d_, ad in con.execute("SELECT DISTINCT lcns_no, chng_dt, addr FROM events WHERE chng_dt BETWEEN ? AND ?", (area.OWNER_FROM, t)):
            d = dong(ad)
            b = at(near.addr_key(ad), d)
            if b:
                b[3].add(d_)
            if d_ >= o_from:
                chg[d].add(lc)
        say("영업 신고", len(last), "허가 연도를 붙인 가게", hit)

        # ── 동네 자료
        ppl = living.people(want)
        start, sell = day(today - dt.timedelta(days=365)), collections.defaultdict(list)
        for sgg, ym, umd, dd, amt, ar in nc.execute("SELECT sgg, ym, umd, day, amt, area FROM deal"):
            if ar and "%s%02d" % (ym, dd or 1) >= start:
                p = amt / ar * deals.PY
                sell[sgg, umd].append(p)
                sell[sgg, ""].append(p)
        R = reb()
        A, pick = R["area"], rent_areas(R["area"])
        out, rows = {r: {} for r in REGS}, []
        mid = lambda L: round(statistics.median(L), 5)
        for k in sorted(want):
            if not xy.get(k):
                continue
            w, c = k.split(), codes.get(k, [])
            o = {"open": food[k], "closed": len(closed[k]), "chg": len(chg[k]), "xy": [mid([p[0] for p in xy[k]]), mid([p[1] for p in xy[k]])]}
            L = life.get(k)
            if L and L[1] is not None:
                o["life"] = L
            if k in ppl:
                o["ppl"] = ppl[k]
            a = pick(k)
            if a in A:
                o["rent"] = a
            sg = str(c[0])[:5] if c else ""
            for q in ((sg, w[-1]), (sg, "")):
                if sg and len(sell.get(q, ())) >= deals.MIN_N:
                    o["sell"] = [round(statistics.median(sell[q])), len(sell[q]), q[1] or " ".join(w[1:-1]) or w[0]]
                    break
            r, n = w[0], sum(cnt[k].values())
            out[r][k.split(" ", 1)[1]] = o
            # 후보 동네: [동, 음식 가게 수, 주민, 영업 중인 음식점, 석 달 동안 닫은 곳, 임대 상권('' 이면 시·도 평균), 1층 평당 월세, 공실률, 업종마다 가게 수, 사장 바뀐 곳, 가게가 든 칸, 한가운데 위치]
            if n >= ROW_MIN and max(cnt[k][x] for x in KINDS) >= 5 and "ppl" in o and o["open"] and r in ready and a in A:
                own, top = A[a], A.get(a.split(">")[0], {})
                full = ">" in a and "r" in own and "v" in own
                v = own if full else top
                if "r" in v and "v" in v:
                    cs = collections.Counter(cell(*p) for p in xy[k])
                    rows.append([k, n, sum(o["ppl"][1]), o["open"], o["closed"], a.split(">")[-1] if full else "", v["r"], v["v"],
                                 [cnt[k][x] for x in KINDS], o["chg"], sorted(x for x, m in cs.items() if m >= 3), [round(x, 3) for x in o["xy"]]])
        rows.sort(key=lambda r: (REGS.index(reg(r[0])), -r[1]))
        school = nc.execute("SELECT name, lat, lon FROM school").fetchall()
    finally:
        con.close()
        nc.close()
        pc.close()

    # ── 쓰기
    size = collections.Counter()
    for n, r in enumerate(REGS):
        D = out[r]
        if not D:
            continue
        box = [f(o["xy"][j] for o in D.values()) + s for j in (0, 1) for f, s in ((min, -.02), (max, .02))]
        tops = {o["rent"].split(">")[0] for o in D.values() if "rent" in o}
        mine = lambda a: a.split(">")[0] in tops
        size["동네"] += write("r/%d.json" % n, {
            "pre": [x for x, m in pre[r].most_common() if m > 20], "gu": sorted({k.rsplit(" ", 1)[0] for k in D if " " in k}, key=lambda x: (-len(x), x)), "dong": D,
            "area": {a: v for a, v in A.items() if mine(a)}, "idx": {a: v for a, v in R["idx"].items() if mine(a)},
            "school": [[x, round(a, 5), round(b, 5)] for x, a, b in school if box[0] < a < box[1] and box[2] < b < box[3]]})
    sh, n_b = collections.defaultdict(dict), 0
    for k, b in B.items():
        if b[6] in REGS:
            h = hx(k)
            sh[REGS.index(b[6]), h[:2]][h] = [*(b[0] or (0, 0)), b[1].split(" ", 1)[-1], sorted(b[2].values(), key=lambda x: (x[1], x[0])), sorted(b[3]), sorted(b[4]), b[5]]
            n_b += bool(b[2])
    for n, x in tops_of(B, lab, t).items():
        size["건물 순위"] += write("t/%d.json" % n, x)
    for a, k in same.items():  # 지번 주소로 찾아도 같은 건물로
        if a not in B and B[k][6] in REGS:
            sh[REGS.index(B[k][6]), hx(a)[:2]][hx(a)] = hx(k)
    for n, r in enumerate(REGS):
        if out[r]:
            for i in range(256):
                size["건물"] += write("b/%d/%02x.json" % (n, i), sh.get((n, "%02x" % i), {}))
    cells = {}
    for s in shops.values():
        c = cells.setdefault(cell(s[1], s[2]), {"d": {}, "s": []})
        c["s"].append(s[:6] + [c["d"].setdefault(s[6], len(c["d"]))])
    big = 0
    for c, v in cells.items():
        big = max(big, write("c/%s.json" % c, {"d": list(v["d"]), "s": v["s"]}))
        size["가게"] += big and os.path.getsize(os.path.join(OUT, "c/%s.json" % c))
    nat = A.get("전국") or {}
    size["첫 화면"] = write("rows.json", {
        "made": now.strftime("%Y-%m-%d %H:%M"), "open_at": op["at"], "since": since, "chg_from": o_from, "gen": max(gen.values(), default=""), "q": R["q"],
        "nat": nat, "regs": [[r, sum(reg(x[0]) == r for x in rows)] for r in REGS], "rows": rows})
    say("건물", len(B), "문 닫은 기록이 있는 건물", n_b, "가게 칸", len(cells), "가장 큰 칸 %dKB" % (big // 1024), "크기(KB)", {k: v // 1024 for k, v in size.items()}, "파일", sum(len(f) for _, _, f in os.walk(OUT)))
    for r in REGS:
        D = out[r]
        n = lambda k: sum(k in o for o in D.values())
        say(r, "동 %d, 인구 %d, 버틴 기간 %d, 임대 상권 %d, 매매가 %d, 후보 동네 %d" % (len(D), n("ppl"), n("life"), sum(">" in o.get("rent", "") for o in D.values()), n("sell"), sum(reg(x[0]) == r for x in rows)))
    if sum(reg(x[0]) == "대구" for x in rows) < 30 or not nat.get("r") or len(shops) < 10000:
        raise SystemExit("자료가 너무 적어 올리지 않음")


if __name__ == "__main__":
    main()
