import os,sys,time,json,collections
sys.path.insert(0,os.getcwd())
import owner_watch as ow, near, area, past
cfg={"api_key":os.environ["FSK_API_KEY"]}
past.BUDGET_S=300
t=time.time();print(past.fetch(cfg,60),"%.0f초"%(time.time()-t),"단계",past.have())
near.fetch(budget=170,only=["27"])
rows=ow.query_events({});dg=[r for r in rows if r["region"]=="대구"]
t=time.time();b,ym,w=near.build(rows);print("세기 %.1f초"%(time.time()-t),ym,w,near.off_until())
c=near.db();print("폐업 대조",c.execute("select count(*),count(id) from off").fetchone());c.close()
nd=[r for r in past.recent("20260901") if (r[4] or "").startswith("대구")];print("대구 9월 이후 폐업",len(nd))
t=time.time();a=area.build(rows);print("area %.0f초"%(time.time()-t),a["from"],a["past"],a["at"])
print("동",[(d.split()[-1],v) for d,v in a["dong"].items() if d.startswith("대구광역시 달서구")])
import re;print("이상한 동",[d for d in a["dong"] if re.search(r"제?\d+동$",d)][:20])
s=a["shop"].values();print("이력",sum("h" in x for x in s),"등급",collections.Counter(x["g"][0] for x in s if "g" in x))
con=ow.db();k=collections.Counter()
ex=None
for raw, in con.execute("select raw from raw_log where src='C004' limit 60000"):
    r=json.loads(raw);k[(r.get("HG_ASGN_LV"),(r.get("ASGN_FROM") or r.get("HG_ASGN_YMD") or "")[:4])]+=1;ex=r
print(k.most_common(15),list(ex))
d=[x for x in dg if "h" in a["shop"][x["lcns_no"]]][:3];print([[y[1:] for y in a["shop"][x["lcns_no"]]["h"]] for x in d])
print("바구니 최대 KB",max(len(json.dumps(x)) for x in b)//1024,"과거 파일MB",os.path.getsize("state/past.db")//2**20)
