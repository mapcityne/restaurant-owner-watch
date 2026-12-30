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
rows=ow.query_events({}); addrs=[r.get('addr') for r in rows]; want=living.dongs(addrs)
living.fetch_school=lambda *a:0; t(living.fetch(addrs)); t(living.fetch(addrs)); t(living.fetch(addrs)); t(living.progress())
c=living.db(); G={x for x,in c.execute('select sgg from ppl_got')}; t(('받은 구',len(G))); H={x for x,in c.execute('select k from ppl')}
pre={' '.join(k.split()[:-1]) for k in H}; m=[k for k in want if ' '.join(k.split()[:-1]) in pre and k not in H]; t(('같은 구인데 못 찾은 동',len(m),'찾은 동',sum(k in H for k in want))); print('동',m[:80])
t(c.execute('select sido,count(*),sum(n is not null),sum(n) from apt group by 1').fetchall())
ar=area.build(rows); t(living.build(ar,{}))
for d in [d for d in ar['ppl'] if '대구' in d][:8]: print('동',d,ar['ppl'][d])
