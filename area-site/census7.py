# -*- coding: utf-8 -*-
"""'동네 알아보기' 자료를 만들어 보고 숫자를 확인함(올리지 않음)"""
import collections, json, statistics as S
import dongview as V, export as ex, living, near
D, out = V.main()
F = {(f, k): v for f, x in out.items() for k, v in x.items()}
full = {r + " " + k: F.get((f, k)) for (f, k) in F for r in [ex.REGS[int(f.split("-")[0])]]}
for k in ("대구 북구 국우동", "대구 군위군 부계면", "대구 중구 동성로2가", "경기 성남시 분당구 서현동", "경기 화성시 동탄구 신동", "세종 나성동", "서울 마포구 서교동"): print("보기", k, json.dumps(full.get(k), ensure_ascii=False)[:2600])
print("기준", json.dumps(json.load(open(ex.OUT + "/v/all.json", encoding="utf-8")), ensure_ascii=False))
bad = collections.Counter()
for k, v in full.items():
    o = D[k][2]
    bad["길 합이 영업 수보다 큼"] += sum(r[1] for r in v["rd"]) > v["n"]; bad["구역 합이 큼"] += sum(z[3] for z in v.get("z", [])) > v["n"]; bad["비율이 0~100 밖"] += any(k2 in v and not 0 <= v[k2][0] <= 100 for k2 in ("c3", "g3", "s3"))
    bad["월세가 이상함"] += "w" in v and not 1 <= v["w"] <= 60; bad["순위 밖"] += any(len(c) > 2 and not 0 <= c[4] <= 100 for c in v["ct"]); bad["이름 없는 구역"] += any(not z[0] for z in v.get("z", []))
print("이상한 것", dict(bad), "동", len(full))
for i, r in enumerate(ex.REGS):
    L = [v for (f, _), v in F.items() if f.split("-")[0] == str(i)]; print(r, len(L), {a: sum(a in v for v in L) for a in ("c3", "g3", "w", "z")}, "길", sum(bool(v["rd"]) for v in L), "길 좌표", round(sum(len(x) > 6 for v in L for x in v["rd"]) / max(1, sum(len(v["rd"]) for v in L)), 3))
nc = living.db()
a = collections.Counter(str(p)[:5] for p, in nc.execute("SELECT pnu FROM land") if str(p)[:2] in ("29", "46", "12")); b = collections.Counter(str(p)[:5] for p, in nc.execute("SELECT pnu FROM shop WHERE pnu IS NOT NULL") if str(p)[:2] in ("29", "46", "12"))
print("땅값 번호", a.most_common(40)); print("가게 번호", b.most_common(40))
c = collections.Counter(str(p)[:2] for p, in nc.execute("SELECT pnu FROM shop WHERE pnu IS NOT NULL")); print("가게 시도 번호", dict(c)); print("땅값 시도 번호", dict(collections.Counter(str(p)[:2] for p, in nc.execute("SELECT pnu FROM land"))))
p = {str(c)[:10]: k for c, k in nc.execute("SELECT code, k FROM ppl") if k.split()[0] == "광주·전남"}; print("인구표 번호", sorted({(c[:5], k.rsplit(" ", 1)[0]) for c, k in p.items()})[:40])
la, sh = {str(x)[:10] for x, in nc.execute("SELECT pnu FROM land") if str(x)[:2] in ("29", "46")}, {str(x)[:10] for x, in nc.execute("SELECT pnu FROM shop WHERE pnu IS NOT NULL") if str(x)[:2] == "12"}
print("뒤 다섯 자리 맞춤", len(la), len(sh), sorted(la)[:5], sorted(sh)[:5])
