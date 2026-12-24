import json, os, re, urllib.parse, urllib.request
K = {k: (os.environ.get(k) or "").strip() for k in ("DATA_GO_KR_KEY", "VWORLD_KEY", "REB_KEY")}
print({k: bool(v) for k, v in K.items()})
def hide(t):
    for v in K.values():
        if v:
            t = t.replace(v, "***").replace(urllib.parse.quote(v, safe=""), "***")
    return t
def get(name, url, n=1500, head=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=dict({"User-Agent": "Mozilla/5.0"}, **(head or {}))), timeout=40) as r:
            t = r.read().decode("utf-8", "replace")
        print("==", name, len(t)); print(hide(t[:n])); return t
    except Exception as ex:
        b = ex.read().decode("utf-8", "replace")[:300] if hasattr(ex, "read") else ""
        print("==", name, "실패", type(ex).__name__, getattr(ex, "code", ""), hide(str(getattr(ex, "reason", ""))), hide(b)); return ""
D = K["DATA_GO_KR_KEY"]; D = D if "%" in D else urllib.parse.quote(D, safe="")
t = get("상가정보", "https://apis.data.go.kr/B553077/api/open/sdsc2/storeListInDong?serviceKey=%s&type=json&divId=signguCd&key=27290&indsLclsCd=I2&numOfRows=1&pageNo=1" % D, 2500)
get("매매가", "https://apis.data.go.kr/1613000/RTMSDataSvcNrgTrade/getRTMSDataSvcNrgTrade?serviceKey=%s&LAWD_CD=27290&DEAL_YMD=202610&numOfRows=4&pageNo=1" % D, 3500)
m = re.search(r'"lnoCd"\s*:\s*"?(\d{19})', t); pnu = m.group(1) if m else "2729011200100010001"
if K["VWORLD_KEY"]:
    for dom in ("res.k-apts.co.kr", "https://res.k-apts.co.kr"):
        get("땅값 " + dom, "https://api.vworld.kr/ned/data/getIndvdLandPriceAttr?key=%s&domain=%s&pnu=%s&stdrYear=2026&format=json&numOfRows=5&pageNo=1" % (K["VWORLD_KEY"], urllib.parse.quote(dom, safe=""), pnu), 1200, {"Referer": "https://res.k-apts.co.kr/"})
if K["REB_KEY"]:
    B = "https://www.reb.or.kr/r-one/openapi/%s?KEY=" + K["REB_KEY"] + "&Type=json"
    names = []
    for p in range(1, 6):
        t = get("통계표 %d" % p, B % "SttsApiTbl.do" + "&pIndex=%d&pSize=1000" % p, 300)
        try:
            rows = [r for x in json.loads(t)["SttsApiTbl"] for r in x.get("row", [])]
        except Exception:
            break
        names += rows
        if len(rows) < 1000:
            break
    hit = [r for r in names if "임대" in json.dumps(r, ensure_ascii=False)]
    print(len(names), len(hit))
    for r in hit:
        print(r.get("STATBL_ID"), r.get("STATBL_NM"), r.get("DTACYCLE_CD"), r.get("DATA_START_YY"), r.get("DATA_END_YY"))
    for r in [r for r in hit if "소규모" in str(r.get("STATBL_NM")) and "임대료" in str(r.get("STATBL_NM"))][:3]:
        for q in ("202603", "202602"):
            t = get(r["STATBL_NM"], B % "SttsApiTblData.do" + "&pIndex=1&pSize=1000&STATBL_ID=%s&DTACYCLE_CD=QY&WRTTIME_IDTFK_ID=%s" % (r["STATBL_ID"], q), 900)
            for l in re.findall(r'"CLS_FULLNM"\s*:\s*"([^"]*대구[^"]*)"', t)[:40]:
                print("  ", l)
