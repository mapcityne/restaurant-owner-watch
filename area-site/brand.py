# -*- coding: utf-8 -*-
"""
공정거래위원회 가맹정보(정보공개서)에서 음식 브랜드별 가맹점 수, 폐점률, 평균 매출, 창업비를 받음 → public/data/brand.json
{yr, rows: [[브랜드, 본사, 업종, 가맹점, 새로 연, 계약 끝난, 해지, 주인 바뀐, 한 해 평균 매출, 평당 매출, 가맹비, 교육비, 보증금, 그 밖, 합계]], ind: {업종: [브랜드 수, 가맹점, 폐점률 %, 평당 매출 가운데 값]}}
금액은 만원. 많은 순 100개에 업종마다 상위 10개를 더함. 받은 것은 people_cache/에 두고 20일마다 다시 받음. 열쇠는 찍지 않음.
"""
import collections
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = os.path.join(HERE, "people_cache", "brand.json")
OUT = os.path.join(HERE, "public", "data", "brand.json")
BASE = "https://apis.data.go.kr/1130000/"
STAT = "FftcBrandFrcsStatsService/getBrandFrcsStats"   # 가맹점 수, 새로 연 곳, 계약 종료·해지, 명의 변경, 평균 매출
COST = "FftcBrandFntnStatsService/getBrandFntnStats"   # 가맹비, 교육비, 보증금, 그 밖의 비용
NAME = {"커피": "카페"}


def call(path, yr, page):
    key = os.environ["DATA_GO_KR_KEY"]
    u = BASE + path + "?" + urllib.parse.urlencode(dict(pageNo=page, numOfRows=1000, yr=yr, resultType="json")) + "&serviceKey=" + (key if "%" in key else urllib.parse.quote(key, safe=""))
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                d = json.loads(r.read())
            if d.get("resultCode") == "00":
                return d
            err = d.get("resultMsg")
        except (OSError, ValueError) as e:
            err = type(e).__name__
        time.sleep(2 * i + 1)
    raise OSError("%s %s쪽 %s" % (path.split("/")[1], page, err))


def rows(path, yr):
    L, p = [], 1
    while True:
        d = call(path, yr, p)
        it = d.get("items") or []
        L += it
        if not it or len(L) >= d["totalCount"]:
            return [x for x in L if x["indutyLclasNm"] == "외식"]
        p += 1


def make():
    yr = time.localtime().tm_year
    for yr in (yr, yr - 1, yr - 2):  # 가장 최근에 나온 해. 새해 초에는 아직 비어 있음
        S = rows(STAT, yr)
        if sum(x["frcsCnt"] for x in S) > 100000:
            break
    else:
        raise OSError("가맹점 수가 비어 있음")
    C = {(x["brandNm"], x["corpNm"]): x for x in rows(COST, yr)}
    w = lambda v: round((v or 0) / 10)  # 천원 → 만원
    A, ind = [], collections.defaultdict(list)
    for x in {(x["brandNm"], x["corpNm"]): x for x in S}.values():
        c, k = C.get((x["brandNm"], x["corpNm"]), {}), NAME.get(x["indutyMlsfcNm"].strip(), x["indutyMlsfcNm"].strip())
        r = [x["brandNm"].strip(), x["corpNm"].strip(), k, x["frcsCnt"], x["newFrcsRgsCnt"], x["ctrtEndCnt"], x["ctrtCncltnCnt"], x["nmChgCnt"], w(x["avrgSlsAmt"]), w(x["arUnitAvrgSlsAmt"])]
        r += [w(c.get(i)) for i in ("jngBzmnJngAmt", "jngBzmnEduAmt", "jngBzmnAssrncAmt", "jngBzmnEtcAmt", "smtnAmt")]
        A.append(r)
        ind[k].append(r)
    A.sort(key=lambda r: -r[3])
    pick = {id(r) for r in A[:100]}
    for L in ind.values():
        pick |= {id(r) for r in sorted(L, key=lambda r: -r[3])[:10] if r[3] >= 30}
    out = {"yr": yr, "all": len(A), "at": time.strftime("%Y-%m-%d"), "rows": [r for r in A if id(r) in pick], "ind": {}}
    for k, L in sorted(ind.items(), key=lambda x: -sum(r[3] for r in x[1])):
        n, e = sum(r[3] for r in L), sum(r[5] + r[6] for r in L)
        py = [r[9] for r in L if r[3] >= 10 and r[9]]
        out["ind"][k] = [len(L), n, round(e / max(1, n + e) * 100, 1), round(statistics.median(py)) if py else 0]
    return out


def main():
    old = None
    if os.path.exists(KEEP):
        with open(KEEP, encoding="utf-8") as f:
            old = json.load(f)
    if not old or time.time() - os.path.getmtime(KEEP) > 20 * 86400:
        try:
            old = make()
            os.makedirs(os.path.dirname(KEEP), exist_ok=True)
            with open(KEEP, "w", encoding="utf-8") as f:
                json.dump(old, f, ensure_ascii=False, separators=(",", ":"))
        except OSError as e:
            print("::warning::프랜차이즈 자료를 못 받음: %s" % e)
    if not old:
        old = {"yr": 0, "all": 0, "at": "", "rows": [], "ind": {}}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(old, f, ensure_ascii=False, separators=(",", ":"))
    print("프랜차이즈 %s년: 음식 브랜드 %d개 가운데 %d개" % (old["yr"], old["all"], len(old["rows"])))
    print(json.dumps(old["ind"], ensure_ascii=False))
    for r in old["rows"][:12]:
        print(r)


if __name__ == "__main__":
    sys.exit(main())
