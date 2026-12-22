import collections, datetime as dt, json, os, re, urllib.request, zlib
K=os.environ["FSK_API_KEY"]; s=(dt.date.today()-dt.timedelta(days=6)).strftime("%Y%m%d")
r=json.loads(urllib.request.urlopen(urllib.request.Request("http://openapi.foodsafetykorea.go.kr/api/%s/I2819/json/1/1000/CHNG_DT=%s"%(K,s),headers={"User-Agent":"Mozilla/5.0"}),timeout=40).read())["I2819"]["row"]
pat=lambda v:re.sub(r"[가-힣]","가",re.sub(r"[A-Za-z]","A",v or "(빈칸)"))[:14]
print("대표자 모양",collections.Counter(pat(x.get("PRSDNT_NM")) for x in r).most_common(12))
print("빈 칸 수",{k:sum(not x.get(k) for x in r) for k in r[0]})
print("기관 모양",collections.Counter(pat(x.get("INSTT_NM")) for x in r).most_common(5))
print("시도",collections.Counter((x.get("LOCP_ADDR") or "").split(" ")[0] for x in r).most_common(25))
b=json.dumps([[x.get(k) for k in ("LCNS_NO","BSSH_NM","INDUTY_NM","LOCP_ADDR","INSTT_NM","CLSBIZ_DT")] for x in r],ensure_ascii=False).encode()
print("1000곳 크기",len(b),"압축",len(zlib.compress(b,9)))
