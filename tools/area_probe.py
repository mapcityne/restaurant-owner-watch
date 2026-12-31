# -*- coding: utf-8 -*-
"""기획안 화면에 쓸 대구 실제 숫자를 동마다 센 값으로만 찍어 봄(대표자 이름 없음). 올리지 않음."""
import collections, json, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [R, os.path.join(R, "area-site")]
import export, living, near, past
export.main()
D = json.load(open(os.path.join(export.OUT, "daegu.json"), encoding="utf-8"))
nc = living.db()
codes = living.bjd_of(nc, {living.dkey(d) for d in D["dong"]})
by = {str(c): d for d in D["dong"] for c in codes.get(living.dkey(d), [])}
off = {int(x) for x in D["off"]}
cnt = collections.defaultdict(collections.Counter)
miss = 0
for i, cat, pnu in nc.execute("SELECT id, cat, pnu FROM shop WHERE sido='27'"):
    if i in off:
        continue
    c = str(pnu)[:10] if pnu else ""
    d = by.get(c) or by.get(c[:8] + "00")
    if d:
        cnt[d][near.CATS[cat]] += 1
    else:
        miss += 1
print("동을 못 찾은 가게", miss, "합", sum(sum(c.values()) for c in cnt.values()))
print("과거폐업", past.have(), past.progress())
out = []
for d, c in cnt.items():
    n = sum(c.values()); x = D["dong"][d]; a = D["reb"]["area"].get(x.get("rent"), {})
    if n >= 100:
        out.append([d.replace("대구광역시 ", ""), n, c["카페"], c["빵·디저트"], c["한식"], c["치킨"], x["open"], x["closed"], sum(x["ppl"][1]) if "ppl" in x else None,
                    (x.get("rent") or "").split(">")[-1], a.get("r"), a.get("v")])
print("ROW " + json.dumps(sorted(out, key=lambda r: -r[1]), ensure_ascii=False))
print("AVG " + json.dumps([D["reb"]["area"].get("대구"), D["reb"]["q"], D["made"], D["since"]], ensure_ascii=False))
# 한 건물에서 문 닫은 음식점: 시안 자리 둘레 150m
pc = past.db()
gone = collections.defaultdict(list)
for b, prms, dt_ in pc.execute("SELECT bldg, prms, dt FROM gone WHERE bldg IS NOT NULL"):
    gone[b].append((prms, dt_))
L = {}
for rk, lat, lon, rd in nc.execute("SELECT rk, lat, lon, rd FROM shop WHERE sido='27'"):
    m = ((lat - 35.862227) * 110950) ** 2 + ((lon - 128.60407) * 90200) ** 2
    if m < 150 ** 2 and rk in gone:
        L[rk] = [rd, round(m ** .5), sorted(gone[rk], key=lambda x: x[1])]
print("BLD " + json.dumps(sorted(L.values(), key=lambda x: -len(x[2]))[:8], ensure_ascii=False))

# 3년 생존: 대구에서 해마다 허가받은 음식점 가운데 세 해를 넘긴 곳(대구인지는 인허가번호의 기관 번호로 봄)
import datetime as dt, re
import area, opened, owner_watch as ow
con = ow.db()
gone_ids = {l for l, in pc.execute("SELECT lcns FROM gone")} | {l for l, in con.execute("SELECT lcns_no FROM closures")}
act, last = {}, con.execute("SELECT MAX(last_seen) FROM shop_hist").fetchone()[0]
for lc, nm, ad, ind, seen in con.execute("SELECT lcns_no, bssh_nm, addr, induty, last_seen FROM shop_hist ORDER BY last_seen"):
    if ow.region_of(ad) == "대구" and (ind or "").strip() in past.KINDS:
        act[lc] = (nm, area.dong_of(ad))
inst = collections.Counter(l[4:7] for l in act if len(l) == 11)
print("SURV0", past.have(), past.progress(), "영업 목록", len(act), "번호 길이", collections.Counter(map(len, act)).most_common(3), "기관", inst.most_common(15))
allc, dgc, gu = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
for lc, ad in con.execute("SELECT DISTINCT lcns_no, addr FROM shop_hist"):
    if len(lc) == 11:
        k = lc[4:8]; allc[k] += 1
        if ow.region_of(ad) == "대구":
            dgc[k] += 1; gu[k][(ad.split() + ["", ""])[1]] += 1
print("CODE", [(k, n, allc[k], round(n / allc[k], 3), gu[k].most_common(2)) for k, n in dgc.most_common(24)])
codes_i = {k for k, n in dgc.items() if n >= 50 and n / allc[k] >= .97}
print("CODEUSE", len(codes_i), sum(dgc[k] for k in codes_i), sum(dgc.values()))
at = {}
for rk, lk, pnu in nc.execute("SELECT rk, lk, pnu FROM shop WHERE sido='27'"):
    c = str(pnu)[:10] if pnu else ""
    d = by.get(c) or by.get(c[:8] + "00")
    if d:
        at.setdefault(rk, d); at.setdefault(lk, d)
def nmcat(n):
    low = (n or "").lower()
    for w, c in opened.BY_NAME:
        if re.search(w, low):
            return c
    return "그 밖"
D3, C3, miss3, tot3 = collections.defaultdict(lambda: [0] * 4), collections.defaultdict(lambda: [0] * 4), 0, 0
Y = collections.defaultdict(lambda: [0, 0])
def add(dong, cat, y, ok):
    j = 0 if y <= 2021 else 2
    for t in (D3[dong], C3[cat]):
        t[j] += 1; t[j + 1] += ok
    Y[y][0] += 1; Y[y][1] += ok
seen = set()
for lc, nm, b, d_, prms, dg in pc.execute("SELECT lcns, name, bldg, dt, prms, dong FROM gone WHERE prms>='20190101' AND prms<'20240101'"):
    if len(lc) != 11 or lc[4:8] not in codes_i or d_ < prms:
        continue
    g = dg if dg in D["dong"] else at.get(b)
    tot3 += 1; miss3 += not g
    seen.add(lc); add(g or "?", nmcat(nm), int(prms[:4]), past.months(prms, d_) >= 36)
for lc, (nm, dg) in act.items():
    if lc not in gone_ids and len(lc) == 11 and lc[4:8] in codes_i and "2019" <= lc[:4] <= "2023":
        add(dg if dg in D["dong"] else "?", nmcat(nm), int(lc[:4]), 1)
G = collections.defaultdict(lambda: [0, 0])
for lc, b, dg in pc.execute("SELECT lcns, bldg, dong FROM gone WHERE prms>='20190101' AND prms<'20240101'"):
    if len(lc) == 11 and lc[4:8] in codes_i:
        g = gu[lc[4:8]].most_common(1)[0][0]; G[g][0] += 1; G[g][1] += bool(dg in D["dong"] or at.get(b))
print("SURVG 구마다 문 닫은 곳과 동을 아는 곳", dict(G))
print("SURV1 문 닫은 곳", tot3, "동 모름", miss3, "해마다", {y: [n, k, round(k / n, 3)] for y, (n, k) in sorted(Y.items())})
print("SURVC", json.dumps({k: v for k, v in C3.items()}, ensure_ascii=False))
print("SURVD", json.dumps({k.replace("대구광역시 ", ""): v for k, v in D3.items() if v[0] + v[2] >= 30}, ensure_ascii=False))
print("CATS", json.dumps(near.CATS, ensure_ascii=False))
print("CNT", json.dumps({d.replace("대구광역시 ", ""): [c[k] for k in near.CATS] for d, c in cnt.items() if sum(c.values()) >= 150}, ensure_ascii=False))
