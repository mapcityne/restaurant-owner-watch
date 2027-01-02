# -*- coding: utf-8 -*-
"""floors.py와 rentcheck.py를 실제 자료로 시험(올리지 않음)"""
import json, os, collections
import export as ex, rentcheck as R
J0 = {r[0]: r[:] for r in R.rd("rows.json")["rows"]}
R.main()
J = R.rd("rows.json"); rows = J["rows"]
P = lambda *a: print(*[x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in a], flush=True)
P("결과", J.get("fit"), J.get("y1"), "추정", sum(len(r) > 12 for r in rows), "조사", sum(bool(r[5]) for r in rows), "모두", len(rows))
by = collections.Counter(r[0].split()[0] for r in rows if len(r) > 12); P("지역마다 추정", by)
v = sorted(r[6] for r in rows if len(r) > 12); P("추정 월세 분포", v[0], v[len(v) // 4], v[len(v) // 2], v[len(v) * 3 // 4], v[-1])
P("바뀐 폭", {k: [J0[k][6], r[6]] for r in rows for k in [r[0]] if k.startswith("대구 북구")})
D = R.rd("r/0.json")["dong"]; P("국우동", D["북구 국우동"].get("fl"), [r for r in rows if r[0] == "대구 북구 국우동"])
P("대구 층별", sum("fl" in o for o in D.values()), len(D), {k: o["fl"] for k, o in D.items() if "fl" in o and k.startswith(("북구", "중구"))})
P("따로 둔 달", {k: o["fl"]["m"] for k, o in D.items() if "m" in o.get("fl", {})})
