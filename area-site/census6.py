# -*- coding: utf-8 -*-
"""주소가 빠진 폐업을 행정안전부 인허가 자료로 채울 수 있는지 대구 북구로 시험(몇십 번만 부름, 합친 숫자만 찍음)"""
import collections, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import area, near, past, owner_watch as ow
K = (os.environ.get("DATA_GO_KR_KEY") or "").strip(); K = K if "%" in K else urllib.parse.quote(K, safe="")
T0 = time.time(); say = lambda *a: print("#%d" % (time.time() - T0), *a, flush=True)

def call(svc, cond, page=1, rows=100):
    u = "https://apis.data.go.kr/1741000/%s/info?serviceKey=%s&pageNo=%d&numOfRows=%d&returnType=json" % (svc, K, page, rows)
    for (f, op), v in cond.items(): u += "&cond%%5B%s%%3A%%3A%s%%5D=%s" % (f, op, urllib.parse.quote(v))
    for w in (1, 3, 6, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(u.replace("/info?", "/info_v2?") if svc.endswith("_v2") else u, headers={"User-Agent": ow.UA}), timeout=25) as r: d = json.loads(r.read().decode())["response"]
            b = d.get("body") or {}; it = b.get("items") or []; it = it.get("item") or [] if isinstance(it, dict) else it
            return (it if isinstance(it, list) else [it]), int(b.get("totalCount") or 0), (d.get("header") or {}).get("resultCode")
        except urllib.error.HTTPError as ex: why = "HTTP %d" % ex.code
        except Exception as ex: why = type(ex).__name__
        time.sleep(w)
    return [], -1, why

def main():
    A = {("OPN_ATMY_GRP_CD", "EQ"): "3450000"}
    for svc in ("general_restaurants_v2", "rest_cafes_v2"):
        for c in ("01", "02", "03", "04", "05"):
            L, n, w = call(svc, {**A, ("SALS_STTS_CD", "EQ"): c}, 1, 5); say(svc, "상태", c, n, w, L and (L[0].get("SALS_STTS_NM"), sorted(k for k in L[0] if L[0][k])))
    got = {}
    for svc in ("general_restaurants_v2", "rest_cafes_v2"):
        for cond in ({("CLSBIZ_YMD", "GTE"): "2022-01-01"}, {("CLSBIZ_YMD", "GTE"): "20220101"}):
            L, n, w = call(svc, {**A, ("SALS_STTS_CD", "EQ"): "03", **cond}, 1, 5); say(svc, "닫은 날 조건", list(cond.values()), n, w, [re.sub(r"\d", "9", str(x.get("CLSBIZ_YMD"))) for x in L[:3]])
        L, n, w = call(svc, {**A, ("SALS_STTS_CD", "EQ"): "03"}); pg = min(90, -(-n // 100)); rows = list(L)
        for p in range(2, pg + 1):
            if time.time() - T0 > 420: break
            rows += call(svc, {**A, ("SALS_STTS_CD", "EQ"): "03"}, p)[0]
        y = collections.Counter(); ad = collections.Counter()
        for r in rows:
            z = re.sub(r"\D", "", str(r.get("CLSBIZ_YMD") or "")); a = r.get("ROAD_NM_ADDR") or ""; b = r.get("LOTNO_ADDR") or ""
            y[z[:4]] += 1; ad[z[:4]] += bool(area.dong_of(a) or area.dong_of(b) or re.search(r"\S+동\s", b)); got[near.norm(r.get("BPLC_NM") or ""), z] = (a, b)
        say(svc, "받은 폐업", len(rows), "/", n, {k: [y[k], ad[k]] for k in sorted(y) if k >= "2016"})
    pc = past.db(); con = ow.db(); miss = C = collections.Counter(); ok = collections.Counter(); org = set()
    og = collections.Counter(lc[4:8] for lc, ad in con.execute("SELECT lcns_no, addr FROM shop_hist") if "대구광역시 북구" in (ad or ""))
    tot = collections.Counter(lc[4:8] for lc, in con.execute("SELECT lcns_no FROM shop_hist")); org = {o for o, n in og.items() if n >= 100 and n / tot[o] > .9}
    for lc, nm, z, b, d in pc.execute("SELECT lcns, name, dt, bldg, dong FROM gone WHERE dt>='20160101'"):
        if lc[4:8] in org and (d in ("", "?") or d is None):
            miss[z[:4]] += 1; ok[z[:4]] += (near.norm(nm), z) in got
    say("북구 기관", len(org), "동을 모르는 폐업 가운데 이름과 닫은 날이 같은 것", {k: [miss[k], ok[k]] for k in sorted(miss) if k < "2028"})
    seen = {n for n, _ in got}; ok2 = collections.Counter()
    for lc, nm, z, b, d in pc.execute("SELECT lcns, name, dt, bldg, dong FROM gone WHERE dt>='20160101'"):
        if lc[4:8] in org and (d in ("", "?") or d is None): ok2[z[:4]] += near.norm(nm) in seen
    say("이름만 같은 것", dict(ok2))
if __name__ == "__main__": main()
