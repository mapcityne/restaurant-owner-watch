import os,json,re,collections
import rent,deals
K=os.environ["REB_KEY"].strip()
T=rent._call(K,"SttsApiTbl.do")
for x in T:
    n=x.get("STATBL_NM") or ""
    if re.search("임대|공실|전환율|수익률|순영업|권리금|상업용",n): print("T",x["STATBL_ID"],x.get("DTACYCLE_CD"),n)
import xml.etree.ElementTree as ET,urllib.request,urllib.parse,datetime as dt
k=os.environ["DATA_GO_KR_KEY"].strip(); k=k if "%" in k else urllib.parse.quote(k,safe="")
for ym in deals.months(dt.date.today(),37):
    for t in range(4):
        try:
            r=urllib.request.urlopen(urllib.request.Request("%s?serviceKey=%s&LAWD_CD=31140&DEAL_YMD=%s&numOfRows=1000&pageNo=1"%(deals.API,k,ym),headers={"User-Agent":deals.ow.UA}),timeout=15).read()
            I=list(ET.fromstring(r).iter("item"));break
        except Exception as e: I=None; err=type(e).__name__
    if I is None: print("X",ym,err);continue
    for x in I:
        d={c.tag:(c.text or "").strip() for c in x}
        print("D",json.dumps(d,ensure_ascii=False))
