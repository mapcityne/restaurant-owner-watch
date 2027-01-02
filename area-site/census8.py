# -*- coding: utf-8 -*-
"""빠진 폐업 주소를 대구부터 채운 뒤 동네별 숫자를 다시 만들어 견줌(올리지 않음)"""
import json, os, size as Z
os.environ["FILL_AREAS"] = " ".join(Z.AREAS[:9]); os.environ["FILL_BUDGET_S"] = "300"
import fill, dongview as V, export as ex, collections
fill.main()
import area, living, near, owner_watch as ow, past
con, nc, pc = ow.db(), living.db(), past.db()
G, O, at, road = V.load(con, nc, pc, V.dt.date.today().strftime("%Y%m%d"))
D = {k: s for k, s in G.items()}
og = V.DD(V.C)
for lc, s in G.items():
    if s[2]: og[lc[4:8]][s[2].split()[0]] += 1
dg = {o for o, c in og.items() if c["대구"] > .9 * sum(c.values()) and sum(c.values()) > 200}
a, b = V.C(), V.C()
for lc, s in G.items():
    if lc[4:8] in dg: a[s[1][:4]] += 1; b[s[1][:4]] += bool(s[2])
print("대구 기관", len(dg), "닫은 해마다 동을 아는 비율", {y: [a[y], round(b[y] / a[y] * 100)] for y in sorted(a) if y >= "2016"})
for y0, y1 in (("2016", "2018"), ("2019", "2020"), ("2016", "2020"), ("2021", "2022"), ("2022", "2022"), ("2021", "2021")):
    c = V.DD(lambda: [0, 0])
    for s, x in V.cohort(G, O, y0, y1):
        if s[2].startswith("대구"):
            for k in (s[2], s[2].rsplit(" ", 1)[0], "대구"): c[k][0] += x; c[k][1] += 1
    print("연 해", y0, y1, {k: [round(c[k][0] / max(1, c[k][1]) * 100, 1), c[k][1]] for k in ["대구", "대구 북구"] + ["대구 북구 " + x for x in "국우동 학정동 동천동 구암동 읍내동 관음동 서변동 태전동 동변동 연경동 산격동 침산동 칠성동2가".split()] + ["대구 군위군 부계면", "대구 중구 동성로2가"]})
    if (y0, y1) in (("2016", "2020"), ("2021", "2022")): globals()["c%s" % y0] = {k: v for k, v in c.items() if k.count(" ") == 2 and v[1] >= 30}
K = [k for k in c2016 if k in c2021]; X = [c2016[k][0] / c2016[k][1] for k in K]; Y = [c2021[k][0] / c2021[k][1] for k in K]
mx, my = sum(X) / len(X), sum(Y) / len(Y); print("앞 시기와 뒤 시기의 닮은 정도", len(K), round(sum((x - mx) * (y - my) for x, y in zip(X, Y)) / (sum((x - mx) ** 2 for x in X) * sum((y - my) ** 2 for y in Y)) ** .5, 3))
con.close(); nc.close(); pc.close()
D, out = V.main()
for k in ("대구 북구 국우동", "대구 군위군 부계면", "대구 중구 동성로2가", "세종 나성동", "광주·전남 서구 상무동", "광주·전남 서구 치평동"):
    i, s, _ = D.get(k, (0, "", 0)); v = next((x[s] for f, x in out.items() if f.startswith("%d-" % i) and s in x), None); print("보기", k, json.dumps(v, ensure_ascii=False)[:9000 if "국우" in k or "부계" in k else 1500])
for i, r in enumerate(ex.REGS):
    L = [v for f, x in out.items() if f.split("-")[0] == str(i) for v in x.values()]; print(r, len(L), {a: sum(a in v for v in L) for a in ("c3", "w", "z", "whole")})
for k in ("북구 국우동", "군위군 부계면"):
    R = V.rd("r/0.json"); o = R["dong"][k]; print("동네", k, json.dumps(o, ensure_ascii=False)); print("학교", json.dumps([x for x in R["school"] if V.near.dist(x[1], x[2], *o["xy"]) < 1500] if hasattr(V.near, "dist") else [x for x in R["school"] if abs(x[1] - o["xy"][0]) < .014 and abs(x[2] - o["xy"][1]) < .017], ensure_ascii=False)); print("건물", json.dumps(V.rd("t/0.json").get(k), ensure_ascii=False)[:3500])
    cs = []
    for f in os.listdir(V.OUT + "/c"):
        v = V.rd("c/" + f); cs += [s[:5] for s in v["s"] if v["d"][s[6]] == "대구 " + k]
    print("가게", k, json.dumps([[s[0], round(s[1], 5), round(s[2], 5), s[3], s[4]] for s in cs], ensure_ascii=False))
A = V.rd("v/all.json"); A.pop("nm"); print("기준", json.dumps(A, ensure_ascii=False)); print("줄", json.dumps([r for r in V.rd("rows.json")["rows"] if r[0] == "대구 북구 국우동"], ensure_ascii=False)); print("넓은 값", json.dumps(V.rd("r/0.json")["area"].get("대구"), ensure_ascii=False)); print("사람", json.dumps(V.rd("people.json").get("대구 북구 국우동"), ensure_ascii=False)[:1200])
