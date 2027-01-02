# -*- coding: utf-8 -*-
"""전수조사 두 번째: 며칠만 열고 닫은 행사 가게를 빼고, 동을 채우고, 점수를 앞 시기로 맞추고 뒤 시기로 시험함"""
import numpy as np
from census import *  # noqa
import census

def days(a, z):
    import datetime as dt
    try: return (dt.date(int(z[:4]), int(z[4:6]), int(z[6:8])) - dt.date(int(a[:4]), int(a[4:6]), int(a[6:8]))).days
    except ValueError: return -1

def auc(p, y):
    r = np.argsort(np.argsort(p)) + 1.0; n1 = y.sum(); n0 = len(y) - n1
    return round(float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)), 4)

def main():
    G, O, Bd, road, nc = load(); say("읽음")
    # ── 동 채우기
    codes = {}
    for c, k in nc.execute("SELECT code, k FROM ppl"): codes[str(c)] = k
    yk, yn = C(), C(); add = 0
    bd = {}
    for s in O.values():
        if s[3] and s[2]: bd[s[3]] = s[2]
    for s in G.values():
        y = s[1][:4]; yn[y] += 1
        if not s[2] and s[3]:
            v = Bd.get(s[3]); p = str(v[3]) if v and v[3] else ""
            s[2] = codes.get(p[:10]) or codes.get(p[:8] + "00") or bd.get(s[3], ""); add += bool(s[2])
        yk[y] += bool(s[2])
    say("동을 더 채운 곳", add, "해마다 동을 아는 비율", {y: round(yk[y] / yn[y], 2) for y in sorted(yn) if y >= "2016"})
    # ── 버틴 날수: 행사 가게 가려내기
    H = C(); byy = DD(C)
    for lc, s in G.items():
        if len(s[0]) == 8 and s[0] >= "2016":
            d = days(s[0], s[1]); b = bisect.bisect_right((3, 7, 14, 31, 62, 92, 183, 365), d); H[b] += 1; byy[s[0][:4]][b] += 1
    say("버틴 날(3,7,14,31,62,92,183,365일 아래, 그 위)", dict(sorted(H.items()))); say("해마다", {y: [v[i] for i in range(9)] for y, v in sorted(byy.items())})
    short = [s for s in G.values() if len(s[0]) == 8 and s[0] >= "2016" and 0 <= days(s[0], s[1]) < 92]
    say("석 달 안에 닫은 곳의 건물(많은 차례)", [(road.get(b, "?"), n) for b, n in C(s[3] for s in short if s[3]).most_common(15)]); say("석 달 안 이름", C(near.norm(s[5])[:4] for s in short).most_common(15))
    bsh = C(s[3] for s in short if s[3]); ev = {b for b, n in bsh.items() if n >= 5}  # 석 달 안에 닫은 가게가 다섯 곳 넘는 건물 = 행사장, 백화점, 휴게소
    evp = lambda s: len(s[0]) == 8 and bool(s[1]) and 0 <= days(s[0], s[1]) < 92 or s[3] in ev
    n0 = len(G); G2 = {k: s for k, s in G.items() if not evp(s)}; O2 = {k: s for k, s in O.items() if s[3] not in ev}
    say("행사 가게를 뺌: 닫은", n0, "→", len(G2), "영업", len(O), "→", len(O2), "행사 건물", len(ev))
    for y in range(2016, 2024):
        L = list(cohort(G2, O2, str(y), str(y))); say("연 해", y, len(L), "3년 안", round(sum(x for _, x in L) / len(L), 4), "1년 안", round(sum(x for _, x in cohort(G2, O2, str(y), str(y), 1)) / len(L), 4))
    # 지역별로 동을 아는 비율(인허가번호 앞 기관번호로 지역을 앎)
    org = DD(C)
    for lc, s in O2.items():
        if s[2]: org[lc[4:8]][s[2].split()[0]] += 1
    o2r = {k: v.most_common(1)[0][0] for k, v in org.items() if v.most_common(1)[0][1] / sum(v.values()) > .9}
    kn, al = C(), C()
    for lc, s in G2.items():
        r = o2r.get(lc[4:8])
        if r and s[1] >= "2016": al[r] += 1; kn[r] += bool(s[2])
    say("지역별 동을 아는 폐업 비율", {r: [round(kn[r] / al[r], 2), al[r]] for r in al})
    f3 = DD(lambda: [0, 0])
    for D_, c in ((G2, 1), (O2, 0)):
        for lc, s in D_.items():
            r = o2r.get(lc[4:8])
            if r and "2021" <= s[0][:4] <= "2023" and (not c or len(s[0]) >= 6): f3[r][1] += 1; f3[r][0] += bool(c and mon(s[0], s[1]) < 36)
    say("지역별 3년 안 폐업(동을 몰라도 모두 셈)", {r: [round(v[0] / v[1], 3), v[1]] for r, v in sorted(f3.items(), key=lambda t: t[1][0] / t[1][1])})
    # ── 주소가 빠진 폐업이 지역마다 다름: 신고받은 기관(인허가번호 5~8째)으로 나눠 확인
    con = ow.db(); shp = C()
    for ad, in con.execute("SELECT addr FROM closures"):
        if not area.dong_of(ad or ""): shp[re.sub(r"[0-9]+", "0", re.sub(r"[가-힣]+", "가", ad or ""))[:40]] += 1
    say("동을 못 읽은 주소 모양(글자를 가림)", shp.most_common(10))
    full = {}
    for r in ("closures", "gone"):
        pass
    oc, ok = DD(C), DD(C); odg = DD(C)
    for lc, s in O2.items():
        if s[2]: odg[lc[4:8]][s[2].rsplit(" ", 1)[0]] += 1
    for lc, s in G2.items():
        if "2018" <= s[1] < "2027" and len(s[0]) >= 6: p = "18~20" if s[1] < "2021" else "21~23" if s[1] < "2024" else "24~26"; oc[lc[4:8]][p] += 1; ok[lc[4:8]][p] += bool(s[2] and s[3])
    big = [o for o in oc if sum(oc[o].values()) >= 300]
    for p in ("18~20", "21~23", "24~26"):
        v = [ok[o][p] / max(1, oc[o][p]) for o in big if oc[o][p] >= 50]; say("기관마다 주소를 아는 폐업 비율", p, len(v), qs(v), "9할 넘는 기관", sum(x >= .9 for x in v), "1할 아래", sum(x < .1 for x in v))
    good = {o for o in big if all(ok[o][p] >= .9 * oc[o][p] for p in ("18~20", "21~23", "24~26"))}
    say("세 시기 모두 9할 넘는 기관", len(good), "지역", C((odg[o].most_common(1) or [("?", 0)])[0][0].split()[0] for o in good))
    fa = lambda X: [round(sum(x for _, x in X) / max(1, len(X)), 3), len(X)]
    def allc(os_, y0, y1):
        D1 = {k: s for k, s in G2.items() if k[4:8] in os_}; D2 = {k: s for k, s in O2.items() if k[4:8] in os_}; X = list(cohort(D1, D2, y0, y1)); return fa(X), fa([t for t in X if t[0][2]])
    for gu in ("대구 북구", "대구 중구", "대구 수성구", "대구 달서구", "대구 군위군", "대구 동구", "대구 서구", "대구 남구", "대구 달성군"):
        os_ = [o for o in odg if odg[o].most_common(1)[0][0] == gu and sum(odg[o].values()) >= 100]
        say("기관", gu, [(round(odg[o].most_common(1)[0][1] / sum(odg[o].values()), 2), sum(odg[o].values())) for o in os_], "주소 아는 비율", {p: [round(sum(ok[o][p] for o in os_) / max(1, sum(oc[o][p] for o in os_)), 2), sum(oc[o][p] for o in os_)] for p in ("18~20", "21~23", "24~26")}, "3년 안 폐업(모두 / 동을 아는 것만)", {y: allc(set(os_), y, str(int(y) + 2)) for y in ("2015", "2018", "2021")})
    yy = C(); yk2 = C()
    os_ = {o for o in odg if odg[o].most_common(1)[0][0] == "대구 북구"}
    for lc, s in G2.items():
        if lc[4:8] in os_ and s[1] >= "2016": yy[s[1][:4]] += 1; yk2[s[1][:4]] += bool(s[2])
    say("대구 북구 해마다 폐업과 동을 아는 수", {y: [yy[y], yk2[y]] for y in sorted(yy) if y < "2028"})
    wh = {k: s for k, s in G2.items()}; B4 = C()
    for lc, s in G2.items():
        if lc[4:8] in os_ and s[1] >= "2022": B4[s[1][:4], bool(s[3]), bool(s[2]), len(s[0]) >= 6] += 1
    say("대구 북구 (해, 건물, 동, 허가일)", sorted(B4.items()))
    # 동마다 3년 안 폐업이 믿을 만한 시기(2015~2018년에 연 가게): 대구 북구 동별
    G2 = {k: s for k, s in G2.items() if k[4:8] in good}; O2 = {k: s for k, s in O2.items() if k[4:8] in good}
    X = list(cohort(G2, O2, "2021", "2023")); say("믿을 만한 기관만: 닫은", len(G2), "영업", len(O2), "21~23년에 연 가게", fa(X), "그중 동을 아는 것", fa([t for t in X if t[0][2]]))
    # ── 이어지는지 다시
    loc = lambda s: Bd.get(s[3]); kr = lambda s: s[2] and s[3] in road and (s[2], road[s[3]])
    def gr(m): return lambda s: loc(s) and s[2] and (int(loc(s)[0] * 110950 / m), int(loc(s)[1] * 90000 / m))
    A, B2 = list(cohort(G2, O2, "2016", "2019")), list(cohort(G2, O2, "2020", "2023"))
    da, db_ = rate(A, lambda s: s[2]), rate(B2, lambda s: s[2])
    for nm, k in (("동", lambda s: s[2]), ("길", kr), ("500m", gr(500)), ("250m", gr(250))):
        a, b = rate(A, k, 20), rate(B2, k, 20); z = {}
        for s, _ in A + B2:
            if k(s): z[k(s)] = s[2]
        say("행사 뺀 뒤 이어지나", nm, spear([(a[x][0], b[x][0]) for x in a if x in b]), "동 값을 뺀 차이", spear([(a[x][0] - da[z[x]][0], b[x][0] - db_[z[x]][0]) for x in a if x in b and z.get(x) in da and z[x] in db_]), "다섯 칸", [q[:2] for q in fifth([(a[x][0], b[x][0], b[x][1]) for x in a if x in b])])
    # ── 점수: 2018~20년에 연 가게로 맞추고 2021~23년에 연 가게로 시험
    nmz = lambda n: (near.norm(re.sub(r"\S+점$", "", n or "")) or near.norm(n))[:6]
    hist = DD(list)
    for s in G2.values():
        if s[4] and len(s[0]) >= 6: hist[s[4]].append((s[1], mon(s[0], s[1])))
    KN = [k for k, _ in KW]
    def feats(y0, y1):
        pre = str(int(y0) - 1); L = [(s, x) for s, x in cohort(G2, O2, y0, y1) if s[2] and loc(s)]; random.shuffle(L); L = L[:130000]
        # y0 바로 앞 해까지의 기록만 씀
        st, cl, rs, rc, cs, cc, gs, gc = (C() for _ in range(8)); P = DD(list); PA = DD(list); brand = C(); lo = str(int(y0) - 3)
        for s in list(G2.values()) + list(O2.values()):
            a, z = s[0], s[1] or "9999"
            if not a: continue
            if a[:4] <= pre and z[:4] >= lo:
                c = lo <= z[:4] <= pre; k, g = s[2], kr(s)
                if k: st[k] += 1; cl[k] += c; gs[k.rsplit(" ", 1)[0]] += 1; gc[k.rsplit(" ", 1)[0]] += c
                if g: rs[g] += 1; rc[g] += c
            if a[:4] <= pre and z[:4] > pre:
                brand[nmz(s[5])] += 1; v = loc(s)
                if v:
                    PA[near.cell(v[0], v[1])].append((1, v[0], v[1])); q = kw(s[5])
                    if q: P[q, near.cell(v[0], v[1])].append((1, v[0], v[1]))
        out, Y, K = [], [], []
        g0 = sum(gc.values()) / max(1, sum(gs.values()))
        class V(dict): pass
        for s, x in L:
            v = loc(s); q = kw(s[5]); gu = s[2].rsplit(" ", 1)[0]; rg = gc[gu] / gs[gu] if gs[gu] else g0
            rd = (cl[s[2]] + 30 * rg) / (st[s[2]] + 30); g = kr(s); rr = (rc[g] + 20 * rd) / (rs[g] + 20) if g else rd
            lim = s[0][:4] + (s[0][4:] if len(s[0]) == 8 else "1231"); pv = [m for z, m in hist.get(s[4], ()) if z <= lim and z[:4] >= str(int(s[0][:4]) - 5)]
            al_ = len(near.around(PA, v[0], v[1], 300)) if len(out) < 130000 else 0
            sm = len(near.around({c: P.get((q, c), ()) for c in [near.cell(v[0], v[1]) + y + w for y in (-100000, 0, 100000) for w in (-1, 0, 1)]}, v[0], v[1], 500)) if q else 0
            b = brand[nmz(s[5])]
            out.append([rg, rd, rr, math.log1p(al_), math.log1p(sm) if q else 0, float(not q), float(b >= 30), float(len(pv)), float(bool(pv) and pv[-1] < 24), float(bool(pv) and pv[-1] >= 120)] + [float(q == n) for n in KN]); Y.append(x); K.append((s[2], q, g))
        return np.array(out), np.array(Y, float), K
    X1, Y1, _ = feats("2018", "2020"); say("맞출 자료", X1.shape, Y1.mean()); X2, Y2, K2 = feats("2021", "2023"); say("시험할 자료", X2.shape, Y2.mean())
    names = ["구 3년 폐업", "동 3년 폐업", "길 3년 폐업", "300m 음식점(log)", "500m 같은 업종(log)", "업종 모름", "체인 30곳+", "앞 5년 폐업 수", "앞 가게 2년 못 버팀", "앞 가게 10년+"] + KN
    mu, sd = X1.mean(0), X1.std(0) + 1e-9; Z1, Z2 = (X1 - mu) / sd, (X2 - mu) / sd
    def fit(cols):
        Q = np.c_[np.ones(len(Z1)), Z1[:, cols]]; w = np.zeros(Q.shape[1])
        for _ in range(25):
            p = 1 / (1 + np.exp(-Q @ w)); W = p * (1 - p); w += np.linalg.solve((Q.T * W) @ Q + 1e-3 * np.eye(len(w)), Q.T @ (Y1 - p))
        p = np.c_[np.ones(len(Z2)), Z2[:, cols]] @ w; return w, p
    def show(nm, cols):
        w, p = fit(cols); o = np.argsort(p); q = [round(float(Y2[i].mean()), 4) for i in np.array_split(o, 5)]
        say("맞추는 힘", nm, "AUC", auc(p, Y2), "다섯 칸(위험 낮은 차례) 실제 3년 안 폐업", q); return w, p
    for i, n in enumerate(names[:10]): say("하나만", n, auc(X2[:, i], Y2))
    show("구", [0]); show("구+동", [0, 1]); show("구+동+길", [0, 1, 2]); show("자리(둘레·이력)", [3, 4, 5, 7, 8, 9]); show("업종·체인", [5, 6] + list(range(10, len(names)))); w, p = show("모두", list(range(len(names))))
    say("무게(표준화)", {n: round(float(a), 3) for n, a in zip(["기본"] + names, w)})
    # 같은 구·같은 업종 안에서도 둘레 같은 업종 수가 차이를 내나(지역 차이 지우기)
    for cat in ("카페", "치킨", "분식", "고기", "중식", "일식"):
        J1 = [i for i, k in enumerate(K2) if k[1] == cat]; byg = DD(list)
        for i in J1: byg[K2[i][0].rsplit(" ", 1)[0]].append(i)
        lo, hi = [0, 0], [0, 0]
        for v in byg.values():
            if len(v) < 12: continue
            v.sort(key=lambda i: X2[i, 4]); t = len(v) // 3
            for u, W in ((v[:t], lo), (v[-t:], hi)): W[0] += sum(Y2[i] for i in u); W[1] += len(u)
        say("같은 구 안에서", cat, "둘레 같은 업종 적은 3분의 1", [round(lo[0] / max(1, lo[1]), 4), lo[1]], "많은 3분의 1", [round(hi[0] / max(1, hi[1]), 4), hi[1]])
    for f, n in ((6, "체인"), (8, "앞 가게 2년 못 버팀"), (9, "앞 가게 10년+")):
        m = X2[:, f] == 1; say("차이", n, [round(float(Y2[m].mean()), 4), int(m.sum())], "나머지", [round(float(Y2[~m].mean()), 4), int((~m).sum())])
    for c in ("카페", "치킨", "피자", "분식", "고기", "중식", "일식"):
        m = np.array([k[1] == c for k in K2]); h = X2[:, 6] == 1; say("체인", c, [round(float(Y2[m & h].mean()), 3), int((m & h).sum())], "혼자", [round(float(Y2[m & ~h].mean()), 3), int((m & ~h).sum())])
    # 업종별 3년 안 폐업(행사 뺀 것), 전국·대구
    L = list(cohort(G2, O2, "2021", "2023")); W = lambda X: [round(sum(x for _, x in X) / max(1, len(X)), 3), len(X)]
    T = DD(list)
    for s, x in L: T[kw(s[5]) or "모름"].append((s, x))
    say("업종 전국", {k: W(v) for k, v in T.items()}); say("전국 모두", W(L))
    # ── 지금 사이트 점수의 동네 부분(손님 25 + 경쟁 15 + 폐업 7)이 3년 안 폐업과 맞나
    R = J("rows.json"); P = J("people.json"); rows = {r[0]: r for r in R["rows"]}; y3 = rate(L, lambda s: s[2], 30); dn = []
    MC = sum(r[4] for r in R["rows"]) / sum(r[3] + r[4] for r in R["rows"])
    for rg in ("대구", "서울", "부산"):
        U = [(k, rows[k], P[k][0]) for k in rows if k in P and k.startswith(rg + " ")]; M = {k: (h[11] + h[12] + h[13] + h[18] + h[19] + h[20]) / 6 for k, _, h in U}; am = sum(M.values()) / len(U); pa = sum(M.values()) / sum(r[1] for _, r, _ in U)
        for k, r, h in U:
            n = (h[2] + h[3] + h[4]) / 3; c = lambda v, a, b: max(a, min(b, v)); cu = c(7.5 * M[k] / am, 0, 15) + c(10 * (M[k] / n - .7), 0, 10); co = c(7.5 * (M[k] / r[1]) / pa, 0, 15); cl_ = c(3.5 * (2 - (r[4] / (r[3] + r[4])) / MC), 0, 7)
            if k in y3: dn.append((rg, cu, co, cl_, y3[k][0]))
    for rg in ("대구", "서울", "부산"):
        v = [d for d in dn if d[0] == rg]; say("지금 점수의 동네 부분과 3년 안 폐업", rg, len(v), "손님", spear([(d[1], d[4]) for d in v])[0], "경쟁", spear([(d[2], d[4]) for d in v])[0], "석 달 폐업", spear([(d[3], d[4]) for d in v])[0], "합", spear([(d[1] + d[2] + d[3], d[4]) for d in v])[0])
    # ── 서울: 동네 매출과 폐업, 손님 점수의 관계(손님 점수가 매출은 맞추나)
    try:
        sl = J("sale.json"); V = DD(list)
        for k, d in sl["d"].items():
            if k in rows and k in P:
                h = P[k][0]; m = (h[11] + h[12] + h[13] + h[18] + h[19] + h[20]) / 6; n = (h[2] + h[3] + h[4]) / 3; r = rows[k]
                for i, cat in enumerate(ex.KINDS):
                    if cat in d and d[cat][0] >= 10: V[cat].append((d[cat][1], m, m / n, m / max(1, d[cat][0]), y3.get(k, [None])[0], r[6] if r[5] else None, r[2] / r[1]))
        for cat, v in V.items(): say("서울 가게 한 곳 매출과", cat, len(v), "점심·저녁 사람", spear([(a[1], a[0]) for a in v])[0], "모이는 정도", spear([(a[2], a[0]) for a in v])[0], "사람÷같은 업종 가게", spear([(a[3], a[0]) for a in v])[0], "3년 폐업", spear([(a[4], a[0]) for a in v])[0], "월세", spear([(a[5], a[0]) for a in v]), "주민÷가게", spear([(a[6], a[0]) for a in v])[0])
    except Exception: traceback.print_exc(file=sys.stdout)
    # ── 국우동 자세히(화면 시안에 쓸 실제 숫자)
    d0 = "대구 북구 국우동"; loc0 = (35.948, 128.575); dist = lambda a, b: math.hypot((a[0] - b[0]) * 110950, (a[1] - b[1]) * 90000)
    a = J("c/%s.json" % "898_2571"); sh = [s for s in a["s"] if a["d"][s[6]] == d0]
    say("국우동 가게 점", json.dumps([[s[0], round((s[1] - 35.9) * 1e5), round((s[2] - 128.5) * 1e5), s[4], s[5]] for s in sh], separators=(",", ":")))
    say("1km 안 가게(업종)", C(near.CATS[s[0]] for s in a["s"] if dist(s[1:3], loc0) <= 1000).most_common())
    say("둘레 동", C(a["d"][s[6]] for s in a["s"]).most_common(12))
    near_d = [k for k in rows if k.startswith("대구 북구 ") and dist(rows[k][11], loc0) < 4500]
    ld = DD(list)
    for won, la, lo in nc.execute("SELECT won, lat, lon FROM land_at"):
        if la: ld[near.cell(la, lo)].append((won, la, lo))
    for k in sorted(near_d, key=lambda k: dist(rows[k][11], loc0)):
        r = rows[k]; w_ = [w for w, _ in near.around(ld, r[11][0], r[11][1], 700)]; Lk = [(s, x) for s, x in cohort(G2, O2, "2016", "2023") if s[2] == k]
        say("견줄 동", k, "가게", r[1], "주민", r[2], "영업", r[3], "업종", r[8], "3년안폐업", W(Lk), "최근", W([t for t in Lk if t[0][0][:4] >= "2021"]), "땅값", round(S.median(w_)) if w_ else None, len(w_), "유동", P.get(k, [None])[0] and [round(z) for z in P[k][0]])
    for g in ("구리로", "도남중앙로7길", "도남길", "학남로", "동암로37길", "동암로", "학남로17길", "도남중앙로8길"):
        v = [(Bd[s[3]][0], Bd[s[3]][1]) for s in O2.values() if s[2] == d0 and road.get(s[3]) == g and s[3] in Bd]; yr = sorted(int(s[0][:4]) for s in O2.values() if s[2] == d0 and road.get(s[3]) == g)
        w_ = [w for w, _ in near.around(ld, *map(S.median, zip(*v)), 300)] if v else []
        say("길", g, "가운데", v and [round(S.median(t), 5) for t in zip(*v)], "연 해 가운데", yr and yr[len(yr) // 2], "21년부터 연", sum(y >= 2021 for y in yr), "닫음", C(s[1][:4] for s in G2.values() if s[2] == d0 and road.get(s[3]) == g), "땅값300m", round(S.median(w_)) if w_ else None, len(w_), "음식점종류", C(near.CATS[s[0]] for s in sh if 0).most_common())
    # 최근 한 해에 닫고 아직 새 가게가 안 들어온 자리
    live = {s[4] for s in O.values() if s[4]}; lately = [s for s in G2.values() if s[1] >= "20260101" and s[2]]; vac = [s for s in lately if s[4] and s[4] not in live]
    say("26년에 닫은 곳", len(lately), "그 자리에 새 가게가 없는 곳", len(vac), "동 수", len({s[2] for s in vac})); v24 = [s for s in G2.values() if "2024" <= s[1][:4] <= "2024" and s[4]]; say("24년에 닫은 자리에 지금 가게가 있는 비율", round(sum(s[4] in live for s in v24) / len(v24), 3))
    say("국우동 빈자리 후보", [(road.get(s[3]), s[5], s[0][:6], s[1]) for s in vac if s[2] == d0])
    # 모든 동: 새로 보여 줄 수 있는 것
    full = C(); allk = set(codes.values()); st = C(s[2] for s in O2.values()); cl = C(s[2] for s in G2.values() if s[1] >= "2016"); rc = DD(set)
    for s in O2.values():
        if kr(s): rc[s[2]].add(road[s[3]])
    lr = rate(cohort(G2, O2, "2016", "2023"), lambda s: s[2])
    for k in allk:
        full["전체"] += 1; full["영업 음식점 1곳+"] += st[k] >= 1; full["10곳+"] += st[k] >= 10; full["닫은 기록 1곳+"] += cl[k] >= 1; full["길 2개+"] += len(rc[k]) >= 2; full["새로 연 가게 10곳+(생존율)"] += lr.get(k, (0, 0))[1] >= 10; full["30곳+"] += lr.get(k, (0, 0))[1] >= 30
    say("모든 동에 보여 줄 수 있는 것", dict(full), "길 수", sum(len(v) for v in rc.values()))
if __name__ == "__main__": main()
