# -*- coding: utf-8 -*-
"""
작업 이력: 자동 갱신 한 번(회차)마다 어디를 언제 불렀고 안에서 무슨 일을 했는지 남겨 관리자 페이지 '호출 이력' 메뉴에 보여 줌.

환경변수 RUN_LOG(파일 이름)가 있을 때만 켜짐. 없으면(집 PC, 시험) 아무 일도 하지 않음.
이 파일을 import한 프로그램은
  - 밖으로 부른 것(정부 API·업체검색 등)을 한 번에 한 줄씩: 시각, 어디, 무엇, 성공/실패, 걸린 시간, 몇 번째 시도, 받은 건수
  - 화면에 찍은 한글 줄(실행 기록)과 step()으로 표시한 작업 단계, 프로그램 오류(어느 파일 몇째 줄인지)
  - 텔레그램·ntfy로 보낸 알림 글(alert)
를 파일에 적음. 주소에는 인증키가 들어 있으므로 주소는 남기지 않고, 아래 where()가 뽑은 말만 남김.

  python run_log.py start   회차가 시작됐다고 알림(관리자 화면에 '진행 중'으로 보임)
  python run_log.py end     이 컴퓨터에 쌓인 기록을 보냄
  python run_log.py steps   끝난 조회 작업의 단계별 시각과 결과를 GitHub에서 읽어 보냄(next 단계에서)
  python run_log.py fill    보내지 못했거나 이 기능이 생기기 전 실행을 GitHub 실행 기록에서 읽어 채움
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.environ.get("RUN_LOG") or ""
FIRST_DAY = "2026-12-18"   # 이보다 앞의 실행은 채우지 않음(사이트를 연 날)
FILL_MAX, FILL_S = 60, 600  # 한 회차에 채울 실행 수와 시간(초)
EV_MAX, TEXT_MAX = 3000, 300
SIDO = {"11": "서울", "26": "부산", "27": "대구", "28": "인천", "12": "광주·전남", "30": "대전", "31": "울산", "3611": "세종", "41": "경기",
        "51": "강원", "43": "충북", "44": "충남", "52": "전북", "47": "경북", "48": "경남", "50": "제주"}
KINDS = {"update.yml": "auto", "screen-now.yml": "screen", "watchdog.yml": "watch", "log-server.yml": "server", "notify-test.yml": "test"}
# 여러 회차에 나눠 조금씩 받는 자료. 몇 개가 답이 없어도 다음 회차에 이어 받으므로, 하나도 못 받았을 때만 실패로 봄(ljh.html의 LATER도 같이)
LATER = {"ppl", "apt", "opened"}
_lock, _tl, _fails, _said = threading.Lock(), threading.local(), {}, set()


def scrub(text):
    """비밀 값과 주소(인증키가 들어 있음)를 가림."""
    for k, v in os.environ.items():
        if len(v) >= 6 and re.search("KEY|PASSWORD|TOKEN|TOPIC|CHAT_ID", k):
            text = text.replace(v, "(가림)").replace(urllib.parse.quote(v, safe=""), "(가림)")
    return re.sub(r"https?://(?!res\.k-apts\.co\.kr|github\.com)\S+", "(주소)", text)


def write(*ev):
    if not FILE:
        return
    try:
        with _lock, open(FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    except OSError:
        pass


def step(name, skip=""):
    """여기부터 이 작업. skip이면 이번엔 하지 않은 까닭."""
    write("s", round(time.time(), 1), name, skip)


def result(src, got, new, ok, note):
    write("r", round(time.time(), 1), src, got, new, ok, note)


def call(svc, q, ok, sec, key=None, n=None, err="", raw=""):
    """부른 것 한 번. 같은 것을 실패 뒤 다시 부르면 몇 번째 시도인지 셈."""
    key = key or (svc, q)
    with _lock:
        nth = _fails.get(key, 0) + 1
        if ok:
            _fails.pop(key, None)
        else:
            _fails[key] = nth
    write("c", round(time.time() - sec, 1), svc, q, 1 if ok else 0, round(sec * 1000), nth, n, err[:120], scrub(raw)[:200])


# ---------------------------------------------------------------- 어디를 무엇으로 불렀는지
def where(url, data=None):
    """주소 → (부른 곳, 무엇을). 모르는 곳은 None(남기지 않음)."""
    u = urllib.parse.urlsplit(url)
    host, path = u.hostname or "", urllib.parse.unquote(u.path)
    q = dict(urllib.parse.parse_qsl(u.query))
    ymd = lambda d: "%s-%s-%s" % (d[:4], d[4:6], d[6:8])
    if host == "openapi.foodsafetykorea.go.kr":
        p = path.strip("/").split("/")  # api/{인증키}/서비스/json/처음/끝/조건
        svc, span, cond = p[2], "%s~%s번째" % (p[4], p[5]), p[6] if len(p) > 6 else ""
        if cond.startswith("CLSBIZ_DT="):
            return "I2819old", "%s년부터 폐업, %s" % (cond[10:14], span)
        return svc, ("%s부터 바뀐 것, " % ymd(cond[8:]) if cond.startswith("CHNG_DT=") else "전체, ") + span
    if host == "www.foodsafetykorea.go.kr":
        if data is None:
            return "site", "검색 화면 열기"
        f = dict(urllib.parse.parse_qsl(data.decode("utf-8", "replace")))
        area = SIDO.get(f.get("s_sido_cd"), "전국")
        if f.get("s_lcns_no"):
            return "name", "%s · %s · %s" % (f["s_lcns_no"], area, "운영 중" if f.get("s_opt6") == "1" else "휴·폐업")
        return "roster", area + (" 가게 수 세기" if "ListCnt" in path else " %s쪽" % f.get("s_page_num"))
    if host == "apis.data.go.kr":
        if "/B553077/" in path:
            return "near", "%s %s쪽" % (SIDO.get(q.get("key"), q.get("key")), q.get("pageNo"))
        if "/AptListService" in path:
            return "apt", "%s 단지 목록 %s쪽" % (SIDO.get(q.get("sidoCode"), q.get("sidoCode")), q.get("pageNo"))
        if "/AptBasisInfoService" in path:
            return "apt", "단지 %s 세대수" % q.get("kaptCode")
        if "/stdgSexdAgePpltn/" in path:
            return "ppl", "지역 %s, %s년 %s월, %s쪽" % (q.get("stdgCd"), q.get("srchFrYm", "")[:4], q.get("srchFrYm", "")[4:], q.get("pageNo"))
        if "/1613000/" in path:
            return "deals", "시·군·구 %s, %s년 %s월, %s쪽" % (q.get("LAWD_CD"), q.get("DEAL_YMD", "")[:4], q.get("DEAL_YMD", "")[4:], q.get("pageNo"))
        if "/1741000/" in path:
            s = path.split("/1741000/")[1].split("/")[0].replace("_v2", "")
            return "opened", "%s 시·군·구 %s, %s쪽" % ({"general_restaurants": "일반음식점", "rest_cafes": "휴게음식점", "bakeries": "제과점"}.get(s, s), q.get("cond[OPN_ATMY_GRP_CD::EQ]", "-"), q.get("pageNo"))
    if host == "www.data.go.kr":
        return "school", "전국 학교 위치"
    if host == "www.reb.or.kr":
        return "rent", "%s쪽" % q.get("pIndex")
    if host == "api.odcloud.kr":
        return "land", "%s쪽" % q.get("page")
    if host == "infuser.odcloud.kr":
        return "land", "새 자료가 있는지 보기"
    if host == "api.telegram.org":
        return "telegram", "알림 보내기"
    if host == "ntfy.sh":
        return "ntfy", "알림 보내기"
    return None


def why(ex):
    """오류를 쉬운 말로. 오류 글에는 주소(인증키)가 섞일 수 있어 그대로 쓰지 않음."""
    if isinstance(ex, urllib.error.HTTPError):
        return "서버 오류 답 %d" % ex.code
    r = getattr(ex, "reason", None)
    ex = r if isinstance(r, BaseException) else ex
    if isinstance(ex, TimeoutError) or "timed out" in str(ex):
        return "시간 안에 답이 없음"
    if isinstance(ex, ConnectionRefusedError):
        return "접속 거절"
    if isinstance(ex, ConnectionError):
        return "연결이 끊김"
    return "연결 실패(%s)" % type(ex).__name__


def raw_of(ex):
    """원인을 찾을 때 볼 원래 오류 글."""
    if isinstance(ex, urllib.error.HTTPError):
        out = "HTTP %d %s" % (ex.code, ex.reason)
        try:  # 정부가 답에 적어 준 까닭. 부른 프로그램도 읽을 수 있게 되돌려 둠
            b = ex.read()
            ex.read = lambda *a: b
            t = re.sub(r"<[^>]*>|\s+", " ", b[:2000].decode("utf-8", "replace")).strip()
            m = re.search(r'"errMsg"\s*:\s*"([^"]*)".*?"returnAuthMsg"\s*:\s*"([^"]*)"', t)
            return out + " · " + (" ".join(m.groups()) if m else t[:120]) if t else out
        except Exception:
            return out
    r = getattr(ex, "reason", None)
    ex = r if isinstance(r, BaseException) else ex
    return "%s: %s" % (type(ex).__name__, ex)


ROW = {"I2861": b'"LCNS_NO"', "I2819": b'"LCNS_NO"', "I2819old": b'"LCNS_NO"', "name": b'"LCNS_NO"', "roster": b'"LCNS_NO"',
       "near": b'"bizesId"', "deals": b"<item>"}


def judge(svc, q, body):
    """답이 왔어도 안의 내용이 거절일 수 있음 → (성공, 받은 건수, 까닭, 원래 답)"""
    n = body.count(ROW[svc]) if svc in ROW else None
    if svc in ("site", "name", "roster"):
        t = body.decode("utf-8", "replace")
        if "서비스 이용이 제한" in t or "이용 제한은" in t or "반복적인 동일기능 호출" in t:
            return False, None, "이용 제한 화면(너무 많이 부름)", re.sub(r"<[^>]+>|\s+", " ", t)[:200]
        if svc != "site" and not t.strip("\x00 \r\n").startswith("{"):
            return False, None, "빈 답(다시 접속 필요)", t[:100]
        if "세기" in q:
            m = re.search(r'"totCnt"\s*:\s*"?(\d+)', t)
            n = int(m.group(1)) if m else None
        return True, None if svc == "site" else n, "", ""
    m = re.search(rb'"CODE"\s*:\s*"((?:INFO|ERROR)-\d+)"', body)
    if m:
        code = m.group(1).decode()
        if code in ("INFO-000", "INFO-200"):
            return True, n if code == "INFO-000" else 0, "" if code == "INFO-000" else "해당 자료 없음", ""
        m = re.search(rb'"MSG"\s*:\s*"([^"]*)"', body)
        return False, None, "정부가 거절(%s)" % code, code + " " + (m.group(1).decode("utf-8", "replace") if m else "")
    m = re.search(rb'(?:"?resultCode"?\s*:\s*"?|<resultCode>|<returnReasonCode>)(\w+)', body)
    if m and m.group(1).decode().strip("0") and svc in ("near", "deals", "opened"):
        return False, None, "정부가 거절(답 %s)" % m.group(1).decode(), re.sub(r"\s+", " ", body[:200].decode("utf-8", "replace"))
    return True, n, "", ""


def _hook():
    real = urllib.request.OpenerDirector.open

    def open_(self, fullurl, data=None, *a, **kw):
        if getattr(_tl, "in_", False):  # 다른 주소로 옮겨 가는 답은 한 번으로 셈
            return real(self, fullurl, data, *a, **kw)
        url, body = (fullurl, data) if isinstance(fullurl, str) else (fullurl.full_url, fullurl.data)
        try:
            w = where(url, body)
        except Exception:
            w = None
        if not w:
            return real(self, fullurl, data, *a, **kw)
        t0, key = time.time(), (w[0], w[1], hash(url.split("?callPage")[0]))
        _tl.in_ = True
        try:
            r = real(self, fullurl, data, *a, **kw)
        except Exception as ex:
            call(w[0], w[1], False, time.time() - t0, key, err=why(ex), raw=raw_of(ex))
            raise
        finally:
            _tl.in_ = False
        read, done = r.read, []

        def read_(*x):
            try:
                b = read(*x)
            except Exception as ex:
                call(w[0], w[1], False, time.time() - t0, key, err=why(ex), raw=raw_of(ex))
                raise
            if not done:
                done.append(1)
                ok, n, err, raw = judge(w[0], w[1], b)
                call(w[0], w[1], ok, time.time() - t0, key, n, err, raw)
            return b
        r.read = read_
        return r
    urllib.request.OpenerDirector.open = open_


class _Tee:
    """화면에 찍는 한글 줄과 오류 줄을 기록에도 남김."""
    def __init__(self, out):
        self.out, self.buf, self.at = out, "", ""

    def write(self, s):
        self.buf += s
        *lines, self.buf = self.buf.split("\n")
        for x in lines:
            m = re.match(r'\s+File "(?:.*/)?([^/"]+)", line (\d+), in (.+)', x)
            if m:
                self.at = "%s %s째 줄 %s" % m.groups()
            elif self.at and re.match(r"[\w.]+(:|$)", x):  # 파이썬 오류의 마지막 줄
                write("x", round(time.time(), 1), scrub(x)[:TEXT_MAX], self.at)
                self.at = ""
            else:
                say(x)
        return self.out.write(s)

    def __getattr__(self, k):
        return getattr(self.out, k)


def clean(line):
    x = re.sub(r"^\[\d\d:\d\d:\d\d\] |^::(warning|error)::", "", line.strip())
    return scrub(x)[:TEXT_MAX] if re.search("[가-힣]", x) else ""


def say(line):
    x = clean(line)
    if x and x not in _said:
        _said.add(x)
        write("m", round(time.time(), 1), x)


def alert(ch, text, ok, err=""):
    """보낸 알림. 갱신 작업 밖(멈춤 감시, 시험 알림)에서는 바로 서버로 보냄."""
    text, err, t = scrub(text)[:1500], scrub(err)[:200], time.time()
    if FILE:
        write("a", round(t, 1), ch, text, 1 if ok else 0, err)
    elif os.environ.get("ADMIN_PASSWORD"):
        try:
            ask("/admin/runs", {"alerts": [[kst(t), ch, text, 1 if ok else 0, err, run_id()]]})
        except Exception as ex:
            print("::warning::알림 이력을 남기지 못함: %s" % type(ex).__name__)


if FILE and __name__ != "__main__":
    _hook()
    sys.stdout, sys.stderr = _Tee(sys.stdout), _Tee(sys.stderr)
    write("p", round(time.time(), 1), " ".join([os.path.basename(sys.argv[0])] + sys.argv[1:2]))


# ---------------------------------------------------------------- 서버로 보내기
def kst(t):
    return dt.datetime.fromtimestamp(t, dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M:%S")


def iso(s):
    """GitHub 시각('2026-12-30T01:23:12Z') → 초"""
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def events():
    try:
        with open(FILE, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except (OSError, ValueError):
        return []


def calls_of(ev):
    """부른 곳마다 [부른 횟수, 실패 횟수]"""
    out = {}
    for e in ev:
        if e[0] == "c":
            x = out.setdefault(e[2], [0, 0])
            x[0] += 1
            x[1] += 1 - e[4]
    return out


def unsolved(ev):
    """다시 불러도 끝내 안 된 곳."""
    last = {}
    for e in ev:
        if e[0] == "c":
            last[(e[2], e[3])] = e[4]
    got = {k[0] for k, ok in last.items() if ok}
    bad = {k[0] for k, ok in last.items() if not ok and not (k[0] in LATER and k[0] in got)}
    return bad | {e[2] for e in ev if e[0] == "r" and not e[5]} | {"x" for e in ev if e[0] == "x"}


def note_of(ev):
    """한 줄 요약."""
    r, out = {}, []
    for e in ev:
        if e[0] == "r":
            r[e[2]] = e
    x = r.get("I2861")
    if x and x[5]:
        out.append("새 대표자 변경 %d건" % x[4] if x[4] else "새 대표자 변경 없음")
    elif x:
        out.append("대표자 변경 목록 못 받음")
    x = r.get("name")
    if x:
        out.append("사장 이름 %d곳 확인%s" % (x[3] or 0, "" if x[5] else "하다 멈춤"))
    x = r.get("roster")
    if x:
        out.append("전국 명부 %s곳 받음" % format(x[3], ",") if x[3] else "새로 연 가게 확인" if x[5] else "전국 명부 받다 멈춤")
    x = r.get("I2819")
    if x:
        out.append("폐업 목록 받음" if x[5] else "폐업 목록 못 받음")
    return ", ".join(out)


def server():
    """(주소, 비밀번호). 아직 log-config.js를 안 만든 단계에서는 지금 사이트에 있는 것을 읽음."""
    pw, text = os.environ.get("ADMIN_PASSWORD", ""), ""
    try:
        with open(os.path.join(HERE, "site", "log-config.js"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        pass
    if pw and 'LOG_URL="http' not in text:
        site = os.environ.get("SITE_URL") or "https://res.k-apts.co.kr/"
        with urllib.request.urlopen(urllib.request.Request(site + "log-config.js", headers={"User-Agent": "jeombbang-update"}), timeout=10) as r:
            text = r.read().decode("utf-8")
    m = re.search(r'LOG_URL="(https?://[^"]+)"', text)
    return (m.group(1) if m else ""), pw


_srv = None


def ask(path, body=None):
    global _srv
    _srv = _srv or server()
    if not all(_srv):
        raise RuntimeError("기록 서버 주소나 ADMIN_PASSWORD가 없음")
    req = urllib.request.Request(_srv[0] + path, data=None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8"), headers={
        "Content-Type": "application/json", "User-Agent": "jeombbang-update", "Authorization": "Bearer " + urllib.parse.quote(_srv[1], safe="")})
    for i in (1, 0):
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                j = json.loads(r.read())
            break
        except Exception:
            if not i:
                raise
            time.sleep(2)
    if not j.get("ok"):
        raise RuntimeError("서버가 받지 않음")
    return j


def send(alerts=(), **run):
    """회차 한 줄 보내기. 넣은 칸만 바뀜. 못 보내도 갱신은 그대로."""
    try:
        ask("/admin/runs", {"runs": [run], "alerts": list(alerts)})
        return True
    except Exception as ex:
        sys.__stdout__.write("::warning::호출 이력을 보내지 못함: %s\n" % type(ex).__name__)
        sys.__stdout__.flush()
        return False


def run_id():
    return os.environ.get("GITHUB_RUN_ID", "")


def base():
    n = os.environ.get("TRY", "0")
    return {"id": run_id(), "kind": "quick" if os.environ.get("QUICK") == "1" else "auto", "try": int(n) if n.isdigit() else 0}


def end():
    ev, js = events(), os.environ.get("JOB_STATUS", "")
    st = ("cancel" if js == "cancelled" else "fail" if js == "failure" else "retry" if os.environ.get("NET_RETRY") == "1"
          else "nogov" if os.environ.get("NET_NO_GOV") == "1" else "part" if unsolved(ev) else "ok")
    note = {"retry": "정부 서버 접속이 안 돼 바로 다른 컴퓨터로 다시 부름", "nogov": "정부 서버 접속이 안 돼 지난 자료로 화면만 올림"}.get(st) or note_of(ev)
    t0 = ev[0][1] if ev else time.time()
    send([[kst(e[1]), e[2], e[3], e[4], e[5], run_id()] for e in ev if e[0] == "a"], **base(), at=kst(t0), fin=kst(time.time()), st=st, note=note, svc=calls_of(ev), data={"ev": ev[:EV_MAX], "cut": max(0, len(ev) - EV_MAX)})


# ---------------------------------------------------------------- 쉬는 동안(next 단계)
_wait = {}


def waiting(next_at, until, why_="", mode="", seen=None):
    """다음에 언제 부를지와 그동안 확인한 것."""
    if not (FILE and run_id()):
        return
    ev = [e for e in events() if e[0] == "c" or e[0] == "x"]
    _wait.setdefault("at", kst(time.time()))
    _wait.update(next=next_at, until=until, mode=mode, ev=ev[-200:], svc=calls_of(ev))
    if why_:
        _wait.update(why=why_, fin=kst(time.time()))
    send(id=run_id(), wait=_wait)


# ---------------------------------------------------------------- GitHub 실행 기록에서 읽기
class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def job_log(job_id):
    """작업의 실행 기록 글. GitHub은 다른 서버의 주소로 넘겨주는데, 거기에 GitHub 열쇠를 함께 보내면 거절당할 수 있어 주소만 받아 따로 받음."""
    req = urllib.request.Request("%s/repos/%s/actions/jobs/%s/logs" % (
        os.environ.get("GITHUB_API_URL") or "https://api.github.com", os.environ["GITHUB_REPOSITORY"], job_id), headers={
            "Authorization": "Bearer " + os.environ.get("GH_TOKEN", ""), "Accept": "application/vnd.github+json", "User-Agent": "jeombbang-update"})
    try:
        with urllib.request.build_opener(_Stay).open(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as ex:
        if ex.code not in (301, 302, 303, 307, 308):
            raise
        url = ex.headers["Location"]
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "jeombbang-update"}), timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def gh(path):
    r = subprocess.run(["gh", "api", "repos/%s/actions/%s" % (os.environ["GITHUB_REPOSITORY"], path)], capture_output=True, timeout=60)
    if r.returncode:
        raise RuntimeError("GitHub 실행 기록을 읽지 못함")
    return json.loads(r.stdout)


def steps_of(job):
    """[단계 이름, 시작, 끝, 결과]. 끝나지 않은 단계는 뺌."""
    return [[s["name"], iso(s["started_at"]), iso(s["completed_at"]), s["conclusion"]] for s in job.get("steps") or []
            if s.get("started_at") and s.get("completed_at") and s["name"] != "Complete job"]


def read_log(text):
    """GitHub 실행 기록 글 → (지역, 오류 줄, 화면에 찍힌 줄, 보낸 알림). 줄마다 앞에 시각이 붙어 있음."""
    region, errs, lines, alerts, seen, var, last = "", [], [], [], set(), {}, None
    for line in text.replace("\r", "").split("\n"):
        m = re.match(r"\ufeff?(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\.\d+Z (.*)", line)
        if not m:
            if last and var:
                var[last] += "\n" + line
            continue
        t, x = iso(m.group(1) + "Z"), m.group(2)
        if x.startswith("##[group]Run "):
            var, last = {}, None
        elif x.startswith("##[endgroup]"):
            last = None
        elif x.startswith("##[error]"):
            if x[9:] not in seen:
                seen.add(x[9:])
                errs.append([t, scrub(x[9:])[:TEXT_MAX]])
        elif re.match(r"  [A-Za-z_]\w*: ?", x):  # 그 단계에 넘긴 값
            last, v = x[2:].split(":", 1)
            var[last] = v.strip()
        elif last:
            var[last] += "\n" + x
        elif "Region: " in x and not region:
            region = x.split("Region: ")[1].strip()
        elif x.startswith("보냄: ") and x != "보냄: 없음":
            alerts.append((t, x[4:], dict(var)))
        elif x[:1] not in ("\x1b", " ") and "\ufffd" not in x and clean(x) and clean(x) not in seen:
            seen.add(clean(x))
            lines.append((t, clean(x)))
    return region, errs, lines, alerts


def steps():
    j = next(x for x in gh("runs/%s/jobs" % run_id())["jobs"] if x["name"] == "update")
    region, errs = "", []
    try:
        region, errs = read_log(job_log(j["id"]))[:2]
    except Exception as ex:
        print("실행 기록 글을 읽지 못함: " + raw_of(ex)[:120], flush=True)
    run = {"id": run_id(), "at": kst(iso(j["started_at"])), "fin": kst(iso(j["completed_at"])), "region": region, "steps": {"s": steps_of(j), "err": errs}}
    if j["conclusion"] == "failure":  # 도중에 죽어 스스로 못 알린 경우까지
        run["st"] = "fail"
    send(**run)


def alert_text(v):
    """옛 실행 기록에 남은 값으로 그때 보낸 알림 글을 되살림."""
    import notify
    keep = dict(os.environ)
    try:
        os.environ.update({k: v.get(k, "") for k in ("NEW_TOTAL", "NEW_MINE", "NEW_NAMED", "RUN_AT", "REGIONS", "ALERT_TEXT", "NOTE_TEXT")}, TEST=v.get("TEST", ""))
        return notify.compose()
    finally:
        os.environ.clear()
        os.environ.update(keep)


def old_run(r):
    """지난 실행 하나를 GitHub 실행 기록에서 되살림. 부른 것 하나하나는 없고 단계와 화면에 찍힌 줄만 있음."""
    kind = KINDS.get(r["path"].split("/")[-1].split("@")[0])
    if not kind:
        return None
    jobs = gh("runs/%s/jobs" % r["id"])["jobs"]
    j = next((x for x in jobs if x["name"] == "update"), jobs[0] if jobs else None)
    c = r["conclusion"]
    run = {"id": str(r["id"]), "kind": kind, "try": 0, "at": kst(iso(r["run_started_at"])), "fin": kst(iso(r["updated_at"])), "old": 1,
           "st": "ok" if c == "success" else "cancel" if c in ("cancelled", "skipped") else "fail", "note": "", "svc": {}}
    if not j or not j.get("steps"):
        run["note"] = "앞 실행이 아직 도는 중이라 겹친 예약 실행을 건너뜀(정상)" if c == "cancelled" else ""
        return run
    run.update(at=kst(iso(j["started_at"])), fin=kst(iso(j["completed_at"])), steps={"s": steps_of(j), "err": []})
    if j["conclusion"] == "failure":
        run["st"] = "fail"
    nx = next((x for x in jobs if x["name"] == "next" and x.get("steps")), None)
    if kind != "auto":
        pass
    elif nx:
        run["wait"] = {"at": kst(iso(nx["started_at"])), "fin": kst(iso(nx["completed_at"])), "until": kst(iso(nx["completed_at"])),
                       "next": kst(iso(nx["completed_at"])), "why": "쉬는 시간 끝", "ev": [], "svc": {}}
    elif all(x["name"] != "next" or x["conclusion"] == "skipped" for x in jobs) and c == "success":
        run["kind"] = "quick"
    try:
        text = job_log(j["id"])
    except urllib.error.HTTPError as ex:
        if ex.code not in (404, 410):  # 실행 기록 글은 90일 뒤 사라짐. 그 밖의 까닭이면 다음 회차에 다시
            raise
        return run
    region, errs, lines, sent = read_log(text)
    run["region"], run["steps"]["err"], ev = region, errs, []
    run["alerts"] = [[kst(t), ch, scrub(alert_text(v))[:1500], 1, "", run["id"]] for t, chs, v in sent for ch in chs.split(", ")]
    for t, x in lines:
        n = re.match(r"접속 (\d)번째 실패", x)
        ev.append(["c", t, "net", "연결만 해 보기", 0, None, int(n.group(1)), None, "시간 안에 답이 없음", "timed out"] if n else ["m", t, x])
        n = re.match(r"정부 서버 접속: (됨|안 됨) \(다시 부른 횟수 (\d+)\)(.*)", x)
        if n:
            run["try"] = int(n.group(2))
            if n.group(1) == "됨":
                ev.append(["c", t, "net", "연결만 해 보기", 1, None, 1, None, "", ""])
            elif "다른 컴퓨터" in n.group(3):
                run.update(st="retry", note="정부 서버 접속이 안 돼 바로 다른 컴퓨터로 다시 부름")
            else:
                run.update(st="nogov", note="정부 서버 접속이 안 돼 지난 자료로 화면만 올림")
        n = re.search(r"새로 ([\d,]+)건, 사이트 확인 (\d+)건", x)
        if n and not run["note"]:
            run["note"] = ("새 대표자 변경 %s건" % n.group(1) if n.group(1) != "0" else "새 대표자 변경 없음") + (
                ", 사장 이름 %s곳 확인" % n.group(2) if n.group(2) != "0" else "")
        if x.startswith("오류:") and run["st"] == "ok":
            run.update(st="part", note="대표자 변경 목록 못 받음")
    # 접속 확인에 실패한 줄은 끝난 뒤 한꺼번에 찍혀 시각이 같음 → 단계 시작부터 고르게 나눔(한 번에 10초, 사이 3초)
    s = next((s for s in run["steps"]["s"] if s[0] == "정부 서버 접속 확인"), None)
    for e in ev:
        if e[0] == "c" and s and not e[4]:
            e[1] = min(s[1] + (e[6] - 1) * 13, s[2])
    run.update(svc=calls_of(ev), data={"ev": ev[:EV_MAX], "cut": 0, "old": 1})
    w = run.get("wait")
    if run["st"] == "retry" or (w and dt.datetime.fromisoformat(w["fin"]) - dt.datetime.fromisoformat(w["at"]) < dt.timedelta(minutes=1)):
        run.pop("wait", None)  # 쉬지 않고 바로 이어 부른 회차
    return run


def fill():
    t0, me = time.time(), run_id()
    oldest = ask("/admin/runs?oldest=1").get("oldest")
    day = (dt.datetime.strptime(oldest, "%Y-%m-%d %H:%M:%S") - dt.timedelta(hours=9)).strftime("%Y-%m-%d") if oldest else ""
    todo = {}
    # 최근 100번(못 보낸 것 채우기) + 가장 오래된 기록보다 앞(이 기능이 생기기 전)
    for q in [""] + (["&created=%s..%s" % (FIRST_DAY, day)] if day >= FIRST_DAY else []):
        for page in range(1, 4):
            runs = [r for r in gh("runs?per_page=100&page=%d%s" % (page, q))["workflow_runs"]]
            done = [r for r in runs if r["status"] == "completed" and str(r["id"]) != me]
            known = set(ask("/admin/runs?known=" + ",".join(str(r["id"]) for r in done))["known"]) if done else set()
            new = [r for r in done if str(r["id"]) not in known]
            todo.update((r["id"], r) for r in new)
            if not q or len(runs) < 100 or new:
                break
    n = 0
    for r in sorted(todo.values(), key=lambda r: r["run_started_at"], reverse=True)[:FILL_MAX]:
        if time.time() - t0 > FILL_S:
            break
        try:
            x = old_run(r)
        except Exception as ex:
            print("지난 실행 하나를 읽지 못함: " + raw_of(ex)[:120], flush=True)
            continue
        if x and send(**x):
            n += 1
    print("지난 실행 %d개 채움(남은 것 %d개)" % (n, len(todo) - n), flush=True)


def main(cmd):
    os.environ.pop("RUN_LOG", None)  # 여기서 부르는 notify.py가 또 기록하지 않게
    if cmd == "start":
        send(**base(), at=kst(time.time()), st="run")
    else:
        {"end": end, "steps": steps, "fill": fill}[cmd]()


if __name__ == "__main__":
    main(sys.argv[1])
