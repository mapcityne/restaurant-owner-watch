# -*- coding: utf-8 -*-
"""
상권분석 창의 '동네에 사는 사람'과 '근처 학교'. 모두 state/near.db에 둠(언제든 다시 받을 수 있어 기록 백업에는 안 들어감).
 1) 인구: 행정안전부 법정동별 성/연령별 주민등록 인구수(data.go.kr 15108074). 달마다 새로 나옴. 시·군·구 하나를 물으면 그 안의 동을 모두 줌
 2) 아파트: 국토교통부 공동주택 단지 목록(15057332)과 기본 정보(15058453). 표에 있는 가게의 동만 단지마다 세대수를 받음
 3) 학교: 전국초중등학교위치표준데이터(15021148). 공공데이터포털의 파일 내려받기로 받음(키 필요 없음)
환경변수: DATA_GO_KR_KEY(공공데이터포털 인증키, 셋 중 앞의 둘)
"""
import concurrent.futures as cf
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import area
import near
import owner_watch as ow

PPL = "https://apis.data.go.kr/1741000/stdgSexdAgePpltn/selectStdgSexdAgePpltn"
APT_LIST = "https://apis.data.go.kr/1613000/AptListService4/getSidoAptList4"
APT = "https://apis.data.go.kr/1613000/AptBasisInfoServiceV6/getAphusBassInfoV6"
FILE = "https://www.data.go.kr/download/"
SCHOOL_PK = "15021148"
BUDGET_S = 50        # 한 회차에 인구와 아파트를 받는 시간(각각)
WORKERS = 8          # 인구 서버는 한 번 답하는 데 10초쯤 걸려(12/30 실측) 여러 개를 함께 물음
PER_RUN = {"동네 인구": 30, "아파트 세대수": 350}  # 한 회차에 받는 양(끝나는 예상 시각에 씀)
APT_ROWS = 1000
APT_DAYS = 30        # 단지 목록을 다시 받는 간격
SCHOOL_DAYS = 60
SCHOOL_MIN = 9000    # 학교는 약 1만 2천 곳. 이보다 적게 오면 잘못 온 것으로 보고 안 바꿈
RADIUS = 1000
SCHOOL_TOP = 5
LEVEL = ("초등학교", "중학교", "고등학교")


def dkey(dong):
    """'광주광역시 동구 계림동'과 '전남광주통합특별시 동구 계림동'처럼 시·도 이름이 달라도 같은 동이면 같은 글."""
    w = (dong or "").split()
    return " ".join([ow.region_of(dong) or w[0]] + w[1:]) if w else ""


def db():
    con = near.db()
    con.executescript("""
      CREATE TABLE IF NOT EXISTS ppl(code TEXT PRIMARY KEY, sgg TEXT, ym TEXT, k TEXT, ages TEXT) WITHOUT ROWID;
      CREATE INDEX IF NOT EXISTS ppl_k ON ppl(k);
      CREATE TABLE IF NOT EXISTS ppl_got(sgg TEXT PRIMARY KEY, ym TEXT) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS apt(code TEXT PRIMARY KEY, sido TEXT, bjd TEXT, n INTEGER) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS school(name TEXT, lat REAL, lon REAL);
    """)
    return con


def _meta(con, k):
    r = con.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return json.loads(r[0]) if r else {}


def _put(con, k, v):
    con.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, json.dumps(v)))


def _get(url, q, key="", timeout=40):
    """자료 하나 받기. 오류 글에 인증키가 섞이지 않게 종류만 남김. 가끔 답 없이 끊겨서 몇 번 더 해 봄."""
    why = ""
    url += "?" + ("serviceKey=%s&" % key if key else "") + urllib.parse.urlencode(q, True)
    for wait in (1, 2, 4, 8, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ow.UA}), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as ex:
            why = "HTTP %s" % ex.code
            if ex.code in (401, 403):
                raise PermissionError(why)
        except Exception as ex:
            why = type(ex).__name__
        time.sleep(wait)
    raise RuntimeError(why)


def _try(f, *a):
    """하나가 안 돼도 나머지는 담을 수 있게, 실패하면 None(다음 회차에 다시). 활용신청이 안 열린 것은 그대로 알림."""
    try:
        return f(*a)
    except PermissionError:
        raise
    except Exception:
        return None


def _stream(f, items, until):
    """items를 WORKERS개씩 함께 물어, 끝나는 대로 (하나, 답)을 내줌. until이 지나면 새로 묻지 않음."""
    items = iter(items)
    with cf.ThreadPoolExecutor(WORKERS) as pool:
        run = {}
        while True:
            while len(run) < WORKERS and time.time() < until:
                x = next(items, None)
                if x is None:
                    break
                run[pool.submit(_try, f, x)] = x
            if not run:
                return
            for d in cf.wait(run, return_when=cf.FIRST_COMPLETED)[0]:
                yield run.pop(d), d.result()


def _list(x):
    return x if isinstance(x, list) else [x] if x else []


# ── 인구
def ppl_page(key, code, lv, ym, page):
    d = _get(PPL, {"stdgCd": code, "srchFrYm": ym, "srchToYm": ym, "lv": lv, "regSeCd": 1, "type": "JSON", "numOfRows": 100, "pageNo": page}, key)["Response"]
    h = d.get("head") or {}
    if str(h.get("resultCode")) not in ("0", "00"):
        if str(h.get("resultCode")) in ("3", "03", "10"):  # 아직 안 나온 달이나 자료가 없는 곳
            return [], 0
        raise RuntimeError("답 %s" % h.get("resultCode"))
    return _list((d.get("items") or {}).get("item") if isinstance(d.get("items"), dict) else d.get("items")), int(h.get("totalCount") or 0)


def ppl_all(key, code, lv, ym):
    rows, n = ppl_page(key, code, lv, ym, 1)
    for p in range(2, -(-n // 100) + 1):
        rows += ppl_page(key, code, lv, ym, p)[0]
    if len(rows) < n:
        raise RuntimeError("%d줄 중 %d줄만 옴" % (n, len(rows)))
    return rows


def ages(r):
    """나이대별 [19세까지, 20대, 30대, 40대, 50대, 60세부터]."""
    a = [int(r.get("male%dAgeNmprCnt" % x) or 0) + int(r.get("feml%dAgeNmprCnt" % x) or 0) for x in range(0, 101, 10)]
    return [a[0] + a[1], a[2], a[3], a[4], a[5], sum(a[6:])]


def fetch_ppl(con, key, until, today):
    """→ 이번에 받은 시·군·구 수."""
    st, n = _meta(con, "ppl"), 0
    if st.get("checked") != today.isoformat():  # 하루 한 번, 새 달 자료가 나왔는지
        first = today.replace(day=1)
        m1 = first - dt.timedelta(days=1)
        for m in (m1, m1.replace(day=1) - dt.timedelta(days=1)):
            ym = m.strftime("%Y%m")
            if ym == st.get("ym"):
                break
            if ppl_page(key, "2700000000", 2, ym, 1)[1]:
                L = []
                with cf.ThreadPoolExecutor(WORKERS) as pool:
                    all_ = list(pool.map(lambda c: ppl_all(key, c + "00000000", 2, ym), near.SIDO))
                for rows in all_:
                    got = [(r["stdgCd"], (r.get("sggNm") or "").strip()) for r in rows]
                    names = [x for _, x in got]
                    # '수원시'처럼 아래에 구가 있는 시는 구로만 받음(겹치지 않게)
                    L += [x for x, s in got if not any(o.startswith(s + " ") for o in names if s)]
                st = {"ym": ym, "sgg": L}
                break
        st["checked"] = today.isoformat()
        _put(con, "ppl", st)
        con.commit()
    if not st.get("ym"):
        return 0
    have = dict(con.execute("SELECT sgg, ym FROM ppl_got"))
    left = [s for s in st["sgg"] if have.get(s) != st["ym"]]
    for s, rows in _stream(lambda c: ppl_all(key, c, 3, st["ym"]), left, until):
        if not rows:
            continue
        con.execute("DELETE FROM ppl WHERE sgg=?", (s,))
        con.executemany("INSERT OR REPLACE INTO ppl VALUES(?,?,?,?,?)", [
            (r["stdgCd"], s, st["ym"], dkey(" ".join(w for w in (r.get("ctpvNm"), r.get("sggNm"), r.get("stdgNm")) if w)), json.dumps(ages(r)))
            for r in rows])
        con.execute("INSERT OR REPLACE INTO ppl_got VALUES(?,?)", (s, st["ym"]))
        n += 1
        _put(con, "ppl_p", {"got": len(st["sgg"]) - len(left) + n, "total": len(st["sgg"])})
        con.commit()
    return n


# ── 아파트
def apt_list(key, sido):
    out, page = [], 1
    while True:
        b = _get(APT_LIST, {"sidoCode": sido, "numOfRows": APT_ROWS, "pageNo": page, "_type": "json"}, key)["response"]["body"]
        items = b.get("items") or []
        L = _list(items.get("item") if isinstance(items, dict) else items)
        out += [(x["kaptCode"], sido, str(x.get("bjdCode") or "")) for x in L if x.get("kaptCode")]
        if not L or page * APT_ROWS >= int(b.get("totalCount") or 0):
            return out
        page += 1


def apt_homes(key, code):
    d = _get(APT, {"kaptCode": code, "_type": "json"}, key, 5)["response"]["body"].get("item") or {}
    try:
        return max(0, int(float(d.get("kaptdaCnt") or 0)))
    except (TypeError, ValueError):
        return 0


def bjd_of(con, want):
    """동(dkey) → 법정동 코드들. 읍·면은 그 안의 리를 모두."""
    out = {}
    for code, k in con.execute("SELECT code, k FROM ppl"):
        if k in want:
            out.setdefault(k, []).append(code)
    return out


def _apt_of(codes):
    """단지 목록의 법정동 코드로 견줄 앞자리. 읍·면은 리까지 적힌 단지와 읍·면까지만 적힌 단지가 섞여 있어 8자리로."""
    return {c if c.endswith("00") else c[:8] for c in codes}


def _apts(con):
    """법정동 코드 10자리와 앞 8자리마다 [단지 코드, 세대수] 목록."""
    by = {}
    for code, bjd, n in con.execute("SELECT code, bjd, n FROM apt"):
        by.setdefault(bjd, []).append((code, n))
        by.setdefault(bjd[:8], []).append((code, n))
    return by


def fetch_apt(con, key, until, today, want):
    st, n = _meta(con, "apt"), 0
    old = (today - dt.timedelta(days=APT_DAYS)).isoformat()
    for s in near.SIDO:
        if time.time() > until:
            return n
        if st.get(s, "") <= old:
            L = apt_list(key, s)
            if L:
                have = {c: x for c, x in con.execute("SELECT code, n FROM apt WHERE sido=?", (s,))}
                con.execute("DELETE FROM apt WHERE sido=?", (s,))
                con.executemany("INSERT OR REPLACE INTO apt VALUES(?,?,?,?)", [x + (have.get(x[0]),) for x in L])
            st[s] = today.isoformat()
            _put(con, "apt", st)
            con.commit()
    by, codes, order = _apts(con), bjd_of(con, set(want)), []
    for k in sorted(codes, key=lambda k: want[k]):  # 자료 받는 지역 순서대로
        for c in _apt_of(codes[k]):
            order += [a for a, x in by.get(c, []) if x is None]
    order = list(dict.fromkeys(order))
    total = len({a for k in codes for c in _apt_of(codes[k]) for a, _ in by.get(c, [])})
    for c, x in _stream(lambda c: apt_homes(key, c), order, until):
        if x is not None:
            con.execute("UPDATE apt SET n=? WHERE code=?", (x, c))
            n += 1
    if total:
        _put(con, "apt_p", {"got": total - len(order) + n, "total": total})
    con.commit()
    return n


# ── 학교
def fetch_school(con, today):
    st = _meta(con, "school")
    if st.get("at", "") > (today - dt.timedelta(days=SCHOOL_DAYS)).isoformat():
        return 0
    h = _get(FILE + "columList.json", {"pk": SCHOOL_PK, "ext": "CSV"})
    total, rows, page = int(h["totalCount"]), [], 1
    while len(rows) < total:
        L = _get(FILE + "standard.json", {"publicDataPk": SCHOOL_PK, "colNmList": h["tableVO"]["colNmList"], "totalCount": total,
                                          "svcTableNm": h["tableVO"]["svcTableNm"], "perPage": 10000, "page": page})
        if not L:
            break
        rows += L
        page += 1
    out = set()
    for r in rows:
        try:
            lat, lon = float(r["LATITUDE"]), float(r["LONGITUDE"])
        except (KeyError, TypeError, ValueError):
            continue
        if r.get("SCHOOL_SE") in LEVEL and r.get("OPER_STTUS") == "운영" and 33 < lat < 39.5 and 124 < lon < 132:
            out.add(((r.get("SCHOOL_NM") or "").strip(), lat, lon))
    if len(out) < SCHOOL_MIN:
        raise RuntimeError("학교가 %d곳만 옴" % len(out))
    con.execute("DELETE FROM school")
    con.executemany("INSERT INTO school VALUES(?,?,?)", sorted(out))
    _put(con, "school", {"at": today.isoformat(), "ref": max(str(r.get("REFERENCE_DATE") or "") for r in rows)})
    con.commit()
    return len(out)


def dongs(addrs):
    """주소들 → {동(dkey): 받는 지역 순서}"""
    return {dkey(d): ow.region_rank(d) for d in {area.dong_of(a) for a in addrs} if d}


def fetch(addrs, budget=BUDGET_S):
    """addrs: 표에 있는 가게의 주소. 하나가 안 돼도 나머지는 받음."""
    con, today, out = db(), dt.date.today(), []
    key = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
    key = key if "%" in key else urllib.parse.quote(key, safe="")
    jobs = [("학교", "%s곳 받음", lambda: fetch_school(con, today))]
    if key:
        jobs += [("동네 인구", "시·군·구 %s곳 받음", lambda: fetch_ppl(con, key, time.time() + budget, today)),
                 ("아파트 세대수", "단지 %s곳 받음", lambda: fetch_apt(con, key, time.time() + budget, today, dongs(addrs)))]
    try:
        for what, text, job in jobs:
            try:
                n = job()
                if n:
                    out.append("%s: %s" % (what, text % format(n, ",")))
            except PermissionError:
                out.append(what + ": 활용신청이 아직 안 열림")
            except Exception as ex:
                con.rollback()
                out.append("%s: 이번엔 못 받음(다음 회차에 이어서) %s" % (what, ex if isinstance(ex, RuntimeError) else type(ex).__name__))
    finally:
        con.close()
    for m in out:
        ow.log(m)
    return " / ".join(out)


def progress():
    """아직 받는 중인 것 [(이름, 받은 수, 전체 수, 단위)]. 새로 들어온 가게의 동 몇 곳만 남았을 때는 뺌."""
    con = db()
    try:
        out = []
        for k, what, unit in (("ppl_p", "동네 인구", "개 시·군·구"), ("apt_p", "아파트 세대수", "개 단지")):
            p = _meta(con, k)
            if p and p["got"] < p["total"] * 0.98:
                out.append((what, p["got"], p["total"], unit))
        return out
    finally:
        con.close()


def people(want):
    """{동: [기준 연월, 나이대별 6칸, 아파트 단지 수, 세대수]}. 아파트 세대수를 아직 다 못 받은 동은 단지 수가 None."""
    con, out = db(), {}
    try:
        listed, by, codes = _meta(con, "apt"), _apts(con), bjd_of(con, set(want.values()))
        for d, k in want.items():
            if k not in codes:
                continue
            rows = con.execute("SELECT ym, ages FROM ppl WHERE k=?", (k,)).fetchall()
            a = [sum(x) for x in zip(*(json.loads(r[1]) for r in rows))]
            if not sum(a):
                continue
            homes = dict(x for c in _apt_of(codes[k]) for x in by.get(c, []))
            ok = any(listed.get(c[:2]) for c in codes[k]) and None not in homes.values()
            L = [n for n in homes.values() if n]
            out[d] = [max(r[0] for r in rows), a, len(L) if ok else None, sum(L) if ok else None]
        return out
    finally:
        con.close()


def schools(spots):
    """{가게: (위도, 경도)} → {가게: [1km 안 학교 수, [[이름, 거리]…]]}, 자료 기준일. 자료가 아직 없으면 ({}, '')."""
    con = db()
    try:
        ref, cells = _meta(con, "school").get("ref", ""), {}
        for name, lat, lon in con.execute("SELECT name, lat, lon FROM school"):
            cells.setdefault(near.cell(lat, lon), []).append((name, lat, lon))
    finally:
        con.close()
    if not cells:
        return {}, ""
    out = {}
    for lc, (lat, lon) in spots.items():
        L = sorted((d, x[0]) for x, d in near.around(cells, lat, lon, RADIUS))
        out[lc] = [len(L), [[n, round(d)] for d, n in L[:SCHOOL_TOP]]]
    return out, ref


def build(ar, spots):
    """area.build가 만든 자료(ar)에 동마다 ppl, 가게마다 sc를 붙임. spots: near.build가 찾은 가게 위치."""
    ar["ppl"] = people({d: dkey(d) for d in ar.get("dong") or {}})
    got, ref = schools(spots)
    for lc, v in got.items():
        if lc in ar["shop"]:
            ar["shop"][lc]["sc"] = v
    ar["sc_at"] = ref
    con = db()
    try:
        p = _meta(con, "ppl_p")
    finally:
        con.close()
    ar["ppl_all"] = bool(p) and p["got"] >= p["total"]  # 다 받았는데 없으면 '모으는 중'이 아니라 자료에 없는 동
    return "사는 사람: 동 %d곳 중 %d곳, 아파트까지 %d곳 / 학교: 가게 %d곳" % (
        len(ar.get("dong") or {}), len(ar["ppl"]), sum(v[2] is not None for v in ar["ppl"].values()), len(got))
