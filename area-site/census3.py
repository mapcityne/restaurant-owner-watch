# -*- coding: utf-8 -*-
"""전수조사 세 번째: 동을 모르는 폐업의 까닭, 매출과 땅값, 월세 추정, 국우동의 업종별 위험"""
import numpy as np
from census import *  # noqa
from census2 import days
import deals

def main():
    G, O, Bd, road, nc = load(); con = ow.db(); say("읽음")
    codes = {str(c): k for c, k in nc.execute("SELECT code, k FROM ppl")}; bd = {s[3]: s[2] for s in O.values() if s[3] and s[2]}
    for s in G.values():
        if not s[2] and s[3]:
            v = Bd.get(s[3]); p = str(v[3]) if v and v[3] else ""; s[2] = codes.get(p[:10]) or codes.get(p[:8] + "00") or bd.get(s[3], "")
    short = lambda s: len(s[0]) == 8 and bool(s[1]) and 0 <= days(s[0], s[1]) < 92
    ev = {b for b, n in C(s[3] for s in G.values() if s[3] and s[0] >= "2016" and short(s)).items() if n >= 5}
    G = {k: s for k, s in G.items() if not (short(s) or s[3] in ev)}; O = {k: s for k, s in O.items() if s[3] not in ev}
    a, b, c_ = C(), C(), C()
    for s in G.values():
        if "2016" <= s[1] < "2027": a[s[1][:4]] += 1; b[s[1][:4]] += bool(s[2]); c_[s[1][:4]] += bool(s[3])
    say("행사를 뺀 해마다 폐업, 동을 아는 비율, 건물 주소를 읽은 비율", {y: [a[y], round(b[y] / a[y], 2), round(c_[y] / a[y], 2)] for y in sorted(a)})
    pat = C(); n = 0
    for ad, in con.execute("SELECT addr FROM closures"):
        n += 1; ad = ad or ""
        if not area.dong_of(ad): pat["괄호 없음" if "(" not in ad else "괄호 있는데 동 이름 없음", "도로명" if near.road_of(ad) else "지번" if near.addr_key(ad) else "번호 없음"] += 1
    say("최근 폐업 목록", n, "동을 못 읽은 주소 모양", pat.most_common(8)); pat = C(); n = 0
    for ad, in con.execute("SELECT addr FROM shop_hist"):
        n += 1; pat["동 앎" if area.dong_of(ad or "") else "괄호 없음" if "(" not in (ad or "") else "괄호에 동 없음"] += 1
    say("명부 주소", n, pat)
    # 길 이름(시군구+길)으로 동을 더 채울 수 있나
    R = J("rows.json"); P = J("people.json"); rows = {r[0]: r for r in R["rows"]}; sl = J("sale.json"); ld = DD(list)
    for won, la, lo in nc.execute("SELECT won, lat, lon FROM land_at"):
        if la: ld[near.cell(la, lo)].append((won, la, lo))
    def land(la, lo, r=700):
        w = [x for x, _ in near.around(ld, la, lo, r)]; return S.median(w) if len(w) >= 3 else None
    LD = {k: land(*r[11]) for k, r in rows.items()}
    # ── 서울 매출: 무엇이 잘 맞추나
    for cat in ex.KINDS:
        V = []
        for k, d in sl["d"].items():
            if k in rows and k in P and cat in d and d[cat][0] >= 10 and LD.get(k):
                h = P[k][0]; m = (h[11] + h[12] + h[13] + h[18] + h[19] + h[20]) / 6; n_ = (h[2] + h[3] + h[4]) / 3; V.append((math.log(d[cat][1]), math.log(m / n_), math.log(LD[k]), math.log(m / d[cat][0]), math.log(rows[k][1])))
        if len(V) < 40: continue
        A = np.array(V); y = A[:, 0]; x0 = y.mean()
        def loo(cols):
            X = np.c_[np.ones(len(A)), A[:, cols]]; H = X @ np.linalg.solve(X.T @ X, X.T); r = (y - H @ y) / (1 - np.diag(H)); return round(float(np.median(np.abs(np.exp(-r) - 1))), 3)
        cur = np.clip(A[:, 3] - A[:, 3].mean(), -math.log(2), math.log(2)) / math.log(2) * .2
        say("서울 매출", cat, len(V), "순위 상관 땅값", spear([(a[2], a[0]) for a in V])[0], "음식점 수", spear([(a[4], a[0]) for a in V])[0], "| 가운데 오차: 모두 평균으로", round(float(np.median(np.abs(np.exp(x0 - y) - 1))), 3), "지금 방법(사람÷가게 ±20%)", round(float(np.median(np.abs(np.exp(x0 + np.log1p(cur) - y) - 1))), 3), "모이는 정도", loo([1]), "땅값", loo([2]), "둘 다", loo([1, 2]), "땅값 기울기", round(float(np.polyfit(A[:, 2], y, 1)[0]), 3))
    # ── 월세: 조사 상권의 땅값 → 월세, 후보 동 모두에
    D = {}
    for i, r in enumerate(ex.REGS):
        for k, o in J("r/%d.json" % i)["dong"].items(): D[r + " " + k] = o
    g = DD(list)
    for k, r in rows.items():
        if r[5] and LD[k]: g[k.split()[0], D[k]["rent"]].append((r[6], LD[k]))
    X = [(k[0], v[0][0], S.median(x[1] for x in v)) for k, v in g.items()]; sl_, ic = np.polyfit([math.log(x[2]) for x in X], [math.log(x[1]) for x in X], 1)
    est = {k: math.exp(ic + sl_ * math.log(w)) for k, w in LD.items() if w}; say("월세 식", len(X), round(float(sl_), 3), round(float(ic), 3), "추정한 동", len(est), "퍼짐", qs(list(est.values())))
    e = [abs(math.exp(ic + sl_ * math.log(x[2])) / x[1] - 1) for x in X]; say("월세 오차", qs(e), "20% 안", round(sum(z < .2 for z in e) / len(e), 2), "30% 안", round(sum(z < .3 for z in e) / len(e), 2))
    for r in ex.REGS:
        v = [est[k] for k in est if k.startswith(r + " ") and not rows[k][5]]; m = [rows[k][6] for k in rows if k.startswith(r + " ") and not rows[k][5]]
        if v: say("월세 추정", r, "지금 쓰는 지역 평균", m[0], "땅값으로 추정", qs(v), len(v), "/", len(m))
    for k in ("대구 북구 국우동", "대구 북구 동천동", "대구 북구 태전동", "대구 중구 동성로2가", "대구 수성구 범어동", "대구 달서구 상인동", "경기 성남시 분당구 서현동", "대구 군위군 부계면"): say("월세 보기", k, k in rows and rows[k][5:7], LD.get(k), round(est.get(k, 0), 2))
    # 모든 동(후보 밖까지)에 땅값이 있나
    allx = {k: D[k]["xy"] for k in D if D[k].get("xy")}; ln = {m: sum(land(*xy, m) is not None for xy in allx.values()) for m in (700, 1000)}; say("땅값으로 월세를 추정할 수 있는 동", ln, "/", len(allx))
    # ── 자료 충분한 정도
    L = list(cohort(G, O, "2016", "2023")); y8 = rate(L, lambda s: s[2]); st = C(s[2] for s in O.values()); T = DD(C)
    for k in set(codes.values()):
        q = (st[k] >= 30) + (y8.get(k, (0, 0))[1] >= 30) + (k in est or bool(D.get(k, {}).get("xy") and land(*D[k]["xy"], 1000))); T[k.split()[0]]["충분" if q == 3 else "일부" if st[k] >= 10 else "적음" if st[k] >= 1 else "가게 없음"] += 1
    for r in ex.REGS: say("자료 정도", r, dict(T[r]))
    say("자료 정도 합", dict(sum(T.values(), C())))
    # ── 국우동: 행사를 빼고 다시
    d0 = "대구 북구 국우동"; W = lambda X_: [round(sum(x for _, x in X_) / max(1, len(X_)), 3), len(X_)]
    say("3년 안 폐업 16~23년", "국우동", W([t for t in L if t[0][2] == d0]), "북구", W([t for t in L if t[0][2].startswith("대구 북구 ")]), "대구", W([t for t in L if t[0][2].startswith("대구 ")]), "전국(동을 아는 곳)", W([t for t in L if t[0][2]]))
    for y in ("2016", "2018", "2020", "2022"): say("  연 해", y, "국우동", W([t for t in L if t[0][2] == d0 and y <= t[0][0][:4] <= str(int(y) + 1)]), "북구", W([t for t in L if t[0][2].startswith("대구 북구 ") and y <= t[0][0][:4] <= str(int(y) + 1)]))
    loc0 = rows[d0][11]; near2 = lambda s, m: s[3] in Bd and math.hypot((Bd[s[3]][0] - loc0[0]) * 110950, (Bd[s[3]][1] - loc0[1]) * 90000) < m
    Q = DD(list); Q2 = DD(list)
    for s, x in L:
        if near2(s, 3000): Q[kw(s[5]) or "모름"].append((s, x))
        if s[2].startswith("대구 "): Q2[kw(s[5]) or "모름"].append((s, x))
    say("국우동 둘레 3km 업종별 3년 안 폐업", {k: W(v) for k, v in Q.items()}); say("대구 업종별", {k: W(v) for k, v in Q2.items()})
    me = [s for s in O.values() if s[2] == d0]; yr = [int(s[0][:4]) for s in me]; say("국우동 영업", len(me), "10년+", sum(y <= 2016 for y in yr), "3년 안 됨", sum(y >= 2024 for y in yr), "20년+", sum(y <= 2006 for y in yr)); cl = C(s[1][:4] for s in G.values() if s[2] == d0 and s[1] >= "2016"); op = C(s[0][:4] for s in list(G.values()) + me if s[2] == d0 and s[0] >= "2016"); say("닫은", sorted(cl.items()), "연", sorted(op.items()))
    lf = [mon(s[0], s[1]) for s in G.values() if s[2] == d0 and len(s[0]) >= 6 and s[1] >= "2016"]; say("국우동 닫은 가게가 버틴 달", len(lf), qs(lf), "평균", round(S.mean(lf)))
    say("국우동 업종(명부 이름으로)", C(kw(s[5]) or "모름" for s in me).most_common())
    # 도남지구(새 동네)와 예전 국우동(옛 동네) 견주기: 경도 128.577 기준
    for nm, f in (("도남지구 쪽", lambda v: v[1] >= 128.577), ("구리로 쪽(북쪽)", lambda v: v[1] < 128.577 and v[0] >= 35.946), ("학남로 쪽(남쪽)", lambda v: v[1] < 128.577 and v[0] < 35.946)):
        z = [s for s in me if s[3] in Bd and f(Bd[s[3]])]; l = [(s, x) for s, x in L if s[2] == d0 and s[3] in Bd and f(Bd[s[3]])]; gg = [s for s in G.values() if s[2] == d0 and s[3] in Bd and f(Bd[s[3]]) and s[1] >= "2016"]; yy = sorted(int(s[0][:4]) for s in z); w = [x for x, _ in near.around(ld, *map(S.median, zip(*[Bd[s[3]][:2] for s in z])), 500)]
        say("구역", nm, "영업", len(z), "연 해 가운데", yy[len(yy) // 2], "10년+", sum(y <= 2016 for y in yy), "닫음16~", len(gg), "3년 안 폐업", W(l), "땅값", S.median(w) if w else None, len(w), "월세 추정", round(math.exp(ic + sl_ * math.log(S.median(w))), 2) if w else None, "업종", C(kw(s[5]) or "모름" for s in z).most_common(8), "길", C(road.get(s[3]) for s in z).most_common(5))
    for cat in ("카페", "치킨", "고기", "분식", "중식", "일식", "피자"):
        z = [s for s in O.values() if kw(s[5]) == cat]; say("둘레 같은 업종", cat, {m: sum(near2(s, m) for s in z) for m in (500, 1000, 2000)})
    # 견줄 기준: 전국 후보 동 한가운데 500m·1km 안 같은 업종 수(상가정보 업종)
    SH = DD(list)
    for f_ in glob.glob(os.path.join(HERE, "public", "data", "c", "*.json")):
        for s in json.load(open(f_, encoding="utf-8"))["s"]: SH[near.cell(s[1], s[2])].append((s[0], s[1], s[2]))
    names = {c: near.CATS.index(c) for c in ("한식", "고기구이", "중식", "일식", "분식", "치킨", "피자", "카페", "주점", "빵·디저트", "횟집·해산물", "국수·냉면")}
    kk = [k for k in rows if k.startswith("대구 ")]; cnt = {}
    for k in kk: cnt[k] = C(x for x, _ in near.around(SH, *rows[k][11], 1000))
    pp1 = {k: sum(r[2] for j, r in rows.items() if j.startswith("대구 ") and math.hypot((r[11][0] - rows[k][11][0]) * 110950, (r[11][1] - rows[k][11][1]) * 90000) <= 1000) for k in kk}
    for c, i in names.items():
        v = sorted(pp1[k] / max(1, cnt[k][i]) for k in kk); m0 = cnt[d0][i]; say("1km 안", c, "국우동", m0, "가게 한 곳에 주민", round(pp1[d0] / max(1, m0)), "대구 동네 가운데값", round(S.median(v)), "대구 동네 가운데 몇 번째로 여유(0~1)", round(sum(x <= pp1[d0] / max(1, m0) for x in v) / len(v), 2))
    say("1km 안 주민", pp1[d0], [k for k in kk if math.hypot((rows[k][11][0] - loc0[0]) * 110950, (rows[k][11][1] - loc0[1]) * 90000) <= 1000])
if __name__ == "__main__": main()
