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
t=g('https://www.data.go.kr/js/biz/mvc/std/std-download-manager.js',{},0,False)
for w in ('async getHeader','async getData','preProcessDataParam(header) {'):
    i=t.find(w); print(t[i:i+900])
h=g('https://www.data.go.kr/download/columList.json',dict(pk='15021148'),1500,False)
g('https://www.data.go.kr/download/standard.json',dict(publicDataPk='15021148',page=1,perPage=3),1500,False)
