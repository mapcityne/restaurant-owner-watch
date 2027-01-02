# -*- coding: utf-8 -*-
"""
월세와 상가 실거래가 견주기. export.py와 floors.py 뒤에 돌려 public/data를 고침.
 1) 한국부동산원이 월세를 조사하지 않은 동네의 월세를 둘레 표준지 땅값으로 추정해 rows.json에 넣음(r[6]), 추정이면 끝에 1을 붙임(r[12])
    조사한 상권의 땅값과 월세로 식을 맞추고, 조사한 땅값 범위를 크게 벗어나면 추정하지 않고 시·도 평균을 그대로 둠
 2) 동네마다 층별 실거래(다섯 해)를 r/*.json에 fl로 넣음: {"s": 첫 해, "f1"·"up"·"b": [평당 가운데 값, 건수], "m": [따로 둔 달, 건수], "y": 한 해 월세 ÷ 1층 값(%)}
"""
import collections
import datetime as dt
import json
import math
import os
import statistics as S
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import deals  # noqa: E402
import export as ex  # noqa: E402
import floors  # noqa: E402
import living  # noqa: E402
import near  # noqa: E402

DD = collections.defaultdict
RENT_MIN, MIN_N = 15, 3
BULK_N, BULK_X = 10, 5   # 한 동에서 한 달에 이만큼 넘게, 여느 달의 이만큼 배 넘게 팔리면 새 건물을 한꺼번에 나눠 판 것으로 보고 따로 둠
# 표준지 땅값은 광주·전남의 옛 시·군·구 번호, 상가정보는 2026년에 바뀐 번호를 씀
GJ = dict(zip(("29110 29140 29155 29170 29200 46110 46130 46150 46170 46230 46710 46720 46730 46770 46780 46790 46800 46810 46820 46830 "
               "46840 46860 46870 46880 46890 46900 46910").split(),
              ("12210 12240 12270 12300 12330 12110 12130 12150 12170 12190 12710 12720 12730 12740 12750 12760 12770 12780 12790 12800 "
               "12810 12820 12830 12840 12850 12860 12870").split()))


def rd(p):
    with open(os.path.join(ex.OUT, p), encoding="utf-8") as f:
        return json.load(f)


def land_gj(nc):
    """광주와 전남 표준지의 자리. 같은 법정동에서 지번이 가장 가까운 가게의 자리를 씀(land.py와 같은 방식)"""
    shops, out = DD(dict), []
    for pnu, la, lo in nc.execute("SELECT pnu, lat, lon FROM shop WHERE pnu IS NOT NULL"):
        p = str(pnu)
        if p[:2] == "12":
            shops[p[:10]][int(p[10:])] = (la, lo)
    for pnu, won in nc.execute("SELECT pnu, won FROM land"):
        p = str(pnu)
        if p[:5] in GJ:
            s, b = shops.get(GJ[p[:5]] + p[5:10]), int(p[10:])
            if s:
                out.append((won, *s[min(s, key=lambda x: (abs(x - b), x))]))
    return out


def fit(pairs):
    """[(땅값, 월세)] → (식, 하나씩 빼고 시험한 오차 가운데 값, (추정할 땅값 범위))"""
    X = [(math.log(a), math.log(b)) for a, b in pairs]

    def line(P):
        mx, my = S.mean(p[0] for p in P), S.mean(p[1] for p in P)
        b = sum((x - mx) * (y - my) for x, y in P) / sum((x - mx) ** 2 for x, _ in P)
        return my - b * mx, b
    e = []
    for i, (x, y) in enumerate(X):
        a, b = line(X[:i] + X[i + 1:])
        e.append(abs(math.exp(a + b * x - y) - 1))
    return line(X), round(S.median(e), 3), (math.exp(min(x for x, _ in X)) / 1.5, math.exp(max(x for x, _ in X)) * 1.5)


def floors_of(L, y0):
    """한 동의 거래 [(달, 종류, 층, 만원, ㎡)] → 층별 평당 가운데 값과 건수"""
    n = collections.Counter(x[0] for x in L)
    rest = lambda m: (len(L) - n[m]) / max(1, floors.YEARS * 12 - 1)
    big = [m for m in n if n[m] >= BULK_N and n[m] >= BULK_X * max(rest(m), .2)]
    g = {"f1": [], "up": [], "b": []}
    for ym, kind, flr, amt, ar in L:
        if ym in big:
            continue
        k = "b" if kind == "일반" else "f1" if flr == 1 else "up" if flr and flr > 1 else ""
        if k:
            g[k].append(amt / ar * deals.PY)
    o = {"s": y0, **{k: [round(S.median(v)), len(v)] for k, v in g.items() if v}}
    if big:
        m = max(big, key=lambda m: n[m])
        o["m"] = [m, n[m]]
    return o if len(o) > 1 else None


def main():
    nc, today, J = living.db(), dt.date.today(), rd("rows.json")
    LD = DD(list)
    for won, la, lo in list(nc.execute("SELECT won, lat, lon FROM land_at")) + land_gj(nc):
        if la:
            LD[near.cell(la, lo)].append((won, la, lo))

    def land(la, lo):
        for m in (700, 1000):
            w = [x for x, _ in near.around(LD, la, lo, m)]
            if len(w) >= 3:
                return S.median(w)
    g = DD(list)
    for r in J["rows"]:
        del r[12:]
        w = land(*r[11]) if r[5] else None
        if w:
            g[r[0].split()[0], r[5]].append((r[6], w))
    n_est = 0
    if len(g) >= RENT_MIN:
        (a, b), err, lim = fit([(S.median(x[1] for x in v), v[0][0]) for v in g.values()])
        for r in J["rows"]:
            w = None if r[5] else land(*r[11])
            if w and lim[0] <= w <= lim[1]:
                r[6] = round(math.exp(a + b * math.log(w)), 2)
                r.append(1)
                n_est += 1
        J["fit"] = [len(g), err]
    ex.say("월세를 땅값으로 추정", n_est, "/", len(J["rows"]), "식", J.get("fit"))

    # ── 층별 실거래
    con = floors.db()
    ok, y0, D = floors.full(con, today), today.year - floors.YEARS, DD(list)
    for sgg, ym, umd, kind, flr, amt, ar in con.execute("SELECT sgg, ym, umd, kind, flr, amt, area FROM fl"):
        if sgg in ok and umd and ym > "%d%02d" % (y0, today.month):
            D[sgg, umd.split()[0]].append((ym, kind, flr, amt, ar))
    con.close()
    rent = {r[0]: r[6] for r in J["rows"] if r[5] or len(r) > 12}
    base, n_fl, names = DD(list), 0, {}
    for i, reg in enumerate(ex.REGS):
        try:
            names[reg] = rd("r/%d.json" % i)
        except OSError:
            continue
    codes = living.bjd_of(nc, {reg + " " + k for reg, x in names.items() for k in x["dong"]})
    for reg, x in names.items():
        for k, o in x["dong"].items():
            c = codes.get(reg + " " + k)
            L = D.get((str(c[0])[:5], k.split()[-1])) if c else None
            v = L and floors_of(L, y0)
            o.pop("fl", None)
            if v:
                w = rent.get(reg + " " + k)
                if w and v.get("f1", [0, 0])[1] >= MIN_N:
                    v["y"] = round(w * 1200 / v["f1"][0], 1)
                    base[reg].append(v["y"])
                    base["전국"].append(v["y"])
                o["fl"] = v
                n_fl += 1
        ex.write("r/%d.json" % ex.REGS.index(reg), x)
    J["y1"] = {k: round(S.median(v), 1) for k, v in base.items() if len(v) >= 5}
    ex.write("rows.json", J)
    ex.say("층별 실거래가 있는 동", n_fl, "다 받은 시·군·구", len(ok), "한 해 월세 ÷ 1층 값", J["y1"])
    nc.close()


if __name__ == "__main__":
    main()
