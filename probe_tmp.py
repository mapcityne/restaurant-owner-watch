import os,json,concurrent.futures as cf
import rent
K=os.environ["REB_KEY"].strip()
I="""T266483143672471 QY 지수소26
T241273134677393 QY 지수소24
A_2024_00236 QY 지수소22
T269273143698159 QY 임대소26
T248223134698125 QY 임대소24
A_2024_00279 QY 임대소22
T269343143745470 QY 임대중26
T265403143656863 QY 임대집26
T265443143777773 QY 층소26
T261943143757415 QY 층중26
T265223143706844 QY 층집26
T263283143729355 QY 공실1층26
T268603140832693 QY 공실1층24
T262053143683833 QY 공실소26
T241833134686576 QY 공실소24
A_2024_00255 QY 공실소22
T261533143711078 QY 공실일반26
T265023143785924 QY 전환소26
T265533143899583 QY 순영업26
A_2024_00445 YY 권리금""".split("\n")
def f(l):
    t,c,n=l.split()
    try: return n,rent._call(K,"SttsApiTblData.do",STATBL_ID=t,DTACYCLE_CD=c)
    except Exception as e: return n,str(e)
with cf.ThreadPoolExecutor(5) as p:
    for n,R in p.map(f,I):
        if isinstance(R,str): print("X",n,R);continue
        print("N",n,len(R),json.dumps(R[0],ensure_ascii=False))
        for r in R:
            s=(r.get("CLS_FULLNM") or "")+"|"+(r.get("GRP_FULLNM") or "")
            if "울산" in s or "전국" in s: print("R",n,r["WRTTIME_IDTFR_ID"],s,r.get("ITM_NM"),r.get("DTA_VAL"),r.get("UI_NM"),sep="\t")
