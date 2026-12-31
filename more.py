# -*- coding: utf-8 -*-
"""
상권분석 창의 견주는 자료. 이미 받아 둔 기록만 쓰고 정부 요청은 늘지 않음.
 - gu: 구·군 전체의 나이대별 인구(living.py의 ppl 표) → 우리 동과 견줌
 - rents: 같은 시·도 다른 조사 상권의 임대료(rent.py의 rent 표)
 - pen: 시·도마다 최근 1년 음식점이 받은 행정처분 내용(I2630 원본)
"""
import datetime as dt
import json
import re

import living
import owner_watch as ow
import past
import rent

# 처분 글에서 찾는 말. 한 처분에 여러 내용이 있으면 각각 한 번씩 셈
WHY = (("건강진단 안 받음", re.compile("건강진단")), ("위생교육 안 받음", re.compile("위생\\s*교육")),
       ("소비기한 지난 재료", re.compile("소비\\s*기한|유통\\s*기한")), ("음식에서 이물 나옴", re.compile("이물")),
       ("청소년에게 술 판매", re.compile("청소년")), ("영업장 넓이 변경 신고 안 함", re.compile("면적|무단\\s*확장|영업장\\s*외|영업장\\s*확장")),
       ("조리장 청결·위생 취급", re.compile("청결|위생적|취급\\s*기준|위생\\s*상태")))
DAYS = 365
MIN_N = 10  # 이보다 적으면 치우칠 수 있어 안 보임


def up(dong):
    """'대구광역시 달서구 상인동' → '대구광역시 달서구'."""
    return " ".join(dong.split()[:-1])


def people(dongs):
    con = living.db()
    try:
        by = {}
        for k, a in con.execute("SELECT k, ages FROM ppl"):
            t = by.setdefault(up(k), [0] * 6)
            for i, x in enumerate(json.loads(a)):
                t[i] += x
        left = {r[0] for r in con.execute("SELECT DISTINCT sgg FROM ppl")}
    finally:
        con.close()
    want = {up(d): up(living.dkey(d)) for d in dongs if len(d.split()) > 2}
    return {g: by[k] for g, k in want.items() if sum(by.get(k, [0]))} if left else {}


def penalties(rows, today):
    """raw_log의 I2630 줄 → {시·도: [처분 수, [[내용, 수]…]]}. 같은 처분이 정정돼 다시 온 줄은 마지막 것만."""
    since, last = (dt.datetime.strptime(today, "%Y%m%d") - dt.timedelta(days=DAYS)).strftime("%Y%m%d"), {}
    for r in rows:
        last[r.get("DSPSDTLS_SEQ") or id(r)] = r
    n = {}
    for r in last.values():
        day, until = (re.sub(r"\D", "", str(r.get(k) or ""))[:8] for k in ("DSPS_DCSNDT", "PUBLIC_DT"))
        g = ow.region_of(r.get("ADDR") or "")
        if not g or not since <= day <= today or (until and until < today) or (r.get("INDUTY_CD_NM") or "").strip() not in past.KINDS:
            continue
        c = n.setdefault(g, [0, {}])
        c[0] += 1
        for name, w in WHY:
            if w.search(r.get("VILTCN") or ""):
                c[1][name] = c[1].get(name, 0) + 1
    return {g: [a, sorted(([k, v] for k, v in c.items()), key=lambda x: -x[1])] for g, (a, c) in n.items() if a >= MIN_N}


def build(ar, rows):
    """area.build가 만든 자료(ar)에 gu·rents·pen을 붙임. 하나가 안 되어도 나머지는 그대로."""
    today, out = dt.date.today().strftime("%Y%m%d"), []

    def pens():
        con = ow.db()
        try:
            return penalties([json.loads(r[0]) for r in con.execute("SELECT raw FROM raw_log WHERE src='I2630' ORDER BY first_seen")], today)
        finally:
            con.close()
    for k, f in (("gu", lambda: people(ar.get("dong") or {})), ("rents", lambda: rent.others({r.get("region") or "" for r in rows})),
                 ("pen", pens if (ar.get("ready") or {}).get("p") else dict)):
        try:
            ar[k] = f()
            out.append("%s %d" % (k, len(ar[k])))
        except Exception as ex:
            print("::warning::견주는 자료 %s를 만들지 못함: %s %s" % (k, type(ex).__name__, ex))
    return "견주는 자료: " + ", ".join(out)
