import os,sys,json,collections,urllib.request,urllib.parse,time
sys.path.insert(0,os.getcwd())
import owner_watch as ow
K=os.environ["DATA_GO_KR_KEY"].strip()
k=K if "%" in K else urllib.parse.quote(K,safe="")
def get(path,n,page=1,**c):
    q="&".join(urllib.parse.quote("cond[%s]"%a.replace("__","::"))+"="+urllib.parse.quote(str(v)) for a,v in c.items())
    u="https://apis.data.go.kr/1741000/%s/info?serviceKey=%s&pageNo=%d&numOfRows=%d&returnType=json&%s"%(path,k,page,n,q)
    t=time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":ow.UA}),timeout=40) as r: s=r.read().decode()
        return json.loads(s),time.time()-t
    except Exception as e:
        b=e.read().decode(errors="replace")[:300] if hasattr(e,"read") else str(e)[:100]
        return {"err":[type(e).__name__,getattr(e,"code",""),b.replace(K,"*").replace(k,"*")]},time.time()-t
def rows(d):
    try:
        i=d["response"]["body"]["items"];i=i.get("item",i) if isinstance(i,dict) else i
        return i if isinstance(i,list) else [i]
    except Exception: return []
for p in ("general_restaurants","rest_cafes"):
    d,t=get(p,1);print(p,"%.1f초"%t,json.dumps(d,ensure_ascii=False)[:2600])
    if "err" in d: continue
    for c in ({"LCPMT_YMD__GTE":"20260901"},{"LCPMT_YMD__GTE":"20260901","SALS_STTS_CD__EQ":"01"},{"LCPMT_YMD__GTE":"20260901","ROAD_NM_ADDR__LIKE":"대구광역시"}):
        d,t=get(p,100,**c);r=rows(d);b=d.get("response",{}).get("body",{})
        print(c,"전체",b.get("totalCount"),"온 것",len(r),"%.1f초"%t,d.get("err"))
        if r:
            for f in ("BZSTAT_SE_NM","SALS_STTS_NM","DTL_SALS_STTS_NM"): print("  ",f,collections.Counter(x.get(f) for x in r).most_common(20))
            print("   좌표 있음",sum(bool(str(x.get("CRD_INFO_X") or "").strip()) for x in r),"허가일",min(x.get("LCPMT_YMD") or "" for x in r),max(x.get("LCPMT_YMD") or "" for x in r))
# 2
