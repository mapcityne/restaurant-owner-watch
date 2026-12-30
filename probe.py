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
import gzip,base64,http.cookiejar
op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); urllib.request.install_opener(op)
t=g('https://www.data.go.kr/js/biz/mvc/std/std-download-manager.js',{},0,False)
for m in re.finditer(r'getHeader\(',t):
    if t[m.end():m.end()+30].find('self.')<0: print(t[m.start():m.start()+700])
U='https://www.data.go.kr/data/15021148/standard.do'
g(U,{},0,False)
def a(u,q):
    r=urllib.request.Request(u+'?'+urllib.parse.urlencode(q,True),headers={'User-Agent':'Mozilla/5.0','X-Requested-With':'XMLHttpRequest','Referer':U,'Accept':'application/json'})
    try:
        b=urllib.request.urlopen(r,timeout=50).read().decode(); print('ok',u,len(b),b[:900],flush=True); return json.loads(b)
    except urllib.error.HTTPError as e: print(e.code,u,re.sub(r'\s+',' ',e.read().decode('utf-8','replace'))[-300:])
    except Exception as e: print(type(e).__name__)
for q in (dict(pk='15021148',fileExt='CSV'),dict(pk='15021148',ext='CSV'),dict(pk='15021148')):
    h=a('https://www.data.go.kr/download/columList.json',q)
    if h: break
if h:
    n=int(h['totalCount']); L=[]
    for p in range(1,n//10000+2):
        d=a('https://www.data.go.kr/download/standard.json',dict(publicDataPk='15021148',colNmList=h['tableVO']['colNmList'],totalCount=n,svcTableNm=h['tableVO']['svcTableNm'],perPage=10000,page=p)) or []; L+=d
    print(len(L),h.get('columList'))
    b=base64.b64encode(gzip.compress(json.dumps(L,ensure_ascii=False).encode())).decode()
    for i in range(0,len(b),20000): print('B64 '+b[i:i+20000])
