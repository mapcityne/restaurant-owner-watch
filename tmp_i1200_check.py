# 임시: I1200을 최대 2번만 불러 PRSDNT_NM 모양만 확인. 공개 로그라 이름·번호 원문은 찍지 않음.
import json, os, re, sys, time, urllib.request
import net_check

KEY = os.environ["FSK_API_KEY"].strip()


def shape(v):
    if v is None:
        return "없음(null)"
    v = str(v).strip()
    if not v:
        return "빈칸"
    kind = "마스킹" if re.search(r"[*○●]", v) else "가림 없음"
    return kind + " " + re.sub(r"[^\s*○●,()]", "O", v)


def call(tail):
    url = "http://openapi.foodsafetykorea.go.kr/api/%s/I1200/json/%s" % (KEY, tail)
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            text = r.read().decode("utf-8", "replace")
        d = json.loads(text)
    except Exception as ex:
        print("실패:", type(ex).__name__, str(ex).replace(KEY, "***")[:200])
        return []
    b = d.get("I1200", d)
    print("RESULT", b.get("RESULT"), "total", b.get("total_count"), "rows", len(b.get("row") or []))
    rows = b.get("row") or []
    for r in rows:
        print("  PRSDNT_NM:", shape(r.get("PRSDNT_NM", None)), "| 키 있음:", "PRSDNT_NM" in r)
    if rows:
        print("  칸별 채워진 건수:", {k: sum(bool(str(r.get(k) or "").strip()) for r in rows) for k in rows[0]})
    return rows


if not net_check.reachable():
    sys.exit("정부 서버 접속 안 됨(요청 안 함)")
print("1) 1~10번째")
rows = call("1/10")
no = next((r["LCNS_NO"] for r in rows if r.get("LCNS_NO")), None)
if no:
    time.sleep(3)
    print("2) 인허가번호 지정 1건")
    one = call("1/1/LCNS_NO=%s" % no)
    print("  같은 번호가 왔는지:", bool(one) and one[0].get("LCNS_NO") == no)
