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
for c,lv in (('2729011200',3),('2729011200',4),('2729011200',7),('2729000000',3),('2700000000',3),('2771025000',3),('2771025021',7),('1100000000',2)):
    g(P,dict(D,stdgCd=c,lv=lv),2600 if lv==3 and c=='2729011200' else 700)
B='https://apis.data.go.kr/1613000/'
g(B+'AptListService4/getLegaldongAptList4',dict(bjdCode='2729011200',numOfRows=3,pageNo=1,_type='json'))
t=g(B+'AptListService4/getTotalAptList4',dict(numOfRows=2,pageNo=1,_type='json'))
g(B+'AptListService4/getSidoAptList4',dict(sidoCode='27',numOfRows=5000,pageNo=1,_type='json'),500)
c=(re.findall(r'A\d{8}',t) or ['A10027875'])[0]
for n in '654': g(B+'AptBasisInfoServiceV%s/getAphusBassInfoV%s'%(n,n),dict(kaptCode=c,_type='json'),1500)
t=g('https://www.data.go.kr/data/15108074/openapi.do',{},100,False)
for m in sorted(set(re.findall(r'/(?:select|get)[A-Z][A-Za-z0-9]+',t)))[:20]: print(m)
t=g('https://www.data.go.kr/data/15021148/standard.do',{},100,False)
for m in sorted(set(re.findall(r'api\.data[^"\'<> \\]+|[^"\' ]*(?:[dD]ownload|csv|Csv)[^"\' ]{0,120}',t)))[:60]: print(m[:200])
g('https://api.data.go.kr/openapi/tn_pubr_public_elesch_mskul_lc_api',dict(pageNo=1,numOfRows=2,type='json'),1200)
