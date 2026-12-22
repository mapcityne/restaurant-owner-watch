"""한 번만 쓰는 점검: 변경 정보(I2861)의 변경구분 종류별 건수와 폐업정보(I2819) 응답 확인. 가게 이름은 찍지 않음."""
import collections, datetime as dt, json, os, time, urllib.request
KEY = os.environ["FSK_API_KEY"]
since = (dt.date.today() - dt.timedelta(days=6)).strftime("%Y%m%d")


def get(svc, a, b):
    url = "http://openapi.foodsafetykorea.go.kr/api/%s/%s/json/%d/%d/CHNG_DT=%s" % (KEY, svc, a, b, since)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
            t = r.read().decode("utf-8", "replace")
    except Exception as ex:
        print(svc, "접속 실패", type(ex).__name__)
        return []
    try:
        d = json.loads(t)
    except ValueError:
        print(svc, "JSON 아님:", t.replace(KEY, "***")[:300])
        return []
    d = d.get(svc) or d
    print(svc, a, "결과", d.get("RESULT"), "전체", d.get("total_count"), "받음", len(d.get("row") or []))
    return d.get("row") or []


rows = []
for i in range(4):
    p = get("I2861", i * 1000 + 1, (i + 1) * 1000)
    rows += p
    if len(p) < 1000:
        break
    time.sleep(1)
print("I2861 항목", sorted(rows[0]) if rows else "-")
print("변경구분", collections.Counter(r.get("LCNS_LEDG_CI_CDNM") for r in rows).most_common())
print("변경사유(상위 40)", collections.Counter((r.get("CHNG_PRVNS") or "")[:30] for r in rows).most_common(40))
words = ("폐업", "휴업", "말소", "취소", "종료")
print("폐업·휴업 낱말 든 건", collections.Counter((w, k, r.get("LCNS_LEDG_CI_CDNM")) for r in rows for k, v in r.items()
      if k != "BSSH_NM" for w in words if w in str(v)).most_common(20))
time.sleep(1)
c = get("I2819", 1, 1000)
print("폐업상태", collections.Counter(r.get("CLSBIZ_DVS_CD_NM") for r in c).most_common())
print("업종", collections.Counter(r.get("INDUTY_NM") for r in c).most_common(10))
print("폐업일자", sorted(collections.Counter(r.get("CLSBIZ_DT") for r in c).items())[-12:])
