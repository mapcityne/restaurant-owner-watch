import os,sys,json,collections,urllib.request,urllib.parse
sys.path.insert(0,os.getcwd())
import owner_watch as ow, near
K=os.environ["DATA_GO_KR_KEY"].strip()
k=K if "%" in K else urllib.parse.quote(K,safe="")
for path in ("general_restaurants/info","rest_cafes/info"):
    try:
        u="https://apis.data.go.kr/1741000/%s?serviceKey=%s&pageNo=1&numOfRows=2&returnType=json"%(path,k)
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":ow.UA}),timeout=40) as r: t=r.read().decode()
        d=json.loads(t);it=json.dumps(d,ensure_ascii=False)
        print(path,it.replace(K,"*")[:1500])
    except Exception as e:
        b=e.read().decode(errors="replace")[:200] if hasattr(e,"read") else ""
        print(path,type(e).__name__,getattr(e,"code",""),b.replace(K,"*").replace(k,"*"))
con=ow.db();c=collections.Counter();s=collections.defaultdict(list)
for lc,nm,ad,ind,fs,ls in con.execute("select * from shop_hist where lcns_no>='2026'"):
    c[ow.region_of(ad),bool(ad)]+=1
    s[lc[:7]].append((lc,fs))
print(sum(c.values()),c.most_common(22))
print([v[-1] for v in list(map(sorted,s.values()))[:6]],"기관",len(s))
print(con.execute("select count(*) from shop_hist where addr like '대구%'").fetchone()[0], con.execute("select count(*) from shop_hist where addr=''").fetchone()[0])
print(con.execute("select v from meta where k='addr_state'").fetchone()[0][:300])
