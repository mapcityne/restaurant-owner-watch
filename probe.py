import json, os, urllib.parse, collections
import land
k = os.environ["DATA_GO_KR_KEY"].strip(); q = k if "%" in k else urllib.parse.quote(k, safe="")
ymd, path = land.latest()
use = collections.Counter()
for p in (25, 300, 420):
    d = land._get("%s%s?page=%d&perPage=1000&serviceKey=%s" % (land.API, path, p, q))["data"]
    use.update(str(x.get("이용상황")) for x in d)
    x = d[0]; print(p, len(d), {a: b for a, b in x.items() if b is not None and a >= "이"}); print({a: b for a, b in x.items() if "번" in a or "구분" in a or "산" in a})
    print("parse", len(land.parse(d)), [a for a in x if "토지" in a], [str(y.get("토지대장번호")) for y in d[:3]])
print(use.most_common(40))
