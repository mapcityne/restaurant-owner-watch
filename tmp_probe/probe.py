import os,sys,time,json,collections,re
sys.path.insert(0,os.getcwd())
import owner_watch as ow, near, area, past
from concurrent.futures import ThreadPoolExecutor
past.BUDGET_S=200
with ThreadPoolExecutor(2) as ex:
    a=ex.submit(past.fetch,{"api_key":os.environ["FSK_API_KEY"]},14);b=ex.submit(near.fetch,170,["27"]);a.result();b.result()
con=ow.db();c=collections.Counter();dg=[]
for lc,nm,ad,ind,fs in con.execute("select lcns_no,bssh_nm,addr,induty,first_seen from shop_hist where lcns_no>='2026'"):
    c[lc[:4],ow.region_of(ad),bool(ad)]+=1
    if (ad or "").startswith("대구"): dg.append((lc,nm,ad,ind))
print("2026 허가",sum(c.values()),c.most_common(20))
print("대구 명부 전체",con.execute("select count(*) from shop_hist where addr like '대구%'").fetchone()[0])
# 번호 순서와 허가일: 폐업 자료(허가일 있음)로
p=past.db();x=[(r[0],r[1]) for r in p.execute("select lcns,prms from gone where lcns>='2026' and prms>='2026'")]
g=collections.defaultdict(list)
for lc,d in x: g[lc[:7]].append((lc,d))
inv=tot=0
for k,v in g.items():
    v.sort()
    for (a1,d1),(a2,d2) in zip(v,v[1:]): tot+=1;inv+=d2<d1
print("길이",collections.Counter(len(l) for l,_ in x),"순서 어긋남",inv,"/",tot,"표본",x[:3], "기관",len(g))
n=near.db();r=collections.Counter()
for lc,nm,ad,ind in dg:
    k=near.addr_key(ad);v=n.execute("select name from shop where rk=?",(k,)).fetchall() if k else []
    r["이름 맞음" if any(near.same_name(nm,q[0]) for q in v) else "건물만" if v else "건물 없음"]+=1
print("대구 2026 허가 대조",len(dg),r)
rows=n.execute("select count(distinct rk) from shop").fetchone();print("건물",rows)
