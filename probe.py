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
import time
H = {"Referer": "https://res.k-apts.co.kr/"}
KV = K["VWORLD_KEY"]
q = urllib.parse.quote
for n in range(3):
    get("땅값ned %d" % n, "https://api.vworld.kr/ned/data/getIndvdLandPriceAttr?key=%s&domain=res.k-apts.co.kr&pnu=2729010200112020021&stdrYear=2026&format=json&numOfRows=5&pageNo=1" % KV, 900, H); time.sleep(1)
get("땅값ned http", "http://api.vworld.kr/ned/data/getIndvdLandPriceAttr?key=%s&domain=res.k-apts.co.kr&pnu=2729010200112020021&stdrYear=2026&format=json&numOfRows=5&pageNo=1" % KV, 900, H)
F = "https://api.vworld.kr/req/data?service=data&request=GetFeature&data=LP_PA_CBND_BUBUN&key=%s&domain=res.k-apts.co.kr&format=json&geometry=false&size=1000&page=1" % KV
get("지적도 pnu", F + "&attrFilter=" + q("pnu:=:2729010200112020021"), 900, H)
get("지적도 상자", F + "&geomFilter=" + q("BOX(128.569,35.859,128.574,35.863)"), 900, H)
get("첫 화면", "https://www.vworld.kr/", 100)
for q3 in ("202603", "202602"):
  for sid in ("T269273143698159", "T248223134698125"):
    t = get("임대료 %s %s" % (sid, q3), "https://www.reb.or.kr/r-one/openapi/SttsApiTblData.do?KEY=" + K["REB_KEY"] + "&Type=json&pIndex=1&pSize=1000&STATBL_ID=%s&DTACYCLE_CD=QY&WRTTIME_IDTFK_ID=%s" % (sid, q3), 1300)
    try:
        R = [r for x in json.loads(t)["SttsApiTblData"] for r in x.get("row", [])]
        print(len(R)); print([(r["CLS_FULLNM"], r["ITM_NM"], r["DTA_VAL"], r["UI_NM"]) for r in R if "대구" in r["CLS_FULLNM"] or r["CLS_FULLNM"].count(">") == 0])
    except Exception as ex: print(type(ex).__name__)
