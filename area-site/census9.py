# -*- coding: utf-8 -*-
"""석 달 폐업 비율을 음식점끼리 맞춰 다시 셈(올리지 않음)"""
import json, os, size as Z
os.environ["FILL_AREAS"] = " ".join(Z.AREAS[:9]); os.environ["FILL_BUDGET_S"] = "300"
import fill, dongview as V, export as ex, collections
fill.main()
import area, living, near, owner_watch as ow, past
con, nc, pc = ow.db(), living.db(), past.db()
t = V.dt.date.today(); since = (t - V.dt.timedelta(days=90)).strftime("%Y%m%d"); J = lambda *a: print(*[x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in a], flush=True)
sh = {r[0] for r in con.execute("SELECT lcns_no FROM closures")}
c, g = V.C(), V.C()
for lc, ad, ind in con.execute("SELECT lcns_no, addr, induty FROM shop_hist"):
    if lc not in sh: c[ind] += 1; g[ind] += ex.dong(ad) == "대구 북구 국우동"
J("업종 전국", c.most_common(12)); J("업종 국우동", g.most_common(12))
before = {r[0]: r[3:5] for r in V.rd("rows.json")["rows"]}
f0 = lambda R: round(sum(x[1] for x in R) / max(1, sum(x[0] + x[1] for x in R)) * 100, 2)
J("전: 추천 동네 전국", f0(before.values()), "대구", f0([v for k, v in before.items() if k.startswith("대구")]), "북구", f0([v for k, v in before.items() if k.startswith("대구 북구")]), "국우동", before.get("대구 북구 국우동"))
G, O, at, road = V.load(con, nc, pc, t.strftime("%Y%m%d"))
m = [s for s in G.values() if s[1] >= since]; J("주소를 몰라도 모두 센 전국", len(O), len(m), round(len(m) / (len(O) + len(m)) * 100, 2), "동을 아는 것", sum(bool(s[2]) for s in m))
og = V.DD(V.C)
for s, lc in ((s, lc) for lc, s in O.items()):
    if s[2]: og[lc[4:8]][s[2].split()[0]] += 1
home = {o: c.most_common(1)[0][0] for o, c in og.items()}
a = V.DD(lambda: [0, 0, 0])
for lc, s in O.items(): a[home.get(lc[4:8], "?")][0] += 1
for lc, s in G.items():
    if s[1] >= since: a[home.get(lc[4:8], "?")][1] += 1; a[home.get(lc[4:8], "?")][2] += bool(s[2])
J("지역마다 [영업, 석 달 닫음, 그중 동 앎]", {k: v + [round(v[1] / (v[0] + v[1]) * 100, 2)] for k, v in a.items()})
J("국우동 석 달", sorted([s[1], s[0], s[5]] for s in G.values() if s[1] >= since and s[2] == "대구 북구 국우동"), "영업", sum(s[2] == "대구 북구 국우동" for s in O.values()))
con.close(); nc.close(); pc.close()
D, out = V.main()
R = V.rd("rows.json")["rows"]; f1 = lambda p: f0([r[3:5] for r in R if r[0].startswith(p)]); af = {r[0]: r[3:5] for r in R}
J("뒤: 전국", f1(""), {r: f1(r + " ") for r in ex.REGS}); J("북구", f1("대구 북구 "), {k[6:]: v for k, v in af.items() if k.startswith("대구 북구 ")}); J("국우동", af.get("대구 북구 국우동"), [r for r in R if r[0] == "대구 북구 국우동"])
hi = sorted((v[1] / sum(v), k) for k, v in af.items() if k.startswith("대구 ") and sum(v) >= 100); J("대구 100곳 넘는 동네 가운데 국우동 차례", [i for i, (_, k) in enumerate(hi[::-1]) if k == "대구 북구 국우동"], len(hi), hi[-8:])
J("월세를 추정으로 바꾼 줄", sum(len(r) > 12 for r in R), len(R))
