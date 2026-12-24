import json, os, urllib.parse, urllib.request, time
import land, deals
k = os.environ["DATA_GO_KR_KEY"].strip(); q = k if "%" in k else urllib.parse.quote(k, safe="")
ymd, path = land.latest(); print(ymd)
for p in (1, 25000, 300000):
    d = land._get("%s%s?page=%d&perPage=1&serviceKey=%s" % (land.API, path, p, q)); print(d.get("totalCount"), json.dumps(d["data"], ensure_ascii=False)[:1500])
for s, m in (("27290", "202611"), ("27290", "202609"), ("12110", "202610"), ("41111", "202610")):
    t = time.time()
    try: r = deals.call(k, s, m); print(s, m, len(r), r[:4])
    except Exception as ex: print(s, m, ex)
    print("%.1f" % (time.time() - t))
