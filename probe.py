import json, os, tempfile, urllib.parse, time, threading, concurrent.futures as cf
os.environ["DATA_DIR"] = tempfile.mkdtemp()
import owner_watch as ow; ow.DATA_DIR = os.environ["DATA_DIR"]
import near, land, deals, rent
t0 = time.time(); k = os.environ["DATA_GO_KR_KEY"].strip(); q = k if "%" in k else urllib.parse.quote(k, safe="")
print(near.fetch(50, only=["27"]), "%.0f" % (time.time() - t0))
ymd, path = land.latest()
get = lambda p: land._get("%s%s?page=%d&perPage=1000&serviceKey=%s" % (land.API, path, p, q))["data"]
with cf.ThreadPoolExecutor(6) as ex:
    pg = range(52, 69)
    lots = [r + (ymd,) for d in ex.map(get, pg) for r in land.parse(d)]
con = land.db(); con.executemany("INSERT OR REPLACE INTO land VALUES(?,?,?)", lots)
con.execute("INSERT OR REPLACE INTO meta VALUES('land', ?)", (json.dumps({"ok": ymd, "done": True}),)); con.commit(); con.close()
print("lots", len(lots))
con = near.db(); st = near._state(con); st["ready"]["27"] = st["ym"]; st["road"] = ["27"]; near._save(con, st); con.commit(); con.close()
land.place()
print(rent.fetch(), "|", deals.fetch(25), "%.0f" % (time.time() - t0))
A = [("대구광역시 달서구 상인로 31 (상인동)", "가"), ("대구광역시 달서구 월배로 210 (상인동)", "가"), ("대구광역시 중구 동성로 30 (동성로2가)", "가"), ("대구광역시 수성구 들안로 60 (두산동)", "가"), ("대구광역시 북구 대학로 80 (산격동)", "가")]
items = near.call(k, "27", 3)[0]
A += [(x["rdnmAdr"] + " (%s)" % x["ldongNm"], x["bizesNm"]) for x in items[::60]][:12]
rows = [dict(lcns_no="%06d" % i, region="대구", addr=a, bssh_nm=n, name_before="") for i, (a, n) in enumerate(A)]
t1 = time.time(); b, ym, w = near.build(rows, 1); print("build", len(b), ym, "%.1f" % (time.time() - t1)); print("attach", deals.attach(b, rows), rent.attach(b, rows))
for r in rows:
    v = b[0].get(r["lcns_no"]) if b else None
    print(r["addr"][6:], "|", None if not v else (v.get("w", {}).get("k"), v.get("w", {}).get("l"), v.get("s1"), v.get("s2")))
