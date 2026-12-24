import os, tempfile, sys, statistics
os.environ["DATA_DIR"] = tempfile.mkdtemp()
import owner_watch as ow; ow.DATA_DIR = os.environ["DATA_DIR"]
import deals, rent, land, near, datetime as dt
con = near.db()
for i, c in enumerate(("27290", "27200")): con.execute("INSERT INTO shop(g,id,gen,pnu) VALUES(1,?,1,?)", (i, int(c + "10200" + "1" * 9)))
con.commit(); con.close()
print(rent.fetch(), deals.fetch(60)); print(land.fetch(40))
R = [("대구광역시 달서구 상인로 7 (%s)" % d) for d in "상인동 월성동 진천동 두류동 이곡동 죽전동 본리동 송현동 감삼동 도원동".split()] + ["대구광역시 남구 대명로 1 (대명동)"]
B = [{str(i): {"sg": 27290 if i < 10 else 27200} for i in range(len(R))}]; rows = [dict(lcns_no=str(i), region="대구", addr=a) for i, a in enumerate(R)]
print(deals.attach(B, rows), rent.attach(B, rows))
for i, a in enumerate(R): print(a[-8:], B[0][str(i)])
con = near.db(); print(con.execute("SELECT * FROM land LIMIT 3").fetchall(), con.execute("SELECT COUNT(*) FROM rent").fetchone())
