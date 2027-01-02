# -*- coding: utf-8 -*-
"""전국 전수조사(분석만 함, 사이트에는 아무것도 올리지 않음). export.py와 people.py가 만든 자료와 state를 읽어 합친 숫자만 찍음."""
import bisect, collections, glob, json, math, os, random, re, sqlite3, statistics as S, sys, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import area, near, past, living, export as ex  # noqa
import owner_watch as ow  # noqa
T0 = time.time(); random.seed(1)
C = collections.Counter; DD = collections.defaultdict
J = lambda p: json.load(open(os.path.join(HERE, "public", "data", p), encoding="utf-8"))
def say(*a): print("#%d" % (time.time() - T0), *a, flush=True)
def rk(v):
    o = sorted(range(len(v)), key=v.__getitem__); r = [0] * len(v); i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]: j += 1
        for q in range(i, j + 1): r[o[q]] = (i + j) / 2
        i = j + 1
    return r
def pear(a, b):
    n = len(a)
    if n < 8: return None
    x, y = sum(a) / n, sum(b) / n
    d = math.sqrt(sum((p - x) ** 2 for p in a) * sum((q - y) ** 2 for q in b))
    return round(sum((p - x) * (q - y) for p, q in zip(a, b)) / d, 3) if d else None
def spear(P):
    P = [(a, b) for a, b in P if a is not None and b is not None]
    return pear(rk([p[0] for p in P]), rk([p[1] for p in P])), len(P)
def qs(v, ps=(.1, .25, .5, .75, .9)):
    v = sorted(v); return [round(v[min(len(v) - 1, int(p * len(v)))], 3) for p in ps] if v else []
def fifth(P, n=5):
    """a로 줄 세워 n칸으로 나눈 뒤 칸마다 b 평균(가게 수로 무게)"""
    P = sorted((a, b, w) for a, b, w in P if a is not None); out = []
    tw = sum(p[2] for p in P); acc = 0; B = [[0, 0, 0] for _ in range(n)]
    for a, b, w in P:
        i = min(n - 1, int(acc / tw * n)); acc += w
        B[i][0] += a * w; B[i][1] += b * w; B[i][2] += w
    return [[round(x / max(1, w), 3), round(y / max(1, w), 4), w] for x, y, w in B]
mon = lambda a, z: (int(z[:4]) - int(a[:4])) * 12 + int(z[4:6]) - int(a[4:6])
KW = [("치킨", r"치킨|통닭|닭강정|BBQ|BHC|교촌|굽네|네네|푸라닭|처갓집|페리카나|멕시카나|호식이"), ("피자", r"피자|도미노"),
      ("카페", r"커피|카페|까페|coffee|cafe|이디야|스타벅스|투썸|메가엠지씨|빽다방|컴포즈|더벤티|할리스|파스쿠찌|공차"),
      ("분식", r"분식|김밥|떡볶이|토스트|만두"), ("중식", r"반점|짬뽕|짜장|마라|중화|차이나|양꼬치|훠궈|홍콩|중국"),
      ("일식", r"스시|초밥|돈까스|돈카츠|라멘|우동|참치|횟집|일식|이자카야|사시미"), ("고기", r"갈비|삼겹|고기|막창|곱창|숯불|한우|정육|불고기|생고기|돼지|오리"),
      ("국·탕·찌개", r"국밥|해장국|감자탕|설렁탕|곰탕|찌개|순대|탕$|추어탕|삼계탕|보쌈|족발"), ("국수·냉면", r"국수|칼국수|냉면|막국수|밀면|쌀국수"),
      ("주점", r"호프|포차|주점|맥주|비어|술집|펍|pub|노가리"), ("빵", r"베이커리|제과|빵|파리바게|뚜레쥬르|도넛|던킨"), ("편의점·PC방", r"CU|씨유|GS25|지에스25|세븐일레븐|이마트24|미니스톱|PC|피씨")]
KW = [(k, re.compile(p, re.I)) for k, p in KW]
def kw(n):
    for k, p in KW:
        if p.search(n or ""): return k
    return ""

def load():
    """가게 하나를 [연 날, 닫은 날, 동, 건물, 자리, 이름]으로"""
    con, nc, pc = ow.db(), living.db(), past.db()
    t = time.strftime("%Y%m%d"); eats = lambda i: (i or "").strip() in past.KINDS
    Bd, road = {}, {}
    for r, l, la, lo, rd, pnu in nc.execute("SELECT rk, lk, lat, lon, rd, pnu FROM shop"):
        for k in (r, l):
            if k: Bd[k] = (la, lo, rd or "", pnu)
    G = {}
    for lc, a, z, b, p, d, nm in pc.execute("SELECT lcns, prms, dt, bldg, place, dong, name FROM gone"):
        G[lc] = [a or "", z, ex.key(d) if d and d != "?" else "", b, p, nm]
    for c in con.execute("SELECT lcns_no, closed_dt, induty, addr, prms_dt, bssh_nm FROM closures WHERE closed_dt<=?", (t,)):
        if eats(c[2]): G[c[0]] = [area.digits(c[4]), c[1], ex.dong(c[3]), near.addr_key(c[3]), past.pkey(c[3]), c[5]]
    H = {}
    for lc, ad, ind, seen, nm in con.execute("SELECT lcns_no, addr, induty, last_seen, bssh_nm FROM shop_hist"):
        if lc not in G and eats(ind) and (lc not in H or seen >= H[lc][0]): H[lc] = (seen, ad, nm)
    O = {}
    for lc, (_, ad, nm) in H.items():
        b = near.addr_key(ad); O[lc] = [lc[:4], "", ex.dong(ad), b, past.pkey(ad), nm]
        rd = near.road_of(ad)
        if b and rd: road[b] = rd
    for b, v in Bd.items():
        if v[2]: road.setdefault(b, v[2])
    return G, O, Bd, road, nc

def secA(G, O, Bd, road, nc):
    R = J("rows.json"); rows = {r[0]: r for r in R["rows"]}; D = {}
    for i, r in enumerate(ex.REGS):
        for k, o in J("r/%d.json" % i)["dong"].items(): D[r + " " + k] = o
    pp = {}; ppl = nc.execute("SELECT code, k, ages FROM ppl").fetchall()
    for c, k, a in ppl: pp[k] = (c, sum(json.loads(a)))
    say("A 인구표 줄", len(ppl), "서로 다른 이름", len(pp), ppl[:2])
    sc, ri, noD, ND = C(), DD(C), C(), C()
    for pnu, in nc.execute("SELECT pnu FROM shop"):
        if pnu:
            p = str(pnu); ri[p[:8]][p[8:10]] += 1
        else: ND["pnu 없음"] += 1
    say("A 상가정보 시군구", len({k[:5] for k in ri}), "읍면동", len(ri), "그 아래 리까지", sum(len(v) for v in ri.values()), ND)
    allk = set(pp) | set(D); why = DD(C)
    full = DD(C)
    for k in allk:
        r = k.split()[0]; o = D.get(k); kind = "읍면" if k[-1] in "읍면" else "동"
        full[r]["전체"] += 1; full[r][kind] += 1
        if not o: full[r]["음식가게 0"] += 1; why[r]["가게 없음"] += 1; continue
        if k in rows: full[r]["후보"] += 1; continue
        why[r][("인구 없음" if "ppl" not in o else "영업 음식점 0" if not o["open"] else "가게 30곳 아래(또는 업종 5곳 아래)")] += 1
    for r in ex.REGS: say("A", r, dict(full[r]), "빠진 까닭", dict(why[r]))
    say("A 합계", dict(sum((full[r] for r in ex.REGS), C())), dict(sum((why[r] for r in ex.REGS), C())), "이름 밖 지역", C(k.split()[0] for k in allk if k.split()[0] not in ex.REGS).most_common(5))
    hv = C()
    for k, o in D.items():
        for x in ("life", "ppl", "sell", "rent"): hv[x] += x in o
        hv["임대 상권 있음"] += ">" in o.get("rent", ""); hv["매매 그 동"] += o.get("sell", [0, 0, ""])[2] == k.split()[-1]
    P = J("people.json"); hv["유동인구"] = sum(k in P for k in D); hv["학교 1km"] = 0
    say("A 자료가 있는 동(전체", len(D), ")", dict(hv), "월 매출", len(J("sale.json")))
    say("A 빠진 큰 동네", sorted(((v[1], k) for k, v in pp.items() if k not in rows), reverse=True)[:25])
    return D, rows, P, R

def cohort(G, O, y0, y1, yrs=3):
    """y0~y1년에 연 가게 [(가게, yrs년 안에 닫았나)]"""
    for s in G.values():
        if len(s[0]) >= 6 and y0 <= s[0][:4] <= y1 and s[1] >= s[0]: yield s, mon(s[0], s[1]) < yrs * 12
    for s in O.values():
        if y0 <= s[0] <= y1: yield s, False

def rate(L, key, mn=0):
    n, f = C(), C()
    for s, x in L:
        k = key(s)
        if k: n[k] += 1; f[k] += x
    return {k: (f[k] / n[k], n[k]) for k in n if n[k] >= mn}

def secB(G, O, Bd, road, D):
    """동보다 작은 구역: 길과 250m·500m 칸"""
    loc = lambda s: Bd.get(s[3])
    say("B 닫은 곳", len(G), "건물 위치를 아는 비율", round(sum(s[3] in Bd for s in G.values()) / len(G), 3), "길 이름", round(sum(s[3] in road for s in G.values()) / len(G), 3), "동", round(sum(bool(s[2]) for s in G.values()) / len(G), 3))
    say("B 영업 중", len(O), "위치", round(sum(s[3] in Bd for s in O.values()) / len(O), 3), "길", round(sum(s[3] in road for s in O.values()) / len(O), 3))
    def grid(m):
        def f(s):
            v = loc(s)
            return v and s[2] and (int(v[0] * 110950 / m), int(v[1] * 90000 / m))
        return f
    keys = {"동": lambda s: s[2], "동+길": lambda s: s[2] and s[3] in road and (s[2], road[s[3]]), "500m 칸": grid(500), "250m 칸": grid(250), "건물": lambda s: s[3], "자리(층·호)": lambda s: s[4]}
    for nm, k in keys.items():
        n = C(k(s) for s in O.values()); n.pop(None, 0); n.pop("", 0); n.pop(False, 0); t = sum(n.values())
        say("B 구역", nm, len(n), {m: [sum(v >= m for v in n.values()), round(sum(v for v in n.values() if v >= m) / t, 3)] for m in (5, 10, 20, 30, 50)})
    A, B2 = list(cohort(G, O, "2016", "2019")), list(cohort(G, O, "2020", "2023"))
    say("B 3년 안에 닫은 비율 2016~19", round(sum(x for _, x in A) / len(A), 4), len(A), "2020~23", round(sum(x for _, x in B2) / len(B2), 4), len(B2))
    for y in range(2016, 2024):
        L = list(cohort(G, O, str(y), str(y))); say("B 연 해", y, len(L), "3년", round(sum(x for _, x in L) / len(L), 4), "1년", round(sum(x for _, x in cohort(G, O, str(y), str(y), 1)) / len(L), 4))
    half = [(s, x) for s, x in B2]; random.shuffle(half); h = len(half) // 2
    reg3 = rate(B2, lambda s: s[2].split()[0] if s[2] else "")
    say("B 지역별 3년 안 폐업", {k: [round(v[0], 3), v[1]] for k, v in reg3.items()})
    for nm, k in keys.items():
        for mn in ((20, 50) if nm in ("동", "동+길", "500m 칸", "250m 칸") else (3,)):
            a, b = rate(A, k, mn), rate(B2, k, mn); c, d = rate(half[:h], k, mn), rate(half[h:], k, mn)
            say("B 이어지나", nm, "연 가게", mn, "이상: 앞 시기→뒤 시기", spear([(a[x][0], b[x][0]) for x in a if x in b]), "같은 시기 반반", spear([(c[x][0], d[x][0]) for x in c if x in d]), "퍼짐", qs([v[0] for v in b.values()]))
            say("B   앞 시기 다섯 칸→뒤 시기 비율", fifth([(a[x][0], b[x][0], b[x][1]) for x in a if x in b]))
    # 같은 동 안에서 길끼리 차이(동 값을 뺀 나머지)가 이어지는지
    for nm in ("동+길", "500m 칸", "250m 칸"):
        k = keys[nm]; z2d = {}
        for s, _ in A + B2:
            if k(s): z2d[k(s)] = s[2]
        da, db_ = rate(A, lambda s: s[2]), rate(B2, lambda s: s[2]); a, b = rate(A, k, 20), rate(B2, k, 20)
        say("B 동 값을 뺀 차이가 이어지나", nm, spear([(a[x][0] - da[z2d[x]][0], b[x][0] - db_[z2d[x]][0]) for x in a if x in b and z2d.get(x) in da and z2d[x] in db_]))
    return keys

def secC(G, O, Bd, road, D, rows, P):
    L = list(cohort(G, O, "2021", "2023")); y = rate(L, lambda s: s[2], 30); say("C 동", len(y), "3년 안 폐업", qs([v[0] for v in y.values()]))
    a = rate(cohort(G, O, "2016", "2019"), lambda s: s[2], 20)
    nat = sum(x for _, x in L) / len(L)
    last = C(s[2] for s in G.values() if s[1] >= "2020" and s[1] < "2021")
    stock = C(s[2] for s in G.values() if s[0] and s[0] < "2021" and s[1] >= "2021"); stock.update(s[2] for s in O.values() if s[0] < "2021")
    old = C(s[2] for s in G.values() if s[0] and s[0] < "2011" and s[1] >= "2021"); old.update(s[2] for s in O.values() if s[0] < "2011")
    newn = C(s[2] for s, _ in cohort(G, O, "2018", "2020"))
    F = DD(dict)
    for k in y:
        o, r = D.get(k), rows.get(k); st = stock[k]
        F["앞 시기 3년 폐업률"][k] = a.get(k, [None])[0]
        if st >= 30:
            F["2020년 폐업률"][k] = last[k] / st; F["10년 넘은 가게 비율"][k] = old[k] / st; F["새로 연 비율(18~20)"][k] = newn[k] / st
        F["가게 수"][k] = st
        if o and "ppl" in o:
            p = sum(o["ppl"][1]); F["주민 수"][k] = p; F["주민÷가게"][k] = p / max(1, st); F["60대부터 비율"][k] = o["ppl"][1][5] / max(1, p); F["20·30대 비율"][k] = (o["ppl"][1][1] + o["ppl"][1][2]) / max(1, p)
            if len(o["ppl"]) > 3 and isinstance(o["ppl"][3], int): F["아파트 세대÷주민"][k] = o["ppl"][3] / max(1, p)
        if r: F["월세(평당)"][k] = r[6] if r[5] else None; F["공실률"][k] = r[7] if r[5] else None; F["석 달 폐업(지금 점수)"][k] = r[4] / max(1, r[3] + r[4])
        if k in P and P[k][0]:
            h = P[k][0]; n = (h[2] + h[3] + h[4]) / 3; dd = (h[11] + h[12] + h[13] + h[18] + h[19] + h[20]) / 6
            if n: F["모이는 정도(실제)"][k] = dd / n; F["점심·저녁 사람"][k] = dd; F["점심·저녁 사람÷가게"][k] = dd / max(1, st)
    for nm, f in F.items():
        T = [(f.get(k), y[k][0]) for k in y]; say("C", nm, "순위 상관", spear(T), "다섯 칸", fifth([(f.get(k), y[k][0], y[k][1]) for k in y]))
    # 지역 차이를 뺀 것
    rg = rate(L, lambda s: s[2].split()[0] if s[2] else "")
    for nm, f in F.items(): say("C 지역 차이를 빼면", nm, spear([(f.get(k), y[k][0] - rg[k.split()[0]][0]) for k in y if f.get(k) is not None]))
    # 석 달 폐업률 대 3년 폐업률: 어느 쪽이 다음 해를 잘 맞추나
    def cl(a_, b_): return C(s[2] for s in G.values() if a_ <= s[1] < b_)
    op = C(s[2] for s in G.values() if s[0] and s[0] < "2025" and s[1] >= "2025"); op.update(s[2] for s in O.values() if s[0] < "2025")
    q, y3, nx = cl("20241001", "20250101"), cl("20220101", "20250101"), cl("20250101", "20260101")
    for m in (30, 100, 300):
        ks = [k for k in op if k and op[k] >= m]; say("C 다음 해 폐업률과 상관(가게", m, "곳 이상)", "석 달", spear([(q[k] / op[k], nx[k] / op[k]) for k in ks]), "3년", spear([(y3[k] / op[k], nx[k] / op[k]) for k in ks]))
    return y

def secD(G, O, Bd, road):
    """자리·업종·둘레 경쟁·프랜차이즈가 3년 안 폐업에 주는 차이"""
    L = list(cohort(G, O, "2021", "2023")); W = lambda X: [round(sum(x for _, x in X) / max(1, len(X)), 4), len(X)]
    say("D 전체", W(L))
    T = DD(list)
    for s, x in L: T[kw(s[5]) or "이름으로 모름"].append((s, x))
    for k, v in sorted(T.items(), key=lambda t: -len(t[1])): say("D 업종(이름으로)", k, "3년", W(v))
    for r in ("대구", "서울", "경기"): say("D 업종", r, {k: W([t for t in v if t[0][2].startswith(r + " ")]) for k, v in T.items()})
    hist = DD(list)
    for s in G.values():
        if s[4] and len(s[0]) >= 6: hist[s[4]].append((s[1], mon(s[0], s[1])))
    for v in hist.values(): v.sort()
    N, M = DD(list), DD(list)
    for s, x in L:
        if not s[4]: continue
        st = s[0] + "0101" if len(s[0]) == 4 else s[0]; lim = str(int(st[:4]) - 5) + st[4:]
        pv = [m for z, m in hist.get(s[4], ()) if lim <= z <= st[:4] + ("1231" if len(s[0]) == 4 else st[4:])]
        N[min(4, len(pv))].append((s, x))
        if pv: M["1년 안" if pv[-1] < 12 else "1~3년" if pv[-1] < 36 else "3~5년" if pv[-1] < 60 else "5~10년" if pv[-1] < 120 else "10년 넘게"].append((s, x))
    say("D 같은 자리에서 앞 5년에 닫은 수 → 3년 안 폐업", {k: W(v) for k, v in sorted(N.items())}); say("D 바로 앞 가게가 버틴 기간 →", {k: W(v) for k, v in M.items()})
    nm = lambda n: near.norm(re.sub(r"\S+점$", "", n or "")) or near.norm(n)
    cnt = C(nm(s[5])[:6] for s in list(O.values()) + list(G.values())); big = {k for k, v in cnt.items() if v >= 200 and len(k) >= 3}
    say("D 체인(같은 이름 200곳 이상)", len(big), cnt.most_common(12))
    for k in ("전체", "치킨", "카페", "피자", "분식", "고기"):
        X = L if k == "전체" else T[k]; say("D 체인/혼자", k, W([t for t in X if nm(t[0][5])[:6] in big]), W([t for t in X if nm(t[0][5])[:6] not in big]))
    fl = lambda s: None
    for k in ("치킨", "카페", "분식", "고기"):
        P = DD(list); mid = "2022"
        for s in list(G.values()) + list(O.values()):
            v = Bd.get(s[3])
            if v and kw(s[5]) == k and s[0] and s[0][:4] <= mid and (not s[1] or s[1][:4] >= mid): P[near.cell(v[0], v[1])].append((1, v[0], v[1]))
        for R in (300, 500):
            Q = DD(list)
            for s, x in T[k]:
                v = Bd.get(s[3])
                if v: n = max(0, len(near.around(P, v[0], v[1], R)) - 1); Q[bisect.bisect_right((0, 2, 5, 10, 20, 40), n)].append((s, x))
            say("D 둘레", R, "m 같은 업종 수(0,1-2,3-5,6-10,11-20,21-40,넘음)", k, {i: W(v) for i, v in sorted(Q.items())})
    al = DD(list)
    for s in O.values():
        v = Bd.get(s[3])
        if v: al[near.cell(v[0], v[1])].append((1, v[0], v[1]))
    Q = DD(list)
    for s, x in random.sample(L, min(60000, len(L))):
        v = Bd.get(s[3])
        if v: n = len(near.around(al, v[0], v[1], 300)); Q[bisect.bisect_right((10, 30, 60, 100, 200, 400), n)].append((s, x))
    say("D 300m 안 모든 음식점 수(10,30,60,100,200,400 이하, 넘음) → 3년 안 폐업", {i: W(v) for i, v in sorted(Q.items())})

def secE(D, rows, R, nc):
    """월세 추정: 상가 실거래가와 표준지 땅값으로 조사 상권의 월세를 맞출 수 있나"""
    import deals
    pr = DD(list); 
    for sgg, umd, amt, ar in nc.execute("SELECT sgg, umd, amt, area FROM deal"):
        if ar: pr[sgg, umd].append(amt / ar * deals.PY)
    say("E 거래", sum(map(len, pr.values())), "거래가 있는 동", len(pr), "5건 이상", sum(len(v) >= 5 for v in pr.values()))
    ld = DD(list); n = 0
    for won, la, lo in nc.execute("SELECT won, lat, lon FROM land_at"):
        if la: ld[near.cell(la, lo)].append((won, la, lo)); n += 1
    say("E 표준지", n)
    A = DD(list)
    for k, r in rows.items():
        la, lo = r[11]; near_ = [w for w, d in near.around(ld, la, lo, 700)]
        F = (S.median(near_) if len(near_) >= 3 else None, D[k].get("sell", [None])[0] if D[k].get("sell", [0, 0, ""])[2] == k.split()[-1] else None)
        D[k]["_l"] = F
        if r[5]: A[k.split()[0], D[k]["rent"]].append((r[6], *F))
    X = []
    for (rg, a), v in A.items():
        l = [x[1] for x in v if x[1]]; s = [x[2] for x in v if x[2]]; X.append((rg, v[0][0], S.median(l) if l else None, S.median(s) if s else None))
    say("E 상권", len(X), "월세~땅값", spear([(x[2], x[1]) for x in X]), "월세~실거래", spear([(x[3], x[1]) for x in X]))
    say("E 땅값을 아는 후보 동", sum(D[k]["_l"][0] is not None for k in rows), "/", len(rows), "실거래가 있는 동", sum(D[k]["_l"][1] is not None for k in rows))
    sido = {}
    for k, r in rows.items():
        if not r[5]: sido[k.split()[0]] = r[6]
    def fit(Y):
        xs, ys = [math.log(y[2]) for y in Y], [math.log(y[1]) for y in Y]; mx, my = S.mean(xs), S.mean(ys)
        b = sum((p - mx) * (q - my) for p, q in zip(xs, ys)) / sum((p - mx) ** 2 for p in xs); return my - b * mx, b
    for i, nm in ((2, "땅값"), (3, "실거래")):
        Y = [(x[0], x[1], x[i]) for x in X if x[i]]; e1, e2, e3 = [], [], []
        for j, y in enumerate(Y):
            rest = Y[:j] + Y[j + 1:]; a, b = fit(rest); g = math.exp(a + b * math.log(y[2])); e1.append(abs(g / y[1] - 1))
            m = [z for z in rest if z[0] == y[0]]
            if m:
                e2.append(abs(S.mean(z[1] for z in m) / y[1] - 1)); adj = S.mean(math.log(z[1]) - a - b * math.log(z[2]) for z in m); w = len(m) / (len(m) + 3); e3.append(abs(math.exp(a + b * math.log(y[2]) + w * adj) / y[1] - 1))
        say("E 하나씩 빼고 맞춤", nm, len(Y), "식", [round(z, 3) for z in fit(Y)], "오차 가운데값 식", qs(e1), "지역 평균", qs(e2), "식+지역 보정", qs(e3))

def secF(G, O, Bd, road, D, rows, P, R, nc):
    """동네 하나 자세히"""
    cells = {}; near1 = lambda a, b: math.hypot((a[0] - b[0]) * 110950, (a[1] - b[1]) * 90000)
    def shops(d, c):
        out = []
        for f in {ex.cell(c[0] + i * .02, c[1] + j * .025) for i in (-1, 0, 1) for j in (-1, 0, 1)}:
            if f not in cells:
                try: cells[f] = J("c/%s.json" % f)
                except OSError: cells[f] = {"d": [], "s": []}
            v = cells[f]; out += [s for s in v["s"] if v["d"][s[6]] == d]
        return out
    for d in ("대구 북구 국우동", "대구 군위군 부계면", "경북 청송군 주왕산면", "경기 성남시 분당구 서현동"):
        o = D.get(d)
        if not o: say("F 없음", d); continue
        i = ex.REGS.index(d.split()[0]); rr = J("r/%d.json" % i); t = J("t/%d.json" % i).get(d.split(" ", 1)[1]); c = o["xy"]; sh = shops(d, c)
        say("F", d, json.dumps(o, ensure_ascii=False), "후보", rows.get(d)); say("F 해마다", json.dumps(t, ensure_ascii=False)[:1500])
        say("F 업종", C(near.CATS[s[0]] for s in sh).most_common(), "크기 아는", sum(bool(s[5]) for s in sh), qs([s[5] for s in sh if s[5]]))
        say("F 허가 해", sorted(C(s[4] for s in sh).items())); say("F 월세·공실", rr["area"].get(o.get("rent")), rr["area"].get(o.get("rent", "").split(">")[0]))
        say("F 유동", json.dumps(P.get(d), ensure_ascii=False)); say("F 학교", [[x[0], round(near1(c, x[1:]))] for x in rr["school"] if near1(c, x[1:]) < 1200])
        W = lambda X: [round(sum(x for _, x in X) / max(1, len(X)), 3), len(X)]
        L = list(cohort(G, O, "2016", "2023")); me = [(s, x) for s, x in L if s[2] == d]; gu = d.rsplit(" ", 1)[0]
        say("F 3년 안 폐업 16~23", W(me), "21~23", W([t for t in me if t[0][0][:4] >= "2021"]), "구", W([t for t in L if t[0][2].startswith(gu + " ")]), "시도", W([t for t in L if t[0][2].startswith(d.split()[0] + " ")]))
        T = DD(list)
        for s, x in me: T[kw(s[5])].append((s, x))
        say("F 업종별", {k: W(v) for k, v in T.items()})
        rd = DD(lambda: [0, 0, 0, 0, C()])
        for s in O.values():
            if s[2] == d: q = rd[road.get(s[3], "?")]; q[0] += 1; q[4][kw(s[5])] += 1; q[3] += s[0] <= "2016"
        for s in G.values():
            if s[2] == d: q = rd[road.get(s[3], "?")]; q[1] += 1; q[2] += s[1] >= "2024"
        for k, q in sorted(rd.items(), key=lambda t: -t[1][0])[:15]: say("F 길", k, "영업", q[0], "닫음16~", q[1], "닫음24~", q[2], "10년넘음", q[3], "3년안폐업", W([t for t in me if road.get(t[0][3], "?") == k]), dict(q[4]))
        ny = C(s[0][:4] for s, _ in cohort(G, O, "2016", "2026")if s[2] == d); cy = C(s[1][:4] for s in G.values() if s[2] == d and s[1] >= "2016"); say("F 연 곳", sorted(ny.items()), "닫은 곳", sorted(cy.items()))
        dl = nc.execute("SELECT ym, amt, area FROM deal WHERE umd=? ORDER BY ym DESC", (d.split()[-1],)).fetchall(); say("F 거래", len(dl), dl[:8])

def main():
    G, O, Bd, road, nc = load(); say("읽음", "닫은", len(G), "영업", len(O), "건물", len(Bd))
    D = rows = P = R = None
    for f, a in ((secA, ()), (secB, 1), (secC, 2), (secD, ()), (secE, 3), (secF, 4)):
        try:
            if f is secA: D, rows, P, R = f(G, O, Bd, road, nc)
            elif f is secB: f(G, O, Bd, road, D)
            elif f is secC: f(G, O, Bd, road, D, rows, P)
            elif f is secD: f(G, O, Bd, road)
            elif f is secE: f(D, rows, R, nc)
            else: f(G, O, Bd, road, D, rows, P, R, nc)
        except Exception: traceback.print_exc(file=sys.stdout)
if __name__ == "__main__": main()
