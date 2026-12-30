import os,re,json,urllib.request,urllib.parse,urllib.error
K=os.environ['DATA_GO_KR_KEY'].strip(); K=K if '%' in K else urllib.parse.quote(K,safe='')
def g(u,q,n=900,key=True):
    url=u+'?'+('serviceKey='+K+'&' if key else '')+urllib.parse.urlencode(q)
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=40) as r: b=r.read(); h=dict(r.headers); s=r.status
    except urllib.error.HTTPError as e: b=e.read(); s=e.code; h={}
    except Exception as e: print('ERR',u,q,type(e).__name__,flush=True); return ''
    t=b.decode('utf-8','replace').replace(K,'KEY').replace(urllib.parse.unquote(K),'KEY')
    print('==',u,q,s,h.get('Content-Type'),len(b)); print(t[:n],flush=True); return t
P='https://apis.data.go.kr/1741000/stdgSexdAgePpltn/selectStdgSexdAgePpltn'
D=dict(srchFrYm='202611',srchToYm='202611',type='JSON',numOfRows=3,pageNo=1)
B='https://apis.data.go.kr/1613000/'
t=g('https://www.data.go.kr/js/biz/mvc/std/std-download-manager.js',{},9000,False)
t=g('https://www.data.go.kr/data/15021148/standard.do',{},10,False)
i=t.find('StdDownloadManager('); print(t[max(0,i-1500):i+1500])
for m in re.finditer('stdCsvDownloadBtn',t): print('..',re.sub(r'\s+',' ',t[max(0,m.start()-300):m.start()+300]))
for m in re.findall(r'<input[^>]+hidden[^>]+>',t)[:40]: print(m)
def J(c,lv,n=100,pg=1,ym='202611'):
    t=g(P,dict(D,stdgCd=c,lv=lv,numOfRows=n,pageNo=pg,srchFrYm=ym,srchToYm=ym),0)
    try: d=json.loads(t)['Response']; x=(d.get('items') or {}).get('item') or []; x=[x] if isinstance(x,dict) else x; print(d['head']['totalCount'],[(r['stdgCd'],r['ctpvNm'],r['sggNm'],r['stdgNm'],r.get('liNm'),r['totNmprCnt'],r['statsYm']) for r in x][:n if lv==2 else 14]); print(sorted(x[0])[:3] if x else d)
    except Exception as e: print(type(e).__name__,t[:300])
J('4100000000',2); J('1200000000',2); J('3600000000',2); J('3611000000',3); J('4111100000',3); J('2771000000',3); J('4800000000',2); J('2729000000',3,3,1,'202612'); J('4100000000',1); J('1100000000',1)
g(B+'AptListService4/getSidoAptList4',dict(sidoCode='12',numOfRows=3,pageNo=1,_type='json'),500)
