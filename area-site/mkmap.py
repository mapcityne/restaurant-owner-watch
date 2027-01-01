# -*- coding: utf-8 -*-
"""
지도 모양(public/map/*.json)을 만듦. 행정구역이 바뀌었을 때만 손으로 돌림: python mkmap.py <koreamapadv/map> <korea-drilldown-svg-map/data/boundaries> public/map
번호는 지역 순서(export.REGS)와 같고 all은 전국. {g: [[구·군 이름, [둘레...]]], t: [동 경계선...]}, 둘레는 만분의 1도로 적은 차이값.
경계: 통계청 SGIS(공공누리 제1유형), 가공 vuski/admdongkor(CC BY 4.0), 2026-10-01 기준.
  npm @makechart/koreamapadv는 좌표가 그림 크기로 바뀌어 있어, 위도·경도가 있는 npm korea-drilldown-svg-map에 맞춰 되돌림.
"""
import json,math,os,sys
import numpy as np
A,B=sys.argv[1]+'/',sys.argv[2]+'/'
def arcs(d):
    s,t=d['transform']['scale'],d['transform']['translate'];out=[]
    for a in d['arcs']:
        x=y=0;L=[]
        for p in a: x+=p[0];y+=p[1];L.append((x*s[0]+t[0],y*s[1]+t[1]))
        out.append(L)
    return out
def rings(g,ar):
    P=[g['arcs']] if g['type']=='Polygon' else g['arcs']
    R=[]
    for p in P:
        for r in p:
            L=[]
            for i in r: a=ar[i] if i>=0 else ar[~i][::-1]; L+=a[1:] if L else a
            R.append(L)
    return R
def bb(R): X=[p[0] for r in R for p in r];Y=[p[1] for r in R for p in r];return min(X),max(X),min(Y),max(Y)
M=lambda lat:math.log(math.tan(math.pi/4+math.radians(lat)/2))
iM=lambda m:math.degrees(2*math.atan(math.exp(m))-math.pi/2)
b=json.load(open(B+'sgg/all.topo.json'));ba=arcs(b);BB={g['properties']['code']:bb(rings(g,ba)) for g in list(b['objects'].values())[0]['geometries']}
old=json.load(open(A+'index.json'))['oldSgg'];inv={v:k for k,v in old.items()}
def fit(d,ar,name):
    U=[];Vv=[];lo=[];la=[]
    for g in d['objects']['sigungu']['geometries']:
        c=g['properties']['code'];o=BB.get(c) or BB.get(inv.get(c)) 
        if not o and c[:2]=='12': o=next((BB[k] for k in BB if k[:2]=='46' and False),None)
        if not o: continue
        x0,x1,y0,y1=bb(rings(g,ar));U+=[x0,x1];lo+=[o[0],o[1]];Vv+=[y0,y1];la+=[M(o[3]),M(o[2])]
    U,lo,Vv,la=map(np.array,(U,lo,Vv,la));
    def ts(a,b):
        i,j=np.triu_indices(len(a),1);w=np.abs(a[i]-a[j])>np.ptp(a)*.2;s=np.median((b[i]-b[j])[w]/(a[i]-a[j])[w]);return s,np.median(b-s*a)
    px=ts(U,lo);py=ts(Vv,la);rx=np.abs(np.polyval(px,U)-lo);ry=np.abs(np.polyval(py,Vv)-la);kx=rx<=np.median(rx)*3+1e-6;ky=ry<=np.median(ry)*3+1e-8
    for _ in range(12):
        px=np.polyfit(U[kx],lo[kx],1);py=np.polyfit(Vv[ky],la[ky],1);rx=np.abs(np.polyval(px,U)-lo);ry=np.abs(np.polyval(py,Vv)-la)
        kx=rx<=max(np.median(rx)*3,1e-6);ky=ry<=max(np.median(ry)*3,1e-8)
    rx=np.abs(np.polyval(px,U)-lo);ry=np.degrees(np.abs(np.polyval(py,Vv)-la))
    print(name,len(U)//2,'lon err med %.5f max %.4f lat med %.5f max %.4f'%(np.median(rx),rx.max(),np.median(ry),ry.max()),'ratio',px[0]*math.pi/180/-py[0])
    return lambda p:(float(np.polyval(px,p[0])),iM(float(np.polyval(py,p[1]))))
def dp(L,e):
    if len(L)<3: return L
    keep={0,len(L)-1};S=[(0,len(L)-1)]
    if L[0]==L[-1]:
        m=max(range(len(L)),key=lambda i:math.dist(L[i],L[0]));keep.add(m);S=[(0,m),(m,len(L)-1)]
    while S:
        i,j=S.pop();(x0,y0),(x1,y1)=L[i],L[j];n=math.hypot(x1-x0,y1-y0) or 1e-12;b_,k=e,None
        for q in range(i+1,j):
            h=abs((x1-x0)*(y0-L[q][1])-(x0-L[q][0])*(y1-y0))/n
            if h>b_: b_,k=h,q
        if k: keep.add(k);S+=[(i,k),(k,j)]
    return [L[i] for i in sorted(keep)]
def flat(L):
    o=[];x=y=0
    for p in L:
        a,c=round(p[0]*1e4),round(p[1]*1e4)
        if o and a==x and c==y: continue
        o+=[a-x,c-y];x,y=a,c
    return o
if __name__=='__main__':
    OUT=sys.argv[3];os.makedirs(OUT,exist_ok=True);tot=0
    JJ=None
    for n,c in enumerate('27 41 11 48 12 26 47 28 51 52 44 43 50 30 31 36'.split()):
        d=json.load(open(A+'province/%s.json'%c));ar=arcs(d);F=fit(d,ar,c);ge=[dp([F(p) for p in a],.0003) for a in ar]
        used=set();G=[]
        for g in d['objects']['sigungu']['geometries']:
            if g['properties']['name']=='울릉군': continue
            for p in ([g['arcs']] if g['type']=='Polygon' else g['arcs']):
                for r in p: used|={i if i>=0 else ~i for i in r}
            R=[r for r in rings(g,ge)];area=lambda r:abs(sum(r[i-1][0]*r[i][1]-r[i][0]*r[i-1][1] for i in range(len(r))))
            m=max(map(area,R));R=sorted([r for r in R if area(r)>min(m*.002,2e-6)],key=area,reverse=True)
            G.append([g['properties']['name'],[flat(r) for r in R]])
        if c=='50': JJ=bb([r for g in d['objects']['sigungu']['geometries'] for r in rings(g,ge)])
        T=[]
        for g in d['objects']['dong']['geometries']:
            for p in ([g['arcs']] if g['type']=='Polygon' else g['arcs']):
                for r in p:
                    for i in r:
                        i=i if i>=0 else ~i
                        if i not in used: used.add(i);T.append(flat(ge[i]))
        s=json.dumps({'g':G,'t':T},ensure_ascii=False,separators=(',',':'));open(OUT+'/%d.json'%n,'w').write(s);print(c,len(s)//1024,'KB',len(G),[g[0] for g in G][:9]);tot+=len(s)
    d=json.load(open(A+'nation.json'));ar=arcs(d);F=fit(d,ar,'nation');G=[];ge=[dp([F(p) for p in a],.006) for a in ar]
    for g in d['objects']['sido']['geometries']:
        area=lambda r:abs(sum(r[i-1][0]*r[i][1]-r[i][0]*r[i-1][1] for i in range(len(r))))
        R=sorted([r for r in rings(g,ge) if area(r)>6e-4 and max(p[0] for p in r)<129.75],key=area,reverse=True);
        if g['properties']['short']=='제주':  # 전국 그림에서는 제주를 위로 옮겨 놓아서 제자리로 되돌림
            m=bb(R);dx,dy=((JJ[0]+JJ[1]-m[0]-m[1])/2,(JJ[2]+JJ[3]-m[2]-m[3])/2);print('제주 옮김 %.3f %.3f'%(dx,dy),[round(x,3) for x in JJ],[round(x,3) for x in m]);R=[[(x+dx,y+dy) for x,y in r] for r in R]
        G.append([g['properties']['short'],[flat(r) for r in R]])
    s=json.dumps({'g':G,'t':[]},ensure_ascii=False,separators=(',',':'));open(OUT+'/all.json','w').write(s);print('all',len(s)//1024,[g[0] for g in G])
