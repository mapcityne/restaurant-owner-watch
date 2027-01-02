# -*- coding: utf-8 -*-
"""
'동네 알아보기' 화면 자료. export.py와 people.py가 public/data를 만든 뒤에 돌림.
동네마다 구역·길·업종·열고 닫은 기록·빈자리·월세 추정을 v/<지역 번호>-<시군구 차례>.json에, 전국 기준값을 v/all.json에 둠.
 - 석 달을 못 채운 가게와 그런 가게가 다섯 곳 넘는 건물(행사장, 백화점)은 폐업 셈에서 뺌
 - 2021년 뒤에 연 가게는 폐업 신고에 주소가 빠진 것이 많음. fill.py가 주소를 채우기 전에는 동네별 '3년 안 폐업'을 2016~2020년에 연 가게로만 셈
 - 체인·업종별 3년 안 폐업은 주소가 없어도 셀 수 있어 2021년부터 셈
"""
import collections
import datetime as dt
import json
import math
import os
import re
import statistics as S
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import area  # noqa: E402
import export as ex  # noqa: E402
import fill  # noqa: E402
import living  # noqa: E402
import near  # noqa: E402
import owner_watch as ow  # noqa: E402
import past  # noqa: E402

C, DD = collections.Counter, collections.defaultdict
OUT = os.path.join(HERE, "public", "data")
CATS = ("한식", "고기구이", "중식", "일식", "분식", "치킨", "피자", "카페", "주점", "빵·디저트", "횟집·해산물", "국수·냉면")
Y0 = 2016            # 폐업 기록이 시작하는 해
COH = ("2016", "2020")  # 동네별 3년 안 폐업을 세는, 문을 연 해
EVENT_DAYS, EVENT_N = 92, 5
ROADS, EMPTY, CHAIN_N = 12, 6, 200
RENT_MIN = 15        # 월세 식을 맞추는 최소 상권 수
KW = [(k, re.compile(p, re.I)) for k, p in (
    ("치킨", r"치킨|통닭|닭강정|BBQ|BHC|교촌|굽네|네네|푸라닭|처갓집|페리카나|멕시카나|호식이"), ("피자", r"피자|도미노"),
    ("카페", r"커피|카페|까페|coffee|cafe|이디야|스타벅스|투썸|메가엠지씨|빽다방|컴포즈|더벤티|할리스|파스쿠찌|공차"),
    ("분식", r"분식|김밥|떡볶이|토스트|만두"), ("중식", r"반점|짬뽕|짜장|마라|중화|차이나|양꼬치|훠궈|홍콩|중국"),
    ("일식", r"스시|초밥|돈까스|돈카츠|라멘|우동|참치|횟집|일식|이자카야|사시미"),
    ("고기구이", r"갈비|삼겹|고기|막창|곱창|숯불|한우|정육|불고기|생고기|돼지|오리"),
    ("국수·냉면", r"국수|칼국수|냉면|막국수|밀면|쌀국수"), ("주점", r"호프|포차|주점|맥주|비어|술집|펍|pub|노가리"),
    ("빵·디저트", r"베이커리|제과|빵|파리바게|뚜레쥬르|도넛|던킨"))]


CVS = re.compile(r"세븐일레븐|GS\s*25|지에스25|씨유|^CU|이마트24|미니스톱", re.I)  # 편의점은 빈자리 목록에서 뺌


def kw(n):
    return next((k for k, p in KW if p.search(n or "")), "")


def brand(n):
    """지점 이름을 뗀 상호"""
    return (near.norm(re.sub(r"\S+점$", "", n or "")) or near.norm(n))[:6]


def mon(a, z):
    return (int(z[:4]) - int(a[:4])) * 12 + int(z[4:6]) - int(a[4:6])


def days(a, z):
    try:
        return (dt.date(int(z[:4]), int(z[4:6]), int(z[6:8])) - dt.date(int(a[:4]), int(a[4:6]), int(a[6:8]))).days
    except ValueError:
        return -1


def rd(p):
    with open(os.path.join(OUT, p), encoding="utf-8") as f:
        return json.load(f)


# 광주와 전남의 땅값은 합치기 전 번호(29, 46), 상가정보는 합친 뒤 번호(12)로 나와 구·군마다 짝을 지음
GJ = dict(zip(("29110 29140 29155 29170 29200 46110 46130 46150 46170 46230 46710 46720 46730 46770 46780 46790 46800 46810 46820 46830 "
               "46840 46860 46870 46880 46890 46900 46910").split(),
              ("12210 12240 12270 12300 12330 12110 12130 12150 12170 12190 12710 12720 12730 12740 12750 12760 12770 12780 12790 12800 "
               "12810 12820 12830 12840 12850 12860 12870").split()))


def land_gj(nc):
    """광주와 전남 표준지의 자리. 같은 법정동에서 지번이 가장 가까운 가게의 자리를 씀(land.place와 같은 방식) → [(땅값, 위도, 경도)]"""
    shops, out, n = DD(dict), [], 0
    for pnu, la, lo in nc.execute("SELECT pnu, lat, lon FROM shop WHERE pnu IS NOT NULL"):
        p = str(pnu)
        if p[:2] == "12":
            shops[p[:10]][int(p[10:])] = (la, lo)
    for pnu, won in nc.execute("SELECT pnu, won FROM land"):
        p = str(pnu)
        if p[:5] in GJ:
            n += 1
            s, b = shops.get(GJ[p[:5]] + p[5:10]), int(p[10:])
            if s:
                out.append((won, *s[min(s, key=lambda x: (abs(x - b), x))]))
    ex.say("동네 알아보기: 광주와 전남 땅값", n, "자리를 찾은 것", len(out))
    return out


def sejong(at):
    """세종은 자료마다 시 이름을 한 번이나 두 번 적어 건물 번호가 어긋남. 상가정보에 있는 쪽으로 고쳐 읽음."""
    V, hit = ("세종특별자치시 세종특별자치시 ", "세종특별자치시 세종시 ", "세종시 ", "세종특별자치시 "), C()

    def go(ad):
        k = near.addr_key(ad)
        if k in at or not (ad or "").startswith("세종"):
            return k
        r = re.sub(r"^(세종\S*\s+)+", "", ad)
        for v in V:
            b = near.addr_key(v + r)
            if b in at:
                hit[v] += 1
                return b
        hit["못 찾음"] += 1
        return k
    return go, hit


def load(con, nc, pc, t):
    """닫은 가게 G, 영업 중인 가게 O: [연 날, 닫은 날, 동, 건물, 자리, 상호]. 행사장과 석 달을 못 채운 가게는 뺌."""
    eats = lambda i: (i or "").strip() in past.KINDS
    at, road = {}, {}
    codes = {str(c): k for c, k in nc.execute("SELECT code, k FROM ppl")}
    for r, l, la, lo, name, pnu in nc.execute("SELECT rk, lk, lat, lon, rd, pnu FROM shop"):
        for k in (r, l):
            if k:
                p = str(pnu or "")
                at[k] = (la, lo, codes.get(p[:10]) or codes.get(p[:8] + "00") or "")
                if name:
                    road[k] = name
    G, H, O = {}, {}, {}
    akey, hit = sejong(at)
    same = {}
    for lc, a, z, b, p, d, nm in pc.execute("SELECT lcns, prms, dt, bldg, place, dong, name FROM gone WHERE dt<=?", (t,)):
        G[lc] = [a or "", z, ex.key(d) if d and d != "?" else "", b, p, nm or ""]
    for c in con.execute("SELECT lcns_no, closed_dt, induty, addr, prms_dt, bssh_nm FROM closures WHERE closed_dt<=?", (t,)):
        if eats(c[2]):
            G[c[0]] = [area.digits(c[4]), c[1], ex.dong(c[3]), akey(c[3]), past.pkey(c[3]), c[5] or ""]
    for lc, ad, ind, seen, nm in con.execute("SELECT lcns_no, addr, induty, last_seen, bssh_nm FROM shop_hist"):
        if lc not in G and eats(ind) and (lc not in H or seen >= H[lc][0]):
            H[lc] = (seen, ad, nm)
    for lc, (_, ad, nm) in H.items():
        b, r = akey(ad), near.road_of(ad)
        same[near.addr_key(ad)] = b
        O[lc] = [lc[:4], "", ex.dong(ad), b, past.pkey(ad), nm or ""]
        if b and r:
            road[b] = r
    for s in G.values():
        s[3] = same.get(s[3], s[3])
    ex.say("동네 알아보기: 세종 건물 이름 고쳐 읽기", dict(hit))
    where = {s[3]: s[2] for s in O.values() if s[3] and s[2]}
    for s in G.values():
        if not s[2] and s[3]:
            s[2] = where.get(s[3]) or (at[s[3]][2] if s[3] in at else "")
    fill_in(G, where)
    brief = lambda s: len(s[0]) == 8 and 0 <= days(s[0], s[1]) < EVENT_DAYS
    ev = {b for b, n in C(s[3] for s in G.values() if s[3] and s[0] >= str(Y0) and brief(s)).items() if n >= EVENT_N}
    n = len(G)
    G = {k: s for k, s in G.items() if not (brief(s) or s[3] in ev)}
    O = {k: s for k, s in O.items() if s[3] not in ev}
    ex.say("동네 알아보기: 닫은 가게", n, "→", len(G), "영업 중", len(O), "행사 건물", len(ev))
    return G, O, at, road


def fill_in(G, where):
    """주소가 빠진 폐업을 행안부 인허가 자료(fill.py)의 상호와 닫은 날로 맞춰 채움. 허가 기관의 시·군·구와 다르면 같은 이름의 다른 가게로 보고 버림."""
    T, og = fill.table(), DD(C)
    for lc, s in G.items():
        if s[2]:
            og[lc[4:8]][s[2].rsplit(" ", 1)[0]] += 1
    home = {o: {k for k, n in c.items() if n >= sum(c.values()) * .05} for o, c in og.items()}
    n = got = 0
    for lc, s in G.items():
        if s[2] or s[1] < "2021":
            continue
        n += 1
        x = T.get((near.norm(s[5]), s[1]))
        d = x and (ex.dong(x[0]) or where.get(near.addr_key(x[0])) or ex.dong(x[1]))
        if d and d.rsplit(" ", 1)[0] in home.get(lc[4:8], ()):
            s[2], s[3], s[4] = d, near.addr_key(x[0]), past.pkey(x[0])
            got += 1
    ex.say("동네 알아보기: 2021년 뒤 동을 모르는 폐업", n, "주소를 채운 것", got)


def now_open(D, op, cl, today):
    """동마다 [영업 중인 음식점, 석 달 동안 닫은 음식점]을 세어 r/*.json에도 적음. 한 곳도 없는 동은 그대로 둠."""
    since = (today - dt.timedelta(days=area.DAYS)).strftime("%Y%m%d")
    m3 = {k: [len(op[k]), sum(s[1] >= since for s in cl.get(k, ()))] for k in D if op.get(k)}
    for i, r in enumerate(ex.REGS):
        try:
            x = rd("r/%d.json" % i)
        except OSError:
            continue
        for k, o in x["dong"].items():
            if r + " " + k in m3:
                o["open"], o["closed"] = m3[r + " " + k]
        ex.write("r/%d.json" % i, x)
    return m3


def span(G, today):
    """동네별 3년 안 폐업을 셀, 문을 연 해. 닫은 기록의 동을 90% 넘게 아는 해까지만 늘림."""
    a, b = C(), C()
    for s in G.values():
        a[s[1][:4]] += 1
        b[s[1][:4]] += bool(s[2])
    e = int(COH[1])
    while e + 1 <= today.year - 4 and all(b[str(y)] >= .9 * max(1, a[str(y)]) for y in range(e + 1, e + 5)):
        e += 1
    ex.say("동네 알아보기: 닫은 해마다 동을 아는 비율", {y: round(b[y] / a[y] * 100) for y in sorted(a) if y >= str(Y0)}, "쓰는 해", e - 4, e)
    return str(e - 4), str(e)


def cohort(G, O, y0, y1):
    """y0~y1년에 연 가게 [(가게, 3년 안에 닫았나)]"""
    for s in G.values():
        if len(s[0]) >= 6 and y0 <= s[0][:4] <= y1 and s[1] >= s[0]:
            yield s, mon(s[0], s[1]) < 36
    for s in O.values():
        if y0 <= s[0] <= y1:
            yield s, False


def rent_fit(rows, land):
    """조사 상권의 월세와 둘레 땅값으로 식을 맞춤 → (식, 상권 수, 하나씩 빼고 시험한 오차 가운데 값)"""
    g = DD(list)
    for k, r in rows.items():
        w = land(*r[11]) if r[5] else None
        if w:
            g[k.split()[0], r[5]].append((r[6], w))
    X = [(math.log(S.median(x[1] for x in v)), math.log(v[0][0])) for v in g.values()]
    if len(X) < RENT_MIN:
        return None, len(X), None, None

    def line(P):
        mx, my = S.mean(p[0] for p in P), S.mean(p[1] for p in P)
        b = sum((x - mx) * (y - my) for x, y in P) / sum((x - mx) ** 2 for x, _ in P)
        return my - b * mx, b
    e = []
    for i, (x, y) in enumerate(X):
        a, b = line(X[:i] + X[i + 1:])
        e.append(abs(math.exp(a + b * x - y) - 1))
    return line(X), len(X), round(S.median(e), 3), (math.exp(min(x for x, _ in X)) / 1.5, math.exp(max(x for x, _ in X)) * 1.5)


def zones(P):
    """가게 자리 [(위도, 경도)]를 가까운 것끼리 많아야 세 구역으로. 가게가 30곳 아래면 나누지 않음."""
    n = 1 if len(P) < 30 else 2 if len(P) < 60 else 3
    kx = math.cos(math.radians(P[0][0]))
    d2 = lambda a, b: (a[0] - b[0]) ** 2 + ((a[1] - b[1]) * kx) ** 2
    mid = (S.median(p[0] for p in P), S.median(p[1] for p in P))
    near_ = sorted(P, key=lambda p: d2(p, mid))[:max(1, len(P) * 95 // 100)]  # 외딴 가게가 한 구역을 차지하지 않게
    c = [max(near_, key=lambda p: d2(p, mid))] if n > 1 else [mid]
    while len(c) < n:
        c.append(max(near_, key=lambda p: min(d2(p, q) for q in c)))
    for _ in range(25):
        L = [[] for _ in c]
        for p in near_:
            L[min(range(len(c)), key=lambda i: d2(p, c[i]))].append(p)
        new = [(S.mean(p[0] for p in q), S.mean(p[1] for p in q)) if q else c[i] for i, q in enumerate(L)]
        if new == c:
            break
        c = new
    return [q for q, l in zip(c, L) if len(l) >= 5] or [mid]


def main():
    t0, today = time.time(), dt.date.today()
    t = today.strftime("%Y%m%d")
    con, nc, pc = ow.db(), living.db(), past.db()
    G, O, at, road = load(con, nc, pc, t)
    rows = {r[0]: r for r in rd("rows.json")["rows"]}
    LD = DD(list)
    for won, la, lo in nc.execute("SELECT won, lat, lon FROM land_at"):
        if la:
            LD[near.cell(la, lo)].append((won, la, lo))
    for won, la, lo in land_gj(nc):
        LD[near.cell(la, lo)].append((won, la, lo))

    def land(la, lo, steps=(700, 1000)):
        for m in steps:
            w = [x for x, _ in near.around(LD, la, lo, m)]
            if len(w) >= 3:
                return S.median(w)
    fit, n_fit, err, lim = rent_fit(rows, land)
    rent = lambda w: round(math.exp(fit[0] + fit[1] * math.log(w)), 2) if fit and w and lim[0] <= w <= lim[1] else None  # 조사한 상권보다 훨씬 싸거나 비싼 땅은 추정하지 않음

    # ── 전국 기준: 업종마다 3년 안 폐업, 체인과 혼자
    y1 = str(today.year - 4)  # 3년이 다 지난 마지막 해
    cnt = C(brand(s[5]) for L in (G, O) for s in L.values())
    big = {k for k, v in cnt.items() if v >= CHAIN_N and len(k) >= 3}
    K = {k: [0, 0, 0, 0] for k, _ in KW}
    al = [0, 0]
    for s, x in cohort(G, O, "2021" if y1 >= "2023" else str(int(y1) - 2), y1):
        al[0] += x
        al[1] += 1
        k = kw(s[5])
        if k:
            i = 0 if brand(s[5]) in big else 2
            K[k][i] += x
            K[k][i + 1] += 1
    D, reg_gu = {}, {}
    for i, r in enumerate(ex.REGS):
        try:
            x = rd("r/%d.json" % i)
        except OSError:
            continue
        reg_gu[i] = x["gu"]
        for k, o in x["dong"].items():
            D[r + " " + k] = (i, k, o)

    # ── 동네마다 모으기
    op, cl, co = DD(list), DD(list), DD(lambda: [0, 0])
    for s in O.values():
        if s[2]:
            op[s[2]].append(s)
    for s in G.values():
        if s[2] and s[1] >= str(Y0):
            cl[s[2]].append(s)
    coh = span(G, today)
    for s, x in cohort(G, O, *coh):
        if s[2]:
            for k in (s[2], s[2].rsplit(" ", 1)[0] + "/", s[2].split()[0] + "//"):
                co[k][0] += x
                co[k][1] += 1
    SH, by = DD(list), DD(list)
    for f in os.listdir(os.path.join(OUT, "c")):
        v = rd("c/" + f)
        for s in v["s"]:
            SH[near.cell(s[1], s[2])].append((s[0], s[1], s[2]))
            by[v["d"][s[6]]].append(s)
    PP = DD(list)
    for k, (_, _, o) in D.items():
        if "ppl" in o:
            PP[near.cell(*o["xy"])].append((sum(o["ppl"][1]), *o["xy"]))
    ix = [near.CATS.index(c) for c in CATS]
    n1, p1, whole = {}, {}, set()
    for k, (_, _, o) in D.items():
        n1[k] = C(c for c, _ in near.around(SH, *o["xy"], 1000))
        p1[k] = sum(p for p, _ in near.around(PP, *o["xy"], 1000))
    for k, (_, _, o) in D.items():  # 읍과 면은 넓어서 1km로 재면 가게도 주민도 대부분 빠짐. 읍·면 전체로 셈
        if k[-1] in "읍면" and "ppl" in o:
            m = C(s[0] for s in by[k])
            if sum(m.values()) > sum(n1[k].values()):
                n1[k], p1[k] = m, sum(o["ppl"][1])
                whole.add(k)
    RK = DD(list)  # 지역·업종마다 '가게 한 곳에 주민' 줄 세우기. 음식 가게 30곳 넘는 동네끼리만 견줌
    for k, (i, _, o) in D.items():
        if len(by[k]) >= 30 and p1[k]:
            for c in ix:
                RK[i, c].append(p1[k] / max(1, n1[k][c]))
    for v in RK.values():
        v.sort()
    now_at = DD(set)  # 자리·건물마다 지금 영업하는 가게가 연 해
    for s in O.values():
        if s[4]:
            now_at[s[4]].add(s[0])
    since = str(today.year - 1) + t[4:]

    out, st, out_w = DD(dict), C(), {}
    for k, (i, short, o) in D.items():
        A, B = op.get(k, []), cl.get(k, [])
        v = {"n": len(A), "old": sum(int(s[0]) <= today.year - 10 for s in A), "p1": p1[k]}
        if k in whole:
            v["whole"] = 1
        yo, yc = C(s[0][:4] for L in (A, B) for s in L), C(s[1][:4] for s in B)
        v["y"] = [[yo[str(y)] for y in range(Y0, today.year + 1)], [yc[str(y)] for y in range(Y0, today.year + 1)]]
        for nm, kk in (("c3", k), ("g3", k.rsplit(" ", 1)[0] + "/"), ("s3", k.split()[0] + "//")):
            if co[kk][1] >= 10:
                v[nm] = [round(co[kk][0] / co[kk][1] * 100, 1), co[kk][1]]
        w = rent(land(*o["xy"]))
        if w:
            v["w"] = out_w[k] = w
        mine = C(s[0] for s in by[k])
        L = []
        for c in ix:
            r_ = RK.get((i, c), [])
            a = p1[k] / max(1, n1[k][c])
            L.append([mine[c], n1[k][c]] + ([round(a), round(S.median(r_)), round(sum(x > a for x in r_) / len(r_) * 100)] if len(r_) >= 5 and p1[k] else []))
        v["ct"] = L
        R = DD(lambda: [0, 0, 0, 0, [], []])
        for s in A:
            q = R[road.get(s[3], "")]
            q[0] += 1
            q[1] += int(s[0]) <= today.year - 10
            q[4].append(int(s[0]))
            if s[3] in at:
                q[5].append(at[s[3]][:2])
        for s in B:
            q = R[road.get(s[3], "")]
            q[2] += 1
            q[3] += int(s[1][:4]) >= today.year - 3
        R.pop("", None)
        rs = sorted(((n, q) for n, q in R.items() if q[0]), key=lambda x: (-x[1][0], x[0]))
        v["rn"] = len(rs)
        v["rd"] = [[n, q[0], q[1], q[2], q[3], int(S.median(q[4])),
                    *( [round(S.median(p[0] for p in q[5]), 5), round(S.median(p[1] for p in q[5]), 5)] if q[5] else [])] for n, q in rs[:ROADS]]
        P = [(s[1], s[2]) for s in by[k]]
        if len(P) >= 10:
            Z = zones(P)
            kx = math.cos(math.radians(Z[0][0]))
            which = lambda p: min(range(len(Z)), key=lambda j: (p[0] - Z[j][0]) ** 2 + ((p[1] - Z[j][1]) * kx) ** 2)
            z = [[C(), 0, 0, 0, []] for _ in Z]
            for s in A:
                if s[3] in at:
                    q = z[which(at[s[3]])]
                    q[0][road.get(s[3], "")] += 1
                    q[1] += 1
                    q[2] += int(s[0]) <= today.year - 10
                    q[4].append(int(s[0]))
            for s in B:
                if s[3] in at:
                    z[which(at[s[3]])][3] += 1
            used, v["z"] = set(), []
            for q, p in zip(z, Z):
                if not q[1]:
                    continue
                n = next((x for x, _ in q[0].most_common() if x and x not in used), "")
                used.add(n)
                v["z"].append([n, round(p[0], 5), round(p[1], 5), q[1], q[2], q[3], int(S.median(q[4])), rent(land(*p, (500, 700))) if fit else None])
            v["z"].sort(key=lambda x: -x[3])
        E = []
        for s in B:
            if s[1] >= since and not CVS.search(s[5]) and s[4] and road.get(s[3]) and not any(y >= s[1][:4] for y in now_at.get(s[4], ())):
                E.append([s[5], road[s[3]], s[1][:6], mon(s[0], s[1]) if len(s[0]) >= 6 else None])
        v["en"] = len(E)
        v["em"] = sorted(E, key=lambda x: x[2], reverse=True)[:EMPTY]
        g = next((n for n, x in enumerate(reg_gu[i]) if short.startswith(x + " ")), -1)
        out["%d-%d" % (i, g)][short] = v
        st["동"] += 1
        for a in ("c3", "w", "z"):
            st[a] += a in v
        st["길"] += bool(v["rd"])
        st["빈자리"] += bool(v["em"])
        st["가게 10곳+"] += v["n"] >= 10
    # 추천에 쓰는 월세: 조사한 상권이 아니면 시·도 평균 대신 땅값으로 추정한 값을 넣고, 끝에 표시(1)를 붙임
    J, n_w = rd("rows.json"), 0
    # 석 달 폐업 비율: 영업 중인 곳(export.py는 즉석식품점 같은 다른 허가까지 센 수를 씀)과 닫은 곳을 모두 음식점으로 맞춤
    m3 = now_open(D, op, cl, today)
    for r in J["rows"]:
        r[3:5] = m3.get(r[0], r[3:5])
        del r[12:]
        w = None if r[5] else out_w.get(r[0])
        if w:
            r[6] = w
            r.append(1)
            n_w += 1
    ex.write("rows.json", J)
    ex.say("동네 알아보기: 추천 동네", len(J["rows"]), "월세를 땅값으로 추정", n_w)
    sz = [ex.write("v/%s.json" % f, x) for f, x in out.items()]
    nm = DD(list)
    for k in sorted(D):
        nm[k.split(" ", 1)[0]].append(k.split(" ", 1)[1])
    al_n, al_o = sum(len(a) for a in op.values()), sum(int(s[0]) <= today.year - 10 for a in op.values() for s in a)
    ex.write("v/all.json", {
        "nm": nm, "old": round(al_o / max(1, al_n) * 100),
        "made": today.isoformat(), "y0": Y0, "coh": coh, "chain": ["2021" if y1 >= "2023" else str(int(y1) - 2), y1, CHAIN_N], "cats": CATS,
        "k": {k: [round(a / b * 100, 1) if b else None, b, round(c / d * 100, 1) if d else None, d, round((a + c) / max(1, b + d) * 100, 1)] for k, (a, b, c, d) in K.items()},
        "all": round(al[0] / max(1, al[1]) * 100, 1), "fit": [n_fit, err]})
    ex.say("동네 알아보기", dict(st), "파일", len(sz), "가장 큰 파일 %dKB, 모두 %dKB" % (max(sz) // 1024, sum(sz) // 1024), "월세 식", n_fit, err, "%d초" % (time.time() - t0))
    if st["동"] < 3000 or al[1] < 50000:
        raise SystemExit("동네 알아보기 자료가 너무 적음")
    return D, out


if __name__ == "__main__":
    main()
