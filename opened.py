# -*- coding: utf-8 -*-
"""
상권분석 '주변 가게'에 더할, 상가정보에 아직 없는 새 가게. 행정안전부 일반음식점(data.go.kr 15154916)·휴게음식점(15154921) 조회서비스를 씀.
상가정보는 석 달마다 나오고 새 가게가 늦게 실려서, FROM 이후 허가받아 영업 중인 곳을 따로 받아 state/near.db의 fresh 표에 둠.
업태(한식·분식·커피숍 등)와 좌표가 함께 옴. 매일 갱신되고 이틀 전 내용까지 나옴.
환경변수: DATA_GO_KR_KEY(상가정보와 같은 키). 활용신청 전이면 기록만 남기고 넘어감
"""
import datetime as dt
import hashlib
import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import near
import owner_watch as ow

SERVICES = ("general_restaurants", "rest_cafes")
FROM = "20260101"
ROWS = 100          # 정부가 정한 한 쪽 최대
CALLS_DAY = 400     # 하루 한도(자료마다 500번)보다 적게
CALLS_RUN = 60
BUDGET_S = 60
SKIP = ("편의점", "백화점", "출장조리", "철도역구내", "고속도로", "유원지", "관광호텔")  # 상가정보의 음식점에 없는 것
BY_TYPE = {"중국식": "중식", "일식": "일식", "경양식": "양식", "패밀리레스트랑": "양식", "분식": "분식", "김밥(도시락)": "분식", "까페": "카페",
           "커피숍": "카페", "다방": "카페", "전통찻집": "카페", "통닭(치킨)": "치킨", "식육(숯불구이)": "고기구이", "횟집": "횟집·해산물",
           "복어취급": "횟집·해산물", "냉면집": "국수·냉면", "외국음식전문점(인도,태국등)": "아시아 음식", "호프/통닭": "주점",
           "정종/대포집/소주방": "주점", "감성주점": "주점", "라이브카페": "주점", "과자점": "빵·디저트", "제과점영업": "빵·디저트", "아이스크림": "빵·디저트",
           "패스트푸드": "버거·샌드위치", "한식": "한식", "탕류(보신용)": "한식"}
BY_NAME = (("치킨|통닭|닭강정", "치킨"), ("피자", "피자"), ("버거|샌드위치|토스트|써브웨이", "버거·샌드위치"), ("족발|보쌈", "족발·보쌈"),
           ("떡볶이|김밥|분식|만두", "분식"), ("커피|카페|까페|coffee|cafe", "카페"), ("베이커리|제과|빵집|도넛|디저트|빙수", "빵·디저트"),
           ("반점|짬뽕|마라", "중식"), ("초밥|스시|라멘|돈까스|이자카야", "일식"), ("쌀국수", "아시아 음식"), ("국수|냉면|칼국수|막국수", "국수·냉면"),
           ("삼겹|갈비|숯불|막창|곱창|고기", "고기구이"), ("횟집|수산|조개|해물", "횟집·해산물"), ("호프|포차|맥주|주막", "주점"))
VAGUE = ("한식", "호프/통닭", "기타", "패스트푸드", "")  # 묶음이 커서 상호로 한 번 더 나누는 업태


def cat_of(kind, name):
    kind, low = (kind or "").strip(), (name or "").lower()
    if kind in VAGUE or kind not in BY_TYPE:
        for w, c in BY_NAME:
            if re.search(w, low):
                return c
    return BY_TYPE.get(kind, "기타")


def to_wgs84(x, y):
    """중부원점TM(EPSG:5174, 베셀) → 위도·경도."""
    a, f = 6377397.155, 1 / 299.1528128
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    m_of = lambda p: a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * p - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * p)
                          + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * p) - 35 * e2 ** 3 / 3072 * math.sin(6 * p))
    mu = (m_of(math.radians(38)) + y - 500000) / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
          + 151 * e1 ** 3 / 96 * math.sin(6 * mu) + 1097 * e1 ** 4 / 512 * math.sin(8 * mu))
    s, c, t = math.sin(p1), math.cos(p1), math.tan(p1) ** 2
    c1, n1 = ep2 * c * c, a / math.sqrt(1 - e2 * s * s)
    r1, d = a * (1 - e2) / (1 - e2 * s * s) ** 1.5, (x - 200000) / n1
    lat = p1 - n1 * math.tan(p1) / r1 * (d ** 2 / 2 - (5 + 3 * t + 10 * c1 - 4 * c1 ** 2 - 9 * ep2) * d ** 4 / 24
                                         + (61 + 90 * t + 298 * c1 + 45 * t ** 2 - 252 * ep2 - 3 * c1 ** 2) * d ** 6 / 720)
    lon = math.radians(127.0028902777778) + (d - (1 + 2 * t + c1) * d ** 3 / 6
                                             + (5 - 2 * c1 + 28 * t - 3 * c1 ** 2 + 8 * ep2 + 24 * t ** 2) * d ** 5 / 120) / c
    # 베셀 → WGS84 (7개 값 변환)
    n = a / math.sqrt(1 - e2 * math.sin(lat) ** 2)
    X, Y, Z = n * math.cos(lat) * math.cos(lon), n * math.cos(lat) * math.sin(lon), n * (1 - e2) * math.sin(lat)
    rx, ry, rz, k = (math.radians(v / 3600) for v in (1.16, -2.31, -1.63, 0))
    k = 1 + 6.43e-6
    X, Y, Z = -115.80 + k * (X - rz * Y + ry * Z), 474.99 + k * (rz * X + Y - rx * Z), 674.11 + k * (-ry * X + rx * Y + Z)
    a, f = 6378137.0, 1 / 298.257223563
    e2, p = f * (2 - f), math.hypot(X, Y)
    lat = math.atan2(Z, p * (1 - e2))
    for _ in range(5):
        lat = math.atan2(Z + e2 * a / math.sqrt(1 - e2 * math.sin(lat) ** 2) * math.sin(lat), p)
    return math.degrees(lat), math.degrees(math.atan2(Y, X))


def call(key, svc, page, **cond):
    """한 쪽 → (목록, 전체 건수). 오류 글에 인증키가 섞이지 않게 종류만 남김."""
    k = key if "%" in key else urllib.parse.quote(key, safe="")
    q = "".join("&%s=%s" % (urllib.parse.quote("cond[%s]" % c.replace("__", "::")), urllib.parse.quote(v)) for c, v in cond.items())
    why = ""
    for wait in (2, 5, 0):
        try:
            req = urllib.request.Request("https://apis.data.go.kr/1741000/%s/info?serviceKey=%s&pageNo=%d&numOfRows=%d&returnType=json%s" % (
                svc, k, page, ROWS, q), headers={"User-Agent": ow.UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.loads(r.read().decode("utf-8")).get("response") or {}
            if str((d.get("header") or {}).get("resultCode")) in ("0", "00"):
                b = d.get("body") or {}
                it = b.get("items") or []
                it = it.get("item") or [] if isinstance(it, dict) else it
                return it if isinstance(it, list) else [it], int(b.get("totalCount") or 0)
            why = "답 %s" % (d.get("header") or {}).get("resultCode")
        except urllib.error.HTTPError as ex:
            why = "HTTP %s" % ex.code
            if ex.code in (401, 403):
                raise PermissionError(why)
        except Exception as ex:
            why = type(ex).__name__
        time.sleep(wait)
    raise RuntimeError(why)


def row_of(x):
    """영업 중인 가게 한 줄. 담지 않을 가게면 None."""
    kind, name = (x.get("BZSTAT_SE_NM") or "").strip(), (x.get("BPLC_NM") or "").strip()
    d = re.sub(r"\D", "", x.get("LCPMT_YMD") or "")[:8]
    if not name or d < FROM or any(w in kind for w in SKIP):
        return None
    try:
        lat, lon = to_wgs84(float(x["CRD_INFO_X"]), float(x["CRD_INFO_Y"]))
    except (KeyError, TypeError, ValueError):
        lat = lon = None
    if lat is None or not (33 < lat < 39.5 and 124 < lon < 132):
        lat = lon = None  # 좌표가 빈 곳은 near.py가 같은 건물 위치로 채움
    return (name, near.CATS.index(cat_of(kind, name)), d, near.addr_key(x.get("ROAD_NM_ADDR")), near.addr_key(x.get("LOTNO_ADDR")), lat, lon, near.road_of(x.get("ROAD_NM_ADDR")))


def save(con, svc, items):
    for x in items:
        i = -int.from_bytes(hashlib.sha256((svc + str(x.get("MNG_NO"))).encode()).digest()[:6], "big") - 1  # 상가정보 번호와 안 겹치게 음수
        v = row_of(x) if str(x.get("SALS_STTS_CD")).lstrip("0") == "1" else None
        if v:
            con.execute("INSERT OR REPLACE INTO fresh(id,name,cat,prms,rk,lk,lat,lon,rd) VALUES(?,?,?,?,?,?,?,?,?)", (i,) + v)
        else:
            con.execute("DELETE FROM fresh WHERE id=?", (i,))


def fetch(budget=BUDGET_S):
    """처음엔 FROM 이후 허가받은 곳 전체를 나눠 받고, 다 받으면 하루 한 번 최근에 바뀐 것만 받음."""
    key = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
    if not key:
        return ""
    con, t0, n = near.db(), time.time(), 0
    today = dt.date.today().isoformat()
    try:
        r = con.execute("SELECT v FROM meta WHERE k='fresh'").fetchone()
        st = json.loads(r[0]) if r else {}
        if st.get("day") != today:
            st.update(day=today, used={})
        for svc in SERVICES:
            s = st.setdefault(svc, {"page": 1})
            if s.get("at") == today:
                continue
            if s.get("at") and not s.get("since"):  # 그 뒤로 바뀐 것(새로 연 곳, 문 닫은 곳). 자료가 이틀 늦어 넉넉히 겹쳐 받음
                s.update(page=1, since=(dt.date.fromisoformat(s["at"]) - dt.timedelta(days=4)).strftime("%Y%m%d000000"))
            cond = {"LCPMT_YMD__GTE": FROM}
            if s.get("since"):
                cond["DAT_UPDT_PNT__GTE"] = s["since"]
            if not s.get("total"):  # 두 자료의 전체 수를 먼저 알아 둠('지금 진행 중' 칸)
                for v in SERVICES:
                    if not (st.get(v) or {}).get("total"):
                        st.setdefault(v, {"page": 1})["total"] = call(key, v, 1, LCPMT_YMD__GTE=FROM)[1]
                        st["used"][v] = st["used"].get(v, 0) + 1
            while time.time() - t0 < budget and n < CALLS_RUN and st["used"].get(svc, 0) < CALLS_DAY:
                items, total = call(key, svc, s["page"], **cond)
                n += 1
                st["used"][svc] = st["used"].get(svc, 0) + 1
                save(con, svc, items)
                s["page"] += 1
                s["total"] = total
                end = len(items) < ROWS or (s["page"] - 1) * ROWS >= total
                if end:
                    s.update(at=today, since=None, page=1)
                con.execute("INSERT OR REPLACE INTO meta VALUES('fresh', ?)", (json.dumps(st),))
                con.commit()
                if end:
                    break
        if not n:
            return ""
    except PermissionError:
        ow.log("새 가게 자료: 활용신청이 아직 안 열림")
        return ""
    except Exception as ex:
        con.rollback()
        ow.log("새 가게 자료를 이번엔 못 받음(다음 회차에 이어서):", str(ex) if isinstance(ex, RuntimeError) else type(ex).__name__)
        return ""
    finally:
        total = con.execute("SELECT COUNT(*) FROM fresh").fetchone()[0]
        con.close()
    msg = "새 가게 자료: 이번 %d쪽, 지금까지 %s곳%s" % (n, format(total, ","), "" if all(st[s].get("at") for s in SERVICES) else " (이어서 받음)")
    ow.log(msg)
    return msg


def progress():
    """처음 전체를 받는 중이면 {got, total}, 아니면 None(활용신청이 안 열려 하나도 못 받은 동안도 None)."""
    if not os.path.exists(os.path.join(ow.DATA_DIR, "near.db")):
        return None
    con = near.db()
    try:
        r = con.execute("SELECT v FROM meta WHERE k='fresh'").fetchone()
    finally:
        con.close()
    st = json.loads(r[0]) if r else {}
    p = [st.get(s) or {} for s in SERVICES]
    if all(s.get("at") for s in p) or not all(s.get("total") for s in p):
        return None
    return {"got": sum(s["total"] if s.get("at") else min((s["page"] - 1) * ROWS, s["total"]) for s in p), "total": sum(s["total"] for s in p)}


def ready():
    """새 가게 자료를 어느 날까지 받았는지(처음 전체를 다 받은 뒤부터). 아직이면 ''."""
    con = near.db()
    try:
        r = con.execute("SELECT v FROM meta WHERE k='fresh'").fetchone()
        st = json.loads(r[0]) if r else {}
        at = [(st.get(s) or {}).get("at") or "" for s in SERVICES]
        return min(at).replace("-", "")
    finally:
        con.close()
