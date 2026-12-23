import os,json,time,urllib.request,urllib.parse
K=(os.environ.get("DATA_GO_KR_KEY") or "").strip()
print("키 있음:",bool(K),"길이",len(K),"퍼센트 부호",("%" in K))
B="https://apis.data.go.kr/B553077/api/open/sdsc2/"
def get(op,**q):
    k=K if "%" in K else urllib.parse.quote(K,safe="")
    u=B+op+"?serviceKey="+k+"&type=json&"+urllib.parse.urlencode(q);t=time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=60) as r: b=r.read().decode("utf-8","replace")
    except urllib.error.HTTPError as e:
        print(op,q,"HTTP",e.code,e.read()[:300].decode("utf-8","replace").replace(K,"(키)"));return
    except Exception as e: print(op,q,type(e).__name__,str(e).replace(K,"(키)")[:200]);return
    try: d=json.loads(b)
    except ValueError: print(op,q,"JSON 아님",b[:300].replace(K,"(키)"));return
    h=d.get("header",{});bd=d.get("body",{}) or {};it=bd.get("items") or []
    print(op,q,"%.1f초"%(time.time()-t),len(b)//1024,"KB",h.get("resultCode"),h.get("resultMsg"),h.get("stdrYm"),"전체",bd.get("totalCount"),"받음",len(it));return it
if K:
    it=get("storeListInRadius",radius=500,cx=128.5372,cy=35.8190,indsLclsCd="I2",numOfRows=1000,pageNo=1)
    if it: print(json.dumps(it[:3],ensure_ascii=False,indent=0))
    for r in (1000,2000,3000): get("storeListInRadius",radius=r,cx=128.5372,cy=35.8190,indsLclsCd="I2",numOfRows=10,pageNo=1)
    for r in (1000,5000,10000): get("storeListInDong",divId="signguCd",key="27290",indsLclsCd="I2",numOfRows=r,pageNo=1)
    get("storeListInDong",divId="ctprvnCd",key="27",indsLclsCd="I2",numOfRows=1000,pageNo=1)
    for c in ("11","12","29","46","51","42","45","52","36"): get("storeListInDong",divId="ctprvnCd",key=c,indsLclsCd="I2",numOfRows=1,pageNo=1)
    get("storeListInUpjong",divId="indsLclsCd",key="I2",numOfRows=1000,pageNo=1)
    if it:
        import collections
        print(collections.Counter((x["indsMclsNm"],x["indsSclsNm"]) for x in it).most_common(60))
