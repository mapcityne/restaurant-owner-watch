# -*- coding: utf-8 -*-
"""
표의 '상권분석' 열을 누르면 뜨는 창의 자료(site/area.enc.json). 이미 모아 둔 기록만 쓰고 정부 요청은 늘지 않음.
 - 동네 움직임: 같은 동의 영업 중 음식점, 최근 3개월 문 연 곳·문 닫은 곳·사장 바뀐 곳
 - 이 자리의 이력: 같은 주소에서 먼저 문 닫은 가게(폐업 자료 I2819, 2026-12-16 전 것은 past.py)
 - 위생과 처분: 위생등급(C004), 행정처분(I2630)
 - 문 닫은 가게가 버틴 기간: 같은 동에서 2016년부터 문 닫은 음식점(past.life)
"""
import datetime as dt
import json
import os
import re

import living
import owner_watch as ow
import past

DAYS = 90                # '최근 3개월'
OPEN_EVERY_H = 6         # 동별 영업 중 가게 수(전국 150만 줄)는 이 간격으로만 다시 셈
OWNER_FROM = "20261214"  # 대표자 변경 기록이 시작된 날
CLOSED_FROM = "20261216"  # 폐업 기록이 시작된 날
MAX_PAST, MAX_PENALTY = 4, 5

_DONG = re.compile(r"^[가-힣]+[0-9.·,]*동(?:\d+가)?$|^[가-힣]+\d+가$")  # 상인동, 성수동2가, 종로1가 (롯데상가 같은 건물 이름은 뺌)
_BLDG = re.compile(r"건축물|상가|아파트|빌딩|단지|빌라|타워|시설|근생|^(?:제|주|연구|공장|창고|관리|판매|상업|업무)\d*동$")  # 주건축물제1동처럼 건물 이름인 것
_DIST = re.compile(r"^[가-힣]+(?:시|군|구)$")


def dong_of(addr):
    """주소에서 '대구광역시 달서구 상인동' 꼴을 뽑음. 읍·면은 읍·면까지. 못 찾으면 ''."""
    a = (addr or "").strip()
    head = re.split(r"[,(]", a, maxsplit=1)[0].split()
    if len(head) < 2:
        return ""
    base = [head[0]]
    i = 1
    while i < len(head) and _DIST.match(head[i]) and len(base) < 3:
        base.append(head[i])
        i += 1
    if i < len(head) and re.match(r"^[가-힣0-9]+(?:읍|면)$", head[i]):
        return " ".join(base + [head[i]])
    for part in reversed(re.findall(r"\(([^()]*)\)", a)):  # 도로명 주소는 맨 뒤 괄호에 동 이름이 있음
        for w in re.split(r"[,\s]+", part):
            if _DONG.match(w) and not _BLDG.search(w):
                return " ".join(base + [w])
    if i + 1 < len(head) and _DONG.match(head[i]) and re.match(r"^(산)?\d", head[i + 1]):  # 옛 지번 주소
        return " ".join(base + [head[i]])
    return ""


def place_of(addr):
    """같은 자리인지 견줄 주소: 괄호를 떼고 띄어쓰기·쉼표를 없앰. 층·호가 다르면 다른 자리로 봄."""
    return re.sub(r"[\s,]+", "", re.sub(r"\([^()]*\)", "", addr or ""))


def digits(v):
    d = re.sub(r"\D", "", str(v or ""))[:8]
    return d if len(d) == 8 else ""


def _meta(con, k):
    r = con.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return json.loads(r["v"]) if r else {}


def ready_regions(con):
    """명부 주소가 다 채워진 지역. 전국 명부 앞부분은 이름만 받아 둬서 주소를 다시 받는 중(addr_fill_once)."""
    fill, st = _meta(con, "fill_state"), _meta(con, "addr_state")
    if not fill.get("done"):
        return set()
    at = ow.addr_at(st)
    left = set() if st.get("done") else {c for c, _ in ow.addr_plan(fill) if not at.get(c, {}).get("done")}
    return {region for region, code in ow.SIDO_CODE.items() if code not in left}


def eats(induty):
    """음식점인지(일반음식점, 휴게음식점, 제과점). 명부와 폐업 자료에는 정육점, 건강식품점, 급식소도 들어 있음"""
    return (induty or "").strip() in past.KINDS


def _open_counts(con, today, ready):
    """동별 영업 중 음식점 수. 한 번 센 값을 기록 폴더에 두고 OPEN_EVERY_H시간 동안 씀. 새로 다 채워진 지역이 생기면 바로 다시 셈."""
    path = os.path.join(ow.DATA_DIR, "area_open.json")
    now = dt.datetime.now()
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
        if old.get("food") and dt.timedelta(0) <= now - dt.datetime.strptime(old["at"], "%Y-%m-%d %H:%M") < dt.timedelta(hours=OPEN_EVERY_H) and ready <= set(old.get("ready", [])):
            return old["n"], old["at"]
    except (OSError, ValueError, KeyError):
        pass
    closed = {r[0] for r in con.execute("SELECT lcns_no FROM closures WHERE closed_dt<=?", (today,))}
    last = {}  # 이사한 가게는 가장 최근 주소로만 셈
    for lc, addr, seen, ind in con.execute("SELECT lcns_no, addr, last_seen, induty FROM shop_hist"):
        if eats(ind) and lc not in closed and (lc not in last or seen >= last[lc][0]):
            last[lc] = (seen, addr)
    n = {}
    for _, addr in last.values():
        d = dong_of(addr)
        if d:
            n[d] = n.get(d, 0) + 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"at": now.strftime("%Y-%m-%d %H:%M"), "n": n, "ready": sorted(ready), "food": 1}, f, ensure_ascii=False)
    return n, now.strftime("%Y-%m-%d %H:%M")


def _raw(con, src, want):
    """raw_log에서 필요한 가게 줄만. 같은 가게는 받은 순서대로."""
    out = {}
    for lc, raw in con.execute("SELECT lcns_no, raw FROM raw_log WHERE src=? ORDER BY first_seen", (src,)):
        if lc in want:
            out.setdefault(lc, []).append(json.loads(raw))
    return out


def _grade(rows, today):
    """지금 유효한 위생등급 [등급, 지정일]. 취소됐거나 기간이 끝났으면 None."""
    r = max(enumerate(rows), key=lambda x: (digits(x[1].get("CHNG_DT")), x[0]))[1]
    end = digits(r.get("ASGN_TO"))
    if digits(r.get("ASGN_CANCEL_YMD")) or (end and end < today) or not (r.get("HG_ASGN_LV") or "").strip():
        return None
    return [r["HG_ASGN_LV"].strip(), digits(r.get("HG_ASGN_YMD")) or digits(r.get("ASGN_FROM"))]


def _penalties(rows, today):
    """행정처분 [확정일, 유형, 위반내용]. 정정된 줄은 마지막 것만, 정부 공개기한이 지난 것은 뺌."""
    last = {}
    for i, r in enumerate(rows):
        last[r.get("DSPSDTLS_SEQ") or i] = r
    out = []
    for r in last.values():
        until = digits(r.get("PUBLIC_DT"))
        if until and until < today:
            continue
        out.append([digits(r.get("DSPS_DCSNDT")), (r.get("DSPS_TYPECD_NM") or r.get("DSPSCN") or "").strip()[:60],
                    (r.get("VILTCN") or "").strip()[:160]])
    return sorted(out, reverse=True)[:MAX_PENALTY]


def build(rows):
    """rows = 화면에 나가는 대표자 변경 목록(build_site의 out_rows)."""
    today = dt.date.today().strftime("%Y%m%d")
    since = (dt.date.today() - dt.timedelta(days=DAYS)).strftime("%Y%m%d")
    con = ow.db()
    try:
        shops = {r["lcns_no"]: r for r in rows if r.get("lcns_no")}
        dong = {lc: dong_of(r.get("addr")) for lc, r in shops.items()}
        need = {d for d in dong.values() if d}
        region = {d: ow.region_of(d) for d in need}
        ready = ready_regions(con)
        n_open, open_at = _open_counts(con, today, ready)
        fill_done = digits(_meta(con, "fill_state").get("done"))
        stat = {d: [n_open.get(d, 0) if region[d] in ready else None, 0 if fill_done else None, 0, 0] for d in need}

        # 문 연 곳: 전국 명부를 다 받은 다음 날부터 처음 보인 가게. 허가 연도가 옛날이면 전에 빠졌던 가게라 안 셈
        opened_from = max(since, (dt.datetime.strptime(fill_done, "%Y%m%d") + dt.timedelta(days=1)).strftime("%Y%m%d")) if fill_done else ""
        if fill_done:
            f = "%s-%s-%s" % (opened_from[:4], opened_from[4:6], opened_from[6:])
            for lc, addr, seen, ind in con.execute(
                    "SELECT s.lcns_no, MAX(s.addr), h.t, MAX(s.induty) FROM (SELECT lcns_no, MIN(first_seen) t FROM owner_hist GROUP BY lcns_no HAVING t>=?) h "
                    "JOIN shop_hist s ON s.lcns_no=h.lcns_no GROUP BY s.lcns_no", (f,)):
                y = lc[:4]
                if not eats(ind):
                    continue
                if y == seen[:4] or (seen[5:7] == "01" and y == str(int(seen[:4]) - 1)):
                    d = dong_of(addr)
                    if d in stat:
                        stat[d][1] += 1
        old = past.have()
        closed_from = since if old else max(since, CLOSED_FROM)
        before, same, total, counted, gone = {}, 0, 0, set(), []
        for c in con.execute("SELECT lcns_no, closed_dt, bssh_nm, induty, addr, prms_dt FROM closures WHERE closed_dt<=?", (today,)):
            if digits(c["prms_dt"]):
                total += 1
                same += c["lcns_no"][:4] == c["prms_dt"][:4]
            d = dong_of(c["addr"])
            food = eats(c["induty"])
            if d and food:
                gone.append((c["lcns_no"], digits(c["prms_dt"]), c["closed_dt"], d))
            if c["closed_dt"] >= closed_from:
                if food and d in stat:
                    stat[d][2] += 1
                    counted.add(c["lcns_no"])
            p = past.pkey(c["addr"])
            if p and c["bssh_nm"]:
                before.setdefault(p, {})[c["lcns_no"]] = [c["bssh_nm"], digits(c["prms_dt"]), c["closed_dt"]]
        for lc, _, _, d, dg in past.recent(closed_from):
            if d <= today and dg in stat and lc not in counted:
                stat[dg][2] += 1
        place = {lc: past.pkey(r.get("addr")) for lc, r in shops.items()}
        for k, v in past.at_places({k for k in place.values() if k}).items():
            for lc, name, prms, d in v:
                if name and d <= today:
                    before.setdefault(k, {}).setdefault(lc, [name, prms, d])
        owner_from = max(since, OWNER_FROM)
        seen_change = set()
        for r in rows:
            lc = r.get("lcns_no")
            if eats(r.get("induty")) and lc in dong and dong[lc] and lc not in seen_change and not r.get("gone") and owner_from <= (r.get("chng_dt") or "") <= today:
                seen_change.add(lc)  # 한 가게는 한 번만
                stat[dong[lc]][3] += 1

        grades, pens = _raw(con, "C004", shops), _raw(con, "I2630", shops)
        out = {}
        for lc, r in shops.items():
            o = {"d": dong[lc]}
            # 지금 가게가 허가받은 해보다 늦게 문 닫은 곳은 같은 주소를 함께 쓰던 가게라 '전에 있던 가게'가 아님
            h = [c for k, c in before.get(place[lc], {}).items() if k != lc and c[2][:4] <= lc[:4]]
            if h:
                o["h"] = sorted(h, key=lambda c: c[2], reverse=True)[:MAX_PAST]
            g = _grade(grades[lc], today) if lc in grades else None
            if g:
                o["g"] = g
            p = _penalties(pens[lc], today) if lc in pens else []
            if p:
                o["p"] = p
            out[lc] = o
        return {
            "dong": stat, "shop": out, "life": past.life({d: living.dkey(d) for d in need}, living.dkey, gone, today),
            "from": {"open": opened_from, "closed": closed_from, "owner": owner_from}, "since": since,
            # 칸마다 적는 기준일
            "past": {2: past.STEPS[1], 1: past.STEPS[0]}.get(old, CLOSED_FROM),
            "at": {"made": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "open": open_at,
                   "g": (_meta(con, "extra_C004").get("at") or "")[:16], "p": (_meta(con, "extra_I2630").get("at") or "")[:16]},
            # 처음 전체를 다 받은 자료만 '없어요'라고 말할 수 있음
            "ready": {"g": bool(_meta(con, "extra_C004").get("full")), "p": bool(_meta(con, "extra_I2630").get("full"))},
            # 인허가번호 앞 4자리가 허가 연도인지 폐업 자료(허가일자가 있음)로 견줘 봄
            "year_ok": round(same / total, 3) if total else None,
        }
    finally:
        con.close()
