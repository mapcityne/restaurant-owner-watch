import os,sys,time,json,collections,sqlite3,urllib.parse
sys.path.insert(0,os.getcwd())
import owner_watch as ow, near, area
t=time.time();print(near.fetch(budget=170,only=["27"]),"%.0f초"%(time.time()-t))
c=near.db();print("쌓은 곳",c.execute("select count(*),sum(rk is null),sum(lk is null) from shop").fetchone(),"파일MB",os.path.getsize(os.path.join(ow.DATA_DIR,"near.db"))//2**20)
print([(near.CATS[a],b) for a,b in c.execute("select cat,count(*) n from shop group by cat order by n desc")]);c.close()
rows=ow.query_events({});print("표",len(rows))
dg=[r for r in rows if r["region"]=="대구"]
t=time.time();b,ym=near.build(dg);vs=[v for x in b for v in x.values()]
print("대구",ym,len(vs),"위치",sum(bool(v) for v in vs),"업종",sum(bool(v) and v["c"] is not None for v in vs),"%.1f초"%(time.time()-t))
t=time.time();near.build(dg);print("다시 %.1f초"%(time.time()-t))
ok=[v for v in vs if v];print("500m 안 평균",sum(sum(v["n"][1].values()) for v in ok)/max(1,len(ok)),"점 글자수 평균",sum(len(v["a"])+len(v["b"]) for v in ok)/max(1,len(ok)),"사장 바뀜 표시",sum(any(x[2] for x in v["s"]) for v in ok))
con=near.db();why=collections.Counter()
allr={r["lcns_no"]:r for r in dg}
for x in b:
    for lc,v in x.items():
        if v: continue
        a=allr[lc]["addr"] or "";k=near.addr_key(a)
        why["주소 못 읽음" if k is None else "그 건물이 자료에 없음"]+=1
print(why);con.close()
t=time.time();a=area.build([{k:r.get(k) for k in ("lcns_no","addr","chng_dt","gone")} for r in rows]);print("area %.0f초"%(time.time()-t),"허가연도 일치",a["year_ok"],a["from"],a["ready"])
s=a["shop"].values();print("가게",len(s),"동 못 찾음",sum(not x["d"] for x in s),"이력",sum("h" in x for x in s),"등급",sum("g" in x for x in s),"처분",sum("p" in x for x in s))
print("명부 준비된 지역 아님",sum(v[0] is None for v in a["dong"].values()),"/",len(a["dong"]))
for d,v in list(a["dong"].items()):
    if d.startswith("대구광역시 달서구"): print(d,v)
ex=[x for x in s if "p" in x][:3];print([[len(q) for q in y["p"][0]] for y in ex],[y["p"][0][:2] for y in ex]);print(collections.Counter(x["g"][0] for x in s if "g" in x))
K=os.environ["FSK_API_KEY"]
for cond in ("CLSBIZ_DT=20160101","CLSBIZ_DT=20260901",""):
    try:
        d=ow.http_get_json("%s/%s/I2819/json/1/5/%s"%(ow.API_BASE,urllib.parse.quote(K),cond));d=d.get("I2819") or d
        print("폐업",cond or "조건 없음",d.get("total_count"),d.get("RESULT"),[(r.get("CLSBIZ_DT"),r.get("PRMS_DT"),r.get("CHNG_DT")) for r in d.get("row") or []])
    except Exception as e: print("폐업",cond,type(e).__name__)
