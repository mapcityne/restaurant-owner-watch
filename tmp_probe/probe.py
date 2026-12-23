import os,sys,subprocess,glob,json,time
sys.path.insert(0,os.getcwd())
import owner_watch as ow, near, past
past.fetch({"api_key":os.environ["FSK_API_KEY"]},2)
near.fetch(budget=170,only=["27"])
env=dict(os.environ,QUICK="1",NO_GOV="1",APP_PASSWORD="probe-only-dummy")
for _ in range(2):
    t=time.time();r=subprocess.run([sys.executable,"build_site.py"],env=env,capture_output=True,text=True)
    print(r.returncode,"%.0f초"%(time.time()-t),[l for l in r.stdout.splitlines() if any(w in l for w in ("주변","상권","warning","못"))],r.stderr[-600:])
g=glob.glob("site/near-*.enc.json");print("파일",len(g),sum(map(os.path.getsize,g))//1024,"KB, area",os.path.getsize("site/area.enc.json")//1024,"KB")
