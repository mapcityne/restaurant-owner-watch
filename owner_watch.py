# -*- coding: utf-8 -*-
"""
음식점 대표자 변경 감시 (식품안전나라)

동작 방식
1) 식품안전나라 OpenAPI I2861 '음식점업소 인허가 변경 정보'에서
   최근 7일 변경분을 가져와, 변경구분이 '소유자 또는 대표자'인 건만 고릅니다.
   (인허가번호는 그대로이고 대표자만 바뀐 건 = 지위승계·대표자 변경)
2) 고른 건마다 식품안전나라 업체검색 화면과 같은 방식으로
   현재 대표자(김*수 형태)와 영업상태(정상/폐업 등)를 조회합니다.
3) 프로그램이 전에 본 대표자 이름이 있으면 '종전 → 현재'로 보여 줍니다.

실행
  python owner_watch.py           웹 화면 실행 (http://127.0.0.1:8765)
  python owner_watch.py --once    한 번만 조회하고 결과를 화면에 출력
  python owner_watch.py --probe   API 키와 사이트 조회가 되는지 점검

Python 3.8 이상, 추가 설치 없음(표준 라이브러리만 사용).
"""
import csv
import datetime as dt
import hashlib
import hmac
import secrets
import http.cookiejar
import io
import json
import os
import re
import sqlite3
import sys
import threading
import time
import traceback
import urllib.parse
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    import run_log
except ImportError:  # 이 파일만 쓰는 곳(Docker)
    run_log = None

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR") or HERE  # 서버 배포 시 영구 저장 폴더
os.makedirs(DATA_DIR, exist_ok=True)
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
DB_PATH = os.path.join(DATA_DIR, "watch.db")
CSV_LOG = os.path.join(DATA_DIR, "대표자변경_감지내역.csv")

API_BASE = "http://openapi.foodsafetykorea.go.kr/api"
SERVICE = "I2861"  # 음식점업소 인허가 변경 정보
OWNER_CHANGE_WORD = "대표자"  # 변경구분 '소유자 또는 대표자'
SITE = "https://www.foodsafetykorea.go.kr"
SITE_PAGE = SITE + "/portal/specialinfo/searchInfoCompany.do?menu_grp=MENU_NEW04&menu_no=2813"
SITE_AJAX = SITE + "/ajax/portal/specialinfo/searchBsnList.do"
SITE_SIDO = "11,26,27,28,30,31,3611,41,51,43,44,52,12,47,48,50"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"

# 화면의 지역 칩 → 주소 앞부분
REGIONS = {
    "서울": ["서울"],
    "부산": ["부산"],
    "대구": ["대구"],
    "인천": ["인천"],
    "광주·전남": ["광주", "전남", "전라남도"],
    "대전": ["대전"],
    "울산": ["울산"],
    "세종": ["세종"],
    "경기": ["경기"],
    "강원": ["강원"],
    "충북": ["충북", "충청북도"],
    "충남": ["충남", "충청남도"],
    "전북": ["전북", "전라북도"],
    "경북": ["경북", "경상북도"],
    "경남": ["경남", "경상남도"],
    "제주": ["제주"],
}

DEFAULT_CONFIG = {
    "api_key": "",
    "poll_minutes": 30,
    "lookback_days": 7,
    "site_lookup": True,
    "site_delay_sec": 2.0,
    "port": 8765,
    "password": "",           # 넣으면 화면 들어올 때 비밀번호를 물음
    # 화면 조건(기본값). 화면에서 바꾸면 여기 저장됩니다.
    "regions": ["대구"],      # 비우면 전국
    "industry_keywords": [],  # 예: ["일반음식점"]
    "name_keywords": [],      # 업체명·주소·인허가번호에 들어갈 단어
    "only_operating": True,   # 영업상태 '정상'만
    "show_prev_owner": True,  # 기존 대표자 칸 같이 보기
    "only_prev": False,       # 기존 대표자를 아는(실제로 이름이 바뀐) 건만
    "roster": True,           # 선택 지역 대표자 명부를 주기적으로 받아 이전 명부와 비교(핵심 감지)
    "roster_hours": 24,       # 명부 비교 간격(시간). 하루 1번(차단 예방)
    "roster_regions": None,   # None이면 화면에서 고른 지역과 같음
    "lookups_per_poll": 60,
    # 버전: "simple" = 간편판(변경된 가게만, 명부 수집 없음) / "compare" = 비교판(기존→변경 대표자)
    "edition": "compare",
}

LOCK = threading.Lock()
STATE = {"last_poll": None, "last_error": None, "running": False, "last_new": 0, "roster": ""}


COLLECTED = []  # 이번 회차에 받은 것. build_site.py가 collect_log.py로 넘겨 관리자 '수집 이력'에 보임


def step(name, skip=""):
    """관리자 '호출 이력'에 보일 작업 단계."""
    if run_log:
        run_log.step(name, skip)


def collected(src, got=None, new=None, ok=1, note=""):
    if run_log and src != "speed":
        run_log.result(src, got, new, ok, note)
    COLLECTED.append((dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), src, got, new, ok, note[:200]))


def speed_track(con, now, new_count, done, left, failed):
    """새 가게 한 묶음의 이름을 모두 확인하는 데 걸린 시간 재기. 묶음은 여러 회차에 걸치므로 meta의 speed_open에 이어 적음.
    다 끝나면 수집 이력에 한 줄(src=speed, 건수=가게 수, 설명=시작 시각과 응답 없던 횟수)을 남김."""
    r = con.execute("SELECT v FROM meta WHERE k='speed_open'").fetchone()
    b = json.loads(r["v"]) if r else None
    if new_count and not b:
        b = {"from": now, "done": 0, "fail": 0}
    if not b:
        return
    b.update(done=b["done"] + done, left=left, fail=b["fail"] + (1 if failed else 0))
    if left:
        con.execute("INSERT OR REPLACE INTO meta VALUES('speed_open', ?)", (json.dumps(b),))
    else:
        con.execute("DELETE FROM meta WHERE k='speed_open'")
        if b["done"]:
            collected("speed", b["done"], note=json.dumps({"from": b["from"], "fail": b["fail"]}))
    con.commit()


def stamp_now():
    """회차가 시작한 때가 아니라 바로 지금. 가게마다 이름을 확인한 순서를 남길 때 씀."""
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


# ---------------------------------------------------------------- 설정
ENV_KEYS = {"api_key": "FSK_API_KEY", "password": "APP_PASSWORD", "edition": "EDITION"}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    # 서버 배포 시 환경변수가 있으면 그 값을 씀(저장소에 키·비밀번호를 올리지 않기 위해)
    for k, env in ENV_KEYS.items():
        if os.environ.get(env):
            cfg[k] = os.environ[env]
    if os.environ.get("PORT"):
        cfg["port"] = int(os.environ["PORT"])
    if cfg.get("edition") == "simple":
        cfg["roster"] = False  # 간편판은 무거운 명부 수집을 하지 않음
    return cfg


def _secret():
    """로그인 쿠키 서명용 비밀값(처음 한 번 만들어 저장)."""
    path = os.path.join(DATA_DIR, ".session_secret")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip().encode()


def make_token(password):
    return hmac.new(_secret(), ("ok:" + password).encode("utf-8"), hashlib.sha256).hexdigest()


def save_config(cfg):
    cfg = dict(cfg)
    for k, env in ENV_KEYS.items():
        if os.environ.get(env):
            cfg.pop(k, None)
    cfg.pop("has_key", None)
    cfg.pop("region_list", None)
    if os.environ.get("PORT"):
        cfg.pop("port", None)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- DB
def db():
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS events(
            lcns_no TEXT, chng_dt TEXT, bssh_nm TEXT, induty TEXT, addr TEXT,
            name_before TEXT, name_after TEXT, owner_prev TEXT, owner_now TEXT,
            status TEXT, detected_at TEXT, is_new INTEGER DEFAULT 1,
            checked_at TEXT, check_tries INTEGER DEFAULT 0,
            PRIMARY KEY(lcns_no, chng_dt));
        CREATE TABLE IF NOT EXISTS owners(
            lcns_no TEXT PRIMARY KEY, owner TEXT, status TEXT, seen_at TEXT);
        CREATE TABLE IF NOT EXISTS owner_hist(
            lcns_no TEXT, owner TEXT, first_seen TEXT, last_seen TEXT,
            PRIMARY KEY(lcns_no, owner));
        CREATE TABLE IF NOT EXISTS closures(
            lcns_no TEXT PRIMARY KEY, closed_dt TEXT, kind TEXT, seen_at TEXT);
        CREATE TABLE IF NOT EXISTS raw_log(
            src TEXT, h TEXT, lcns_no TEXT, first_seen TEXT, raw TEXT,
            PRIMARY KEY(src, h)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS raw_log_seen ON raw_log(first_seen);
        CREATE TABLE IF NOT EXISTS shop_hist(
            lcns_no TEXT, bssh_nm TEXT, addr TEXT, induty TEXT, first_seen TEXT, last_seen TEXT,
            PRIMARY KEY(lcns_no, bssh_nm, addr)) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
        """
    )
    cols = [r[1] for r in con.execute("PRAGMA table_info(events)")]
    if "instt" not in cols:
        con.execute("ALTER TABLE events ADD COLUMN instt TEXT")
    if "source" not in cols:
        con.execute("ALTER TABLE events ADD COLUMN source TEXT DEFAULT 'API'")
    if "rechecked_at" not in cols:  # 다음 날 한 번 더 확인한 시각
        con.execute("ALTER TABLE events ADD COLUMN rechecked_at TEXT")
    if "recheck_n" not in cols:  # 다시 확인한 횟수(99 = 다시 확인 끝)
        con.execute("ALTER TABLE events ADD COLUMN recheck_n INTEGER DEFAULT 0")
        # 전에 한 번 다시 확인한 건은 1번 한 것으로 침(의심 건은 남은 횟수만큼 더 봄)
        con.execute("UPDATE events SET recheck_n=1 WHERE rechecked_at IS NOT NULL")
    if "missing_n" not in cols:  # 정부 변경 목록에서 연속으로 안 보인 횟수(취소·정정 의심)
        con.execute("ALTER TABLE events ADD COLUMN missing_n INTEGER DEFAULT 0")
    if "named_at" not in cols:  # 지금 보이는 대표자 이름을 처음 확인한 시각(이름이 바뀌면 바뀐 때). 표는 이 순서로 보임
        con.execute("ALTER TABLE events ADD COLUMN named_at TEXT")
    have = [r[1] for r in con.execute("PRAGMA table_info(closures)")]
    more = [c for c in ("bssh_nm", "induty", "addr", "instt", "prms_dt") if c not in have]  # 폐업 가게 메뉴에 보여 줄 칸
    if more:
        for c in more:
            con.execute("ALTER TABLE closures ADD COLUMN %s TEXT" % c)
        con.execute("DELETE FROM meta WHERE k='closed_at'")  # 새 칸을 채우려고 바로 다시 받음
        con.commit()
    return con


# ---------------------------------------------------------------- 원본 쌓아 두기(지우지 않음)
def keep_raw(con, src, rows, now):
    """정부에서 받은 줄을 그대로 쌓음. 똑같은 줄은 처음 한 번만 남고, 내용이 달라진 줄은 새로 쌓임.
    정부는 최근 7일치만 주므로 여기 안 남기면 다시 받을 수 없음. 날짜별 파일로 내보내는 일은 archive.py."""
    n = con.total_changes
    recs = []
    for r in rows:
        raw = json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        recs.append((src, hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24], r.get("LCNS_NO") or "", now, raw))
    con.executemany("INSERT OR IGNORE INTO raw_log VALUES(?,?,?,?,?)", recs)
    return con.total_changes - n


def keep_shop(con, b, now):
    """명부에서 본 가게의 상호·주소·업종. 상호나 주소가 달라지면 옛 줄은 두고 새 줄이 생김(같은 자리 이력용)."""
    if not b.get("LCNS_NO"):
        return
    con.execute("INSERT INTO shop_hist VALUES(?,?,?,?,?,?) ON CONFLICT(lcns_no, bssh_nm, addr) "
                "DO UPDATE SET last_seen=excluded.last_seen, induty=excluded.induty",
                (b["LCNS_NO"], b.get("BSSH_NM") or "", b.get("SITE_ADDR") or "", b.get("INDUTY_CD_NM") or "",
                 now[:10], now[:10]))


# ---------------------------------------------------------------- 식품안전나라 OpenAPI
def _retry(fn, tries=3, waits=(10, 30)):
    """해외 서버(GitHub)에서 접속이 가끔 끊기므로 몇 번 다시 시도한다."""
    for i in range(tries):
        try:
            return fn()
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            if i == tries - 1:
                raise
            time.sleep(waits[min(i, len(waits) - 1)])


def http_get_json(url, timeout=60):
    def go():
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    return _retry(go)


class TooFarBack(RuntimeError):
    """변경일 조건이 정부 허용 범위(7일 전)를 넘음."""


API_PAGE = 1000  # 정부 API가 한 번에 주는 최대 건수


def fetch_changes(api_key, since_yyyymmdd):
    """since 이후의 음식점 인허가 변경 전체(모든 변경구분)를 가져온다."""
    rows, start, size, total = [], 1, API_PAGE, 0
    while True:
        end = start + size - 1
        url = "%s/%s/%s/json/%d/%d/CHNG_DT=%s" % (
            API_BASE, urllib.parse.quote(api_key), SERVICE, start, end, since_yyyymmdd)
        data = http_get_json(url).get(SERVICE, {})
        res = data.get("RESULT", {})
        code = res.get("CODE", "")
        if code == "INFO-200":  # 해당하는 데이터가 없음
            break
        if code and code != "INFO-000":
            if code == "ERROR-303" and start == 1:
                raise TooFarBack("API 오류 %s: %s" % (code, res.get("MSG")))
            raise RuntimeError("API 오류 %s: %s" % (code, res.get("MSG")))
        part = data.get("row", []) or []
        rows.extend(part)
        total = int(data.get("total_count", "0") or 0)
        # 정부가 알려 주는 전체 건수(total_count)가 실제보다 적게 나올 때가 있어(12/21: 2737건이라는데 3000건 옴)
        # 전체 건수는 믿지 않고, 한 쪽이 1000건 꽉 차 있으면 다음 쪽을 계속 받음(최대 20쪽)
        if api_key == "sample" or len(part) < size or start > 19 * size:
            break
        start = end + 1
        time.sleep(0.3)
    # 점검용 기록(추가 요청 없음): 정부가 알려 준 전체 건수와 실제 받은 건수, 날짜별 건수
    by_day = {}
    for r in rows:
        by_day[r.get("CHNG_DT") or "?"] = by_day.get(r.get("CHNG_DT") or "?", 0) + 1
    order = [r.get("CHNG_DT") for r in rows[:1] + rows[-1:]]
    log("변경 목록: 전체 %s건 중 %d건 받음%s, 첫·끝 변경일 %s, 날짜별 %s" % (
        total if rows else 0, len(rows), " (전체 건수가 실제와 다름)" if rows and total != len(rows) else "",
        order, json.dumps(dict(sorted(by_day.items())), ensure_ascii=False)))
    return rows


def norm_owner(name):
    """대표자 이름 정리: 여러 명('박*해,박나해')이면 순서와 상관없이 같은 값이 되게 정렬해 둔다."""
    parts = []
    for p in (name or "").split(","):
        p = p.strip()
        if p and p not in parts:
            parts.append(p)
    return ",".join(sorted(parts))


def maybe_cut(rows):
    """끝이 잘렸을 수 있는 목록인가. 정부 서버는 자기가 아는 전체 건수(total_count)를 1000건 단위로 올린 데까지만 주는데,
    새 자료가 들어온 직후에는 그 건수가 옛 값이라 뒤가 잘림(12/24: 3843이라며 실제 4228건 중 4000건, 2663이라며 3049건 중 3000건).
    잘리면 늘 1000의 배수로 끝나고, 그 밖의 건수면 끝까지 받은 것(4229건도 한 번에 다 옴)."""
    return bool(rows) and len(rows) % API_PAGE == 0


def fetch_changes_all(api_key, since_yyyymmdd):
    """목록이 잘렸으면 날짜를 줄여 가며 다시 받아 합침(6일 전 → 5 → 4 → 3 → 1일 전 → 오늘).
    잘리지 않은 첫 날짜부터는 빠짐없이 받은 것이고, 그 날짜를 STATE['complete_from']에 남긴다.
    정부 OpenAPI 호출만 늘고, 차단됐던 업체검색 사이트 요청은 늘지 않음."""
    STATE["complete_from"] = since_yyyymmdd
    STATE["cap_warn"] = ""
    rows = fetch_changes(api_key, since_yyyymmdd)
    if not maybe_cut(rows) or api_key == "sample":
        return rows
    key = lambda r: tuple(r.get(k) or "" for k in ("LCNS_NO", "CHNG_DT", "LCNS_LEDG_CI_CDNM", "CHNG_BF_CN", "CHNG_AF_CN", "CHNG_PRVNS"))
    seen = {key(r) for r in rows}
    STATE["complete_from"] = None
    for back in (6, 5, 4, 3, 1, 0):
        d = (dt.date.today() - dt.timedelta(days=back)).strftime("%Y%m%d")
        if d <= since_yyyymmdd or (back == 0 and dt.datetime.now().hour < 19):  # 오늘 날짜 조회는 19시부터(INFO-700)
            continue
        part = fetch_changes(api_key, d)
        extra = [r for r in part if key(r) not in seen]
        seen.update(key(r) for r in extra)
        rows.extend(extra)
        log("목록 끝이 잘려 %s 이후 다시 받음: %d건 중 새로 %d건 추가" % (d, len(part), len(extra)))
        if not maybe_cut(part):
            STATE["complete_from"] = d
            break
        time.sleep(0.3)
    cf = STATE["complete_from"]
    if cf is None or cf >= (dt.date.today() - dt.timedelta(days=2)).strftime("%Y%m%d"):
        # 최근 사흘치도 잘림 → 일부가 빠졌을 수 있음
        STATE["cap_warn"] = ("정부가 변경 목록을 끝까지 주지 않아 %s 전 자료는 이번에 일부 빠졌을 수 있어요. 다음 회차에 다시 받아요." % fmt_d(cf)
                             if cf else "정부가 변경 목록을 끝까지 주지 않아 이번에 일부 빠졌을 수 있어요. 다음 회차에 다시 받아요.")
    return rows


def fmt_d(d):
    return "%s-%s-%s" % (d[:4], d[4:6], d[6:]) if d and len(d) == 8 else (d or "")


def ymd_diff(a, b):
    """두 날짜(YYYYMMDD) 사이 일수(a-b). 틀린 값이면 큰 수."""
    try:
        return (dt.datetime.strptime(a, "%Y%m%d") - dt.datetime.strptime(b, "%Y%m%d")).days
    except (TypeError, ValueError):
        return 999


RENAME_DAYS = 3  # 대표자 변경 앞뒤 며칠 안의 상호 변경을 '종전 상호'로 붙임


def pick_rename(renames, lcns_no, chng_dt):
    """같은 가게의 상호 변경 중 대표자 변경일과 가장 가까운 것(앞뒤 RENAME_DAYS일 안)."""
    best = None
    for r in renames.get(lcns_no, []):
        gap = abs(ymd_diff(r.get("CHNG_DT"), chng_dt))
        if gap <= RENAME_DAYS and (best is None or gap < best[0]):
            best = (gap, r)
    return best[1] if best else None


def prev_from_hist(con, lcns_no, owner, chng_dt):
    """사이트 이름이 기록의 '기존' 이름과 같을 때, 그 이름이 사실 새 사장 이름인지 이름 기록으로 가려 봄.
    그 이름을 변경일 당일이나 그 뒤에 처음 봤고(=바뀐 뒤에 기록됨), 그 전에 본 다른 이름이 있으면
    그 다른 이름이 진짜 기존 대표자. 변경일 전부터 보던 이름이면 None(사이트가 아직 옛 이름일 수 있음)."""
    owner = norm_owner(owner)
    cur = con.execute("SELECT first_seen FROM owner_hist WHERE lcns_no=? AND owner=?", (lcns_no, owner)).fetchone()
    if not cur or not cur["first_seen"] or cur["first_seen"][:10].replace("-", "") < (chng_dt or ""):
        return None
    r = con.execute("SELECT owner FROM owner_hist WHERE lcns_no=? AND owner<>? AND last_seen<=? "
                    "ORDER BY last_seen DESC LIMIT 1", (lcns_no, owner, cur["first_seen"])).fetchone()
    return r["owner"] if r else None


def is_owner_change(row):
    return OWNER_CHANGE_WORD in (row.get("LCNS_LEDG_CI_CDNM") or "")


# ---------------------------------------------------------------- 폐업한 가게 (OpenAPI I2819 식품접객업 폐업정보)
CLOSED_SERVICE = "I2819"
CLOSED_EVERY_H = 6       # 이만큼 지나야 다시 받음(하루 4번, 한 번에 4~5쪽)
CLOSED_ALERT_H = 24      # 이만큼 계속 못 받으면 알림
CLOSED_MAX_PAGES = 15


def closures_once(cfg):
    """최근 7일 사이 폐업으로 등록된 가게(인허가번호·폐업일)를 받아 closures 표에 쌓는다.
    표에 합치는 일은 query_events가 함. 정부 OpenAPI만 쓰고 업체검색 사이트 요청은 늘지 않음.
    못 받아도 대표자 변경 갱신은 그대로 진행하고 다음 회차에 다시 시도한다."""
    key = (cfg.get("api_key") or "").strip()
    now = dt.datetime.now()
    fmt = "%Y-%m-%d %H:%M:%S"
    con = db()
    try:
        meta = {r["k"]: r["v"] for r in con.execute("SELECT k, v FROM meta WHERE k IN ('closed_at','closed_fail')")}
        last = meta.get("closed_at")
        if not key or (last and now - dt.datetime.strptime(last, fmt) < dt.timedelta(hours=CLOSED_EVERY_H)):
            return ""
        since = (dt.date.today() - dt.timedelta(days=6)).strftime("%Y%m%d")
        try:
            got = kept = 0
            for i in range(CLOSED_MAX_PAGES):
                url = "%s/%s/%s/json/%d/%d/CHNG_DT=%s" % (
                    API_BASE, urllib.parse.quote(key), CLOSED_SERVICE, i * 1000 + 1, (i + 1) * 1000, since)
                res = http_get_json(url)
                data = res.get(CLOSED_SERVICE) or res
                code = (data.get("RESULT") or {}).get("CODE", "")
                if code == "INFO-200":
                    break
                if code != "INFO-000":
                    raise RuntimeError("API 답 %s" % (code or "없음"))
                part = data.get("row") or []
                kept += keep_raw(con, CLOSED_SERVICE, part, now.strftime(fmt))
                con.executemany("INSERT OR REPLACE INTO closures(lcns_no,closed_dt,kind,seen_at,bssh_nm,induty,addr,instt,prms_dt) "
                                "VALUES(?,?,?,?,?,?,?,?,?)", [
                    (r["LCNS_NO"], r["CLSBIZ_DT"], r.get("CLSBIZ_DVS_CD_NM") or "", now.strftime(fmt),
                     r.get("BSSH_NM") or "", r.get("INDUTY_NM") or "", r.get("LOCP_ADDR") or "", r.get("INSTT_NM") or "", r.get("PRMS_DT") or "")
                    for r in part if r.get("LCNS_NO") and re.fullmatch(r"\d{8}", r.get("CLSBIZ_DT") or "")])
                got += len(part)
                if len(part) < 1000:
                    break
                time.sleep(0.3)
        except Exception as ex:
            con.rollback()
            first = meta.get("closed_fail") or now.strftime(fmt)
            con.execute("INSERT OR REPLACE INTO meta VALUES('closed_fail', ?)", (first,))
            con.commit()
            log("폐업 목록을 이번엔 못 받음(다음 회차에 다시):", type(ex).__name__, str(ex)[:80])
            collected("I2819", ok=0, note="못 받음, 다음 회차에 다시")
            if now - dt.datetime.strptime(first, fmt) >= dt.timedelta(hours=CLOSED_ALERT_H):
                return "폐업 목록 받기 실패가 하루 넘게 이어지고 있어요. 새로 폐업한 가게가 표에 남아 있을 수 있어요."
            return ""
        con.execute("DELETE FROM meta WHERE k='closed_fail'")
        con.execute("INSERT OR REPLACE INTO meta VALUES('closed_at', ?)", (now.strftime(fmt),))
        con.commit()
    finally:
        con.close()
    collected("I2819", got, kept)
    msg = "폐업 목록: 최근 7일 %d곳 받음(원본 새로 %d건 쌓음)" % (got, kept)
    log(msg)
    return msg


# ---------------------------------------------------------------- 행정처분·위생등급 (아직 화면엔 없음, 원본만 쌓음)
EXTRA_SERVICES = (("I2630", "행정처분"), ("C004", "위생등급"))
EXTRA_EVERY_H = 12        # 바뀐 것만 받는 간격
EXTRA_PAGES_PER_RUN = 20  # 처음 전체를 받을 때 한 회차 쪽 수(날짜 조건 없는 호출은 1시간 100번까지)


def extra_once(cfg):
    """공개 기한이 지나면 사라질 수 있는 자료를 원본 그대로 쌓음.
    처음엔 지금 공개된 전체를 여러 회차에 나눠 받고, 그다음부터는 최근 바뀐 것만 받음(정부는 7일치까지만 줌).
    활용신청 전이라 못 받는 것은 기록만 남기고 조용히 넘어가고, 신청이 되면 저절로 시작됨."""
    key = (cfg.get("api_key") or "").strip()
    out = []
    if not key:
        return out
    fmt = "%Y-%m-%d %H:%M:%S"
    con = db()
    try:
        for svc, label in EXTRA_SERVICES:
            r = con.execute("SELECT v FROM meta WHERE k=?", ("extra_" + svc,)).fetchone()
            st = json.loads(r["v"]) if r else {}
            now = dt.datetime.now()
            age = (now - dt.datetime.strptime(st["at"], fmt)).total_seconds() / 3600 if st.get("at") else None
            if st.get("full") and age is not None and age > 6 * 24:
                st = {"ok": st.get("ok")}  # 일주일 가까이 못 받았으면 빈 날이 생기므로 전체를 다시 받음
            full = not st.get("full")
            if not full and age < EXTRA_EVERY_H:
                continue
            if full and not st.get("page"):
                st.update(page=1, got=0, begun=now.strftime(fmt))
            page, got, kept, end = st["page"] if full else 1, 0, 0, False
            cond = "" if full else "/CHNG_DT=" + (dt.date.today() - dt.timedelta(days=6)).strftime("%Y%m%d")
            try:
                for _ in range(EXTRA_PAGES_PER_RUN):
                    res = http_get_json("%s/%s/%s/json/%d/%d%s" % (
                        API_BASE, urllib.parse.quote(key), svc, (page - 1) * 1000 + 1, page * 1000, cond))
                    data = res.get(svc) or res
                    code = (data.get("RESULT") or {}).get("CODE", "")
                    if code not in ("INFO-000", "INFO-200"):
                        raise RuntimeError("API 답 %s" % (code or "없음"))
                    part = (data.get("row") or []) if code == "INFO-000" else []
                    kept += keep_raw(con, svc, part, now.strftime(fmt))
                    got += len(part)
                    page += 1
                    st["ok"] = 1
                    if data.get("total_count"):
                        st["total"] = int(data["total_count"])
                    if full:
                        st.update(page=page, got=st["got"] + len(part))
                    if len(part) < 1000:
                        end = True
                        break
                    time.sleep(0.5)
                if full and end:
                    # 전체를 받는 사이 바뀐 것도 놓치지 않게, 받기 시작한 때를 기준으로 바뀐 것을 이어 받음
                    st.update(full=now.strftime(fmt), at=st["begun"])
                    if st["got"] < st.get("total", 0):
                        log("%s 전체: 정부가 알려 준 %d건보다 적게 %d건 받음(한도 의심)" % (label, st["total"], st["got"]))
                elif not full:
                    st["at"] = now.strftime(fmt)
                msg = "%s 원본: 이번 %d건 받아 새로 %d건 쌓음%s" % (
                    label, got, kept, (" (전체 %d건째%s)" % (st["got"], " 완료" if end else "")) if full else "")
                collected(svc, got, kept, note="처음 전체 받기 %s건째%s" % (format(st["got"], ","), ", 완료" if end else "") if full else "")
            except Exception as ex:
                # 받은 쪽까지는 저장돼 있음. 한 번이라도 됐던 자료가 안 될 때만 '실패'로 알림
                msg = "%s 원본 받기 %s(다음 회차에 다시): %s %s" % (
                    label, "실패" if st.get("ok") else "아직 안 됨, 활용신청 확인 필요", type(ex).__name__, str(ex)[:80])
                if key in msg:
                    msg = msg.replace(key, "(키)")
                if st.get("ok"):
                    collected(svc, got, kept, 0, "받다가 끊김, 다음 회차에 이어서")
            con.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", ("extra_" + svc, json.dumps(st)))
            con.commit()
            log(msg)
            out.append(msg)
    finally:
        con.close()
    return out


CLOSED_SHOW_DAYS = 60


def closed_rows():
    """화면 '폐업한 가게 보기'용 목록(최근 CLOSED_SHOW_DAYS일 폐업 + 미리 신고된 예정).
    폐업 자료엔 대표자 이름이 비어 있어, 전국 명부로 받아 둔 이름이 있으면 붙인다."""
    con = db()
    rows = con.execute(
        "SELECT c.lcns_no, c.closed_dt, c.kind, c.bssh_nm, c.induty, c.addr, c.instt, c.prms_dt, o.owner FROM closures c "
        "LEFT JOIN owners o ON o.lcns_no=c.lcns_no WHERE c.closed_dt>=? AND COALESCE(c.bssh_nm,'')<>'' "
        "ORDER BY c.closed_dt DESC, c.lcns_no",
        ((dt.date.today() - dt.timedelta(days=CLOSED_SHOW_DAYS)).strftime("%Y%m%d"),)).fetchall()
    con.close()
    return [[r["lcns_no"], r["closed_dt"], r["kind"], r["bssh_nm"], r["induty"], r["addr"], r["instt"],
             r["owner"] or "", region_of(r["addr"]), r["prms_dt"] or ""] for r in rows]


# ---------------------------------------------------------------- 과다 호출 방지 (식품안전나라 차단 예방)
# 2026-12-18 사용자 PC IP가 "반복적인 동일기능 호출"로 24시간 차단됨 → 설정과 상관없이 아래 한도를 넘지 않음
MIN_SITE_DELAY = 2.0      # 사이트 요청 사이 최소 간격(초)
RECHECK_MAX = 3           # 의심 건 다시 확인 최대 횟수(20시간 뒤, 그 1일 뒤, 그 2일 뒤)
MAX_LOOKUPS = 60          # 한 번 돌 때 가게 이름 확인 최대 개수
MIN_ROSTER_HOURS = 24     # 명부 통째 받기는 하루 1번까지
ROSTER_PAGE_DELAY = 8.0   # 명부 쪽(1000곳) 사이 간격(초)
# 새 가게(이름을 아직 한 번도 안 물어본 건) 이름만 먼저 확인하는 '이름 먼저' 회차
FIRST_LOOKUPS = 20        # 새 건이 들어온 첫 회차는 대구부터 20곳만 확인하고 바로 올림
LOOKUP_DELAY = 4.0        # 이름 확인 사이 간격(초). 시·도만 찾게 해 답이 빨라진 만큼 더 쉼
SLOW_LOOKUP_DELAY = 10.0  # 한 번이라도 제한당한 뒤의 간격
SLOW_DAYS = 30            # 제한당한 뒤 이만큼은 천천히(회차당 20곳, 약 13분마다)
FULL_LIST_MIN = 55        # 7일치 전체 목록은 이 간격(분)으로만. 사이에는 어제·오늘치만 보고 새 건이 있으면 전체를 받음
# 정부가 새 건을 몰아 올리는 시간(12/18~23 기록: 낮 12:17~12:50, 저녁 18:40쯤, 밤 00:36~00:48). 이때는 3분마다 새 건을 봄(wait_next.py)
WATCH_WINDOWS = (("00:30", "01:00"), ("12:10", "13:10"), ("18:20", "19:20"))
QUIET_LEAD_MIN = 20       # 그 시간 직전부터는 오래 걸리는 일(명부·다시 확인)을 시작하지 않음
BLOCK_WORDS = ("서비스 이용이 제한", "이용 제한은", "반복적인 동일기능 호출")


class SiteBlocked(RuntimeError):
    pass


def site_delay(cfg):
    return max(MIN_SITE_DELAY, float(cfg.get("site_delay_sec", MIN_SITE_DELAY)))


def blocked_until():
    """차단 기록이 있으면 풀리는 시각(문자열), 없으면 None."""
    try:
        con = db()
        r = con.execute("SELECT v FROM meta WHERE k='blocked_until'").fetchone()
        con.close()
    except Exception:
        return None
    if r and r["v"] > dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"):
        return r["v"]
    return None


def mark_blocked(text):
    m = re.search(r"(\d{4})\.(\d{1,2})\.(\d{1,2})\s+(\d{1,2}):(\d{2}):(\d{2})", text or "")
    if m:
        until = "%s-%02d-%02d %02d:%s:%s" % (m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5), m.group(6))
    else:
        until = (dt.datetime.now() + dt.timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    con = db()
    con.execute("INSERT OR REPLACE INTO meta VALUES('blocked_until', ?)", (until,))
    slow = (dt.datetime.now() + dt.timedelta(days=SLOW_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    con.execute("INSERT OR REPLACE INTO meta VALUES('slow_until', ?)", (slow,))
    con.commit()
    con.close()
    STATE["last_error"] = "식품안전나라가 접속을 막았습니다(%s까지). 그때까지 사이트 조회를 쉽니다." % until
    log(STATE["last_error"])
    return until


def slow_mode():
    """제한당한 적이 있으면 SLOW_DAYS 동안 True (이름 확인을 천천히)."""
    con = db()
    r = con.execute("SELECT v FROM meta WHERE k='slow_until'").fetchone()
    con.close()
    return bool(r and r["v"] > dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


def watch_window(now, lead_min=0):
    """지금이 새 건이 몰리는 시간이면 (시작, 끝), 아니면 None. lead_min이면 그만큼 앞부터."""
    for a, b in WATCH_WINDOWS:
        t0, t1 = (now.replace(hour=int(x[:2]), minute=int(x[3:]), second=0, microsecond=0) for x in (a, b))
        if t0 - dt.timedelta(minutes=lead_min) <= now < t1:
            return t0, t1
    return None


def busy_now():
    """명부·다시 확인처럼 오래 걸리는 일을 미뤄야 하는가."""
    return bool(STATE.get("burst") or watch_window(dt.datetime.now(), QUIET_LEAD_MIN))


def owner_keys(rows):
    return {(r.get("LCNS_NO"), r.get("CHNG_DT")) for r in rows if is_owner_change(r)}


# ---------------------------------------------------------------- 사이트(대표자 이름·영업상태)
class SiteClient:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.call_page = None
        self.tx = 0

    def _open(self, url, data=None):
        req = urllib.request.Request(url, data=data, headers={
            "User-Agent": UA, "Referer": SITE_PAGE,
            "X-Requested-With": "XMLHttpRequest" if data else "",
        })
        until = blocked_until()
        if until:
            raise SiteBlocked("식품안전나라 이용 제한 중(%s까지)" % until)

        def go():
            with self.opener.open(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        txt = _retry(go, waits=(5, 15))
        if any(w in txt for w in BLOCK_WORDS):
            raise SiteBlocked("식품안전나라 이용 제한(%s까지)" % mark_blocked(txt))
        return txt

    def _start(self):
        html = self._open(SITE_PAGE)
        m = re.search(r"""<input[^>]*(?:id|name)=["']callPage["'][^>]*value=["'](\d+)["']""", html)
        if not m:
            raise RuntimeError("사이트 검색 화면에서 callPage 값을 찾지 못했습니다(사이트 구조 변경 가능성).")
        self.call_page = m.group(1)
        # 사이트 화면의 스크립트가 callPage 쿠키를 심는데, 이 쿠키가 없으면 조회 응답이 비어 옴
        self.jar.set_cookie(http.cookiejar.Cookie(
            0, "callPage", self.call_page, None, False, "www.foodsafetykorea.go.kr", False, False,
            "/", True, False, None, False, None, None, {}))

    def search(self, sido=SITE_SIDO, lcns_no="", page=1, size=10, operating="1", cnt=False):
        """업체검색 화면과 같은 조회. operating: '1'=운영, '2'=휴/폐업."""
        for attempt in range(2):
            if not self.call_page:
                self._start()
            self.tx += 1
            form = {
                "menu_no": "2813", "menu_grp": "MENU_NEW04", "s_mode": "1", "s_opt": "all",
                "s_sido_cd": sido, "s_bsn_nm": "", "s_lcns_no": lcns_no,
                "s_opt1": "N", "s_opt2": "N", "s_opt3": "N", "s_opt4": "", "s_keyword": "",
                "s_opt5": "N", "s_opt5_sdt": "", "s_opt5_edt": "", "s_opt6": operating, "s_opt7": "N",
                "s_induty_cd": "all", "s_order_by": "reg_dt", "s_list_cnt": str(size), "s_page_num": str(page),
                "s_tx_id": str(self.tx), "callPage": self.call_page,
            }
            body = urllib.parse.urlencode(form).encode()
            url = SITE_AJAX.replace("searchBsnList.do", "searchBsnListCnt.do") if cnt else SITE_AJAX
            txt = self._open(url + "?callPage=" + self.call_page, body).strip("\x00 \r\n")
            if not txt.startswith("{"):
                self.call_page = None  # 세션 만료 → 다시 시작
                continue
            data = json.loads(txt)
            return int(data.get("totCnt") or 0) if cnt else (data.get("bsnList") or [])
        raise RuntimeError("사이트 조회 응답이 비어 있습니다(세션 문제 또는 차단).")

    def lookup(self, lcns_no, addr=""):
        """인허가번호로 현재 대표자(마스킹)·영업상태 조회. 운영 → 휴/폐업 순서로 찾음. 없으면 None.
        주소의 시·도에서만 찾음(전국 조건은 9~14초, 시·도 하나는 2초 남짓: 12/22 시험). 거기 없으면 전국에서 한 번 더."""
        sido = SIDO_CODE.get(region_of(addr))
        plan = ([(sido, "1"), (sido, "2")] if sido else []) + [(SITE_SIDO, "1"), (SITE_SIDO, "2")]
        for i, (sd, op) in enumerate(plan):
            if i:
                time.sleep(MIN_SITE_DELAY)
            for b in self.search(sido=sd, lcns_no=lcns_no, operating=op):
                if b.get("LCNS_NO") == lcns_no:
                    return {"owner": norm_owner(b.get("PRSDNT_NM")), "status": b.get("CLSBIZ_DVS_CD_NM") or "",
                            "bssh_nm": b.get("BSSH_NM") or "", "addr": b.get("SITE_ADDR") or "",
                            "instt": b.get("INSTT_CD_NM") or ""}
        return None


# 화면 지역 칩 → 사이트 시도 코드
SIDO_CODE = {"서울": "11", "부산": "26", "대구": "27", "인천": "28", "광주·전남": "12", "대전": "30",
             "울산": "31", "세종": "3611", "경기": "41", "강원": "51", "충북": "43", "충남": "44",
             "전북": "52", "경북": "47", "경남": "48", "제주": "50"}
# 자료를 받는 지역 순서(사용자 결정): 대구 먼저, 그다음은 대표자 변경이 많이 들어온 순(12/18~24 기록 3,299건 기준).
# 위 SIDO_CODE의 순서는 받던 자리 기록에 쓰이니 바꾸지 말 것
COLLECT_ORDER = [SIDO_CODE[r] for r in ("대구", "경기", "서울", "경남", "광주·전남", "부산", "경북", "인천", "강원", "전북", "충남", "충북",
                                        "제주", "대전", "울산", "세종")]


def region_rank(addr):
    """받는 순서에서 이 주소의 지역이 몇 번째인지."""
    c = SIDO_CODE.get(region_of(addr))
    return COLLECT_ORDER.index(c) if c else len(COLLECT_ORDER)


def remember_owner(con, lcns_no, owner, status, now):
    """대표자 이름을 기록해 둔다. 나중에 대표자가 바뀌면 이 기록이 '종전 대표자'가 된다."""
    owner = norm_owner(owner)
    if not owner:
        return
    con.execute("INSERT OR REPLACE INTO owners VALUES(?,?,?,?)", (lcns_no, owner, status, now))
    con.execute("INSERT INTO owner_hist VALUES(?,?,?,?) ON CONFLICT(lcns_no, owner) "
                "DO UPDATE SET last_seen=excluded.last_seen", (lcns_no, owner, now, now))


def roster_once(cfg, force=False):
    if cfg.get("edition") == "simple":
        return "간편판은 명부를 받지 않습니다."
    """'대표자 명부 비교' (핵심 감지): 선택 지역의 운영 중 업소 대표자를 통째로 받아 지난 명부와 비교.
    인허가번호가 같은데 대표자 이름이 달라진 곳을 바로 기록한다(기존 → 변경 이름 포함)."""
    regions = cfg.get("roster_regions")
    if regions is None:
        regions = cfg.get("regions") or []
    codes = [SIDO_CODE[r] for r in regions if r in SIDO_CODE]
    if not codes:
        return "명부 지역이 없습니다."
    con = db()
    last = con.execute("SELECT v FROM meta WHERE k='roster_at'").fetchone()
    hours = max(MIN_ROSTER_HOURS, float(cfg.get("roster_hours", MIN_ROSTER_HOURS)))
    if blocked_until():
        con.close()
        return "식품안전나라 이용 제한 중이라 명부를 쉽니다(%s까지)." % blocked_until()
    key = ",".join(codes)
    if not force and last and "|" in last["v"]:
        k0, t0 = last["v"].split("|", 1)
        try:
            age = (dt.datetime.now() - dt.datetime.strptime(t0, "%Y-%m-%d %H:%M:%S")).total_seconds() / 3600
        except ValueError:
            age = 999
        if k0 == key and age < hours:
            con.close()
            return "명부는 %.1f시간 전에 받았습니다." % age
    # 이 지역 명부를 전에 받은 적이 있어야 '바뀜'을 판단할 수 있음
    had_roster = con.execute("SELECT v FROM meta WHERE k=?", ("roster_codes_" + key,)).fetchone() is not None
    site = SiteClient()
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    today = dt.date.today().strftime("%Y%m%d")
    total_saved = changed = 0
    for code in codes:
        total = site.search(sido=code, cnt=True)
        pages = (total + 999) // 1000
        for page in range(1, pages + 1):
            STATE["roster"] = "명부 확인 중 %s %d/%d쪽" % (code, page, pages)
            for b in site.search(sido=code, page=page, size=1000):
                lc, owner = b.get("LCNS_NO"), norm_owner(b.get("PRSDNT_NM"))
                old = con.execute("SELECT owner FROM owners WHERE lcns_no=?", (lc,)).fetchone()
                # 핵심: 같은 인허가번호인데 대표자 이름이 달라졌으면 바로 기록
                if had_roster and old and old["owner"] and owner and norm_owner(old["owner"]) != owner:
                    dup = con.execute("SELECT 1 FROM events WHERE lcns_no=? AND owner_now=?", (lc, owner)).fetchone()
                    if not dup:
                        con.execute(
                            "INSERT OR IGNORE INTO events(lcns_no,chng_dt,bssh_nm,induty,addr,owner_prev,owner_now,status,"
                            "instt,detected_at,is_new,checked_at,check_tries,source,named_at) VALUES(?,?,?,?,?,?,?,?,?,?,1,?,0,'명부비교',?)",
                            (lc, today, b.get("BSSH_NM"), b.get("INDUTY_CD_NM"), b.get("SITE_ADDR"), old["owner"], owner,
                             b.get("CLSBIZ_DVS_CD_NM"), b.get("INSTT_CD_NM"), now, now, now))
                        changed += 1
                        log("대표자 변경 발견:", lc, b.get("BSSH_NM"), old["owner"], "→", owner)
                remember_owner(con, lc, owner, b.get("CLSBIZ_DVS_CD_NM") or "", now)
                total_saved += 1
            con.commit()
            time.sleep(max(ROSTER_PAGE_DELAY, site_delay(cfg)))
    con.execute("INSERT OR REPLACE INTO meta VALUES(?, ?)", ("roster_codes_" + key, now))
    con.execute("INSERT OR REPLACE INTO meta VALUES('roster_at', ?)", (key + "|" + now,))
    con.execute("INSERT OR REPLACE INTO meta VALUES('roster_time', ?)", (now,))
    con.commit()
    con.close()
    STATE["roster"] = "명부 %s곳 확인, 대표자 바뀐 곳 %d곳%s (%s)" % (
        format(total_saved, ","), changed, "" if had_roster else " (첫 명부라 다음 확인부터 비교)", now)
    if changed:
        append_csv_log()
    log(STATE["roster"])
    return STATE["roster"]


FILL_PAGES_PER_RUN = 30   # 전국 명부 나눠 받기: 한 번 돌 때 최대 쪽 수(1쪽 = 1000곳)


def roster_fill_once(cfg, max_pages=FILL_PAGES_PER_RUN):
    """전국 운영 업소 대표자 이름을 뒤에서 한 번 채워 두기(기존 대표자 확보용).
    화면 목록에는 아무것도 더하지 않고, 이름 기록(owners/owner_hist)만 채운다.
    차단 예방: 한 번 돌 때 max_pages쪽만, 쪽 사이 8초 이상. 다 받으면 다시 받지 않음."""
    if blocked_until():
        return "식품안전나라 이용 제한 중이라 전국 명부는 쉽니다."
    con = db()
    row = con.execute("SELECT v FROM meta WHERE k='fill_state'").fetchone()
    st = json.loads(row["v"]) if row else {}
    if st.get("done"):
        con.close()
        return ""
    codes = list(dict.fromkeys(SIDO_CODE.values()))
    st.setdefault("i", 0)
    st.setdefault("page", 1)
    st.setdefault("saved", 0)
    if "addr_from" not in st:  # 여기부터는 주소·상호·업종도 저장함(그 앞은 addr_fill_once가 나중에 다시 받음)
        st["addr_from"] = [st["i"], st["page"]]
    st.setdefault("started", dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    before = st["saved"]
    site = SiteClient()
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    got = 0
    try:
        while got < max_pages and st["i"] < len(codes):
            code = codes[st["i"]]
            if not st.get("pages"):
                st["pages"] = max(1, (site.search(sido=code, cnt=True) + 999) // 1000)
                time.sleep(site_delay(cfg))
            if st["page"] > st["pages"]:
                st.update(i=st["i"] + 1, page=1, pages=None)
                continue
            for b in site.search(sido=code, page=st["page"], size=1000):
                if b.get("LCNS_NO"):
                    remember_owner(con, b["LCNS_NO"], b.get("PRSDNT_NM") or "", b.get("CLSBIZ_DVS_CD_NM") or "", now)
                    keep_shop(con, b, now)
                    st["saved"] += 1
            st["page"] += 1
            got += 1
            con.execute("INSERT OR REPLACE INTO meta VALUES('fill_state', ?)", (json.dumps(st),))
            con.commit()
            time.sleep(max(ROSTER_PAGE_DELAY, site_delay(cfg)))
    finally:
        if st["i"] >= len(codes):
            st["done"] = now
        con.execute("INSERT OR REPLACE INTO meta VALUES('fill_state', ?)", (json.dumps(st),))
        con.commit()
        con.close()
    collected("roster", st["saved"] - before, note="%d/%d 지역%s" % (
        min(st["i"] + 1, len(codes)), len(codes), ", 완료" if st.get("done") else ""))
    msg = "전국 명부 채우기: 이번 %d쪽, 지금까지 %s곳 (%d/%d 지역)%s" % (
        got, format(st["saved"], ","), min(st["i"] + 1, len(codes)), len(codes), " 완료" if st.get("done") else "")
    log(msg)
    return msg


def newcomers_once(cfg):
    """새로 문 연 가게 대표자 이름 채우기(하루 1번, 전국 명부를 다 받은 뒤부터).
    지역마다 가장 최근 등록된 1000곳을 받아, 명부에 없던 가게 이름만 기록한다(화면 목록엔 안 나옴).
    사이트 정렬 방향을 모르므로 인허가번호 앞 4자리(연도)로 첫 쪽이 최신인지 보고, 아니면 마지막 쪽을 받는다."""
    if blocked_until():
        return ""
    con = db()
    st = con.execute("SELECT v FROM meta WHERE k='fill_state'").fetchone()
    if not st or not json.loads(st["v"]).get("done"):
        con.close()
        return ""
    today = dt.date.today().strftime("%Y%m%d")
    last = con.execute("SELECT v FROM meta WHERE k='newcomers_at'").fetchone()
    if last and last["v"] >= today:
        con.close()
        return ""
    site = SiteClient()
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    this_year = dt.date.today().year
    added = 0
    notes = []
    row = con.execute("SELECT v FROM meta WHERE k='newcomers_order'").fetchone()
    order = json.loads(row["v"]) if row else {}  # 지역별 정렬 방향: "new"=첫 쪽이 최신, "old"=끝 쪽이 최신
    try:
        for code in COLLECT_ORDER:
            page = []
            if order.get(code) != "old":
                page = site.search(sido=code, page=1, size=1000)
                time.sleep(max(ROSTER_PAGE_DELAY, site_delay(cfg)))
                years = [int(b["LCNS_NO"][:4]) for b in page if (b.get("LCNS_NO") or "")[:4].isdigit()]
                if years:
                    order[code] = "old" if max(years) < this_year - 1 else "new"
            if order.get(code) == "old":  # 첫 쪽이 오래된 가게 → 마지막 쪽이 최신
                pages = (site.search(sido=code, cnt=True) + 999) // 1000
                time.sleep(site_delay(cfg))
                page = site.search(sido=code, page=pages, size=1000)
                time.sleep(max(ROSTER_PAGE_DELAY, site_delay(cfg)))
                # 마지막 쪽은 몇 곳뿐일 수 있어 그 앞쪽도 받음(첫 쪽을 매일 받지 않으니 요청 수는 전과 같음)
                if pages > 1 and len(page) < 1000:
                    page = page + site.search(sido=code, page=pages - 1, size=1000)
                    time.sleep(max(ROSTER_PAGE_DELAY, site_delay(cfg)))
                notes.append(code + ":끝쪽")
            for b in page:
                lc = b.get("LCNS_NO")
                keep_shop(con, b, now)
                if lc and not con.execute("SELECT 1 FROM owners WHERE lcns_no=?", (lc,)).fetchone():
                    remember_owner(con, lc, b.get("PRSDNT_NM") or "", b.get("CLSBIZ_DVS_CD_NM") or "", now)
                    added += 1
            con.commit()
        con.execute("INSERT OR REPLACE INTO meta VALUES('newcomers_at', ?)", (today,))
        con.execute("INSERT OR REPLACE INTO meta VALUES('newcomers_order', ?)", (json.dumps(order),))
        con.commit()
    finally:
        con.close()
    collected("roster", new=added, note="새로 문 연 가게")
    msg = "새로 문 연 가게 이름 %d곳 추가%s" % (added, (" (" + ", ".join(notes) + ")") if notes else "")
    log(msg)
    return msg


ADDR_PAGES_PER_RUN = 10   # 주소 다시 받기: 급하지 않아 전국 명부보다 천천히


def addr_plan(fill):
    """주소를 다시 채울 지역을 받는 순서대로 [(코드, 마지막 쪽 또는 None=끝까지)]. 나머지는 명부를 받을 때 주소까지 받음."""
    codes = list(dict.fromkeys(SIDO_CODE.values()))
    # 이 기능 전에 명부가 이미 끝났으면 addr_from이 없음 → 전부 다시
    end_i, end_page = fill.get("addr_from") or [len(codes), 1]
    out = []
    for c in COLLECT_ORDER:
        j = codes.index(c)
        if j < end_i:
            out.append((c, None))
        elif j == end_i and end_page > 1:
            out.append((c, end_page - 1))
    return out


def addr_at(st):
    """지역마다 어디까지 받았는지 {코드: {page, pages, done}}. 예전 기록(지역 차례 번호 i와 쪽 번호)은 이 모양으로 옮김."""
    if "at" in st:
        return st["at"]
    codes = list(dict.fromkeys(SIDO_CODE.values()))
    i, at = st.get("i", 0), {}
    for c in codes[:i]:
        at[c] = {"page": 1, "done": "예전 기록"}
    if i < len(codes) and st.get("page", 1) > 1:
        at[codes[i]] = {"page": st["page"], "pages": st.get("pages")}
    if st.get("first") and not at.get("27", {}).get("done"):  # 대구를 먼저 받던 때
        at["27"] = dict(st["first"])
    return at


def addr_fill_once(cfg, max_pages=ADDR_PAGES_PER_RUN):
    """전국 명부를 이름만 저장하던 때 받은 쪽들을 한 번 더 받아 주소·상호·업종을 채움(명부를 다 받은 뒤부터, 한 바퀴만).
    대표자 이름은 이미 있으면 안 건드림: 변경 건보다 먼저 새 이름으로 덮으면 기존 대표자를 잃음."""
    if blocked_until():
        return ""
    con = db()
    got = 0
    try:
        meta = {r["k"]: json.loads(r["v"]) for r in con.execute(
            "SELECT k, v FROM meta WHERE k IN ('fill_state','addr_state')")}
        fill, st = meta.get("fill_state") or {}, meta.get("addr_state") or {"saved": 0}
        if not fill.get("done") or st.get("done"):
            return ""
        before = st["saved"]
        at = addr_at(st)
        st = {"saved": st["saved"], "at": at}
        plan = addr_plan(fill)
        site = SiteClient()
        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        def save():
            con.execute("INSERT OR REPLACE INTO meta VALUES('addr_state', ?)", (json.dumps(st),))
            con.commit()
        while True:
            code, last = next((x for x in plan if not at.get(x[0], {}).get("done")), (None, None))
            if not code:
                st["done"] = now
                save()
                break
            if got >= max_pages:
                break
            w = at.setdefault(code, {"page": 1})
            if not w.get("pages"):
                w["pages"] = max(1, (site.search(sido=code, cnt=True) + 999) // 1000)
                time.sleep(site_delay(cfg))
            if w["page"] > min(w["pages"], last or w["pages"]):
                w["done"] = now
                save()
                continue
            for b in site.search(sido=code, page=w["page"], size=1000):
                lc = b.get("LCNS_NO")
                if not lc:
                    continue
                keep_shop(con, b, now)
                if not con.execute("SELECT 1 FROM owners WHERE lcns_no=?", (lc,)).fetchone():
                    remember_owner(con, lc, b.get("PRSDNT_NM") or "", b.get("CLSBIZ_DVS_CD_NM") or "", now)
                st["saved"] += 1
            w["page"] += 1
            got += 1
            save()
            time.sleep(max(ROSTER_PAGE_DELAY, site_delay(cfg)))
    finally:
        con.close()
    collected("roster", st["saved"] - before, note="주소 채우기%s" % (", 완료" if st.get("done") else ""))
    msg = "명부 주소 채우기: 이번 %d쪽, 지금까지 %s곳%s" % (got, format(st["saved"], ","), " 완료" if st.get("done") else "")
    log(msg)
    return msg


FILL_STOP_ALERT = 3  # 명부 채우기가 이만큼 연달아 멈추면 알림


def fill_stops(stopped):
    """명부 채우기가 연달아 멈춘 횟수. 끝까지 돌면 0으로."""
    con = db()
    r = con.execute("SELECT v FROM meta WHERE k='fill_stops'").fetchone()
    n = (int(r["v"]) if r else 0) + 1 if stopped else 0
    con.execute("INSERT OR REPLACE INTO meta VALUES('fill_stops', ?)", (str(n),))
    con.commit()
    con.close()
    return n


def run_fill_safe():
    if busy_now():
        log("새 가게 이름이 먼저라 전국 명부는 다음에 받음")
        return ""
    try:
        msg = roster_fill_once(load_config()) or newcomers_once(load_config()) or addr_fill_once(load_config())
        fill_stops(False)
        return msg
    except Exception as ex:
        n = fill_stops(True)
        msg = "전국 명부 채우기 멈춤(다음 실행에 이어서, 연달아 %d번째): %s" % (n, ex)
        collected("roster", ok=0, note="받다가 끊김, 다음 회차에 이어서")
        log(msg)
        # 한두 번은 다음 회차에 저절로 이어지므로 실행 기록에만 남기고, 계속 멈출 때만 돌려주어 텔레그램으로 알림
        return msg if n >= FILL_STOP_ALERT else ""


# ---------------------------------------------------------------- 감시 1회
def peek_since():
    """새 건이 있는지만 가볍게 볼 때의 시작 날짜 = 어제. 오늘 날짜로 물으면 19시 전에는 정부가 거절함(INFO-700).
    어제부터 물으면 오늘 들어온 건도 함께 옴."""
    return (dt.date.today() - dt.timedelta(days=1)).strftime("%Y%m%d")


def nothing_new_today(key):
    """전체 목록을 받은 지 얼마 안 됐으면 어제·오늘치만 물어보고, 새 대표자 변경이 없으면 True(전체를 안 받음).
    정부 API는 06~19시에 300번까지라, 자주 돌아도 한도를 넘지 않게 하려는 것."""
    con = db()
    try:
        r = con.execute("SELECT v FROM meta WHERE k='full_at'").fetchone()
        ago = (dt.datetime.now() - dt.timedelta(minutes=FULL_LIST_MIN)).strftime("%Y-%m-%d %H:%M:%S")
        if not r or r["v"] < ago or r["v"][:10] != dt.date.today().isoformat():
            return False
        try:
            keys = owner_keys(fetch_changes(key, peek_since()))
        except RuntimeError as ex:  # 정부가 이 조건을 거절하면 늘 하던 대로 전체를 받음
            log("가볍게 보기 거절됨 → 전체 목록을 받음:", ex)
            return False
        # 전에 본 건 = 표에 있는 건 + 명부 비교로 먼저 잡혀 변경일만 다른 건은 전체를 받을 때 정리됨
        new = [k for k in keys if not con.execute("SELECT 1 FROM events WHERE lcns_no=? AND chng_dt=?", k).fetchone()]
        if new:
            log("새 대표자 변경 %d건 보임 → 전체 목록을 받음" % len(new))
            return False
        STATE["complete_from"], STATE["cap_warn"] = None, ""
        STATE["today_seen"] = len(keys)
        return True
    finally:
        con.close()


def poll_once(cfg, verbose=False):
    key = (cfg.get("api_key") or "").strip()
    if not key:
        raise RuntimeError("인증키가 없습니다. 설정에서 식품안전나라 인증키를 넣어 주세요.")
    # 정부가 허용하는 7일 전까지 받음(오늘 포함 8일). 거부(ERROR-303)하면 하루 줄여 다시 받음
    days = max(1, min(7, int(cfg.get("lookback_days", 7))))
    con = db()
    r = con.execute("SELECT v FROM meta WHERE k='lookback_303'").fetchone()  # 거부당한 날(그날은 다시 안 해 봄)
    con.close()
    today_s = dt.date.today().strftime("%Y%m%d")
    back = days - 1 if (r and r["v"] == today_s) else days
    since = (dt.date.today() - dt.timedelta(days=back)).strftime("%Y%m%d")
    STATE.update(burst=False, names_left=0, names_done=0, today_seen=None)
    step("정부 변경 목록 받기")
    try:
        rows = [] if nothing_new_today(key) else fetch_changes_all(key, since)
    except TooFarBack:
        con = db()
        con.execute("INSERT OR REPLACE INTO meta VALUES('lookback_303', ?)", (today_s,))
        con.commit()
        con.close()
        since = (dt.date.today() - dt.timedelta(days=days - 1)).strftime("%Y%m%d")
        rows = fetch_changes_all(key, since)
    step("새 대표자 변경 골라내 저장하기")
    hits = [r for r in rows if is_owner_change(r)]
    full = STATE["today_seen"] is None
    if full:
        STATE["today_seen"] = len({k for k in owner_keys(rows) if (k[1] or "") >= peek_since()})
    # 대표자 변경 앞뒤 3일 안에 상호 변경도 있으면 상호 변경 전/후를 붙여 준다
    renames = {}
    for r in rows:
        if "명칭" in (r.get("LCNS_LEDG_CI_CDNM") or "") or "상호" in (r.get("LCNS_LEDG_CI_CDNM") or ""):
            renames.setdefault(r.get("LCNS_NO"), []).append(r)

    con = db()
    first_run = con.execute("SELECT v FROM meta WHERE k='baseline_done'").fetchone() is None
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # 대표자 변경뿐 아니라 상호·주소 변경까지 받은 그대로 쌓아 둠
    kept = keep_raw(con, SERVICE, rows, now)
    con.commit()
    log("변경 원본: %d건 중 새로 %d건 쌓음" % (len(rows), kept))
    new_count = 0
    for r in hits:
        k = (r.get("LCNS_NO"), r.get("CHNG_DT"))
        if con.execute("SELECT 1 FROM events WHERE lcns_no=? AND chng_dt=?", k).fetchone():
            continue
        # 명부 비교로 먼저 잡힌 같은 업소 건이 있으면 새로 만들지 않고 실제 변경일만 맞춰 줌
        rd = con.execute("SELECT chng_dt FROM events WHERE lcns_no=? AND source='명부비교' AND chng_dt>=?",
                         (k[0], k[1])).fetchone()
        if rd:
            con.execute("UPDATE events SET chng_dt=?, source='명부비교+API' WHERE lcns_no=? AND chng_dt=?",
                        (k[1], k[0], rd["chng_dt"]))
            continue
        rn = pick_rename(renames, k[0], k[1]) or {}
        prev = con.execute("SELECT owner FROM owners WHERE lcns_no=?", (k[0],)).fetchone()  # 바뀌기 전 기록
        con.execute(
            "INSERT INTO events(lcns_no,chng_dt,bssh_nm,induty,addr,name_before,name_after,owner_prev,"
            "detected_at,is_new) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (k[0], k[1], r.get("BSSH_NM"), r.get("INDUTY_CD_NM"), r.get("SITE_ADDR"),
             rn.get("CHNG_BF_CN") or "", rn.get("CHNG_AF_CN") or "",
             prev["owner"] if prev else "", now, 0 if first_run else 1))
        new_count += 1
    if full:
        con.execute("INSERT OR REPLACE INTO meta VALUES('full_at', ?)", (now,))
    if first_run:
        con.execute("INSERT OR REPLACE INTO meta VALUES('baseline_done', ?)", (now,))
    # 상호 변경이 대표자 변경보다 늦게 들어온 경우: 이미 저장된 건에도 종전 상호를 채움(추가 요청 없음)
    named = 0
    for lc in renames:
        for e in con.execute("SELECT chng_dt FROM events WHERE lcns_no=? AND COALESCE(name_before,'')='' "
                             "AND chng_dt>=?", (lc, since)).fetchall():
            rn = pick_rename(renames, lc, e["chng_dt"])
            if rn and rn.get("CHNG_BF_CN"):
                con.execute("UPDATE events SET name_before=?, name_after=? WHERE lcns_no=? AND chng_dt=?",
                            (rn.get("CHNG_BF_CN") or "", rn.get("CHNG_AF_CN") or "", lc, e["chng_dt"]))
                named += 1
    collected(SERVICE, len(rows) if full else None, new_count, note=(
        "대표자 변경 %s건" % format(len(hits), ",") + (", 원본 새로 %s건" % format(kept, ",") if kept else "")) if full else "어제·오늘치만 확인")
    if named:
        log("늦게 들어온 상호 변경 %d건을 종전 상호로 채움" % named)
    # 취소·정정 의심: 빠짐없이 받은 날짜 범위 안인데 정부 목록에서 사라진 대표자 변경 건
    # (목록이 잘린 날짜는 없어진 건지 잘린 건지 모르므로 보지 않음. 여러 번 연속 안 보여야 표시)
    cf = STATE.get("complete_from")
    if cf and not first_run:
        listed = {(r.get("LCNS_NO"), r.get("CHNG_DT")) for r in hits}
        days_seen = {r.get("CHNG_DT") for r in rows}
        for e in con.execute("SELECT lcns_no, chng_dt, missing_n FROM events WHERE COALESCE(source,'API') LIKE '%API' "
                             "AND chng_dt>=? AND chng_dt<=?", (cf, today_s)).fetchall():
            if (e["lcns_no"], e["chng_dt"]) in listed:
                if e["missing_n"]:
                    con.execute("UPDATE events SET missing_n=0 WHERE lcns_no=? AND chng_dt=?", (e["lcns_no"], e["chng_dt"]))
            elif e["chng_dt"] in days_seen:  # 그날 자료가 아예 안 온 회차는 세지 않음
                con.execute("UPDATE events SET missing_n=missing_n+1 WHERE lcns_no=? AND chng_dt=?",
                            (e["lcns_no"], e["chng_dt"]))
    con.commit()

    step("사장 이름 확인하기")
    # 사이트에서 현재 대표자·영업상태 채우기 (아직 못 채운 건, 최대 5번 시도)
    checked = 0
    if cfg.get("site_lookup", True) and not blocked_until():
        todo = con.execute("SELECT lcns_no, chng_dt, owner_prev, owner_now, addr, check_tries FROM events "
                           "WHERE checked_at IS NULL AND check_tries < 5 AND (chng_dt <= ? OR owner_now IS NULL) "
                           "ORDER BY chng_dt DESC", (dt.date.today().strftime("%Y%m%d"),)).fetchall()
        # 내가 고른 지역부터 먼저, 한 번에 너무 오래 걸리지 않게 개수 제한
        mine = set(cfg.get("regions") or [])
        # 그다음은 COLLECT_ORDER 순
        rank = lambda e: -1 if region_of(e["addr"]) in mine else region_rank(e["addr"])
        todo = sorted(todo, key=rank)
        cap = min(MAX_LOOKUPS, int(cfg.get("lookups_per_poll", MAX_LOOKUPS)))
        slow = slow_mode()
        # 이름을 한 번도 안 물어본 새 가게가 있으면 이번 회차는 그것만 확인하고 바로 올림(예정일이 남은 건은 맨 뒤)
        fresh = [e for e in todo if e["owner_now"] is None and not e["check_tries"]]
        fresh.sort(key=lambda e: e["chng_dt"] > today_s)
        if fresh:
            STATE["burst"] = True
            if slow or new_count or STATE.get("fresh_only"):
                n_mine = sum(1 for e in fresh if region_of(e["addr"]) in mine)
                cap = min(cap, max(FIRST_LOOKUPS, 0 if slow else n_mine))
            todo = fresh[:cap]
        elif busy_now() or STATE.get("fresh_only"):  # 새 건이 몰리는 시간에는 새 건을 바로 받을 수 있게 다시 확인을 미룸
            todo = []
        else:
            todo = todo[:cap]
        STATE["names_left"] = len(fresh)
        # 다시 확인: 처음 확인한 이름이 아직 옛 사장일 수 있어서 남는 칸만 써서(60곳 한도 그대로) 다시 조회.
        # 의심 건(기존 이름을 모르거나 기존=지금 이름)은 처음 확인 20시간 뒤, 그 1일 뒤, 그 2일 뒤까지 3번,
        # 나머지는 20시간 뒤 1번. 이름이 바뀌면 그걸로 끝. 변경일이 7일 넘게 지나면 더 안 봄.
        again = []
        if len(todo) < cap and not busy_now() and not STATE.get("fresh_only"):
            ago = lambda h: (dt.datetime.now() - dt.timedelta(hours=h)).strftime("%Y-%m-%d %H:%M:%S")
            again = con.execute(
                "SELECT lcns_no, chng_dt, owner_prev, owner_now, addr, recheck_n FROM events "
                "WHERE checked_at IS NOT NULL AND owner_now IS NOT NULL AND COALESCE(recheck_n,0) < ? "
                "AND chng_dt >= ? AND chng_dt <= ? AND ("
                " (COALESCE(recheck_n,0)=0 AND checked_at <= ?) OR"
                " (recheck_n=1 AND rechecked_at <= ?) OR (recheck_n=2 AND rechecked_at <= ?))"
                " ORDER BY chng_dt DESC",
                (RECHECK_MAX, since, dt.date.today().strftime("%Y%m%d"), ago(20), ago(24), ago(48))).fetchall()
            sus = lambda e: not e["owner_prev"] or norm_owner(e["owner_prev"]) == norm_owner(e["owner_now"])
            again = [e for e in again if (e["recheck_n"] or 0) == 0 or sus(e)]
            # 기존 이름을 모르거나 기존=지금 이름인 건(옛 사장 이름이 남았을 수 있는 건)부터
            again = sorted(again, key=lambda e: (0 if sus(e) else 1, e["recheck_n"] or 0, rank(e)))
            again = again[:cap - len(todo)]
        site = SiteClient()
        pause = SLOW_LOOKUP_DELAY if slow else max(LOOKUP_DELAY, site_delay(cfg))
        for e in again:
            try:
                info = site.lookup(e["lcns_no"], e["addr"])
            except Exception as ex:
                STATE["last_error"] = "사이트 조회 실패: %s" % ex
                log(STATE["last_error"])
                todo = []
                break
            n_next = (e["recheck_n"] or 0) + 1
            alt = None
            if info and info["owner"] == norm_owner(e["owner_now"]) and norm_owner(e["owner_prev"]) == info["owner"]:
                # 기존=지금 이름: 그 '기존' 이름이 사실 명부 채우는 중에 저장된 새 사장 이름인지 이름 기록으로 확인
                alt = prev_from_hist(con, e["lcns_no"], info["owner"], e["chng_dt"])
            if info and info["owner"] and info["owner"] != norm_owner(e["owner_now"]):
                # 처음 확인 때 본 이름이 옛 사장이었음 → 그 이름이 기존 대표자, 지금 이름이 변경 대표자
                # (더 오래된 기록의 이름을 쓰면 그 전 주인이 들어가므로 쓰지 않음)
                prev = e["owner_now"]
                con.execute("UPDATE events SET owner_now=?, owner_prev=?, status=?, instt=?, rechecked_at=?, recheck_n=99, named_at=? "
                            "WHERE lcns_no=? AND chng_dt=?",
                            (info["owner"], prev, info["status"], info.get("instt", ""), now, stamp_now(), e["lcns_no"], e["chng_dt"]))
                remember_owner(con, e["lcns_no"], info["owner"], info["status"], now)
                log("다시 확인해 이름 고침:", e["lcns_no"], e["owner_now"], "→", info["owner"])
            elif alt:
                con.execute("UPDATE events SET owner_prev=?, rechecked_at=?, recheck_n=99 WHERE lcns_no=? AND chng_dt=?",
                            (alt, now, e["lcns_no"], e["chng_dt"]))
                log("이름 기록으로 기존 대표자 되살림:", e["lcns_no"], alt)
            else:
                # 이름은 그대로여도 영업상태(휴업·폐업)는 바뀌었을 수 있어 새로 받은 값으로 고침
                con.execute("UPDATE events SET rechecked_at=?, recheck_n=?, status=COALESCE(NULLIF(?,''), status) "
                            "WHERE lcns_no=? AND chng_dt=?",
                            (now, n_next, info["status"] if info else "", e["lcns_no"], e["chng_dt"]))
            con.commit()
            checked += 1
            time.sleep(pause)
        for e in todo:
            try:
                info = site.lookup(e["lcns_no"], e["addr"])
            except Exception as ex:  # 사이트 문제는 다음 회차에 다시
                STATE["last_error"] = "사이트 조회 실패: %s" % ex
                log(STATE["last_error"])
                break
            if info:
                owner = info["owner"]
                # 기존 대표자 = 이 변경이 들어왔을 때 기록에 있던 이름. 다른(더 오래된) 이름으로 바꾸지 않음
                prev = norm_owner(e["owner_prev"])
                if prev and prev == owner:
                    # 기록의 '기존' 이름이 명부 채우는 중 저장된 새 사장 이름이면, 이름 기록에서 진짜 기존 이름을 찾음
                    prev = norm_owner(prev_from_hist(con, e["lcns_no"], owner, e["chng_dt"])) or prev
                # 기존 이름과 같으면 사이트가 아직 갱신 전일 수 있음 → 다음 회차에 다시 확인
                done = None if (prev and prev == owner) else now
                # 변경일이 미래(예정)인 건은 그날이 지나야 사이트 이름이 확실하므로 그때 다시 확인
                future = (e["chng_dt"] or "") > dt.date.today().strftime("%Y%m%d")
                if future:
                    done = None
                elif done is None and (e["check_tries"] or 0) + 1 >= 5:
                    # 5번 봐도 그대로면 일단 확인 끝으로 두고, 20시간 뒤 '다음 날 확인'에서 한 번 더 봄
                    done = now
                con.execute("UPDATE events SET owner_now=?, owner_prev=?, status=?, instt=?, checked_at=?, "
                            "check_tries=check_tries+?, named_at=CASE WHEN ?='' OR owner_now=? THEN named_at ELSE ? END "
                            "WHERE lcns_no=? AND chng_dt=?",
                            (owner, prev, info["status"], info.get("instt", ""), done, 0 if future else 1,
                             owner or "", owner, stamp_now(),
                             e["lcns_no"], e["chng_dt"]))
                remember_owner(con, e["lcns_no"], owner, info["status"], now)
            else:
                con.execute("UPDATE events SET check_tries=check_tries+1 WHERE lcns_no=? AND chng_dt=?",
                            (e["lcns_no"], e["chng_dt"]))
            con.commit()
            checked += 1
            if STATE["burst"]:
                STATE["names_left"] -= 1
                STATE["names_done"] += 1
                if not STATE["names_left"]:
                    break  # 새 가게 이름을 다 확인함. 끝난 시각을 바로 적도록 쉬지 않고 나감
            time.sleep(pause)
    left = con.execute("SELECT COUNT(*) FROM events WHERE checked_at IS NULL AND owner_now IS NULL AND check_tries=0").fetchone()[0]
    if not first_run:
        speed_track(con, now, new_count, STATE["names_done"], left, str(STATE.get("last_error") or "").startswith("사이트 조회 실패"))
    con.close()
    append_csv_log()
    site_bad = str(STATE.get("last_error") or "").startswith("사이트 조회 실패")
    if checked or site_bad:
        collected("name", checked, ok=0 if site_bad else 1, note="사이트가 답하지 않아 멈춤, 다음 회차에 이어서" if site_bad else "")
    STATE["last_poll"] = now
    STATE["last_new"] = 0 if first_run else new_count
    msg = "조회 완료: 최근 %d일 변경 %d건 중 대표자 변경 %d건, 새로 %d건, 사이트 확인 %d건%s" % (
        days, len(rows), len(hits), new_count, checked, " (첫 실행이라 기준선으로 저장)" if first_run else "")
    log(msg)
    return msg


def append_csv_log():
    """감지 내역 전체를 CSV로 다시 씀 (엑셀에서 바로 열리도록 utf-8-sig)."""
    con = db()
    rows = con.execute("SELECT * FROM events ORDER BY chng_dt DESC, detected_at DESC").fetchall()
    con.close()
    with open(CSV_LOG, "w", encoding="utf-8-sig", newline="") as f:
        write_csv(f, [dict(r) for r in rows])


CSV_HEADER = [("chng_dt", "변경일자"), ("lcns_no", "인허가번호"), ("bssh_nm", "업체명"), ("induty", "업종"),
              ("owner_prev", "기존대표자"), ("owner_now", "변경대표자"), ("addr", "소재지"), ("instt", "인허가기관"),
              ("status", "영업상태"),
              ("name_before", "변경전상호"), ("name_after", "변경후상호"), ("detected_at", "감지시각")]


def write_csv(f, rows):
    w = csv.writer(f)
    w.writerow([h for _, h in CSV_HEADER])
    for r in rows:
        r = dict(r)
        # 기존 이름이 지금 이름과 같으면 '기존 대표자를 모름'과 같으므로 비워 둔다(화면과 똑같이)
        if r.get("owner_prev") and norm_owner(r.get("owner_prev")) == norm_owner(r.get("owner_now")):
            r["owner_prev"] = ""
        w.writerow([r.get(k) or "" for k, _ in CSV_HEADER])


# ---------------------------------------------------------------- 조건 필터
def region_of(addr):
    a = (addr or "").strip()
    for label, prefixes in REGIONS.items():
        if any(a.startswith(p) for p in prefixes):
            return label
    return ""


def filter_events(rows, q):
    regions = q.get("regions") or []
    inds = [s for s in (q.get("industry_keywords") or []) if s]
    kws = [s for s in (q.get("name_keywords") or []) if s]
    since = (q.get("since") or "").replace("-", "")
    out = []
    for r in rows:
        if regions and region_of(r["addr"]) not in regions:
            continue
        if inds and not any(s in (r["induty"] or "") for s in inds):
            continue
        hay = " ".join([r["bssh_nm"] or "", r["addr"] or "", r["lcns_no"] or "", r["name_before"] or ""])
        if kws and not any(s in hay for s in kws):
            continue
        if q.get("only_operating") and r["status"] and r["status"] != "정상":
            continue
        # 변경일 또는 프로그램이 찾아낸 날짜가 기준일 이후면 보여 줌
        if since and (r["chng_dt"] or "") < since and not (
                "명부" in (r["source"] or "") and (r["detected_at"] or "")[:10].replace("-", "") >= since):
            continue
        if q.get("only_prev") and not (r["owner_prev"] and r["owner_now"] and norm_owner(r["owner_prev"]) != norm_owner(r["owner_now"])):
            continue
        if q.get("only_new") and not r["is_new"]:
            continue
        out.append(r)
    return out


def query_events(q):
    con = db()
    # 폐업일이 지난 가게만 폐업으로 봄(미리 신고된 폐업 예정은 그날까지 영업 중)
    rows = [dict(r) for r in con.execute(
        "SELECT e.*, c.closed_dt FROM events e LEFT JOIN closures c ON c.lcns_no=e.lcns_no AND c.closed_dt<=? "
        "ORDER BY e.chng_dt DESC, e.detected_at DESC", (dt.date.today().strftime("%Y%m%d"),))]
    con.close()
    for r in rows:
        if r["closed_dt"]:
            r["status"] = "폐업"
        r["region"] = region_of(r["addr"])
    return filter_events(rows, q)


# ---------------------------------------------------------------- 백그라운드 감시
def run_poll_safe():
    if STATE["running"]:
        return "이미 조회 중입니다."
    with LOCK:
        STATE["running"] = True
        try:
            msg = poll_once(load_config())
            STATE["last_error"] = None
            return msg
        except Exception as ex:
            STATE["last_error"] = str(ex)
            log("오류:", ex)
            collected(SERVICE, ok=0, note="못 받음, 다음 회차에 다시")
            traceback.print_exc()
            return "오류: %s" % ex
        finally:
            STATE["running"] = False


def run_roster_safe(force=False):
    try:
        return roster_once(load_config(), force)
    except Exception as ex:
        STATE["roster"] = "명부 받기 실패: %s" % ex
        log(STATE["roster"])
        return STATE["roster"]


def roster_loop():
    while True:
        if load_config().get("roster", True):
            run_roster_safe()
        time.sleep(300)  # 5분마다 확인, 실제 받기는 roster_hours 간격


def watcher():
    threading.Thread(target=roster_loop, daemon=True).start()
    while True:
        cfg = load_config()
        if (cfg.get("api_key") or "").strip():
            run_poll_safe()
        time.sleep(max(5, int(cfg.get("poll_minutes", 30))) * 60)


# ---------------------------------------------------------------- 웹 화면
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}

    def _q(self):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        g = lambda k: (qs.get(k) or [""])[0]
        split = lambda s: [x.strip() for x in s.split(",") if x.strip()]
        return {"regions": split(g("regions")), "industry_keywords": split(g("ind")),
                "name_keywords": split(g("kw")), "since": g("since"),
                "only_operating": g("op") == "1", "only_new": g("new") == "1",
                "only_prev": g("prev") == "1"}

    def _authed(self):
        pw = load_config().get("password") or ""
        if not pw:
            return True
        m = re.search(r"ow_auth=([0-9a-f]+)", self.headers.get("Cookie") or "")
        return bool(m) and hmac.compare_digest(m.group(1), make_token(pw))

    def _need_login(self, path):
        if self._authed():
            return False
        if path.startswith("/api/") or path.endswith(".csv"):
            self._json({"error": "login"}, 401)
        else:
            self._send(200, LOGIN_PAGE, "text/html; charset=utf-8")
        return True

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if self._need_login(path):
            return
        if path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if path == "/api/events":
            rows = query_events(self._q())
            con = db()
            total = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            con.close()
            return self._json({"rows": rows[:2000], "count": len(rows), "total": total,
                               "new": sum(1 for r in rows if r["is_new"]), "state": STATE})
        if path == "/api/config":
            cfg = load_config()
            cfg["has_key"] = bool(cfg.get("api_key"))
            cfg["api_key"] = ("*" * 6 + cfg["api_key"][-4:]) if cfg.get("api_key") else ""
            cfg.pop("password", None)
            cfg["region_list"] = list(REGIONS)
            return self._json(cfg)
        if path == "/export.csv":
            buf = io.StringIO()
            write_csv(buf, query_events(self._q()))
            name = urllib.parse.quote("대표자변경_%s.csv" % dt.date.today().strftime("%Y%m%d"))
            return self._send(200, "\ufeff" + buf.getvalue(), "text/csv; charset=utf-8",
                              {"Content-Disposition": "attachment; filename*=UTF-8''" + name})
        self._send(404, "{}")

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/login":
            n = int(self.headers.get("Content-Length") or 0)
            form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8"))
            given = (form.get("pw") or [""])[0]
            pw = load_config().get("password") or ""
            if pw and hmac.compare_digest(given.encode("utf-8"), pw.encode("utf-8")):
                secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
                cookie = "ow_auth=%s; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax%s" % (make_token(pw), secure)
                self.send_response(303)
                self.send_header("Set-Cookie", cookie)
                self.send_header("Location", "/")
                self.end_headers()
                return
            time.sleep(1)
            return self._send(200, LOGIN_PAGE.replace("<!--ERR-->", "<p class=e>비밀번호가 맞지 않습니다.</p>"),
                              "text/html; charset=utf-8")
        if self._need_login(path):
            return
        if path == "/api/poll":
            return self._json({"msg": run_poll_safe(), "state": STATE})
        if path == "/api/config":
            body = self._body()
            cfg = load_config()
            for k in ("poll_minutes", "lookback_days", "regions", "industry_keywords",
                      "name_keywords", "only_operating", "site_lookup", "show_prev_owner", "roster", "only_prev",
                      "roster_hours"):
                if k in body:
                    cfg[k] = body[k]
            if body.get("api_key") and not body["api_key"].startswith("*"):
                cfg["api_key"] = body["api_key"].strip()
            save_config(cfg)
            return self._json({"ok": True})
        if path == "/api/roster":
            threading.Thread(target=run_roster_safe, args=(True,), daemon=True).start()
            return self._json({"ok": True})
        if path == "/api/seen":
            con = db()
            con.execute("UPDATE events SET is_new=0")
            con.commit()
            con.close()
            return self._json({"ok": True})
        self._send(404, "{}")


LOGIN_PAGE = """<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>음식점 대표자 변경 감시</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f6f7f9;font-family:"Malgun Gothic",system-ui,sans-serif}
form{background:#fff;border:1px solid #e3e6ea;border-radius:12px;padding:28px;width:min(340px,92vw)}
h1{font-size:18px;margin:0 0 16px}input{width:100%;box-sizing:border-box;font-size:16px;padding:10px;border:1px solid #ccd;border-radius:8px}
button{margin-top:12px;width:100%;padding:10px;font-size:16px;border:0;border-radius:8px;background:#1f6feb;color:#fff;cursor:pointer}
.e{color:#b42318;font-size:14px}label.ck{display:inline-flex;align-items:center;gap:8px;padding:8px 14px;border:1px solid #d0d7e2;border-radius:999px;cursor:pointer;font-size:15px;background:#fff;user-select:none}
label.ck input{width:20px;height:20px;margin:0;accent-color:#2563eb;cursor:pointer}
label.ck:has(input:checked){border-color:#2563eb;background:#eff6ff;color:#1d4ed8;font-weight:600}
.hint{font-size:13px;color:#6b7280;margin:2px 0 8px 80px}
</style></head><body>
<form method="post" action="/login"><h1>음식점 대표자 변경 감시</h1><!--ERR-->
<input type="password" name="pw" placeholder="비밀번호" autofocus autocomplete="current-password"><button>들어가기</button></form>
</body></html>"""


PAGE = r"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>음식점 대표자 변경 감시</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--line:#e3e6ea;--ink:#1d2329;--sub:#66707a;--acc:#1f6feb;--new:#d9480f}
*{box-sizing:border-box}body{margin:0;font-family:"Malgun Gothic",system-ui,sans-serif;background:var(--bg);color:var(--ink);font-size:14px}
header{background:#fff;border-bottom:1px solid var(--line);padding:14px 20px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
h1{font-size:18px;margin:0;flex:1}
button{border:1px solid var(--line);background:#fff;border-radius:8px;padding:8px 12px;cursor:pointer;font:inherit}
button.pri{background:var(--acc);color:#fff;border-color:var(--acc)}
main{padding:16px 20px;max-width:1400px;margin:auto}
.stats{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:12px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;min-width:150px}
.stat b{display:block;font-size:20px}.stat span{color:var(--sub);font-size:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin-bottom:12px}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:6px 0}
.row label.t{width:70px;color:var(--sub)}
.chip{border:1px solid var(--line);border-radius:999px;padding:5px 11px;cursor:pointer;user-select:none;background:#fff}
.modes{display:flex;gap:0;margin-bottom:12px}.mode{border-radius:0;padding:10px 18px;font-weight:700}
.mode:first-child{border-radius:8px 0 0 8px}.mode:last-child{border-radius:0 8px 8px 0}.mode.on{background:#333;color:#fff;border-color:#333}
.full-only{}body.simple .full-only,body.simple .pv{display:none}
.chip.on{background:var(--acc);border-color:var(--acc);color:#fff}
input[type=text],input[type=date],input[type=number],input[type=password]{border:1px solid var(--line);border-radius:8px;padding:7px 9px;font:inherit}
.bar{display:flex;justify-content:space-between;align-items:end;margin:6px 0 8px;font-size:15px}
.bar strong{color:#1f5fbf;font-size:18px}
.scroll{overflow-x:auto;border-top:2px solid #333}
table{width:100%;border-collapse:collapse;background:#fff;min-width:980px}
th,td{border-bottom:1px solid var(--line);padding:12px 8px;text-align:center;vertical-align:middle}
th{background:#f4f5f7;font-weight:700;white-space:nowrap}
td.addr{text-align:left;max-width:260px}td.nm{color:#1f6fbf}
td.old{color:var(--sub);text-decoration:line-through}td.cur{font-weight:700}
table.hidepv .pv{display:none}
.badge{background:var(--new);color:#fff;border-radius:6px;padding:1px 6px;font-size:11px;margin-left:4px}
.own{font-weight:600}.muted{color:var(--sub);font-size:12px}
.err{color:#b42318;margin-top:6px}
dialog{border:1px solid var(--line);border-radius:12px;padding:18px;max-width:520px;width:92%}
dialog .row label{width:130px}

</style></head><body>
<header><h1>음식점 대표자 변경 감시</h1>
<button class="pri" id="btnPoll">지금 조회</button>
<button id="btnCsv">CSV 받기</button>
<button id="btnSeen">모두 확인함</button>
<button id="btnSet">설정</button></header>
<main>
<div class="modes"><button type="button" id="mSimple" class="mode">변경된 가게만</button><button type="button" id="mFull" class="mode">기존·변경 대표자 비교</button></div>
<div class="stats">
 <div class="stat"><span>조건에 맞는 대표자 변경</span><b id="sCount">-</b></div>
 <div class="stat"><span>새로 감지</span><b id="sNew">-</b></div>
 <div class="stat"><span>마지막 조회</span><b id="sLast" style="font-size:14px">-</b></div>
</div>
<div class="card">
 <div class="row"><label class="t">지역</label><div id="regions" class="row" style="margin:0"></div></div>
 <div class="row"><label class="t">검색</label><input type="text" id="kw" placeholder="업체명·주소·인허가번호 (쉼표로 여러 개)" style="flex:1;min-width:220px"></div>
 <div class="row"><label class="t">업종</label><input type="text" id="ind" placeholder="예: 일반음식점, 휴게음식점" style="flex:1;min-width:220px"></div>
 <div class="row"><label class="t">변경일</label><input type="date" id="since"> 이후
  <label><input type="checkbox" id="op" checked> 영업중(정상)만</label>
  <label><input type="checkbox" id="onlyNew"> 새로 감지된 것만</label></div>
 <div class="row full-only"><label class="t">대표자</label>
  <label class="ck"><input type="checkbox" id="showPrev"> 기존 대표자도 함께 보기</label>
  <label class="ck"><input type="checkbox" id="onlyPrev"> 기존·변경 대표자 둘 다 확인된 가게만</label>
  <span class="muted" id="rosterMsg"></span></div>
 <div id="err" class="err"></div>
</div>
<div class="bar"><div>총 <strong id="tot">0</strong>건이 검색되었습니다</div></div>
<div class="scroll"><table id="tbl"><thead><tr><th>번호</th><th>인허가번호</th><th>업체명</th><th>업종</th>
<th class="pv">기존 대표자</th><th>변경 대표자</th><th>소재지</th><th>인허가기관</th><th>영업상태</th><th>변경일</th></tr></thead>
<tbody id="tb"></tbody></table></div>
</main>
<dialog id="dlg"><h3 style="margin-top:0">설정</h3>
 <div class="row"><label>식품안전나라 인증키</label><input type="password" id="cKey" style="flex:1"></div>
 <div class="row"><label>조회 간격(분)</label><input type="number" id="cPoll" min="5" style="width:90px"></div>
 <div class="row"><label>최근 며칠(최대 7)</label><input type="number" id="cDays" min="1" max="7" style="width:90px"></div>
 <div class="row"><label>대표자·영업상태 조회</label><input type="checkbox" id="cSite"></div>
 <div class="row"><label>대표자 명부 비교(매시간)</label><input type="checkbox" id="cRoster"> <button id="cRosterNow" type="button">지금 받기</button></div>
 <p class="muted">명부 비교: 고른 지역의 운영 중 업소 대표자를 매시간 통째로 받아 지난번과 비교합니다. 인허가번호가 같은데 대표자 이름이 달라진 곳을 바로 잡습니다. 대구 기준 약 6만5천 곳, 한 번에 7~10분 걸립니다.</p>
 <p class="muted">인증키는 식품안전나라 → 공공데이터 활용 → 인증키 신청에서 받습니다.</p>
 <div class="row" style="justify-content:flex-end"><button id="cCancel">닫기</button><button class="pri" id="cSave">저장</button></div>
</dialog>
<script>
const $=id=>document.getElementById(id);let cfg={},on=new Set();
let MODE='simple';try{MODE=localStorage.getItem('ow_mode')||'simple'}catch(e){}
function setMode(m,redraw){MODE=m;document.body.classList.toggle('simple',m==='simple');
 document.getElementById('mSimple').classList.toggle('on',m==='simple');document.getElementById('mFull').classList.toggle('on',m==='full');
 try{localStorage.setItem('ow_mode',m)}catch(e){};if(redraw)redraw()}

function params(){const p=new URLSearchParams({regions:[...on].join(','),kw:$('kw').value,ind:$('ind').value,
 since:$('since').value,op:$('op').checked?1:0,new:$('onlyNew').checked?1:0,prev:(MODE==='full'&&$('onlyPrev').checked)?1:0});return p.toString()}
function esc(s){return (s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function fmt(d){return d&&d.length==8?d.slice(0,4)+'-'+d.slice(4,6)+'-'+d.slice(6):(d||'')}
async function load(){
 const r=await fetch('/api/events?'+params()).then(r=>r.json());
 $('sCount').textContent=r.count.toLocaleString();$('sNew').textContent=r.new.toLocaleString();
 $('sLast').textContent=(r.state.running?'조회 중… ':'')+(r.state.last_poll||'아직 없음');
 $('rosterMsg').textContent=r.state.roster?'· '+r.state.roster:'';
 $('err').textContent=r.state.last_error||(cfg.has_key?'':'설정에서 인증키를 먼저 넣어 주세요.');
 $('tot').textContent=r.count.toLocaleString();
 $('tbl').classList.toggle('hidepv',!$('showPrev').checked);
 const n=r.count;
 $('tb').innerHTML=r.rows.map((e,i)=>{
  const cur=e.owner_now?esc(e.owner_now):'<span class="muted">'+(e.check_tries>=5?'사이트에 없음':'확인 중')+'</span>';
  const old=e.owner_prev&&e.owner_prev!=e.owner_now?esc(e.owner_prev):'<span class="muted">-</span>';
  const nm=esc(e.bssh_nm)+(e.is_new?'<span class="badge">새로</span>':'')+
   (e.name_before?'<div class="muted">(종전 상호 '+esc(e.name_before)+')</div>':'');
  return `<tr><td>${n-i}</td><td>${esc(e.lcns_no)}</td><td class="nm">${nm}</td><td>${esc(e.induty)}</td>
  <td class="pv old">${old}</td><td class="cur">${cur}</td><td class="addr">${esc(e.addr)}</td><td>${esc(e.instt)||'-'}</td>
  <td>${esc(e.status)||'-'}</td><td>${fmt(e.chng_dt)}</td></tr>`}).join('')||
  '<tr><td colspan="10" class="muted">조건에 맞는 대표자 변경이 없습니다.</td></tr>';
}
function saveFilters(){fetch('/api/config',{method:'POST',body:JSON.stringify({regions:[...on],
 industry_keywords:$('ind').value.split(',').map(s=>s.trim()).filter(Boolean),
 name_keywords:$('kw').value.split(',').map(s=>s.trim()).filter(Boolean),only_operating:$('op').checked,only_prev:$('onlyPrev').checked})})}
let t;function changed(){clearTimeout(t);t=setTimeout(()=>{load();saveFilters()},300)}
async function init(){
 cfg=await fetch('/api/config').then(r=>r.json());
 on=new Set(cfg.regions||[]);
 const all=document.createElement('span');all.className='chip'+(on.size?'':' on');all.textContent='전국';
 all.onclick=()=>{on.clear();draw();changed()};$('regions').appendChild(all);
 const chips=cfg.region_list.map(n=>{const c=document.createElement('span');c.className='chip';c.textContent=n;
  c.onclick=()=>{on.has(n)?on.delete(n):on.add(n);draw();changed()};$('regions').appendChild(c);return c});
 function draw(){all.classList.toggle('on',!on.size);chips.forEach(c=>c.classList.toggle('on',on.has(c.textContent)))}
 window.draw=draw;draw();
 $('kw').value=(cfg.name_keywords||[]).join(', ');$('ind').value=(cfg.industry_keywords||[]).join(', ');
 $('op').checked=cfg.only_operating!==false;$('showPrev').checked=false;$('onlyPrev').checked=false;
 {const d=new Date();$('since').value=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
 $('showPrev').addEventListener('change',()=>{load();fetch('/api/config',{method:'POST',body:JSON.stringify({show_prev_owner:$('showPrev').checked})})});
 ['kw','ind','since','op','onlyNew','onlyPrev'].forEach(id=>$(id).addEventListener('input',changed));
 if(cfg.edition){MODE=cfg.edition==='simple'?'simple':'full';document.querySelector('.modes').style.display='none';
  document.querySelector('h1').textContent+=cfg.edition==='simple'?' (간편판)':' (비교판)'}
 setMode(MODE);$('mSimple').onclick=()=>setMode('simple',load);$('mFull').onclick=()=>setMode('full',load);
 load();setInterval(load,20000);
}
$('btnPoll').onclick=async()=>{$('btnPoll').disabled=true;$('sLast').textContent='조회 중…';
 const r=await fetch('/api/poll',{method:'POST'}).then(r=>r.json());$('btnPoll').disabled=false;
 $('err').textContent=r.msg.startsWith('오류')?r.msg:'';await load();if(!r.msg.startsWith('오류'))$('err').textContent='';alert(r.msg)};
$('btnCsv').onclick=()=>location.href='/export.csv?'+params();
$('btnSeen').onclick=async()=>{await fetch('/api/seen',{method:'POST'});load()};
$('btnSet').onclick=()=>{$('cKey').value=cfg.api_key||'';$('cPoll').value=cfg.poll_minutes;$('cDays').value=cfg.lookback_days;
 $('cSite').checked=cfg.site_lookup!==false;$('cRoster').checked=cfg.roster!==false;$('dlg').showModal()};
$('cRosterNow').onclick=async()=>{await fetch('/api/roster',{method:'POST'});$('dlg').close();load()};
$('cCancel').onclick=()=>$('dlg').close();
$('cSave').onclick=async()=>{await fetch('/api/config',{method:'POST',body:JSON.stringify({api_key:$('cKey').value,
 poll_minutes:+$('cPoll').value||30,lookback_days:Math.min(7,Math.max(1,+$('cDays').value||7)),site_lookup:$('cSite').checked,roster:$('cRoster').checked})});
 $('dlg').close();cfg=await fetch('/api/config').then(r=>r.json());load()};
init();
</script></body></html>"""


# ---------------------------------------------------------------- 실행
def probe(cfg):
    key = (cfg.get("api_key") or "").strip() or "sample"
    print("1) OpenAPI 점검 (키: %s)" % ("sample(5건만)" if key == "sample" else "설정된 키"))
    since = (dt.date.today() - dt.timedelta(days=6)).strftime("%Y%m%d")
    try:
        rows = fetch_changes_all(key, since)
        hits = [r for r in rows if is_owner_change(r)]
        print("   성공: %s 이후 변경 %d건, 그중 대표자 변경 %d건" % (since, len(rows), len(hits)))
        for r in hits[:3]:
            print("   예:", r.get("CHNG_DT"), r.get("LCNS_NO"), r.get("BSSH_NM"), r.get("SITE_ADDR"))
    except Exception as ex:
        print("   실패:", ex)
        hits = []
    print("2) 사이트 대표자 조회 점검")
    try:
        lc = hits[0]["LCNS_NO"] if hits else "20200401435"
        print("   ", lc, SiteClient().lookup(lc))
    except Exception as ex:
        print("   실패:", ex)


def main():
    cfg = load_config()
    if not os.path.exists(CONFIG_PATH):
        save_config(cfg)
    if "--probe" in sys.argv:
        return probe(cfg)
    if "--once" in sys.argv:
        print(poll_once(cfg))
        for r in query_events({"regions": cfg.get("regions"), "industry_keywords": cfg.get("industry_keywords"),
                               "name_keywords": cfg.get("name_keywords"),
                               "only_operating": cfg.get("only_operating")})[:50]:
            print(r["chng_dt"], r["lcns_no"], r["bssh_nm"], (r["owner_prev"] or "?"), "→",
                  (r["owner_now"] or "확인 중"), r["status"] or "", r["addr"])
        return
    port = int(cfg.get("port", 8765))
    host = os.environ.get("HOST", "127.0.0.1")
    srv = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=watcher, daemon=True).start()
    url = "http://127.0.0.1:%d" % port
    log("화면 주소:", url, "(이 창을 닫으면 프로그램이 꺼집니다)")
    if "--no-browser" not in sys.argv and host == "127.0.0.1":
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
