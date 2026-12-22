import os,sys,time,json,datetime as dt
sys.path.insert(0,'.')
import owner_watch as ow, urllib.request
d=(dt.datetime.utcnow()+dt.timedelta(hours=9)).strftime('%Y%m%d')
u='%s/%s/I2861/json/1/400/CHNG_DT=%s'%(ow.API_BASE,os.environ['FSK_API_KEY'],d)
rows=ow.http_get_json(u)['I2861']['row']
h=[r for r in rows if ow.is_owner_change(r) and r['CHNG_DT']==d]
h=list({r['LCNS_NO']:r for r in h}.values())[:12]
A=h[:6]
s=ow.SiteClient()
def go(name,**k):
    t=time.time()
    try:
        r=s.search(**k); e=''
    except ow.SiteBlocked as x: print('BLOCKED',x); sys.exit()
    except Exception as x: r=[];e=str(x)[:80]
    el=time.time()-t
    ids={b.get('LCNS_NO') for b in r}
    print('%-28s %.1fs rows=%d hit=%d/%d %s'%(name,el,len(r),len(ids&{x['LCNS_NO'] for x in A}),len(A),e),flush=True)
    time.sleep(3); return r
code=lambda r: ow.SIDO_CODE.get(ow.region_of(r['SITE_ADDR']),'')
t=time.time(); s._start(); print('start %.1fs'%(time.time()-t)); time.sleep(3)
for r in A[:3]: go('nation op1',lcns_no=r['LCNS_NO'])
for r in A[:3]:
    print('region',code(r)); go('one-sido op1',sido=code(r),lcns_no=r['LCNS_NO'])
go('comma x6',lcns_no=','.join(r['LCNS_NO'] for r in A))
b=go('prefix10',sido=code(A[0]),lcns_no=A[0]['LCNS_NO'][:9],size=1000)
print('keys',sorted((b or [{}])[0]))
n=go('sort top50',sido=code(A[0]),size=50)
print([ (x.get('LCNS_NO') or '')[:4] for x in n[:10]])
