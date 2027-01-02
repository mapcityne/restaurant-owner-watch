# -*- coding: utf-8 -*-
"""월세 추정과 매매가를 국토교통부 상업업무용 부동산 실거래가와 견줌(분석만, 올리지 않음)"""
import collections, datetime as dt, json, math, os, re, statistics as S, sys, time, urllib.parse, urllib.request, concurrent.futures as cf, xml.etree.ElementTree as ET
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import deals, export as ex, living, near, dongview as V, owner_watch as ow
DD, PY = collections.defaultdict, deals.PY
con, nc = ow.db(), living.db(); today = dt.date.today()
rows = {r[0]: r for r in V.rd("rows.json")["rows"]}
LD = DD(list)
for won, la, lo in nc.execute("SELECT won, lat, lon FROM land_at"):
    if la: LD[near.cell(la, lo)].append((won, la, lo))
for won, la, lo in V.land_gj(nc): LD[near.cell(la, lo)].append((won, la, lo))
def land(la, lo, steps=(700, 1000)):
    for m in steps:
        w = [x for x, _ in near.around(LD, la, lo, m)]
        if len(w) >= 3: return S.median(w)
D = {}
for i, r in enumerate(ex.REGS):
    for k, o in V.rd("r/%d.json" % i)["dong"].items(): D[r + " " + k] = o
code = {}
for c, k in nc.execute("SELECT code, k FROM ppl"): code[k] = str(c)[:5]
start = (today - dt.timedelta(days=365)).strftime("%Y%m%d"); P, G = DD(list), DD(list); allp = []
for sgg, ym, umd, d, amt, ar in nc.execute("SELECT sgg, ym, umd, day, amt, area FROM deal"):
    if ar and "%s%02d" % (ym, d or 1) >= start:
        p = amt / ar * PY; P[sgg, (umd.split() or [""])[0]].append(p); G[sgg].append(p); allp.append(p)
print("1년 실거래", len(allp), "평당 가운데", round(S.median(allp)), "동", len(P), "3건 넘는 동", sum(len(v) >= 3 for v in P.values()), "5건", sum(len(v) >= 5 for v in P.values()), "10건", sum(len(v) >= 10 for v in P.values()))
sale = {k: P.get((code.get(k, ""), k.split()[-1]), []) for k in D}
print("동네와 이어진 것", sum(bool(v) for v in sale.values()), "3건+", sum(len(v) >= 3 for v in sale.values()), "5건+", sum(len(v) >= 5 for v in sale.values()), "/", len(D))
def cor(X, Y):
    mx, my = S.mean(X), S.mean(Y); return sum((x - mx) * (y - my) for x, y in zip(X, Y)) / math.sqrt(sum((x - mx) ** 2 for x in X) * sum((y - my) ** 2 for y in Y))
def rank(X):
    o = sorted(range(len(X)), key=lambda i: X[i]); r = [0] * len(X)
    for n, i in enumerate(o): r[i] = n
    return r
L = {k: land(*o["xy"]) for k, o in D.items()}
for mn in (3, 5, 10, 20):
    K = [k for k in D if len(sale[k]) >= mn and L[k]]; X = [math.log(L[k]) for k in K]; Y = [math.log(S.median(sale[k])) for k in K]
    print("땅값과 실거래가", mn, "건 넘는 동", len(K), "관계", round(cor(X, Y), 3), "순위", round(cor(rank(X), rank(Y)), 3))
fit, n, err, lim = V.rent_fit(rows, land); rent = lambda w: math.exp(fit[0] + fit[1] * math.log(w))
print("월세 식", n, err, fit)
# 부동산원 월세와 실거래가(조사 상권 둘레 1km 동네들의 거래)
pos = [(k, *D[k]["xy"]) for k in D if sale[k]]
def near_sale(la, lo, m=1000):
    v = []
    for k, a, b in pos:
        if abs(a - la) < .012 and abs(b - lo) < .015 and math.hypot((a - la) * 110950, (b - lo) * 88900) <= m: v += sale[k]
    return v
g = DD(list)
for k, r in rows.items():
    if r[5]: g[k.split()[0], r[5]].append((r[6], *r[11], r[7]))
T = []
for a, v in g.items():
    la, lo = S.median(x[1] for x in v), S.median(x[2] for x in v); s, w = near_sale(la, lo), land(la, lo)
    if len(s) >= 5 and w: T.append((a, v[0][0], S.median(s), w, len(s), v[0][3]))
y = [math.log(t[1]) for t in T]; xs, xl = [math.log(t[2]) for t in T], [math.log(t[3]) for t in T]
print("조사 상권", len(T), "월세와 실거래가 관계", round(cor(xs, y), 3), "월세와 땅값 관계", round(cor(xl, y), 3))
def solve(A, b):
    n = len(A[0]); M = [[sum(r[i] * r[j] for r in A) for j in range(n)] + [sum(r[i] * q for r, q in zip(A, b))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda q: abs(M[q][i])); M[i], M[p] = M[p], M[i]
        for j in range(n):
            if j != i: f = M[j][i] / M[i][i]; M[j] = [u - f * w for u, w in zip(M[j], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]
def loo(F):
    e = []
    for i in range(len(y)):
        c = solve([f for j, f in enumerate(F) if j != i], [q for j, q in enumerate(y) if j != i]); e.append(abs(math.exp(sum(a * b for a, b in zip(c, F[i])) - y[i]) - 1))
    return round(S.median(e) * 100, 1), round(sum(x <= .3 for x in e) / len(e) * 100)
print("하나씩 빼고 시험한 오차(가운데%, 30% 안%) 땅값만", loo([[1, a] for a in xl]), "실거래가만", loo([[1, a] for a in xs]), "둘 다", loo([[1, a, b] for a, b in zip(xl, xs)]))
yl = [t[1] * 12 / t[2] * 100 for t in T]; q = lambda L, p: sorted(L)[int((len(L) - 1) * p)]
print("조사 월세 12달 ÷ 실거래가(%): 가운데", round(S.median(yl), 2), "아래 10%", round(q(yl, .1), 2), "위 10%", round(q(yl, .9), 2))
# 추정 월세를 실거래가로 검산
Yd = {k: rent(L[k]) * 12 / S.median(sale[k]) * 100 for k in D if len(sale[k]) >= 5 and L[k] and lim[0] <= L[k] <= lim[1]}; v = list(Yd.values())
print("추정 월세 12달 ÷ 실거래가(%)", len(v), "가운데", round(S.median(v), 2), "10%", round(q(v, .1), 2), "25%", round(q(v, .25), 2), "75%", round(q(v, .75), 2), "90%", round(q(v, .9), 2), "2~9% 안", round(sum(2 <= x <= 9 for x in v) / len(v) * 100))
for r in ex.REGS:
    w = [x for k, x in Yd.items() if k.split()[0] == r]; a = [p for k in D if k.split()[0] == r for p in sale[k]]
    if a: print(r, "거래", len(a), "평당", round(S.median(a)), "견준 동", len(w), "비율 가운데", w and round(S.median(w), 2), "3건 넘는 동", sum(len(sale[k]) >= 3 for k in D if k.split()[0] == r), "/", sum(k.split()[0] == r for k in D))
for k in D:
    if k.startswith("대구 북구 ") and sale[k]: print("북구", k.split()[-1], "1년", len(sale[k]), "평당", round(S.median(sale[k])), "땅값으로 추정한 월세", L[k] and round(rent(L[k]), 2), "비율", L[k] and round(rent(L[k]) * 1200 / S.median(sale[k]), 2))
# 북구 다섯 해: 층과 건물 종류까지
K = (os.environ.get("DATA_GO_KR_KEY") or "").strip(); K = K if "%" in K else urllib.parse.quote(K, safe="")
def raw(ym):
    for w in (1, 3, 6, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request("%s?serviceKey=%s&LAWD_CD=27230&DEAL_YMD=%s&numOfRows=1000&pageNo=1" % (deals.API, K, ym), headers={"User-Agent": ow.UA}), timeout=20) as r: root = ET.fromstring(r.read())
            return [{c.tag: (c.text or "").strip() for c in x} for x in root.iter("item")]
        except Exception as e: why = type(e).__name__
        time.sleep(w)
    print("못 받음", ym, why); return []
with cf.ThreadPoolExecutor(4) as p: R = [x for v in p.map(raw, deals.months(today, 61)) for x in v]
ok = [x for x in R if not x.get("shareDealingType") and not x.get("cdealType") and re.search("근린생활|판매", x.get("buildingUse", "")) and x.get("buildingAr") and x.get("dealAmount")]
for x in ok: x["p"] = int(x["dealAmount"].replace(",", "")) / float(x["buildingAr"]) * PY
print("북구 다섯 해", len(R), "쓸 것", len(ok), "칸", sorted(R[0]) if R else "")
fl = lambda x: x.get("floor", "")
def line(n, L): print(n, len(L), "평당 가운데", L and round(S.median(x["p"] for x in L)), "1층", sum(fl(x) == "1" for x in L), (lambda a: a and round(S.median(a)))([x["p"] for x in L if fl(x) == "1"]), "1층 아님(집합)", (lambda a: (len(a), a and round(S.median(a))))([x["p"] for x in L if x.get("buildingType") == "집합" and fl(x) != "1"]), "일반 건물", (lambda a: (len(a), a and round(S.median(a))))([x["p"] for x in L if x.get("buildingType") == "일반"]))
line("북구 전체", ok)
for yy in range(today.year - 5, today.year + 1): line("북구 %d년" % yy, [x for x in ok if x.get("dealYear") == str(yy)])
for u in "국우동 학정동 동천동 구암동 읍내동 관음동 태전동 서변동 동변동 연경동 산격동 침산동".split(): line(u, [x for x in ok if x.get("umdNm") == u])
for x in sorted((x for x in R if x.get("umdNm") in ("국우동", "학정동", "도남동")), key=lambda x: (x["dealYear"], int(x["dealMonth"]))): print("거래", x.get("umdNm"), x["dealYear"] + "." + x["dealMonth"], x.get("buildingType"), x.get("buildingUse"), "층", fl(x), "지은 해", x.get("buildYear"), "㎡", x.get("buildingAr"), "대지", x.get("plottageAr"), "만원", x.get("dealAmount"), "지분" if x.get("shareDealingType") else "", "취소" if x.get("cdealType") else "", round(x.get("p", 0)))
