import os,time,json,statistics as S,threading
import concurrent.futures as cf
os.environ['DATA_DIR']='state'
import urllib.request,urllib.parse,urllib.error
import owner_watch as ow, area, near, past, living
K=os.environ['DATA_GO_KR_KEY'].strip(); K=K if '%' in K else urllib.parse.quote(K,safe='')
T=time.time()
def t(m): print('[%.0f초] %s'%(time.time()-T,m),flush=True)
def one(url,q):
    a=time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url+'?serviceKey='+K+'&'+urllib.parse.urlencode(q),headers={'User-Agent':ow.UA}),timeout=40) as r: b=r.read(); w='ok %d'%len(b)
    except Exception as e: w=type(e).__name__+str(getattr(e,'code',''))
    return round(time.time()-a,1),w
def P(c,n=100): return living.PPL,{'stdgCd':c,'srchFrYm':'202611','srchToYm':'202611','lv':3,'regSeCd':1,'type':'JSON','numOfRows':n,'pageNo':1}
cs=['2711000000','2714000000','2717000000','2720000000','2723000000','2726000000','2729000000','2771000000','1111000000','1114000000','1117000000','1120000000']
for w in (1,2,4):
    a=time.time()
    with cf.ThreadPoolExecutor(w) as p: r=list(p.map(lambda c:one(*P(c)),cs[:4*w] if w<3 else cs))
    t(('인구',w,round(time.time()-a,1),r))
t(one(living.APT_LIST,{'sidoCode':'27','numOfRows':1000,'pageNo':1,'_type':'json'})); t(one(living.APT_LIST,{'sidoCode':'12','numOfRows':1000,'pageNo':1,'_type':'json'}))
ks=['A10022743','A10023084','A70493201','A10027875','A10020566','A10022426','A10022674','A70042101']
for w in (1,4):
    a=time.time()
    with cf.ThreadPoolExecutor(w) as p: r=list(p.map(lambda c:one(living.APT,{'kaptCode':c,'_type':'json'}),ks))
    t(('아파트',w,round(time.time()-a,1),r))
past.have=lambda:2; past.fill_dong(); c=past.db()
F,N=[],[]
for a,b,d in c.execute("select prms,dt,dong from gone where prms<>''"):
    if a<=b<='20261230': (N if d=='?' else F).append(past.months(a,b))
f=lambda L:(len(L),S.median(L),round(S.mean(L)),round(sum(x<12 for x in L)/len(L)*100,1))
t(('찾음',f(F),'못 찾음',f(N),'전체',f(F+N)))
rows=ow.query_events({}); ar=area.build(rows); b,ym,wait,spots,nf=near.build(rows,64); t(living.fetch_school(living.db(),__import__('datetime').date.today())); t(living.build(ar,spots))
o=sorted(v['o'][0] for x in b for v in x.values() if v); t(('근처 새 사장님 수 중앙/최대/0곳/전체',o[len(o)//2],o[-1],sum(x==0 for x in o),len(o)))
s=sorted(v['sc'][0] for v in ar['shop'].values() if 'sc' in v); t(('학교 수',s[len(s)//2],s[-1],ar['sc_at']))
for d in ('대구광역시 달서구 상인동','대구광역시 달서구 죽전동','대구광역시 달성군 화원읍','서울특별시 강남구 역삼동','경기도 수원시 장안구 조원동'): print('동',d,ar['ppl'].get(d),ar['life'].get(d))
L=list(ar['life'].values()); t(('life',len(L),sum(v[1] is not None for v in L)))
