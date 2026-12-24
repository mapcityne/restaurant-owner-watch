import json, os, re, urllib.parse, urllib.request
key = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
print({"DATA": bool(key)})
def get(u, n):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
            t = r.read().decode("utf-8", "replace"); print(len(t), t[:n]); return t
    except Exception as ex:
        print(type(ex).__name__, getattr(ex, "code", ""), ex.read().decode("utf-8", "replace")[:300] if hasattr(ex, "read") else getattr(ex, "reason", "")); return ""
t = get("https://infuser.odcloud.kr/oas/docs?namespace=15004246/v1", 200)
P = {}
try:
    d = json.loads(t); P = d["paths"]
    for p, v in P.items(): print(p, v["get"].get("summary"))
except Exception as ex: print(type(ex).__name__)
k = key if "%" in key else urllib.parse.quote(key, safe="")
p = sorted(P, key=lambda p: str(P[p]["get"].get("summary")))[-1] if P else "/15004246/v1/uddi:x"
get("https://api.odcloud.kr/api%s?page=1&perPage=3&serviceKey=%s" % (p, k), 2500)
