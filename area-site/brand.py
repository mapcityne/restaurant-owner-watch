# -*- coding: utf-8 -*-
"""
공정거래위원회 가맹정보(정보공개서)에서 음식 브랜드별 숫자를 받음 → public/data/brand.json
{yr, rows: [[브랜드, 본사, 업종, 가맹점, 새로 연, 계약 끝난, 해지, 주인 바뀐, 한 해 평균 매출, 평당 매출, 가맹비, 교육비, 보증금, 그 밖, 합계,
  해마다 [[해, 가맹점, 새로 연, 계약 끝나거나 해지된, 주인 바뀐, 한 해 평균 매출, 창업비 합계]], 본사 {st 시작한 날, fin 재무, law 법 위반} 또는 0, 같은 본사 [음식 브랜드 수, 가맹점 합계, 다른 브랜드]]],
 ind: {업종: [브랜드 수, 가맹점, 폐점률 %, 평당 매출 가운데 값]}}
금액은 만원. 많은 순 300개에 업종마다 상위 20개를 더함. 받은 것은 people_cache/에 두고 20일마다 다시 받음. 열쇠는 찍지 않음.
export.py가 만든 가게 자료(c/*.json)에서 상호로 브랜드 가게를 세어 bs/<지역 번호>.json에 둠: {d: [동], b: {브랜드 번호: [동 번호, 몇 곳, ...]}}, bs/all.json: {브랜드 번호: 전국에서 찾은 수}
"""
import collections
import concurrent.futures
import json
import os
import re
import shutil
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
# 아래 셋은 활용신청이 되어 있을 때만 받음. 안 되어 있으면 본사 칸은 비움
LIST = "FftcBrandRlsInfo2_Service/getBrandinfo"                    # 브랜드 → 본부 번호, 가맹사업 시작한 날
FIN = "FftcjnghdqrtrsFnnrInfo3_Service/getjnghdqrtrsFnlttinfo2"    # 본사 재무
LAW = "FftcJnghdqrtrsExctvVioltInfo2_Service/getjnghdqrtrsLawVioltinfo"  # 법 위반 횟수
NAME = {"커피": "카페"}
VER = 2  # 담는 모양이 바뀌면 올림. 받아 둔 것이 옛 모양이면 다시 받음
# 정보공개서 이름과 간판 이름이 다른 곳
ALIAS = {"메가엠지씨커피": ["메가MGC커피", "메가커피", "메가엠지씨"], "비비큐": ["BBQ", "비비큐치킨"], "비에이치씨": ["BHC"], "파리바게뜨": ["파리바게트"], "배스킨라빈스": ["베스킨라빈스"], "던킨": ["던킨도너츠"], "투썸플레이스": ["투썸", "TWOSOME"], "뚜레쥬르": ["뚜레주르"], "본죽": ["본죽앤비빔밥", "본죽비빔밥"], "역전할머니맥주1982": ["역전할머니맥주", "역전할머니"],
         "텐퍼센트스페셜티커피": ["텐퍼센트"], "지코바양념치킨": ["지코바"], "불닭발땡초동대문엽기떡볶이": ["동대문엽기떡볶이", "엽기떡볶이", "동대문엽기"], "던킨던킨도너츠": ["던킨"], "피나치공": ["피자나라치킨공주"],
         "명랑시대쌀핫도그": ["명랑핫도그", "명랑시대"], "크라운호프보리장인": ["크라운호프", "크라운맥주"], "카페요아정": ["요아정", "요거트아이스크림의정석"], "카페만월경": ["만월경"], "바다양푼이동태탕찜": ["바다양푼이"], "오구피자": ["오구쌀피자"]}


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


def extra(path, yr, **kw):
    """활용신청이 필요한 자료. 못 받으면 None."""
    key, L, p = os.environ["DATA_GO_KR_KEY"], [], 1
    while True:
        u = BASE + path + "?" + urllib.parse.urlencode(dict(pageNo=p, numOfRows=1000, jngBizCrtraYr=yr, resultType="json", **kw)) + "&serviceKey=" + (key if "%" in key else urllib.parse.quote(key, safe=""))
        d, err = None, ""
        for i in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                    d = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                err = "HTTP %d" % e.code
                if e.code in (401, 403, 404):
                    break
            except (OSError, ValueError) as e:
                err = type(e).__name__
            time.sleep(2 * i + 1)
        if not d or str(d.get("resultCode", "00")) != "00":
            print("못 받음:", path.split("/")[0], yr, err or str((d or {}).get("resultMsg"))[:80])
            return None
        it = d.get("items") or []
        it = it.get("item", []) if isinstance(it, dict) else it
        L += it
        if not it or len(L) >= int(d.get("totalCount") or 0):
            if not kw:
                print("받음:", path.split("/")[0], yr, len(L))
            return L
        p += 1


def office(yr):
    """(브랜드, 대표 업종) → 본사 자료"""
    B = extra(LIST, yr)
    if not B:
        return {}
    F, fin = extra(FIN, yr), {}
    for x in F or []:
        k = x.get("jnghdqrtrsMnno")
        if k and x.get("fnlttWrtYn") != "N" and x.get("crrncyUnitCdNm") == "KR" and str(x.get("acntgYr") or "") >= str(fin.get(k, {}).get("acntgYr") or ""):
            fin[k] = x
    print("재무 단위:", collections.Counter((x.get("crrncyUnitCdNm"), x.get("fnlttWrtYn")) for x in F or []).most_common(8))
    out = collections.defaultdict(list)
    for x in B:
        m, o = x.get("jnghdqrtrsMnno"), {"st": str(x.get("jngBizStrtDate") or "")[:10], "m": x.get("jnghdqrtrsMnno")}
        if m in fin:
            o["fin"] = [fin[m].get(k) for k in ("acntgYr", "assetsAmtScopeVal", "caplAmtScopeVal", "debtAmtScopeVal", "slsAmtScopeVal", "bsnProfitAmtScopeVal", "thstrmNtpfAmtScopeVal", "crrncyUnitCdNm")]
        out[(x.get("brandNm") or "").strip()].append(o)
    return {k: v[0] for k, v in out.items() if len(v) == 1}


def laws(R, yr):
    """본사마다 한 번씩 물어야 하는 법 위반 횟수를 보여 줄 브랜드의 본사만 받음"""
    N = {r[16]["m"] for r in R if r[16] and r[16].get("m") and "law" not in r[16]}
    if not N:
        return
    one = lambda m: (m, extra(LAW, yr, jnghdqrtrsMnno=m))
    L = sorted(N)
    got = dict([one(L[0])])
    if got[L[0]] is not None or len(L) < 50:
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            got.update(ex.map(one, L[1:]))
    for r in R:
        x = got.get(r[16].get("m")) if r[16] else None
        if x:
            r[16]["law"] = [max(int(y.get(k) or 0) for y in x) for k in ("ftcCorecActnCnt", "cvlstFailrCnt", "petyAdjuCnt")]
    print("법 위반 횟수를 받은 본사 %d / %d, 기록이 있는 브랜드 %d" % (sum(bool(x) for x in got.values()), len(N), sum(any(r[16].get("law") or []) for r in R if r[16])))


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
    hist, byn = collections.defaultdict(dict), collections.defaultdict(lambda: collections.defaultdict(set))
    past = lambda y: [[x["brandNm"].strip(), x["corpNm"].strip(), y, x["frcsCnt"], x["newFrcsRgsCnt"], x["ctrtEndCnt"] + x["ctrtCncltnCnt"], x["nmChgCnt"], w(x["avrgSlsAmt"])] for x in rows(STAT, y)]

    def year(y):
        """지난해 숫자는 바뀌지 않으므로 한 번만 받아 둠"""
        fn = os.path.join(os.path.dirname(KEEP), "brand-%d.json" % y)
        if os.path.exists(fn):
            with open(fn, encoding="utf-8") as f:
                return json.load(f)
        try:
            L = past(y)
            k = {(x["brandNm"].strip(), x["corpNm"].strip()): w(x["smtnAmt"]) for x in rows(COST, y)}
        except OSError as e:
            print("::warning::%d년 프랜차이즈 자료를 못 받음: %s" % (y, e))
            return []
        L = [x + [k.get((x[0], x[1]), 0)] for x in L]
        os.makedirs(os.path.dirname(fn), exist_ok=True)
        with open(fn, "w", encoding="utf-8") as f:
            json.dump(L, f, ensure_ascii=False, separators=(",", ":"))
        print("%d년 %d개" % (y, len(L)), flush=True)
        return L
    now = [[x["brandNm"].strip(), x["corpNm"].strip(), yr, x["frcsCnt"], x["newFrcsRgsCnt"], x["ctrtEndCnt"] + x["ctrtCncltnCnt"], x["nmChgCnt"], w(x["avrgSlsAmt"]), w(C.get((x["brandNm"], x["corpNm"]), {}).get("smtnAmt"))] for x in S]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for L in [now, *ex.map(year, range(yr - 4, yr))]:
            for b, c, y, *v in L:
                hist[b, c][y] = [y, *v]
                byn[b][y].add(c)
    off = office(yr)
    A, ind = [], collections.defaultdict(list)
    for x in {(x["brandNm"], x["corpNm"]): x for x in S}.values():
        c, k = C.get((x["brandNm"], x["corpNm"]), {}), NAME.get(x["indutyMlsfcNm"].strip(), x["indutyMlsfcNm"].strip())
        r = [x["brandNm"].strip(), x["corpNm"].strip(), k, x["frcsCnt"], x["newFrcsRgsCnt"], x["ctrtEndCnt"], x["ctrtCncltnCnt"], x["nmChgCnt"], w(x["avrgSlsAmt"]), w(x["arUnitAvrgSlsAmt"])]
        r += [w(c.get(i)) for i in ("jngBzmnJngAmt", "jngBzmnEduAmt", "jngBzmnAssrncAmt", "jngBzmnEtcAmt", "smtnAmt")]
        b, H = r[0], dict(hist[r[0], r[1]])
        for y, cs in byn[b].items():  # 본사 이름이 바뀐 해는 브랜드 이름으로 이음(같은 이름이 하나뿐일 때)
            if y not in H and len(cs) == 1:
                H[y] = hist[b, next(iter(cs))][y]
        r += [[H[y] for y in sorted(H)], off.get(b) or 0]
        A.append(r)
        ind[k].append(r)
    A.sort(key=lambda r: -r[3])
    corp = collections.defaultdict(list)
    for r in A:
        corp[r[1]].append(r)
    for r in A:
        r.append([len(corp[r[1]]), sum(x[3] for x in corp[r[1]]), [x[0] for x in corp[r[1]] if x is not r][:4]])
    pick = {id(r) for r in A[:300]}
    for L in ind.values():
        pick |= {id(r) for r in sorted(L, key=lambda r: -r[3])[:20] if r[3] >= 20}
    out = {"ver": VER, "yr": yr, "all": len(A), "at": time.strftime("%Y-%m-%d"), "rows": [r for r in A if id(r) in pick], "ind": {}}
    for k, L in sorted(ind.items(), key=lambda x: -sum(r[3] for r in x[1])):
        n, e = sum(r[3] for r in L), sum(r[5] + r[6] for r in L)
        py = [r[9] for r in L if r[3] >= 10 and r[9]]
        out["ind"][k] = [len(L), n, round(e / max(1, n + e) * 100, 1), round(statistics.median(py)) if py else 0]
    return out


norm = lambda s: re.sub(r"[^0-9A-Z가-힣]", "", (s or "").upper().replace("&", "앤"))


def names_of(b):
    """브랜드 이름 → 상호 앞부분으로 쓸 이름들"""
    m = re.match(r"([^(]+)(?:\((.+)\))?", b)
    base = [m.group(1)] + ([m.group(2)] if m.group(2) else []) if m else [b]
    L = [norm(x) for x in base] + [norm(x) for x in ALIAS.get(norm(base[0]), [])]
    return [x for x in dict.fromkeys(L) if len(x) >= 2]


def stores(d):
    """상가정보 상호로 브랜드 가게를 셈. 상호가 이름으로 시작하는 곳만. 공정위 가맹점 수와 많이 다르면 이름이 겹치거나 다른 것이라 뺌."""
    C = os.path.join(HERE, "public", "data", "c")
    out = os.path.join(HERE, "public", "data", "bs")
    shutil.rmtree(out, ignore_errors=True)
    if not os.path.isdir(C) or not d["rows"]:
        return
    with open(os.path.join(HERE, "public", "data", "rows.json"), encoding="utf-8") as f:
        regs = [r[0] for r in json.load(f)["regs"]]
    P = collections.defaultdict(list)  # 첫 두 글자 → [(이름, 브랜드, 짧은 이름인지)]
    for i, r in enumerate(d["rows"]):
        N = names_of(r[0])
        short = [re.sub("(커피|치킨|피자|떡볶이|버거|도시락|분식|김밥)$", "", x) for x in N]
        for x in N:
            P[x[:2]].append((x, i, 0))
        for x in short:
            if x not in N and len(x) >= 2:
                P[x[:2]].append((x, i, 1))
    for L in P.values():
        L.sort(key=lambda x: (-len(x[0]), x[2]))
    full, near = collections.Counter(), collections.Counter()
    G = [collections.defaultdict(collections.Counter) for _ in range(2)]
    for fn in os.listdir(C):
        with open(os.path.join(C, fn), encoding="utf-8") as f:
            v = json.load(f)
        for s in v["s"]:
            nm, dong = norm(s[3]), v["d"][s[6]]
            hit = next((x for x in P.get(nm[:2], ()) if nm.startswith(x[0])), None)
            if hit:
                (near if hit[2] else full)[hit[1]] += 1
                if dong:
                    G[hit[2]][hit[1]][dong] += 1
    tot, by = {}, collections.defaultdict(dict)
    for i, r in enumerate(d["rows"]):
        a, b, n = full[i], full[i] + near[i], max(1, r[3])
        use = 1 if b != a and abs(b / n - 1) < abs(a / n - 1) else 0
        c = b if use else a
        if not .6 <= c / n <= 1.4:
            continue
        tot[i] = [c, [x for x in names_of(r[0])][:5] + ([re.sub("(커피|치킨|피자|떡볶이|버거|도시락|분식|김밥)$", "", x) for x in names_of(r[0])] if use else [])]
        for dong, m in (G[0][i] + G[1][i] if use else G[0][i]).items():
            by[dong.split(" ", 1)[0]].setdefault(i, {})[dong] = m
    os.makedirs(out)
    size = 0
    for n, g in enumerate(regs):
        D, o = {}, {}
        for i, x in by.get(g, {}).items():
            o[i] = [y for dong, m in sorted(x.items(), key=lambda z: -z[1]) for y in (D.setdefault(dong, len(D)), m)]
        with open(os.path.join(out, "%d.json" % n), "w", encoding="utf-8") as f:
            json.dump({"d": [x.split(" ", 1)[-1] for x in D], "b": o}, f, ensure_ascii=False, separators=(",", ":"))
        size += os.path.getsize(os.path.join(out, "%d.json" % n))
    with open(os.path.join(out, "all.json"), "w", encoding="utf-8") as f:
        json.dump(tot, f, ensure_ascii=False, separators=(",", ":"))
    print("동네별 브랜드 가게: 센 브랜드 %d / %d, 파일 %dKB" % (len(tot), len(d["rows"]), size // 1024))
    print("많은 브랜드:", ", ".join("%s %d/%d%s" % (r[0][:12], full[i], r[3], "+%d" % near[i] if near[i] else "") + ("" if i in tot else " 뺌") for i, r in enumerate(d["rows"][:80])))


def main():
    old = None
    if os.path.exists(KEEP):
        with open(KEEP, encoding="utf-8") as f:
            old = json.load(f)
    if not old or old.get("ver") != VER or time.time() - os.path.getmtime(KEEP) > 20 * 86400:
        try:
            old = make()
            os.makedirs(os.path.dirname(KEEP), exist_ok=True)
            with open(KEEP, "w", encoding="utf-8") as f:
                json.dump(old, f, ensure_ascii=False, separators=(",", ":"))
        except OSError as e:
            print("::warning::프랜차이즈 자료를 못 받음: %s" % e)
    if old and old.get("ver") == VER and not any(r[16] and "law" in r[16] for r in old["rows"]) and os.environ.get("DATA_GO_KR_KEY"):  # 활용신청이 되면 본사 자료를 채움
        off = office(old["yr"])
        if off:
            for r in old["rows"]:
                r[16] = off.get(r[0]) or 0
    miss = lambda: sum(bool(r[16]) and "law" not in r[16] for r in old["rows"])
    if old and old.get("ver") == VER and miss() and os.environ.get("DATA_GO_KR_KEY"):  # 지난번에 끊겨서 못 받은 본사만 다시
        n = miss()
        laws(old["rows"], old["yr"])
        if miss() < n:
            t = os.path.getmtime(KEEP)
            with open(KEEP, "w", encoding="utf-8") as f:
                json.dump(old, f, ensure_ascii=False, separators=(",", ":"))
            os.utime(KEEP, (t, t))  # 20일마다 새로 받는 때는 그대로
    if not old:
        old = {"yr": 0, "all": 0, "at": "", "rows": [], "ind": {}}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(old, f, ensure_ascii=False, separators=(",", ":"))
    print("프랜차이즈 %s년: 음식 브랜드 %d개 가운데 %d개" % (old["yr"], old["all"], len(old["rows"])))
    print(json.dumps(old["ind"], ensure_ascii=False))
    for r in old["rows"][:3]:
        print(r)
    print("본사 자료가 있는 브랜드", sum(bool(r[16]) for r in old["rows"] if len(r) > 16), "다섯 해가 다 있는 브랜드", sum(len(r[15]) == 5 for r in old["rows"] if len(r) > 15))
    stores(old)


if __name__ == "__main__":
    sys.exit(main())
