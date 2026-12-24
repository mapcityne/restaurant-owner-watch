# 임시: 보고서 시안에 쓸 가게 고르기. 공개 기록이라 결과는 암호화해서만 남김
PUB = b'''-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAwWDXqj7JpqUEUiv8Uz1R
3KFZOGwqFfDWp2uAUBw6u7vhd8yzGjSJjeKTTSRH0aQ8RAIKPuHvaEtTDNR4NEdX
m5Y5stFn8x0++6uh0rgOhVbF+i9p66JQ9t2QmwqKaNKNiIC9uAy2/OrPlFnTVXfI
4ayCthruSOP1IT4ggO/ZRgb8zc4Yg8Nbxh6A/ntxms1I1EVwpMtCSXRl1637vDd4
X+cl+fyDFkS6xmWOAwwknfpS055p8g7dBEeF+6nCr85xb7hjJp3f5L1ZychAbrrm
tKD4Q4K4CIVP5zbd77Kw29IBFhX5lxAphkfAfuEHYWPmnNraA1ivRSDSp2IhjfpV
QGeTAOiiEV/UHlEX/YazyN7XuoApXawT8i9UIQKxRZhT2v4b/jV2aLZHj0D8mfOs
FXfWM0bJuhd9EIkO/cpXVUrvpXZhUq/5DFpHd63D/thmWKkqT/kE8iTlLIIx0C49
HF9C5AVKe8ublMNRbHd72PQwUvhUclcMNrccD8SQxc0pAgMBAAE=
-----END PUBLIC KEY-----'''
import base64, concurrent.futures as cf, datetime as dt, gzip, json, os, time, urllib.parse, urllib.request, urllib.error
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
import owner_watch as ow, area, near, past, deals, rent, land

def out(o):
    k = Fernet.generate_key()
    p = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
    e = serialization.load_pem_public_key(PUB).encrypt(k, p)
    s = base64.b64encode(e).decode() + "." + Fernet(k).encrypt(gzip.compress(json.dumps(o, ensure_ascii=False, default=str).encode())).decode()
    for i in range(0, len(s), 8000):
        print("OUT " + s[i:i + 8000])
    print("OUTEND", len(s), flush=True)

D = (os.environ.get("DATA_GO_KR_KEY") or "").strip()
Q = D if "%" in D else urllib.parse.quote(D, safe="")

def api(path, **q):
    u = "https://apis.data.go.kr/" + path + "?serviceKey=" + Q + "&" + urllib.parse.urlencode(q)
    w = ""
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ow.UA}), timeout=15) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as ex:
            w = str(ex.code)
        except Exception as ex:
            w = type(ex).__name__
        time.sleep(1.5)
    return {"err": w}

def bld(op, pnu):
    p = str(pnu)
    d = api("1613000/BldRgstHubService/" + op, sigunguCd=p[:5], bjdongCd=p[5:10], platGbCd=int(p[10]) - 1, bun=p[11:15], ji=p[15:], numOfRows=100, pageNo=1, _type="json")
    try:
        b = d["response"]["body"]; it = b.get("items") or {}
        it = it.get("item", []) if isinstance(it, dict) else []
        return it if isinstance(it, list) else [it]
    except Exception:
        return d.get("err", "답 모양 다름")

import re, rent as R, statistics
PNU, PN2 = 2711015700100240086, 2711015700100240018
lat, lon = 35.8606119017325, 128.604214589162
o = {}
n = near.db()
gy, gx, sh = int(lat / near.DLAT), int(lon / near.DLON), []
for y in (gy - 1, gy, gy + 1):
    sh += n.execute("SELECT id, name, cat, lat, lon, rd, pnu, rk FROM shop WHERE g BETWEEN ? AND ?", (y * 100000 + gx - 1, y * 100000 + gx + 1)).fetchall()
o["inb"] = [x for x in sh if x[6] in (PNU, PN2)]
off = {r[0] for r in n.execute("SELECT id FROM off WHERE id IS NOT NULL")}
o["off"] = [x[0] for x in sh if x[0] in off]
o["land"] = [list(x) for y in (gy - 1, gy, gy + 1) for x in n.execute("SELECT won, rd, lat, lon FROM land_at WHERE g BETWEEN ? AND ?", (y * 100000 + gx - 1, y * 100000 + gx + 1))]
o["lots"] = n.execute("SELECT pnu, won FROM land WHERE pnu BETWEEN ? AND ?", (PNU // 10**9 * 10**9, PNU // 10**9 * 10**9 + 10**9 - 1)).fetchall()
o["landmeta"] = n.execute("SELECT v FROM meta WHERE k='land'").fetchone()[0]
o["fresh"] = [list(x) for x in n.execute("SELECT * FROM fresh WHERE name LIKE '%수오미엔%'")]; n.close()
def rad(r, **q):
    L, pg = [], 1
    while True:
        d = api("B553077/api/open/sdsc2/storeListInRadius", type="json", radius=r, cx=lon, cy=lat, numOfRows=1000, pageNo=pg, **q)
        b = d.get("body") or {}
        L += b.get("items") or []
        if pg * 1000 >= int(b.get("totalCount") or 0): return L or d.get("err")
        pg += 1
def deal(m):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request("%s?serviceKey=%s&LAWD_CD=27110&DEAL_YMD=%s&numOfRows=1000&pageNo=1" % (deals.API, Q, m), headers={"User-Agent": ow.UA}), timeout=15) as r:
                return [{c.tag: (c.text or "").strip() for c in x} for x in deals.ET.fromstring(r.read()).iter("item")]
        except Exception: time.sleep(1)
    return "못 받음 " + m
def lot():  # 표준지 원본 한 줄: 번호 순서라고 보고 찾아감
    st = json.loads(o["landmeta"]); want = min((x[0] for x in o["lots"]), key=lambda v: abs(v - PNU)); lo, hi, got = 1, st["pages"], []
    for _ in range(16):
        m = (lo + hi) // 2
        L = land._get("%s%s?page=%d&perPage=1000&serviceKey=%s" % (land.API, st["path"], m, Q))["data"]
        k = next(c for c in L[0] if "토지대장번호" in c); v = [int(re.sub(r"\D", "", str(x[k]))) for x in L]
        got.append((m, v[0], v[-1]))
        if min(v) <= want <= max(v):
            hit = [x for x, y in zip(L, v) if y // 10**9 == PNU // 10**9]
            if any(y == want for y in v): return {"want": want, "rows": hit}
        if want < v[0]: hi = m - 1
        else: lo = m + 1
        if lo > hi: break
    return {"want": want, "trail": got}
def idx():
    K = os.environ["REB_KEY"].strip(); res = {}
    for x in R._call(K, "SttsApiTbl.do"):
        nm = x.get("STATBL_NM") or ""
        if "소규모 상가" in nm and re.search("임대가격지수|공실률|지역별 임대료", nm) and "층별" not in nm:
            try:
                rows = R._call(K, "SttsApiTblData.do", STATBL_ID=x["STATBL_ID"], DTACYCLE_CD="QY")
                res[nm] = [[r["CLS_FULLNM"], r["WRTTIME_IDTFR_ID"], r["ITM_NM"], r["DTA_VAL"]] for r in rows if r["CLS_FULLNM"].startswith("대구") and ("삼덕" in r["CLS_FULLNM"] or r["CLS_FULLNM"] == "대구")]
            except Exception as ex: res[nm] = type(ex).__name__
    return res
def safe(f, *a, **k):
    try: return f(*a, **k)
    except Exception as ex: return "오류 " + type(ex).__name__

def fsk(svc, cond):
    u = "http://openapi.foodsafetykorea.go.kr/api/%s/%s/json/1/200/%s" % (os.environ["FSK_API_KEY"].strip(), svc, cond)
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ow.UA}), timeout=60) as r:
        return json.loads(r.read())
def mois(svc):
    r = []
    for q in ({"cond[BPLC_NM::LIKE]": "수오미엔"}, {"cond[ROAD_NM_ADDR::LIKE]": "대구광역시 중구 동덕로 64"}):
        r.append(api("1741000/%s/info" % svc, returnType="json", pageNo=1, numOfRows=100, **q))
    return r
T0 = time.time()
def res(f):
    try: return f.result(timeout=max(1, 200 - (time.time() - T0)))
    except cf.TimeoutError: return '시간 넘김'
P = cf.ThreadPoolExecutor(14)
J = {"food": P.submit(safe, rad, 1000, indsLclsCd="I2"), "all": P.submit(safe, rad, 500), "lot": P.submit(safe, lot), "idx": P.submit(safe, idx)}
for op in ("getBrTitleInfo", "getBrRecapTitleInfo", "getBrFlrOulnInfo", "getBrJijiguInfo", "getBrHsprcInfo", "getBrAtchJibunInfo", "getBrBasisOulnInfo", "getBrExposPubuseAreaInfo"):
    J[op] = P.submit(safe, bld, op, PNU); J[op + "_18"] = P.submit(safe, bld, op, PN2)
J["m1"] = P.submit(safe, mois, "general_restaurants")
M = [P.submit(safe, deal, m) for m in deals.months(dt.date.today(), 13)]
if os.environ["N"] == "1":
    J["fsk_I2500"] = P.submit(safe, fsk, "I2500", "BSSH_NM=" + urllib.parse.quote("수오미엔"))
for k, f in J.items(): o[k] = res(f); print(k, len(o[k]) if isinstance(o[k], (list, dict)) else o[k], flush=True)
o["deal"] = [res(f) for f in M]; print("거래", [len(x) if isinstance(x, list) else x for x in o["deal"]], flush=True)
keepc = ("bizesId", "bizesNm", "brchNm", "indsLclsNm", "indsMclsNm", "indsSclsNm", "rdnm", "flrNo", "lon", "lat", "bldMngNo")
if isinstance(o["food"], list):
    o["mine"] = [x for x in o["food"] if str(x.get("lnoCd")) in (str(PNU), str(PN2)) or "수오미엔" in (x.get("bizesNm") or "")]
    o["food"] = [[x.get(c) for c in keepc] for x in o["food"]]
if isinstance(o["all"], list): o["all"] = [[x.get(c) for c in keepc[:10]] for x in o["all"] if x.get("indsLclsCd") != "I2"]
print("api 끝", flush=True)
p = past.db(); p.row_factory = None
AD = sorted({x["rdnmAdr"] for x in o.get("mine", []) if str(x.get("lnoCd")) in (str(PNU), str(PN2))} | {"대구광역시 중구 동덕로 64"})
o["here"] = [list(x) for a in AD for x in p.execute("SELECT * FROM gone WHERE place=? OR bldg=?", (past.pkey(a + "(대봉동)"), past.pkey(a + "(대봉동)")))]
o["gone"] = [list(x) for x in p.execute("SELECT * FROM gone WHERE dong LIKE '%중구 대봉동' OR name LIKE '%수오미엔%'")]; o["paststate"] = past.state(p); p.close()
con = ow.db(); con.row_factory = None
o["ev"] = [list(x) for x in con.execute("SELECT lcns_no, bssh_nm, induty, addr, chng_dt, name_before FROM events WHERE addr LIKE '%대봉동%' OR addr LIKE '%대봉1동%' OR bssh_nm LIKE '%수오미엔%'")]
o["cl"] = [list(x) for x in con.execute("SELECT lcns_no, bssh_nm, addr, closed_dt, prms_dt FROM closures WHERE addr LIKE '대구광역시 중구%대봉%'")]
out(o)
if os.environ["N"] == "1":
    q = {}
    q["sh"] = [list(x) for x in con.execute("SELECT * FROM shop_hist WHERE bssh_nm LIKE '%수오미엔%' OR addr LIKE '%중구 동덕로 6_%' OR addr LIKE '%중구 동덕로 6_-%'")]
    print("shop_hist", len(q["sh"]), flush=True)
    L = sorted({x[0] for x in q["sh"]})
    q["oh"] = [list(x) for l in L for x in con.execute("SELECT * FROM owner_hist WHERE lcns_no=?", (l,))]
    q["ow"] = [list(x) for l in L for x in con.execute("SELECT * FROM owners WHERE lcns_no=?", (l,))]
    if L: q["raw"] = [list(x) for x in con.execute("SELECT src, first_seen, raw FROM raw_log WHERE src IN ('I2861','C004','I2630') AND lcns_no IN (%s)" % ",".join("?" * len(L)), L)]
    out(q)
os._exit(0)
