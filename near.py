# -*- coding: utf-8 -*-
"""
상권분석 창의 '주변 가게'(300m·500m·1km 동그라미). 소상공인시장진흥공단 상가(상권)정보 API(data.go.kr 15012005)를 씀.
 1) fetch(): 전국 음식점 상호·업종·좌표를 시·도별로 받아 state/near.db에 둠. 분기마다 새 자료가 나오면 다시 받음
 1-2) 도로 이름(rd)과 필지 번호(pnu)는 12/24부터 함께 받음. 그 전에 받은 지역은 다 받은 뒤 한 번 더 받아 채움(대구만 먼저). st["road"]: 도로 이름까지 받은 지역
 2) build(): 표에 있는 가게의 위치를 도로명 주소로 찾아 주변 가게를 세어 둠(한 번 센 가게는 다시 안 셈)
기록 백업(archive.py)에는 안 들어감: 언제든 다시 받을 수 있는 자료라서.
환경변수: DATA_GO_KR_KEY(공공데이터포털 인증키). 없으면 이 칸만 빠짐
"""
import base64
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import math
import os
import re
import sqlite3
import statistics
import time
import urllib.parse
import urllib.request

import owner_watch as ow
import past

API = "https://apis.data.go.kr/B553077/api/open/sdsc2/storeListInDong"
SIDO = [c[:2] for c in ow.COLLECT_ORDER]  # 받는 순서. 세종은 두 자리(36)로 물음
SIDO_NAME = {c[:2]: n for n, c in ow.SIDO_CODE.items()}
SIDO_WAS = ["27", "11", "26", "28", "12"]  # 12/24까지 쓰던 순서의 앞부분. 그때 받던 지역을 이어받는 데만 씀
BUDGET_S = 150     # 한 회차에 받는 시간. 전국 약 860쪽이라 여러 회차에 나눠 받음
WORKERS = 3
CHECK_DAYS = 7     # 새 분기 자료가 나왔는지 보는 간격
RADII = (300, 500, 1000)
NEAREST = 10
NEW_DAYS = 30      # '근처 새 사장님'은 최근 30일에 바뀐 곳
NEW_TOP = 12
ZONES = (30, 10)   # 1km 안 그 길의 음식점 수: 30곳부터 메인, 10곳부터 이면, 나머지 배후(index.html zone과 같게)
LAND_MIN = 3       # 땅값을 보여 주는 표준지 최소 수
ROAD_TOP = 7       # '길별'에 이름을 적는 길 수
NO_ROAD = 255      # 길 이름을 모르는 가게(한 바이트에 담는 길 번호는 0~254)
CATS = ["한식", "고기구이", "족발·보쌈", "횟집·해산물", "국수·냉면", "중식", "일식", "양식", "아시아 음식", "분식",
        "치킨", "피자", "버거·샌드위치", "빵·디저트", "카페", "주점", "기타"]
DLAT, DLON = 0.01, 0.0125  # 찾기용 칸 크기(둘 다 1km보다 큼 → 둘레 9칸만 보면 1km 안은 모두 들어 있음)


def cat_of(m, s):
    m, s = (m or "").strip(), (s or "").strip()
    if m == "한식":
        if "구이" in s and "해산물" not in s or "곱창" in s:
            return "고기구이"
        if "족발" in s:
            return "족발·보쌈"
        if "횟집" in s or "해산물" in s:
            return "횟집·해산물"
        if "국수" in s or "냉면" in s:
            return "국수·냉면"
        return "한식"
    if m.startswith("비알코올"):
        return "카페"
    if m == "서양식":
        return "양식"
    if m == "동남아시아":
        return "아시아 음식"
    if m in ("중식", "일식", "주점"):
        return m
    for w, c in (("치킨", "치킨"), ("피자", "피자"), ("버거", "버거·샌드위치"), ("토스트", "버거·샌드위치"), ("분식", "분식"),
                 ("빵", "빵·디저트"), ("떡", "빵·디저트"), ("아이스크림", "빵·디저트")):
        if w in s:
            return c
    return "기타"


_ROAD = re.compile(r"^(.+?(?:로|길))\s*(?:지하\s*)?(\d+(?:-\d+)?)(?=$|[\s,(])")
_LOT = re.compile(r"^(.+?(?:동|가|리))\s*(산?\s*\d+(?:-\d+)?)(?=$|[\s,(]|번지)")


def addr_key(addr):
    """건물까지의 주소를 숫자 하나로. 읍·면 이름은 자료마다 있기도 없기도 해서 뺌. 못 읽으면 None."""
    a = " ".join((addr or "").split())
    m = _ROAD.match(a) or _LOT.match(a)
    if not m:
        return None
    t = "".join(w for w in m.group(1).split() if not re.fullmatch(r"[가-힣0-9]+[읍면]", w)) + "|" + m.group(2).replace(" ", "")
    return int.from_bytes(hashlib.sha256(t.encode()).digest()[:8], "big", signed=True)


def road_of(addr):
    """도로명 주소의 길 이름('상인로', '월배로71길'). 지번 주소면 None."""
    m = _ROAD.match(" ".join((addr or "").split()))
    return m.group(1).split()[-1] if m else None


def norm(name):
    return re.sub(r"\([^)]*\)|[^0-9a-z가-힣]", "", (name or "").lower())


def same_name(a, b):
    """'맘스터치 월배점'과 '맘스터치'처럼 한쪽이 다른 쪽으로 시작하면 같은 가게로 봄(같은 건물 안에서만 견줌)."""
    a, b = norm(a), norm(b)
    return len(a) > 1 and len(b) > 1 and (a == b or a.startswith(b) or b.startswith(a))


def cell(lat, lon):
    return int(lat / DLAT) * 100000 + int(lon / DLON)


def around(cells, lat, lon, r):
    """cells {칸: [(무엇, 위도, 경도)…]}에서 r미터(1km까지) 안의 것 [(무엇, 거리)…]."""
    kx, ky, g, out = 111320 * math.cos(math.radians(lat)), 110950, cell(lat, lon), []
    for y in (-100000, 0, 100000):
        for x in (-1, 0, 1):
            for what, la, lo in cells.get(g + y + x, ()):
                d = math.hypot((lo - lon) * kx, (la - lat) * ky)
                if d <= r:
                    out.append((what, d))
    return out


def db():
    con = sqlite3.connect(os.path.join(ow.DATA_DIR, "near.db"))
    con.executescript("""
      CREATE TABLE IF NOT EXISTS shop(g INTEGER, id INTEGER, gen INTEGER, sido TEXT, name TEXT, cat INTEGER, rk INTEGER, lk INTEGER,
        lat REAL, lon REAL, rd TEXT, pnu INTEGER, PRIMARY KEY(g, id, gen)) WITHOUT ROWID;
      CREATE INDEX IF NOT EXISTS shop_rk ON shop(rk);
      CREATE TABLE IF NOT EXISTS fresh(id INTEGER PRIMARY KEY, name TEXT, cat INTEGER, prms TEXT, rk INTEGER, lk INTEGER, lat REAL, lon REAL,
        g INTEGER, rd TEXT);
      CREATE INDEX IF NOT EXISTS fresh_g ON fresh(g);
      CREATE INDEX IF NOT EXISTS fresh_rk ON fresh(rk);
      CREATE TABLE IF NOT EXISTS land_at(g INTEGER, won INTEGER, rd TEXT, lat REAL, lon REAL);
      CREATE INDEX IF NOT EXISTS land_at_g ON land_at(g);
      CREATE TABLE IF NOT EXISTS near(lcns TEXT PRIMARY KEY, sig TEXT, v TEXT) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS off(lcns TEXT, ver TEXT, id INTEGER, PRIMARY KEY(lcns, ver)) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
    """)
    for t in ("shop", "fresh"):  # 도로 이름 칸이 없던 때 만든 기록
        if "rd" not in [r[1] for r in con.execute("PRAGMA table_info(%s)" % t)]:
            con.execute("ALTER TABLE %s ADD COLUMN rd TEXT" % t)
    if "pnu" not in [r[1] for r in con.execute("PRAGMA table_info(shop)")]:
        con.execute("ALTER TABLE shop ADD COLUMN pnu INTEGER")
    return con


def _state(con):
    r = con.execute("SELECT v FROM meta WHERE k='st'").fetchone()
    return json.loads(r[0]) if r else {}


def _fin(st):
    """이번 분기 자료를 다 받은 지역(지역 목록을 따로 적기 전의 기록에서)."""
    return [c for c, ym in st.get("ready", {}).items() if ym == st["ym"]]


def _left(st):
    """아직 받을 지역(받는 순서대로). 대구 → 한 번도 안 받은 지역 → 도로 이름만 없는 지역."""
    fin, road = st.get("fin", _fin(st)), st["road"]
    return sorted((c for c in SIDO if c not in fin or c not in road), key=lambda c: (c != SIDO[0], c in fin))


def _save(con, st):
    con.execute("INSERT OR REPLACE INTO meta VALUES('st', ?)", (json.dumps(st),))
    con.commit()


def call(key, sido, page, rows=1000):
    """한 쪽 받기 → (목록, 전체 건수, 기준 연월). 오류 글에 인증키가 섞이지 않게 종류만 남김."""
    k = key if "%" in key else urllib.parse.quote(key, safe="")
    q = urllib.parse.urlencode({"type": "json", "divId": "ctprvnCd", "key": sido, "indsLclsCd": "I2", "numOfRows": rows, "pageNo": page})
    why = ""
    for wait in (2, 5, 0):
        try:
            req = urllib.request.Request(API + "?serviceKey=" + k + "&" + q, headers={"User-Agent": ow.UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read().decode("utf-8"))
            h, b = d.get("header") or {}, d.get("body") or {}
            if h.get("resultCode") == "00":
                return b.get("items") or [], int(b.get("totalCount") or 0), h.get("stdrYm") or ""
            why = "답 %s" % h.get("resultCode")
        except Exception as ex:
            why = type(ex).__name__ + (" %s" % ex.code if hasattr(ex, "code") else "")
        time.sleep(wait)
    raise RuntimeError("상가정보 받기 실패: " + why)


def _rows(items, sido, gen):
    out = []
    for x in items:
        try:
            lat, lon = float(x["lat"]), float(x["lon"])
            i = int(re.sub(r"\D", "", x["bizesId"])[-18:])
        except (KeyError, TypeError, ValueError):
            continue
        if not (33 < lat < 39.5 and 124 < lon < 132):
            continue
        b = (x.get("brchNm") or "").strip()
        name = (x.get("bizesNm") or "").strip()
        if b and not name.endswith(b):
            name += " " + b
        out.append((cell(lat, lon), i, gen, sido, name, CATS.index(cat_of(x.get("indsMclsNm"), x.get("indsSclsNm"))),
                    addr_key(x.get("rdnmAdr")), addr_key(x.get("lnoAdr")), round(lat, 6), round(lon, 6), road_of(x.get("rdnmAdr")),
                    int(x["lnoCd"]) if re.fullmatch(r"\d{19}", str(x.get("lnoCd") or "")) else None))
    return out


def fetch(budget=BUDGET_S, only=None):
    """이번 회차 몫만큼 받음. 새 분기 자료를 받는 동안에는 지난 자료가 그대로 쓰이고, 시·도 하나가 끝날 때마다 바뀜."""
    key = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
    if not key:
        return ""
    con, t0, got = db(), time.time(), 0
    try:
        st = _state(con)
        today = dt.date.today().isoformat()
        if st and "road" not in st:  # 도로 이름을 안 받던 때의 기록: 받던 지역은 마저 받고 나중에 다시 받음
            st.update(road=[], rgot=0, done=None, rd=False)
        if not st or (st.get("done") and st.get("checked", "") <= (dt.date.today() - dt.timedelta(days=CHECK_DAYS)).isoformat()):
            ym = call(key, SIDO[0], 1, 1)[2]
            if not st or ym != st.get("ym"):
                st = {"ym": ym, "gen": st.get("gen", 0) + 1, "i": 0, "page": 1, "fin": [], "ready": st.get("ready", {}), "got": 0, "road": [], "rgot": 0,
                      "t0": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
            st["checked"] = today
            _save(con, st)
        if st.get("done"):
            return ""
        with cf.ThreadPoolExecutor(WORKERS) as pool:
            if not st.get("total") and not only:  # '지금 진행 중' 칸에 몇 곳 중 몇 곳인지 보여 줄 전체 수
                if "got" not in st:
                    st["got"] = con.execute("SELECT COUNT(*) FROM shop WHERE gen=?", (st["gen"],)).fetchone()[0]
                st["total"] = sum(r[1] for r in pool.map(lambda s: call(key, s, 1, 1), SIDO))
                _save(con, st)
            if "now" not in st and st["i"] < len(SIDO) and st["page"] > 1:
                st["now"] = SIDO_WAS[st["i"]] if st["i"] < len(SIDO_WAS) else None
            while _left(st) and time.time() - t0 < budget:
                left = _left(st)
                sido = st["now"] if st.get("now") in left else left[0]  # 받던 지역은 순서가 바뀌어도 마저 받음
                if st.get("now") != sido:
                    st.update(now=sido, page=1, pages=None, rd=True)
                if only and sido not in only:
                    break
                if not st.get("pages"):
                    st["pages"] = max(1, math.ceil(call(key, sido, 1, 1)[1] / 1000))
                pages = list(range(st["page"], min(st["page"] + WORKERS * 2, st["pages"] + 1)))
                for items, _, _ in pool.map(lambda p: call(key, sido, p), pages):
                    con.executemany("INSERT OR REPLACE INTO shop VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", _rows(items, sido, st["gen"]))
                    got += len(items)
                    if sido not in st.get("fin", _fin(st)):
                        st["got"] = st.get("got", 0) + len(items)
                    if st.get("rd"):
                        st["rgot"] += len(items)
                st["page"] += len(pages)
                if st["page"] > st["pages"]:
                    con.execute("DELETE FROM shop WHERE sido=? AND gen<>?", (sido, st["gen"]))
                    st["fin"] = st.get("fin", _fin(st))
                    if sido not in st["fin"]:
                        st["fin"] = st["fin"] + [sido]
                    if st.get("rd"):
                        st["road"] = st["road"] + [sido]
                    st["ready"][sido] = st["ym"]
                    st.update(i=len(st["fin"]), page=1, pages=None, now=None)
                _save(con, st)
        if not _left(st):
            st["done"] = today
            _save(con, st)
    except Exception as ex:
        con.rollback()
        msg = str(ex) if isinstance(ex, RuntimeError) else "상가정보 받기 멈춤: " + type(ex).__name__
        ow.log(msg + " (다음 회차에 이어서)")
        return msg
    finally:
        con.close()
    msg = "상가정보: 이번 %s곳 받음(%d/%d 지역%s)" % (format(got, ","), min(st["i"] + 1, len(SIDO)), len(SIDO), (", 길 이름 %d/%d" % (len(st["road"]), len(SIDO))) + (", 완료" if st.get("done") else ""))
    ow.log(msg)
    return msg


def progress():
    """받는 중이면 {got, total, t0, now(지금 받는 지역), done(끝난 지역 수), road(도로 이름만 더 받는 중인지)}, 다 받았거나 아직 시작 전이면 None."""
    if not os.path.exists(os.path.join(ow.DATA_DIR, "near.db")):
        return None
    con = db()
    try:
        st = _state(con)
    finally:
        con.close()
    if not st or st.get("done") or not st.get("total"):
        return None
    if "road" in st and len(st.get("fin", _fin(st))) >= len(SIDO):
        left = _left(st)
        return {"got": min(st["rgot"], st["total"]), "total": st["total"], "t0": st.get("t0"), "road": True,
                "now": SIDO_NAME[st["now"] if st.get("now") in left else left[0]] if left else "", "done": len(st["road"]), "n": len(SIDO)}
    return {"got": min(st.get("got", 0), st["total"]), "total": st["total"], "t0": st.get("t0"),
            "now": next((SIDO_NAME[c] for c in ([st["now"]] if st.get("now") else []) + SIDO if c not in st.get("fin", _fin(st))), ""), "done": st["i"], "n": len(SIDO)}


def _b64(dots):
    """점들을 [방향 0~255, 거리 0~250(4m 단위)] 두 바이트씩."""
    return base64.b64encode(bytes(v for d, a in dots for v in (a, min(250, round(d / 4))))).decode()


def _place_fresh(con):
    """opened.py가 받은 새 가게 중 동그라미에 넣을 것의 칸(g)을 정함. 상가정보에 같은 건물·같은 상호가 있으면 이미 센 가게라 안 넣음."""
    out = []
    for i, name, rk, lat, lon in con.execute("SELECT id, name, rk, lat, lon FROM fresh").fetchall():
        inb = con.execute("SELECT name, lat, lon FROM shop WHERE rk=? ORDER BY gen DESC", (rk,)).fetchall() if rk else []
        if any(same_name(name, x[0]) for x in inb):
            out.append((None, lat, lon, i))
            continue
        if inb:
            lat, lon = inb[0][1:]  # 같은 건물은 상가정보 좌표에 맞춤
        out.append((cell(lat, lon) if lat else None, lat, lon, i))
    con.executemany("UPDATE fresh SET g=?, lat=?, lon=? WHERE id=?", out)
    return sum(x[0] is not None for x in out)


def _off(con, ver, base):
    """자료 기준 달 이후 문 닫은 가게(같은 건물·같은 상호)의 번호. 동그라미에서 뺌."""
    con.execute("DELETE FROM off WHERE ver<>?", (ver,))
    have = {r[0] for r in con.execute("SELECT lcns FROM off")}
    today = dt.date.today().strftime("%Y%m%d")
    todo = {lc: (n, b) for lc, n, b, d, _ in past.recent(base) if d <= today}
    mc = ow.db()
    try:
        for r in mc.execute("SELECT lcns_no, bssh_nm, addr FROM closures WHERE closed_dt BETWEEN ? AND ?", (base, today)):
            todo[r["lcns_no"]] = (r["bssh_nm"], addr_key(r["addr"]))
    finally:
        mc.close()
    for lc, (name, b) in todo.items():
        if lc not in have:
            # 문 닫고 같은 이름으로 새로 허가받은 곳(fresh)은 지금도 영업 중이라 빼지 않음
            again = b and any(same_name(name, n) for n, in con.execute("SELECT name FROM fresh WHERE rk=?", (b,)))
            hit = None if again or not b else next(
                (i for i, n in con.execute("SELECT id, name FROM shop WHERE rk=?", (b,)) if same_name(name, n)), None)
            con.execute("INSERT INTO off VALUES(?,?,?)", (lc, ver, hit))
    con.execute("INSERT OR REPLACE INTO meta VALUES('off_at', ?)", (today,))
    return {r[0] for r in con.execute("SELECT id FROM off WHERE id IS NOT NULL")}


def off_until():
    """문 닫은 가게를 어느 날까지 뺐는지."""
    con = db()
    try:
        r = con.execute("SELECT v FROM meta WHERE k='off_at'").fetchone()
        return r[0] if r else ""
    finally:
        con.close()


def _roads(around, home):
    """길마다 센 것. around: (길 이름, 거리) 목록. r: 길 이름(많은 순, 화면에 안 적는 길은 빈칸), k: 1km 안 수, q: 거리별 {길 번호: 수}, h: 이 가게 길 번호."""
    tot = {}
    for name, _ in around:
        if name:
            tot[name] = tot.get(name, 0) + 1
    if home:
        tot.setdefault(home, 0)
    names = sorted(tot, key=lambda x: (-tot[x], x))
    if home and names.index(home) >= NO_ROAD:
        names.remove(home)
        names.insert(NO_ROAD - 1, home)
    names = names[:NO_ROAD]
    no = {x: i for i, x in enumerate(names)}
    q = []
    for R in RADII:
        c = {}
        for name, d in around:
            if d <= R and name in no:
                c[no[name]] = c.get(no[name], 0) + 1
        q.append(c)
    show = {no[home]} if home else set()
    for c in q:
        show.update(sorted(c, key=lambda i: (-c[i], i))[:ROAD_TOP])
    return no, {"r": [x if i in show else "" for i, x in enumerate(names)], "k": [tot[x] for x in names], "q": q, "h": no[home] if home else None}


def _one(con, r, off, roads=False):
    """가게 하나의 주변. 위치를 못 찾으면 None. roads: 이 지역의 도로 이름을 다 받았는지."""
    k = addr_key(r.get("addr"))
    if k is None:
        return None
    inb = con.execute("SELECT id, gen, name, cat, lat, lon, rd FROM shop WHERE rk=?", (k,)).fetchall()
    if not inb and _LOT.match(" ".join((r.get("addr") or "").split())):
        inb = con.execute("SELECT id, gen, name, cat, lat, lon, rd FROM shop WHERE lk=? LIMIT 50", (k,)).fetchall()
    gen = max((x[1] for x in inb), default=0)
    inb = [x for x in inb if x[1] == gen] + con.execute("SELECT id, 0, name, cat, lat, lon, rd FROM fresh WHERE rk=? AND g IS NOT NULL", (k,)).fetchall()
    if not inb:
        return None
    me = next((x for n in (r.get("bssh_nm"), r.get("name_before")) if n for x in inb if same_name(n, x[2])), None)
    lat, lon, home = (me or inb[0])[4:]
    home = home or next((x[6] for x in inb if x[6]), None)  # 옛 기록과 섞인 건물은 이름이 있는 줄에서
    kx, ky = 111320 * math.cos(math.radians(lat)), 110950
    gy, gx = int(lat / DLAT), int(lon / DLON)
    seen, around = set(), []
    for y in (gy - 1, gy, gy + 1):
        for i, g, name, cat, la, lo, rd in con.execute(
                "SELECT id, gen, name, cat, lat, lon, rd FROM shop WHERE g BETWEEN ?1 AND ?2 UNION ALL "
                "SELECT id, 0, name, cat, lat, lon, rd FROM fresh WHERE g BETWEEN ?1 AND ?2 ORDER BY 2 DESC",
                (y * 100000 + gx - 1, y * 100000 + gx + 1)):
            dx, dy = (lo - lon) * kx, (la - lat) * ky
            d = math.hypot(dx, dy)
            if d <= RADII[-1] and i not in seen and i not in off and not (me and i == me[0]):
                seen.add(i)
                around.append((d, int(math.atan2(-dy, dx) / math.tau * 256) % 256, i, name, cat, rd))
    around.sort()
    n = []
    for R in RADII:
        c = {}
        for x in around:
            if x[0] > R:
                break
            c[x[4]] = c.get(x[4], 0) + 1
        n.append(c)
    cat = me[3] if me else None
    same = [x for x in around if x[4] == cat]
    out = {"me": me[0] if me else None, "xy": [round(lat, 6), round(lon, 6)], "c": cat, "n": n, "s": [[x[3], round(x[0]), x[2]] for x in same[:NEAREST]],
            "a": _b64((x[0], x[1]) for x in same), "b": _b64((x[0], x[1]) for x in around if x[4] != cat)}
    pnu = con.execute("SELECT pnu FROM shop WHERE rk=? AND pnu IS NOT NULL LIMIT 1", (k,)).fetchone()
    if pnu:
        out["sg"] = pnu[0] // 10 ** 14  # 시·군·구 코드(deals.py가 씀)
    if roads and home:
        no, w = _roads([(x[5], x[0]) for x in around], home)
        idx = lambda xs: base64.b64encode(bytes(no.get(x[5], NO_ROAD) for x in xs)).decode()
        out["w"] = dict(w, a=idx(same), b=idx(x for x in around if x[4] != cat))  # a·b: 위 점들과 같은 차례의 길 번호
        won = ([], [], [])
        for y in (gy - 1, gy, gy + 1):
            for p, rd, la, lo in con.execute("SELECT won, rd, lat, lon FROM land_at WHERE g BETWEEN ? AND ?", (y * 100000 + gx - 1, y * 100000 + gx + 1)):
                if rd in no and math.hypot((lo - lon) * kx, (la - lat) * ky) <= RADII[-1]:
                    c = w["k"][no[rd]]
                    won[0 if c >= ZONES[0] else 1 if c >= ZONES[1] else 2].append(p)
        if any(len(x) >= LAND_MIN for x in won):  # 상권마다 [평당 만원, 표준지 수]
            out["w"]["l"] = [[round(statistics.median(x) * 3.305785 / 10000), len(x)] if len(x) >= LAND_MIN else None for x in won]
    return out


def _dir(a, b):
    """a에서 본 b의 방향 0~255(동쪽이 0, 시계 방향. 점 그림과 같은 셈)."""
    kx = 111320 * math.cos(math.radians(a[0]))
    return int(math.atan2(-(b[0] - a[0]) * 110950, (b[1] - a[1]) * kx) / math.tau * 256) % 256


def newcomers(out, shops, today):
    """가게마다 1km 안에서 최근 NEW_DAYS일에 사장이 바뀐 다른 가게: o = [모두 몇 곳, [[인허가번호, 상호, 업종 번호, 바뀐 날, 거리, 방향 0~255]…]]. → 센 기간의 첫날"""
    since = max((dt.datetime.strptime(today, "%Y%m%d") - dt.timedelta(days=NEW_DAYS)).strftime("%Y%m%d"), past.area.OWNER_FROM)
    cells = {}
    for lc, r in shops.items():
        v = out.get(lc)
        if v and v["day"] and since <= v["day"] and not (r.get("closed_dt") and r["closed_dt"] <= today):
            cells.setdefault(cell(*v["xy"]), []).append((lc, *v["xy"]))
    for lc, v in out.items():
        if v:
            L = sorted((d, k) for k, d in around(cells, *v["xy"], RADII[-1]) if k != lc)
            v["o"] = [len(L), [[k, shops[k].get("bssh_nm") or "", out[k]["c"], out[k]["day"], round(d), _dir(v["xy"], out[k]["xy"])] for d, k in L[:NEW_TOP]]]
    return since


def build(rows, bucket_n=64):
    """→ (가게번호 → 주변 자료)를 bucket_n묶음으로 나눈 목록, 기준 연월, 아직 안 받은 지역, {가게: 위치}, 근처 새 사장님을 센 첫날. 자료가 아직 없으면 ([], '', [], {}, '')."""
    if not os.path.exists(os.path.join(ow.DATA_DIR, "near.db")):
        return [], "", [], {}, ""
    con = db()
    try:
        st = _state(con)
        if not st.get("ready"):
            return [], "", [], {}, ""
        road = [w for c in st.get("road", []) for w in SIDO_NAME[c].split("·")]
        wait = [w for c, n in SIDO_NAME.items() if c not in st["ready"] for w in n.split("·")]
        shops = {}
        for r in rows:  # 같은 가게는 가장 최근 변경 건으로
            o = shops.get(r.get("lcns_no"))
            if r.get("lcns_no") and (not o or (r.get("chng_dt") or "") > (o.get("chng_dt") or "")):
                shops[r["lcns_no"]] = r
        # 받은 시·도가 늘거나 새 자료로 바뀌면 다시 셈(시·도 경계 근처까지 맞게)
        ver = hashlib.sha256(json.dumps([st["ready"], st.get("road", []), con.execute("SELECT v FROM meta WHERE k='land_at'").fetchone()], sort_keys=True).encode()).hexdigest()[:8]
        off_at = (con.execute("SELECT v FROM meta WHERE k='off_at'").fetchone() or [""])[0]
        today, off = dt.date.today().strftime("%Y%m%d"), None
        if off_at != today or con.execute("SELECT 1 FROM off WHERE ver=? LIMIT 1", (ver,)).fetchone() is None:
            _place_fresh(con)
            off = _off(con, ver, min(st["ready"].values()) + "01")  # 하루 한 번(또는 새 자료가 오면) 폐업한 곳을 빼고 모두 다시 셈
        ver += today + "o"
        if off is None:
            off = {r[0] for r in con.execute("SELECT id FROM off WHERE id IS NOT NULL")}
        have = {a: (b, c) for a, b, c in con.execute("SELECT lcns, sig, v FROM near")}
        out = {}
        for lc, r in shops.items():
            sig = ver + hashlib.sha256(("%s|%s|%s" % (r.get("addr"), r.get("bssh_nm"), r.get("name_before"))).encode()).hexdigest()[:8]
            if lc in have and have[lc][0] == sig:
                out[lc] = json.loads(have[lc][1])
                continue
            v = _one(con, r, off, r.get("region") in road) if r.get("region") not in wait else None  # 덜 받은 지역은 세지 않음(적게 나오므로)
            out[lc] = json.loads(json.dumps(v))
            con.execute("INSERT OR REPLACE INTO near VALUES(?,?,?)", (lc, sig, json.dumps(v, ensure_ascii=False)))
        con.commit()
    finally:
        con.close()
    # 가까운 같은 업종 가게 중 우리 표에 사장 바뀜이 있는 곳 표시
    changed = {}
    for r in rows:
        v, d = out.get(r.get("lcns_no")), r.get("chng_dt") or ""
        if v and v["me"] and not r.get("gone") and d <= today:
            changed[v["me"]] = max(d, changed.get(v["me"], ""))
    day = {}  # 가게마다 가장 최근에 사장이 바뀐 날(예정과 취소 의심은 뺌)
    for r in rows:
        if not r.get("gone") and (r.get("chng_dt") or "") <= today:
            day[r.get("lcns_no")] = max(r.get("chng_dt") or "", day.get(r.get("lcns_no"), ""))
    for lc, v in out.items():
        if v:
            v["day"] = day.get(lc, "")
    new_from = newcomers(out, shops, today)
    spots = {lc: tuple(v["xy"]) for lc, v in out.items() if v}
    buckets = [{} for _ in range(bucket_n)]
    for lc, v in out.items():
        if v:
            v = dict(v, s=[[a, d, changed.get(i, "")] for a, d, i in v["s"]])
            for k in ("me", "xy", "day"):
                v.pop(k)
        buckets[int(lc[-6:]) % bucket_n if lc[-6:].isdigit() else 0][lc] = v
    return buckets, max(st["ready"].values()), wait, spots, new_from
