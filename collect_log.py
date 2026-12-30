# -*- coding: utf-8 -*-
"""
수집 이력: 무엇을 언제 몇 건 받았는지 한 줄씩 남겨 관리자 페이지 '수집 이력' 메뉴에 보여 줌.

  기록  : 조회(build_site.py)와 원본 보관(archive.py)이 add()로 state/watch.db의 collect_log 표에 남김
  보내기: python collect_log.py → 아직 안 보낸 줄과 쌓인 양을 접속 기록 서버(worker)로 보냄.
          못 보낸 줄은 표에 남아 있다가 다음 회차에 다시 감
"""
import datetime as dt
import json
import os
import re
import sqlite3
import urllib.parse
import urllib.request

import run_log  # noqa: F401  (작업 이력에 남김)

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.environ.get("DATA_DIR") or os.path.join(HERE, "state")
DB_PATH = os.path.join(STATE, "watch.db")
BACKFILL = os.path.join(HERE, "collect_backfill.json")  # 이 기능이 생기기 전(12/18~) 회차. 실행 기록에서 옮김
CHUNK = 500
SPEED_MIN = 20  # 이보다 적은 묶음은 한 곳당 시간이 들쭉날쭉해 비교에 쓰지 않음(ljh.html과 같은 값)
# 걸린 시간을 자동으로 재기 전 묶음(실행 기록에서 옮김): 끝난 시각, 가게 수, 시작 시각, 응답 없던 횟수
SPEED_PAST = [
    ("2026-12-22 23:01:40", 253, "2026-12-22 19:30:20", 0),
    ("2026-12-23 13:13:26", 156, "2026-12-23 12:52:51", 0),
    ("2026-12-23 19:34:52", 342, "2026-12-23 18:51:18", 0),
    ("2026-12-24 00:46:31", 4, "2026-12-24 00:46:00", 0),
    ("2026-12-24 13:21:11", 191, "2026-12-24 12:50:08", 1),
]


def stamp():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def table(con):
    con.execute("CREATE TABLE IF NOT EXISTS collect_log(at TEXT, src TEXT, got INTEGER, new INTEGER, "
                "ok INTEGER, note TEXT, sent INTEGER DEFAULT 0, PRIMARY KEY(at, src)) WITHOUT ROWID")


def add(rows):
    """rows: [(시각, 자료, 받은 건수, 새로 쌓인 건수, 성공 1/0, 설명)]. 건수를 모르면 None."""
    con = sqlite3.connect(DB_PATH, timeout=30)
    try:
        table(con)
        con.executemany("INSERT OR REPLACE INTO collect_log(at,src,got,new,ok,note) VALUES(?,?,?,?,?,?)", rows)
        con.commit()
    finally:
        con.close()


def backfill(con):
    if con.execute("SELECT 1 FROM meta WHERE k='collect_backfill'").fetchone() or not os.path.exists(BACKFILL):
        return
    with open(BACKFILL, encoding="utf-8") as f:
        con.executemany("INSERT OR IGNORE INTO collect_log(at,src,got,new,ok,note) VALUES(?,?,?,?,?,?)", json.load(f))
    con.execute("INSERT OR REPLACE INTO meta VALUES('collect_backfill', ?)", (stamp(),))
    con.commit()


def speed_past(con):
    if con.execute("SELECT 1 FROM meta WHERE k='speed_past'").fetchone():
        return
    con.executemany("INSERT OR IGNORE INTO collect_log(at,src,got,new,ok,note) VALUES(?,'speed',?,NULL,1,?)",
                    [(end, n, json.dumps({"from": beg, "fail": fail})) for end, n, beg, fail in SPEED_PAST])
    con.execute("INSERT OR REPLACE INTO meta VALUES('speed_past', ?)", (stamp(),))
    con.commit()


def span(sec):
    m = round(sec / 60)
    return "%d초" % sec if sec < 60 else "%d분" % m if m < 60 else "%d시간 %d분" % divmod(m, 60)


def when(at):
    """'12/24 낮'처럼. ljh.html의 when과 같은 구분."""
    h = int(at[11:13])
    part = "새벽" if h < 6 else "오전" if h < 11 else "낮" if h < 17 else "저녁" if h < 21 else "밤"
    return "%d/%d %s" % (int(at[5:7]), int(at[8:10]), part)


def speed_text(rows):
    """이번에 이름 확인이 끝난 묶음을 앞 묶음들과 비교한 보고 글. 끝난 묶음이 없거나 가게가 적으면 빈 글."""
    cur = next((r for r in rows if r[1] == "speed" and r[2] >= SPEED_MIN), None)
    if not cur:
        return ""
    con = sqlite3.connect(DB_PATH, timeout=30)
    try:
        table(con)
        speed_past(con)
        old = con.execute("SELECT at, got, note FROM collect_log WHERE src='speed' AND at<? AND got>=? ORDER BY at DESC LIMIT 3",
                          (cur[0], SPEED_MIN)).fetchall()
    finally:
        con.close()
    lines, pers = [], []
    for end, n, note in [(cur[0], cur[2], cur[5])] + old:
        beg = json.loads(note)["from"]
        sec = (dt.datetime.fromisoformat(end) - dt.datetime.fromisoformat(beg)).total_seconds()
        pers.append(round(sec / n, 1))
        lines.append("%s: %s · %d곳 · 한 곳당 %.1f초" % (when(beg), span(sec), n, pers[-1]))
    text = "새 사장 이름 확인 비교 보고\n\n▶ 이번 %s\n   (%s ~ %s)" % (lines[0], json.loads(cur[5])["from"][11:16], cur[0][11:16])
    if old:
        gap = round(pers[0] - pers[1], 1)
        text += "\n→ 바로 앞보다 한 곳당 %s\n\n이전 기록\n%s" % (
            "%.1f초 %s" % (abs(gap), "느려짐" if gap > 0 else "빨라짐") if gap else "속도 같음", "\n".join("· " + x for x in lines[1:]))
    return text


def totals(con):
    """지금까지 쌓인 양."""
    meta = dict(con.execute("SELECT k, v FROM meta").fetchall())
    one = lambda sql: con.execute(sql).fetchone()[0]
    fill = json.loads(meta.get("fill_state") or "{}")
    return {
        "at": stamp(),
        "events": one("SELECT COUNT(*) FROM events"),
        "named": one("SELECT COUNT(*) FROM events WHERE COALESCE(owner_now,'')<>''"),
        "owners": one("SELECT COUNT(*) FROM owners"),
        "closed": one("SELECT COUNT(*) FROM closures"),
        "raw": {s: n for s, n in con.execute("SELECT src, COUNT(*) FROM raw_log GROUP BY src")},
        "fill": {"i": fill.get("i", 0), "page": fill.get("page"), "pages": fill.get("pages"), "done": fill.get("done")},
        "speed": json.loads(meta.get("speed_open") or "null"),  # 지금 이름을 확인하는 중인 묶음
        "raw_done": meta.get("raw_done"),
        "backup_at": meta.get("backup_at"),
        "mb": round(sum(os.path.getsize(os.path.join(STATE, f)) for f in os.listdir(STATE)
                        if os.path.isfile(os.path.join(STATE, f))) / 1024 / 1024, 1),
    }


def server_url():
    """'접속 기록 주소 넣기' 단계가 적어 둔 서버 주소."""
    try:
        with open(os.path.join(HERE, "site", "log-config.js"), encoding="utf-8") as f:
            m = re.search(r'LOG_URL="(https?://[^"]+)"', f.read())
        return m.group(1) if m else ""
    except OSError:
        return ""


def post(url, password, body):
    req = urllib.request.Request(url + "/admin/collect", data=json.dumps(body, ensure_ascii=False).encode("utf-8"), headers={
        "Content-Type": "application/json", "User-Agent": "jeombbang-update",
        "Authorization": "Bearer " + urllib.parse.quote(password, safe="")})
    with urllib.request.urlopen(req, timeout=20) as r:
        if not json.loads(r.read()).get("ok"):
            raise RuntimeError("서버가 받지 않음")


def send(url, password):
    con = sqlite3.connect(DB_PATH, timeout=30)
    try:
        table(con)
        backfill(con)
        speed_past(con)
        rows = con.execute("SELECT at, src, got, new, ok, note FROM collect_log WHERE sent=0 ORDER BY at").fetchall()
        total = totals(con)
        for i in range(0, max(1, len(rows)), CHUNK):  # 새 줄이 없어도 쌓인 양은 보냄
            part = rows[i:i + CHUNK]
            post(url, password, {"rows": part, "sum": total})
            con.executemany("UPDATE collect_log SET sent=1 WHERE at=? AND src=?", [(r[0], r[1]) for r in part])
            con.commit()
        print("수집 이력 %d줄 보냄" % len(rows))
    finally:
        con.close()


if __name__ == "__main__":
    u, p = server_url(), os.environ.get("ADMIN_PASSWORD", "")
    if u and p:
        send(u, p)
    else:
        print("기록 서버 주소나 ADMIN_PASSWORD가 없어 수집 이력은 보내지 않음")
