# -*- coding: utf-8 -*-
"""
GitHub Actions용: 조회 → 명부 → 결과를 비밀번호로 암호화해 site/data.enc.json 으로 저장.
환경변수: FSK_API_KEY(식품안전나라 인증키), APP_PASSWORD(화면 비밀번호),
          REGIONS(명부 지역, 쉼표로. 기본 '대구'), DATA_DIR(기록 저장 폴더)
"""
import base64
import datetime as dt
import gzip
import json
import os
import sys
import time

os.environ.setdefault("DATA_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "state"))
import area  # noqa: E402
import collect_log  # noqa: E402
import deals  # noqa: E402
import land  # noqa: E402
import living  # noqa: E402
import more  # noqa: E402
import near  # noqa: E402
import net_check  # noqa: E402
import rent  # noqa: E402
import opened  # noqa: E402
import owner_watch as ow  # noqa: E402
import past  # noqa: E402
import run_log  # noqa: E402
from cryptography.hazmat.primitives import hashes  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC  # noqa: E402

ITER = 200000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site", "data.enc.json")
OUT_CLOSED = os.path.join(os.path.dirname(OUT), "closed.enc.json")  # 폐업한 가게(화면에서 켤 때만 받음)
OUT_AREA = os.path.join(os.path.dirname(OUT), "area.enc.json")  # 상권분석 창(누를 때만 받음)
NEAR_N = 64  # 주변 가게는 near-00~63.enc.json으로 나눔(인허가번호 끝 6자리를 64로 나눈 나머지, 누른 가게가 든 것만 받음)


def encrypt(obj, password, gz=False):
    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(password.encode("utf-8"))
    raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    ct = AESGCM(key).encrypt(iv, gzip.compress(raw) if gz else raw, None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "iter": ITER, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


GB = 1024 ** 3
GONE_RUNS = 4  # 정부 전체 목록(약 1시간마다, 밤 2시간마다)에서 이만큼 연속 안 보이면 '취소 의심'
REPEAT_HOURS = 1  # 같은 내용이 계속되면 1시간마다 다시 알림


def dir_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def collect_alerts(log):
    """텔레그램으로 알릴 점: 오류·차단·명부 상태·기록 용량(1GB 넘을 때마다). 같은 내용이 계속되면 1시간마다."""
    path = os.path.join(ow.DATA_DIR, "alerts.json")
    try:
        with open(path, encoding="utf-8") as f:
            sent = json.load(f)
    except Exception:
        sent = {}
    now = dt.datetime.now()
    found = []
    if ow.STATE.get("last_error"):
        found.append(("err", "갱신 중 오류: %s" % plain(ow.STATE["last_error"])[:300]))
    for m in log:
        le = ow.STATE.get("last_error") or ""
        if m and ("오류" in m or "멈춤" in m or "실패" in m) and not (le and le in m):
            found.append(("log", m[:200]))
    if ow.STATE.get("cap_warn"):
        found.append(("cap", ow.STATE["cap_warn"]))
    until = ow.blocked_until()
    if until:
        found.append(("block", "식품안전나라 이용 제한 중(%s까지). 그때까지 이름 확인과 명부 받기를 쉬어요." % until))
    # 전국 명부를 다 받았을 때 한 번
    con = ow.db()
    st = con.execute("SELECT v FROM meta WHERE k='fill_state'").fetchone()
    con.close()
    if st:
        fs = json.loads(st["v"])
        if fs.get("done") and not sent.get("fill_done"):
            found.append(("fill_done", "전국 명부 다 받았어요: %s곳. 이제 전국 기존 대표자가 채워져요." % format(fs.get("saved", 0), ",")))
    # 기록 용량: 1GB, 2GB… 넘을 때마다 한 번
    size = dir_size(ow.DATA_DIR)
    gb = size // GB
    print("기록 용량: %.1f MB" % (size / 1024 / 1024))
    if gb > int(sent.get("gb", 0)):
        found.append(("gb", "기록 저장 용량이 %dGB를 넘었어요(지금 %.1fGB). GitHub 임시 저장 공간은 10GB까지예요." % (gb, size / GB)))
        sent["gb"] = gb
    out = []
    for key, text in found:
        if key == "fill_done":
            sent["fill_done"] = now.strftime("%Y-%m-%d %H:%M")
            out.append(text)
            continue
        if key == "gb":
            out.append(text)
            continue
        last = sent.get("t_" + text)
        if last and now - dt.datetime.strptime(last, "%Y-%m-%d %H:%M") < dt.timedelta(hours=REPEAT_HOURS):
            continue
        sent["t_" + text] = now.strftime("%Y-%m-%d %H:%M")
        out.append(text)
    # 오래된 기록 정리
    cut = (now - dt.timedelta(days=2)).strftime("%Y-%m-%d %H:%M")
    sent = {k: v for k, v in sent.items() if not k.startswith("t_") or v >= cut}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(sent, f, ensure_ascii=False)
    return out


def md(t):
    return "%d/%d" % (t.month, t.day) if t else ""


def recheck_end(r):
    """다시 확인이 끝날 때(예상). 처음 확인 20시간 뒤, 그 1일 뒤, 그 2일 뒤까지 3번이고 변경일이 7일 지나면 그만 봄(owner_watch.py run_poll)."""
    p = lambda v: dt.datetime.strptime(v, "%Y-%m-%d %H:%M:%S") if v else dt.datetime.now()
    n = r.get("recheck_n") or 0
    end = p(r.get("checked_at")) + dt.timedelta(hours=92) if n == 0 else (
        p(r.get("rechecked_at")) + dt.timedelta(hours=72 if n == 1 else 48))
    return min(end, dt.datetime.strptime(r["chng_dt"], "%Y%m%d") + dt.timedelta(days=7, hours=23))


DAY_GAP_MIN = 35  # 낮에 자료를 받는 회차 사이(12/23 실측 34~35분)
# 새 가게 이름을 먼저 확인하느라 자료 받기를 쉬는 때(몰리는 시간과 그 뒤 이름 확인까지)
NAMES_FIRST = (("00:20", "01:10"), ("12:00", "13:50"), ("18:10", "19:50"))


def runs_after(now):
    """앞으로 자료를 받을 회차의 시각들(어림). 낮은 35분마다, 저녁 8시~새벽 6시는 짝수 시."""
    t = now
    while True:
        if t.hour >= 20 or t.hour < 6:
            t = t.replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=2 - t.hour % 2)
        else:
            t += dt.timedelta(minutes=DAY_GAP_MIN)
        if not any(a <= t.strftime("%H:%M") < b for a, b in NAMES_FIRST):
            yield t


def end_at(left, per_run, now):
    """남은 양을 회차마다 per_run(시각)만큼 받으면 언제 끝날지. 하루 반 안이면 시까지, 더 멀면 날짜만. 두 달 넘게 걸리면 안 적음."""
    t = now
    for t in runs_after(now):
        if left <= 0 or t > now + dt.timedelta(days=60):
            break
        left -= per_run(t)
        if left <= 0:
            break
    if left > 0:
        return ""
    if t - now > dt.timedelta(hours=36):
        return md(t)
    t += dt.timedelta(minutes=59)  # 이르게 적지 않게 올림
    return "%s %d시" % (md(t), t.hour)


def area_progress(now):
    """상권분석 자료 중 아직 받는 중인 것. c는 막대 옆에 적는 '받은 수 / 전체 수'."""
    out = []
    try:
        c = lambda p, u: "%s / %s%s" % (format(p["got"], ","), format(p["total"], ","), u)
        con = ow.db()
        try:
            fill, st = area._meta(con, "fill_state"), area._meta(con, "addr_state")
            left = con.execute("SELECT (SELECT COUNT(*) FROM owners) - (SELECT COUNT(DISTINCT lcns_no) FROM shop_hist)").fetchone()[0] if st and not st.get("done") else 0
        finally:
            con.close()
        if fill.get("done") and st and not st.get("done"):
            plan, at = [c for c, _ in ow.addr_plan(fill)], ow.addr_at(st)
            todo = [c for c in plan if not at.get(c, {}).get("done")]
            got = st.get("saved", 0)
            total = got + max(0, left)  # 주소를 아직 모르는 가게 수를 더한 어림값
            w = at.get(todo[0], {}) if todo else {}
            per = lambda t: ow.ADDR_PAGES_PER_RUN * 1000
            here = end_at((w["pages"] - w["page"] + 1) * 1000, per, now) if w.get("pages") else ""
            d = "%d개 지역 중 %d개 끝남%s. 끝난 지역부터 가게 수가 나와요." % (len(plan), len(plan) - len(todo), ", 지금 %s 받는 중%s" % (
                near.SIDO_NAME[todo[0][:2]], "(%d%%%s)" % (int((w["page"] - 1) / w["pages"] * 100), here and ", %s쯤 끝" % here) if w.get("pages") else "") if todo else "")
            out.append({"t": "상권분석: 동네별 영업 중 가게 수", "pct": min(99, int(got / max(1, total) * 100)), "c": "%s / 약 %s곳" % (format(got, ","), format(round(total, -4), ",")), "eta": end_at(total - got, per, now),
                        "d": d})
        p = near.progress()
        if p:
            pct, eta = int(p["got"] / p["total"] * 100), end_at(p["total"] - p["got"], lambda t: 60000, now)  # 12/24 실측 한 회차 66,775곳
            out.append({"t": "상권분석: " + ("주변 가게 길 이름" if p.get("road") else "주변 가게 위치"), "pct": min(99, pct), "c": c(p, "곳"), "eta": eta,
                        "d": "%d개 지역 중 %d개 끝남%s. 끝난 지역부터 %s 나와요." % (p["n"], p["done"], ", 지금 %s 받는 중" % p["now"] if p["now"] else "", "길별 음식점 수가" if p.get("road") else "주변 가게 그림이")})
        p = opened.progress()
        if p:
            out.append({"t": "상권분석: 새로 연 가게", "pct": min(99, int(p["got"] / p["total"] * 100)), "c": c(p, "곳"), "eta": end_at(p["total"] - p["got"], lambda t: opened.CALLS_RUN * opened.ROWS, now),
                        "d": "올해 허가받은 음식점을 받아 주변 가게 그림에 더해요."})
        p = past.progress()
        if p:
            # 밤에는 시간 제한에 걸려 한 회차 약 14쪽(12/24 실측)
            pct, eta = int(p["got"] / p["total"] * 100), end_at(p["total"] - p["got"], lambda t: past.PAGES_DAY * 1000 if 6 <= t.hour < 19 else 13000, now)
            out.append({"t": "상권분석: 옛 폐업 기록", "pct": min(99, pct), "c": c(p, "건"), "eta": eta,
                        "d": "%s년 %d월부터의 기록이에요. %s" % (p["from"][:4], int(p["from"][4:6]),
                             "최근 3개월 문 닫은 곳을 셀 때 써요." if p["from"] == past.STEPS[0] else "이 자리에 전에 있던 가게와 동네 가게가 버틴 기간을 보여 줄 때 써요.")})
        for what, got, total, unit in living.progress():
            out.append({"t": "상권분석: " + what, "pct": min(99, int(got / total * 100)), "c": "%s / %s%s" % (format(got, ","), format(total, ","), unit),
                        "eta": end_at(total - got, lambda t: living.PER_RUN[what], now), "d": "'동네에 사는 사람' 칸에 써요. 받은 동네부터 나와요."})
    except Exception as ex:
        print("::warning::진행 상황을 읽지 못함: %s %s" % (type(ex).__name__, ex))
    return out


def near_fresh():
    """주변 가게에 새로 연 가게까지 들어갔는지. 소식 글의 자료 설명을 바꾸는 데 씀."""
    try:
        con = near.db()
        try:
            n = con.execute("SELECT COUNT(*) FROM fresh WHERE g IS NOT NULL").fetchone()[0]
        finally:
            con.close()
        return bool(n and opened.ready())
    except Exception as ex:
        print("::warning::새 가게 자료 상태를 읽지 못함: %s" % type(ex).__name__)
        return False


NAME_SEC = 9.0  # 새 가게 한 곳 이름을 확인하는 데 걸리는 시간(초). 잰 기록이 없을 때만 씀(12/23~24 실측 7.6~9.8초)


def names_state():
    """새 사장 이름 확인이 어디까지 됐는지(표 위 진행 막대). 남은 수와 끝날 때(예상). 확인할 가게가 없으면 None.
    몇 곳 확인했는지는 화면이 표 자료로 직접 셈."""
    try:
        con = ow.db()
        try:
            r = con.execute("SELECT v FROM meta WHERE k='speed_open'").fetchone()
            past = con.execute("SELECT at, got, note FROM collect_log WHERE src='speed' ORDER BY at DESC LIMIT 5").fetchall()
        finally:
            con.close()
        t = lambda v: dt.datetime.strptime(v, "%Y-%m-%d %H:%M:%S")
        now = dt.datetime.now()
        b = json.loads(r["v"]) if r else None
        if b and b.get("left"):
            big = next((x for x in past if x["got"] >= collect_log.SPEED_MIN), None)
            sec = (t(big["at"]) - t(json.loads(big["note"])["from"])).total_seconds() / big["got"] if big else NAME_SEC
            if b["done"] >= collect_log.SPEED_MIN:  # 이번 묶음의 빠르기를 알면 그걸로
                sec = (now - t(b["from"])).total_seconds() / b["done"]
            stop = ow.blocked_until()
            return {"from": b["from"], "at": int(now.timestamp()), "left": b["left"],
                    "end": None if stop else int(now.timestamp() + b["left"] * sec), "stop": stop and stop[:16],
                    "order": [n for c in ow.COLLECT_ORDER for n, v in ow.SIDO_CODE.items() if v == c]}
    except Exception as ex:
        print("::warning::이름 확인 진행 상황을 읽지 못함: %s %s" % (type(ex).__name__, ex))
    return None


def progress_items(rows):
    """화면 '지금 진행 중' 칸: 진행 중인 일만 담고, 끝나면 빠져서 칸이 저절로 사라짐."""
    now = dt.datetime.now()
    out = area_progress(now)  # 동네별 영업 중 가게 수가 맨 위(사용자 결정)
    con = ow.db()
    st = con.execute("SELECT v FROM meta WHERE k='fill_state'").fetchone()
    con.close()
    fs = json.loads(st["v"]) if st else {}
    if fs and not fs.get("done"):
        n = len(dict.fromkeys(ow.SIDO_CODE.values()))
        pages = fs.get("pages") or 0
        pct = min(0.99, (fs.get("i", 0) + ((fs.get("page", 1) - 1) / pages if pages else 0)) / n)
        eta = None
        try:
            t0 = dt.datetime.strptime(fs.get("started", ""), "%Y-%m-%d %H:%M:%S")
            if pct > 0.02:
                eta = t0 + (now - t0) / pct
        except ValueError:
            pass
        out.append({"t": "전국 가게 대표자명 수집 중", "pct": round(pct * 100),
                    "d": "%s곳 수집 (%d/%d 지역). 다 모으면 다른 지역도 기존 대표자가 채워져요." % (
                        format(fs.get("saved", 0), ","), min(fs.get("i", 0) + 1, n), n),
                    "eta": md(eta)})
    # 변경 대표자 다시 확인(옛 사장 이름이 남았을 수 있는 건)
    left, last = 0, None
    for r in rows:
        if r.get("rck"):
            left += 1
            end = recheck_end(r)
            last = max(last, end) if last else end
    if left:
        out.append({"t": "변경 대표자 다시 확인 중", "n": left,
                    "d": "%s곳은 사이트에 새 이름이 늦게 반영됐을 수 있어 며칠 동안 다시 봐요. 이 가게들은 이름 밑에 '○/○까지 이름 확인'이 붙어 있어요." % format(left, ","),
                    "eta": md(last)})
    return out


def plain(msg):
    """영어 오류 글을 알아보기 쉬운 말로."""
    if any(w in msg for w in ("timed out", "urlopen error", "Connection reset", "Remote end closed")):
        return "정부 서버(식품안전나라)가 응답하지 않았어요. 사이트는 마지막 자료 그대로이고, 다음 갱신 때 저절로 다시 시도해요. (%s)" % msg[:80]
    return msg


def take_unsent(rows, last, quick):
    """아직 알리지 않은 새 가게. '화면만 반영'(quick) 회차가 먼저 받은 건은 이름을 확인하는 다음 회차에 알림."""
    if not last:
        return []
    con = ow.db()
    r = con.execute("SELECT v FROM meta WHERE k='notified_upto'").fetchone()
    seen = [x.get("detected_at") or "" for x in rows]
    upto = r["v"] if r else max([d for d in seen if d < last] or [""])
    con.execute("INSERT OR REPLACE INTO meta VALUES('notified_upto', ?)", (upto if quick else last,))
    con.commit()
    con.close()
    return [] if quick else [x for x in rows if x.get("is_new") and upto < (x.get("detected_at") or "") <= last]


def next_mode():
    """다음 회차를 언제 부를지(wait_next.py): names=바로 이어서 이름 확인, slow=천천히 이어서, retry=잠시 뒤, ''=평소."""
    st = ow.STATE
    if not st.get("names_left") or ow.blocked_until():
        return ""
    if not st.get("names_done"):
        return "retry"  # 사이트가 답을 안 해 한 곳도 못 확인함
    return "slow" if ow.slow_mode() else "names"


def main():
    password = os.environ.get("APP_PASSWORD", "")
    if not password or not os.environ.get("FSK_API_KEY"):
        sys.exit("FSK_API_KEY, APP_PASSWORD 시크릿이 필요합니다.")
    cfg = ow.load_config()
    cfg["regions"] = [r.strip() for r in os.environ.get("REGIONS", "대구").split(",") if r.strip()]
    cfg["roster_regions"] = cfg["regions"]
    cfg["site_delay_sec"] = 2.0
    # 화면만 빨리 바꿀 때: 명부·다시 확인 없이 정부 목록만 받아 바로 올림. 이름을 안 물어본 새 가게가 있으면 20곳까지는 확인
    cfg["site_lookup"] = True
    ow.STATE["fresh_only"] = os.environ.get("QUICK") == "1"
    ow.save_config(cfg)  # run_* 함수들이 설정 파일을 다시 읽으므로 저장
    log = []
    # 정부 서버에 접속이 안 되는 회차(net_check.py): 조회를 건너뛰고 지난 기록으로 화면만 올림
    quick, no_gov = os.environ.get("QUICK") == "1", os.environ.get("NO_GOV") == "1"
    if no_gov:
        os.environ["SKIP_ROSTER"] = "1"
        if not quick:
            ow.STATE["last_error"] = "컴퓨터를 바꿔 가며 %d번 해 봐도 접속이 안 됨: timed out" % (net_check.MAX_TRY + 1)
            ow.collected(ow.SERVICE, ok=0, note="정부 서버 접속이 안 됨, 다음 회차에 다시")
    if os.environ.get("SKIP_ROSTER") != "1" and os.environ.get("QUICK") != "1" and ow.load_config().get("edition") != "simple":
        log.append(ow.run_roster_safe())
    if no_gov:
        run_log.step("정부 자료 받기", "정부 서버 접속이 안 돼 건너뜀")
    else:
        log.append(ow.run_poll_safe())
        run_log.step("폐업 목록 받기")
        log.append(ow.closures_once(ow.load_config()))
        later = "화면만 반영하는 회차라 건너뜀" if quick else ("새 가게 이름이 먼저라 다음 회차로 미룸" if ow.STATE.get("burst") else "새 자료가 들어오는 시간이라 다음 회차로 미룸") if ow.busy_now() else ""
        run_log.step("행정처분·위생등급 받기", later)
        if not later:
            log.extend(m for m in ow.extra_once(ow.load_config()) if "실패" in m)  # 평소 진행은 실행 기록에만 남음
    if quick or ow.busy_now():
        run_log.step("상권분석 자료 받기", "화면만 반영하는 회차라 건너뜀" if quick else ("새 가게 이름이 먼저라 다음 회차로 미룸" if ow.STATE.get("burst") else "새 자료가 들어오는 시간이라 다음 회차로 미룸"))
    else:
        run_log.step("주변 가게 자료 받기")
        m = near.fetch()  # 식품안전나라와 다른 서버라 접속이 안 되는 회차에도 받음
        if "실패" in m or "멈춤" in m:
            print("::warning::" + m)  # 다음 회차에 이어 받으므로 텔레그램 알림은 안 보냄
        run_log.step("새로 연 가게 자료 받기")
        opened.fetch()
        run_log.step("상가 매매가 받기")
        deals.fetch()
        run_log.step("상가 임대료 받기")
        rent.fetch()
        run_log.step("땅값 받기")
        land.fetch()
        if not no_gov:
            run_log.step("옛 폐업 기록 받기")
            past.fetch(ow.load_config())
        try:
            past.fill_dong()
        except Exception as ex:
            print("::warning::옛 폐업 기록의 동을 채우지 못함: %s %s" % (type(ex).__name__, ex))
        run_log.step("동네 인구·아파트·학교 받기")
        try:
            living.fetch([r.get("addr") for r in ow.query_events({})])
        except Exception as ex:
            print("::warning::동네 인구·아파트·학교를 받지 못함: %s" % type(ex).__name__)
    # 간편판: 기존 대표자 이름 확보용 전국 명부를 뒤에서 조금씩 채움(화면 목록엔 안 나옴)
    if os.environ.get("QUICK") != "1" and os.environ.get("SKIP_ROSTER") != "1" and ow.load_config().get("edition") == "simple":
        run_log.step("전국 명부 이름 채우기")
        m = ow.run_fill_safe()
        if m:
            log.append(m)
    run_log.step("표로 정리하고 암호화하기")
    try:
        collect_log.add(ow.COLLECTED)
    except Exception as ex:  # 이력을 못 남겨도 갱신은 그대로
        print("::warning::수집 이력을 남기지 못함: %s" % ex)
    if ow.STATE.get("last_error"):
        log.append("오류: " + ow.STATE["last_error"])
    # 확인한 시각을 모두 남겨 둠(새 건이 0건인 회차도 화면 목록에 보이게)
    runs_path = os.path.join(ow.DATA_DIR, "runs.json")
    try:
        with open(runs_path, encoding="utf-8") as f:
            runs = json.load(f)
    except Exception:
        runs = []
    if ow.STATE.get("last_poll"):
        t = ow.STATE["last_poll"][:16]
        if t not in runs:
            runs.append(t)
    runs = sorted(r for r in runs if r >= "2026-12-20")[-200:]  # 12/20부터 기록
    with open(runs_path, "w", encoding="utf-8") as f:
        json.dump(runs, f)
    rows = ow.query_events({})
    keep = ["lcns_no", "chng_dt", "bssh_nm", "induty", "addr", "owner_prev", "owner_now", "status",
            "instt", "name_before", "detected_at", "is_new", "region", "check_tries", "source", "closed_dt"]
    old_d = (dt.date.today() - dt.timedelta(days=7)).strftime("%Y%m%d")
    out_rows = []
    for r in rows:
        o = {k: r.get(k) for k in keep}
        if r.get("owner_now"):  # 이름을 확인한 시각. 이 칸이 생기기 전 건은 확인을 마친 회차 시각
            o["named_at"] = r.get("named_at") or r.get("checked_at")
        # 다시 확인을 다 해도 기존=변경 이름이 같음 → 가린 이름이 같아 구분이 안 되는 경우(가족 승계 등)
        if (r.get("owner_prev") and ow.norm_owner(r["owner_prev"]) == ow.norm_owner(r.get("owner_now"))
                and r.get("checked_at") and ((r.get("recheck_n") or 0) >= ow.RECHECK_MAX or (r.get("chng_dt") or "") < old_d)):
            o["same"] = 1
        # 아직 다시 확인이 남은 의심 건(옛 사장 이름이 남았을 수 있음)
        # 기존=지금 이름인 건은 처음 몇 회차 동안 checked_at이 비어 있으므로(poll_once가 곧 다시 봄) 그때도 표시함. 예정 건은 '예정' 이름표가 따로 있음
        n = r.get("recheck_n") or 0
        no_prev = not r.get("owner_prev")
        same_now = not no_prev and ow.norm_owner(r["owner_prev"]) == ow.norm_owner(r.get("owner_now"))
        if (r.get("owner_now") and n < ow.RECHECK_MAX and old_d <= (r.get("chng_dt") or "") <= dt.date.today().strftime("%Y%m%d")
                and ((r.get("checked_at") and no_prev) or same_now)):
            o["rck"] = 1
            o["rck_end"] = recheck_end(r).strftime("%Y%m%d")  # 이름표에 보일 끝나는 날(예상)
            r["rck"] = 1
        # 정부 변경 목록에서 여러 번 연속 사라짐 → 취소·정정 의심
        if (r.get("missing_n") or 0) >= GONE_RUNS:
            o["gone"] = 1
        out_rows.append(o)
    payload = {
        # 이번에 자료를 못 받았으면 마지막으로 받은 시각을 보여 줌(새로 받은 것처럼 보이지 않게)
        "updated": runs[-1] if runs and not ow.STATE.get("last_poll") else dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "regions": cfg["regions"],
        "edition": ow.load_config().get("edition", "compare"),
        "region_list": list(ow.REGIONS),
        "log": log,
        "runs": runs,
        "rows": out_rows,
        "progress": progress_items(rows),
        "near_fresh": near_fresh(),
        "names": names_state(),
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(encrypt(payload, password), f)
    closed = ow.closed_rows()
    with open(OUT_CLOSED, "w", encoding="utf-8") as f:
        json.dump(encrypt(closed, password, gz=True), f)
    print("폐업한 가게 목록: %d곳 (%.0f KB)" % (len(closed), os.path.getsize(OUT_CLOSED) / 1024))
    run_log.step("상권 자료 만들기")
    try:
        ar = area.build(out_rows)
    except Exception as ex:  # 상권 자료를 못 만들어도 갱신은 그대로
        print("::warning::상권 자료를 만들지 못함: %s %s" % (type(ex).__name__, ex))
        ar = {}
    spots = {}
    try:
        t0 = time.time()
        try:
            land.place()
        except Exception as ex:  # 땅값을 못 정해도 주변 가게는 그대로
            print("::warning::땅값의 길을 정하지 못함: %s %s" % (type(ex).__name__, ex))
        buckets, ym, wait, spots, new_from = near.build(out_rows, NEAR_N)
        for what, m in (("상가 매매가", deals), ("상가 임대료", rent)):
            try:
                print("%s: %d곳에 붙임" % (what, m.attach(buckets, out_rows)))
            except Exception as ex:  # 못 붙여도 주변 가게는 그대로
                print("::warning::%s를 붙이지 못함: %s %s" % (what, type(ex).__name__, ex))
        for i, b in enumerate(buckets):
            with open(os.path.join(os.path.dirname(OUT), "near-%02d.enc.json" % i), "w", encoding="utf-8") as f:
                json.dump(encrypt(b, password, gz=True), f)
        if buckets:
            ar["near"] = {"n": NEAR_N, "ym": ym, "cats": near.CATS, "off": near.off_until(), "fresh": opened.ready(), "wait": wait, "new": new_from}
            vs = [v for b in buckets for v in b.values()]
            print("주변 가게: %d곳 중 위치 찾음 %d, 업종까지 찾음 %d (%.0f초)" % (
                len(vs), sum(bool(v) for v in vs), sum(bool(v) and v["c"] is not None for v in vs), time.time() - t0))
    except Exception as ex:
        print("::warning::주변 가게 자료를 만들지 못함: %s %s" % (type(ex).__name__, ex))
    try:
        if ar:
            print(living.build(ar, spots))
            print("버틴 기간: 동 %d곳" % sum(v[1] is not None for v in ar["life"].values()))
    except Exception as ex:
        print("::warning::사는 사람·학교 자료를 만들지 못함: %s %s" % (type(ex).__name__, ex))
    if ar:
        print(more.build(ar, out_rows))
    with open(OUT_AREA, "w", encoding="utf-8") as f:
        json.dump(encrypt(ar, password, gz=True), f)
    sh = (ar.get("shop") or {}).values()
    print("상권 자료: 가게 %d곳, 동 못 찾음 %d, 자리 이력 %d, 위생등급 %d, 처분 %d, 허가 연도 일치 %s (%.0f KB)" % (
        len(sh), sum(not x["d"] for x in sh), sum("h" in x for x in sh), sum("g" in x for x in sh), sum("p" in x for x in sh),
        ar.get("year_ok"), os.path.getsize(OUT_AREA) / 1024))
    run_log.step("알릴 내용 정하기")
    # 이번 갱신에서 새로 들어온 건수 → 알림 단계(notify.py)로 넘김
    last = ow.STATE.get("last_poll") or ""
    fresh = take_unsent(rows, last, quick and not ow.STATE.get("names_done"))
    mine = [r for r in fresh if ow.region_of(r.get("addr")) in cfg["regions"]]
    named = [r for r in fresh if r.get("owner_now")]
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write("new_total=%d\nnew_mine=%d\nnew_named=%d\nrun_at=%s\n" % (len(fresh), len(mine), len(named), last[:16]))
            f.write("burst=%s\nmode=%s\ntoday_seen=%s\n" % ("1" if ow.STATE.get("burst") else "", next_mode(),
                                                            "" if ow.STATE.get("today_seen") is None else ow.STATE["today_seen"]))
    alerts = collect_alerts(log)
    if gh_out and alerts:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write("alert_text<<ALERT_EOF\n%s\nALERT_EOF\n" % "\n".join(alerts))
    print("알릴 점:", alerts or "없음")
    # 새 가게 이름을 다 확인했으면 걸린 시간을 바로 앞 묶음과 비교해 알림
    try:
        speed = collect_log.speed_text(ow.COLLECTED)
    except Exception as ex:
        speed = ""
        print("::warning::걸린 시간 비교 글을 만들지 못함: %s" % ex)
    if speed:
        print(speed)
        if gh_out:
            with open(gh_out, "a", encoding="utf-8") as f:
                f.write("note_text<<NOTE_EOF\n%s\nNOTE_EOF\n" % speed)
    print("이번 갱신 새로 들어온 건: %d건 (%s %d건)" % (len(fresh), ",".join(cfg["regions"]), len(mine)))
    print("\n".join(str(x) for x in log))
    print("저장:", OUT, len(rows), "건")


if __name__ == "__main__":
    main()
