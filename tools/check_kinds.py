"""한 번만 쓰는 점검: 폐업정보(I2819)를 실제로 받아 종류·건수·대표자 변경 건과 겹치는 수를 셈. 가게 이름은 찍지 않음."""
import collections, datetime as dt, json, os, time, urllib.request
KEY = os.environ["FSK_API_KEY"]
C = collections.Counter
day = lambda n: (dt.date.today() - dt.timedelta(days=n)).strftime("%Y%m%d")


def get(svc, a, b, cond):
    url = "http://openapi.foodsafetykorea.go.kr/api/%s/%s/json/%d/%d%s" % (KEY, svc, a, b, "/" + cond if cond else "")
    time.sleep(0.5)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as r:
            t = r.read().decode("utf-8", "replace")
        d = json.loads(t)
    except Exception as ex:
        print(svc, cond, "실패", type(ex).__name__)
        return []
    d = d.get(svc) or d
    print(svc, a, cond, "결과", (d.get("RESULT") or {}).get("CODE"), (d.get("RESULT") or {}).get("MSG", "")[:60],
          "전체", d.get("total_count"), "받음", len(d.get("row") or []))
    return d.get("row") or []


def pages(svc, cond, n):
    out = []
    for i in range(n):
        p = get(svc, i * 1000 + 1, (i + 1) * 1000, cond)
        out += p
        if len(p) < 1000:
            break
    return out


c = pages("I2819", "CHNG_DT=" + day(6), 6)
if c:
    print("항목", sorted(c[0]))
    print("폐업상태", C(r.get("CLSBIZ_DVS_CD_NM") for r in c).most_common())
    print("업종", C(r.get("INDUTY_NM") for r in c).most_common(12))
    d = C((r.get("CLSBIZ_DT") or "빈칸") for r in c)
    print("폐업일자 최근", sorted(d.items())[-14:], "| 30일보다 옛날", sum(v for k, v in d.items() if k < day(30)))
    print("번호 길이", C(len(r.get("LCNS_NO") or "") for r in c), "서로 다른 번호", len({r.get("LCNS_NO") for r in c}))
    print("대구", sum("대구" in (r.get("LOCP_ADDR") or "") for r in c))
    e = [r for r in pages("I2861", "CHNG_DT=" + day(6), 4) if "대표자" in (r.get("LCNS_LEDG_CI_CDNM") or "")]
    cl = {r["LCNS_NO"]: r for r in c}
    m = [(r["CHNG_DT"], cl[r["LCNS_NO"]].get("CLSBIZ_DT"), cl[r["LCNS_NO"]].get("CLSBIZ_DVS_CD_NM")) for r in e if r["LCNS_NO"] in cl]
    print("대표자 변경", len(e), "그중 폐업 목록에 있음", len(m), "(변경일, 폐업일, 상태)", m[:15])
    x = c[0]
    print("번호로 조회", [(r.get("CLSBIZ_DVS_CD_NM"), r["LCNS_NO"] == x["LCNS_NO"]) for r in get("I2819", 1, 5, "LCNS_NO=" + x["LCNS_NO"])])
    print("폐업일자로 조회", C(r.get("CLSBIZ_DVS_CD_NM") for r in get("I2819", 1, 1000, "CLSBIZ_DT=" + day(20))))
