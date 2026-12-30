import os,time,json,collections
os.environ['DATA_DIR']='state'
import owner_watch as ow, area, near, past, living, land, build_site
T=time.time()
def t(m): print('[%.0f초] %s'%(time.time()-T,m),flush=True)
rows=ow.query_events({}); t('표 %d줄'%len(rows)); addrs=[r.get('addr') for r in rows]
t(living.fetch(addrs,150)); t(living.fetch(addrs,60)); t(living.progress())
c=living.db(); t([c.execute('select count(*) from '+x).fetchone()[0] for x in ('ppl','ppl_got','apt','school')]); t(c.execute('select sido,count(*),sum(n is not null) from apt group by 1').fetchall())
want=living.dongs(addrs); k={x for x,in c.execute('select k from ppl')}; got={x[0] for x in c.execute('select sgg from ppl_got')}
miss=[w for w in want if w not in k]; t('동 %d, 인구 없는 동 %d'%(len(want),len(miss))); print(miss[:60]); c.close()
real=past.have(); past.have=lambda:2; past.fill_dong(); t('동 채움, 실제 단계 %s'%real)
p=past.db(); t(p.execute("select count(*),sum(dong='?'),sum(prms='') from gone").fetchone()); t(p.execute("select substr(dt,1,4),count(*),sum(dong='?') from gone group by 1").fetchall())
ar=area.build(rows); t('area')
b,ym,wait,spots,nf=near.build(rows,64); t('near %d %s'%(len(spots),nf)); t(living.build(ar,spots))
sz=len(json.dumps(ar)); t('area json %d KB, near %d KB'%(sz/1024,sum(len(json.dumps(x)) for x in b)/1024))
o=[v['o'][0] for x in b for v in x.values()]; o.sort(); t(('근처 새 사장님 수 중앙/최대',o[len(o)//2],o[-1],sum(x==0 for x in o)))
s=[v['sc'][0] for v in ar['shop'].values() if 'sc' in v]; s.sort(); t(('학교 수',s[len(s)//2],s[-1],ar['sc_at']))
for d in ('대구광역시 달서구 상인동','대구광역시 달서구 죽전동','대구광역시 달성군 화원읍','서울특별시 강남구 역삼동','경기도 수원시 장안구 조원동','대구광역시 중구 동성로2가'): print(d,ar['ppl'].get(d),ar['life'].get(d))
L=[v for v in ar['life'].values()]; print('life',len(L),sum(v[1] is not None for v in L))
