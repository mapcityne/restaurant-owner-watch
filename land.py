# -*- coding: utf-8 -*-
"""
상권분석 창의 메인·이면·배후별 '땅값'. 국토교통부 표준지공시지가(data.go.kr 15004246, 해마다 한 번, 약 60만 곳)를 state/near.db의 land 표에 둠.
(필지마다 값이 있는 개별공시지가는 브이월드에서만 주는데, GitHub 컴퓨터에서는 접속이 안 돼서 표준지를 씀)
표준지에는 길 이름과 좌표가 없어, 같은 번지 묶음(동 + 본번)에서 번지가 가장 가까운 음식점의 길에 있는 땅으로 봄.
환경변수: DATA_GO_KR_KEY(상가정보와 같은 키). 활용신청 전이면 기록만 남기고 넘어감
"""
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import near
import owner_watch as ow

DOCS = "https://infuser.odcloud.kr/oas/docs?namespace=15004246/v1"
API = "https://api.odcloud.kr/api"
ROWS = 1000
BUDGET_S = 60
WORKERS = 4
CHECK_DAYS = 30
USE = re.compile("상업|주상|업무")  # 이용상황: 상업용·상업기타·주상용·주상기타·업무용 등


def _get(url, timeout=40):
    why = ""
    for wait in (2, 5, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ow.UA}), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as ex:
            why = "HTTP %s" % ex.code
            if ex.code in (401, 403):
                raise PermissionError(why)
        except Exception as ex:  # 오류 글에 인증키가 섞이지 않게 종류만 남김
            why = type(ex).__name__
        time.sleep(wait)
    raise RuntimeError(why)


def latest():
    """가장 새 자료의 (기준일, 주소)."""
    out = []
    for p, v in _get(DOCS)["paths"].items():
        m = re.search(r"표준지공시지가_(\d{4}0101)$", v["get"].get("summary") or "")
        if m:
            out.append((m.group(1), p))
    return max(out)


def db():
    con = near.db()
    con.executescript("""
      CREATE TABLE IF NOT EXISTS land(pnu INTEGER PRIMARY KEY, won INTEGER, ymd TEXT);
    """)
    return con


def parse(items):
    out = []
    for x in items:
        x = {re.sub(r"\s|\(.*", "", k): v for k, v in x.items()}  # 실제 칸 이름은 '토지대장번호(PNU)'
        pnu = re.sub(r"\D", "", str(x.get("토지대장번호") or ""))
        won = re.sub(r"\D", "", str(x.get("공시지가") or "").split(".")[0])
        if len(pnu) == 19 and won and int(won) and USE.search(str(x.get("이용상황") or "")):
            out.append((int(pnu), int(won)))
    return out


def fetch(budget=BUDGET_S):
    key = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
    if not key:
        return ""
    con, t0, n, today = db(), time.time(), 0, dt.date.today()
    k = key if "%" in key else urllib.parse.quote(key, safe="")
    try:
        r = con.execute("SELECT v FROM meta WHERE k='land'").fetchone()
        st = json.loads(r[0]) if r else {}
        if not st or (st.get("done") and st["at"] <= (today - dt.timedelta(days=CHECK_DAYS)).isoformat()):
            ymd, path = latest()
            if ymd != st.get("ymd"):
                st = {"ymd": ymd, "path": path, "page": 1, "ok": st.get("ok", "")}
            st["at"] = today.isoformat()
        if not st.get("done"):
            get = lambda p: _get("%s%s?page=%d&perPage=%d&serviceKey=%s" % (API, st["path"], p, ROWS, k))
            with cf.ThreadPoolExecutor(WORKERS) as pool:
                while not st.get("done") and time.time() - t0 < budget:
                    if not st.get("pages"):
                        st["pages"] = -(-int(_get("%s%s?page=1&perPage=1&serviceKey=%s" % (API, st["path"], k))["totalCount"]) // ROWS)
                    pages = list(range(st["page"], min(st["page"] + WORKERS * 3, st["pages"] + 1)))
                    for d in pool.map(get, pages):
                        con.executemany("INSERT OR REPLACE INTO land VALUES(?,?,?)", [r + (st["ymd"],) for r in parse(d.get("data") or [])])
                    n += len(pages)
                    st["page"] += len(pages)
                    if st["page"] > st["pages"]:
                        con.execute("DELETE FROM land WHERE ymd<>?", (st["ymd"],))
                        if not con.execute("SELECT 1 FROM land LIMIT 1").fetchone():
                            raise RuntimeError("담을 표준지가 없음(칸 이름이 바뀌었을 수 있음)")
                        st.update(done=True, ok=st["ymd"])
                    con.execute("INSERT OR REPLACE INTO meta VALUES('land', ?)", (json.dumps(st),))
                    con.commit()
        else:
            con.execute("INSERT OR REPLACE INTO meta VALUES('land', ?)", (json.dumps(st),))
            con.commit()
        if not n:
            return ""
        msg = "땅값(표준지): %d/%d쪽, 상가로 쓰는 땅 %s곳" % (st["page"] - 1, st["pages"], format(con.execute("SELECT COUNT(*) FROM land").fetchone()[0], ","))
    except PermissionError:
        msg = "땅값(표준지): 활용신청이 아직 안 열림"
    except Exception as ex:
        con.rollback()
        msg = "땅값(표준지)을 이번엔 못 받음(다음 회차에 이어서): " + (str(ex) if isinstance(ex, RuntimeError) else type(ex).__name__)
    finally:
        con.close()
    ow.log(msg)
    return msg


def place():
    """표준지마다 어느 길인지 정해 land_at 표에 둠(near.py가 셈). 새 땅값이 오거나 길 이름을 받은 지역이 늘 때만 다시 함."""
    con = db()
    try:
        r = con.execute("SELECT v FROM meta WHERE k='land'").fetchone()
        ok = json.loads(r[0]).get("ok", "") if r else ""
        sig = json.dumps([ok, near._state(con).get("road", [])])
        r = con.execute("SELECT v FROM meta WHERE k='land_at'").fetchone()
        if not ok or (r and r[0] == sig):
            return
        lots = con.execute("SELECT pnu, won FROM land WHERE ymd=?", (ok,)).fetchall()
        want, shops = {p // 10000 for p, _ in lots}, {}
        for pnu, rd, lat, lon in con.execute("SELECT pnu, rd, lat, lon FROM shop WHERE pnu IS NOT NULL AND rd IS NOT NULL"):
            if pnu // 10000 in want:
                shops.setdefault(pnu // 10000, {}).setdefault(pnu % 10000, (rd, lat, lon))
        out = []
        for pnu, won in lots:
            s = shops.get(pnu // 10000)
            if s:
                rd, lat, lon = s[min(s, key=lambda b: (abs(b - pnu % 10000), b))]
                out.append((near.cell(lat, lon), won, rd, lat, lon))
        con.execute("DELETE FROM land_at")
        con.executemany("INSERT INTO land_at VALUES(?,?,?,?,?)", out)
        con.execute("INSERT OR REPLACE INTO meta VALUES('land_at', ?)", (sig,))
        con.commit()
        ow.log("땅값(표준지): %s곳 중 %s곳의 길을 정함" % (format(len(lots), ","), format(len(out), ",")))
    finally:
        con.close()
