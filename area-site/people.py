# -*- coding: utf-8 -*-
"""
지역마다 따로 공개하는 동네별 사람 수를 한 모양으로 줄임 → public/data/people.json, 서울 동네별 추정 매출 → public/data/sale.json
people.json {동: [시간대별 천 명 24칸, 성·나이 %, 달마다 점심·저녁 천 명 12칸, 자료 이름, 첫 달 202508, 기준이 된 행정동]}
성·나이는 12칸(10대 남, 10대 여, …, 60대 여)이거나 8칸(남, 여, 10대까지, 20대, …, 60대부터. 부산은 성별과 나이를 따로 공개함)
- 대구: 아래. - 서울: 생활인구(서울시·KT, 2026년 7월로 끝남). - 부산: 일별 행정동 생활인구 월별 일평균(이용허락 제한 없음)
- 서울 매출: 서울시 상권분석서비스(추정매출-행정동, 점포-행정동), 이용허락 제한 없음
줄인 값은 people_cache/에 두고 다시 받지 않음. 못 받은 지역은 비워 두고 나머지는 그대로 올림.
대구시 서비스인구 통계(s4u.daegu.go.kr, 2025년 월별 엑셀).한 번 받은 파일은 people_cache/에 두고 다시 받지 않음. 이용 조건이 적혀 있지 않아 저장소에는 올리지 않음.
"""
import collections
import concurrent.futures
import csv
import io
import json
import os
import re
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "public", "data")
ZIP = os.path.join(HERE, "people_cache", "s4u2025.zip")
SITE = "https://s4u.daegu.go.kr"


def good(p):
    try:
        with zipfile.ZipFile(p) as z:
            return z.testzip() is None and sum(n.endswith(".xlsx") for n in z.namelist()) >= 12
    except (OSError, zipfile.BadZipFile):
        return False


def get():
    """자꾸 끊기는 서버라 여러 번 나눠 다시 부름."""
    if good(ZIP):
        return True
    os.makedirs(os.path.dirname(ZIP), exist_ok=True)
    jar = ZIP + ".c"
    base = ["curl", "-sSL", "--http1.1", "-m", "25", "-A", "Mozilla/5.0", "-b", jar, "-c", jar]
    for i in range(12):
        subprocess.run(base + [SITE + "/user/resource/list.do", "-o", os.devnull], stderr=subprocess.DEVNULL)
        subprocess.run(base + ["-e", SITE + "/user/resource/list.do", SITE + "/admin/board/downloadFile.do?seq=26", "-o", ZIP], stderr=subprocess.DEVNULL)
        if good(ZIP):
            print("서비스인구 받음(%d번째)" % (i + 1))
            return True
        time.sleep(4)
    return False


def name_of(f):
    """시·도 파일은 동 이름만 있어 '대명1동' 여러 개를 '대명동' 하나로 묶음."""
    return re.sub(r"(\d|[,.·]|제)+(가)?동$", "동", f.strip())


def read():
    import openpyxl
    H, A, M = (collections.defaultdict(lambda n=n: [0] * n) for n in (24, 12, 12))
    with zipfile.ZipFile(ZIP) as z:
        xs = sorted((n for n in z.namelist() if n.endswith(".xlsx")), key=lambda n: re.findall(r"2025\D?(\d\d)", n)[-1:] or [n])
        for m, n in enumerate(xs[:12]):
            w = openpyxl.load_workbook(io.BytesIO(z.read(n)), data_only=True, read_only=True)
            for r in w["시간대별"].iter_rows(min_row=2, values_only=True):
                if r[1]:
                    for h in range(24):
                        H[r[1]][h] += (r[2 + h] or 0) / 12
                    M[r[1]][m] = sum(r[13:16] + r[20:23]) / 6
            for r in w["성연령별"].iter_rows(min_row=2, values_only=True):
                if r[1]:
                    for i in range(12):
                        A[r[1]][i] += (r[2 + i] or 0) / 12
    return H, A, M


def hdongs():
    with open(os.path.join(HERE, "hdong.json"), encoding="utf-8") as f:
        return json.load(f)


def match(HD, key):
    """법정동 '서울 중구 신당동'을 이루는 행정동 번호들. 통째로 그 안에 있거나 이름이 같은 행정동, 없으면 그 동이 든 가장 작은 행정동 하나."""
    gu, _, dong = key.rpartition(" ")
    L = HD.get(gu) or {}
    g = re.fullmatch(r"(.+)동(\d)가", dong)
    num = r"[\d·.,]*"
    same = (lambda n: bool(re.fullmatch(re.escape(g[1]) + num + g[2] + num + "가" + num + "동", n))) if g else (lambda n: n == dong or name_of(n) == dong)
    A = [c for c, v in L.items() if v[1:] == [dong] or same(v[0])]
    if not A:
        A = sorted((c for c, v in L.items() if dong in v[1:]), key=lambda c: len(L[c]))[:1]
    return A


def lab(HD, key, A):
    n = [re.sub(r"제(?=\d)", "", HD[key.rpartition(" ")[0]][c][0]) for c in A]
    return "" if n == [key.split()[-1]] else "·".join(dict.fromkeys(n))


def fetch(out, *args):
    """작은 파일로 끝나면(오류 글) 안 받은 것으로 봄."""
    for i in range(4):
        r = subprocess.run(["curl", "-sSL", "--http1.1", "-m", "240", "-A", "Mozilla/5.0", "-o", out, *args], stderr=subprocess.DEVNULL)
        if r.returncode == 0 and os.path.getsize(out) > 100000:
            return out
        time.sleep(3 * i + 2)
    raise OSError("못 받음: " + os.path.basename(out))


def cached(name, make):
    p = os.path.join(HERE, "people_cache", name)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    v = make()
    with open(p, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False)
    return v


DATA = "https://datafile.seoul.go.kr/bigfile/iot/inf/nio_download.do?&useCache=false"
MEAL = (11, 12, 13, 18, 19, 20)
MONTHS = ["202508", "202509", "202510", "202511", "202512", "202601", "202602", "202603", "202604", "202605", "202606", "202607"]


def seoul_month(ym):
    """{행정동: [날짜 평균 24시간, 성·나이 12칸]}. 한 달 파일이 커서(100MB) 한 줄씩 읽음."""
    p = fetch(os.path.join("/tmp", "ld%s.zip" % ym), "-d", "infId=OA-14991&seqNo=&seq=%s&infSeq=3" % ym[2:], DATA)
    H, A, days = collections.defaultdict(lambda: [0.0] * 24), collections.defaultdict(lambda: [0.0] * 12), set()
    with zipfile.ZipFile(p) as z:
        i = z.infolist()[0]
        with z.open(i) as f:  # 달마다 글자 방식이 다름
            enc = "utf-8-sig" if f.read(3) == b"\xef\xbb\xbf" else "cp949"
        r = csv.reader(io.TextIOWrapper(z.open(i), enc))
        next(r)
        for x in r:
            h, d = int(x[1]), x[2]
            days.add(x[0])
            H[d][h] += float(x[3] or 0)
            if h in MEAL:
                a = A[d]
                for i in range(12):  # 5살씩 나뉜 칸 두 개가 10살. 4번 칸은 0~9살, 10~14살부터 씀
                    b = (5 if i % 2 == 0 else 19) + i // 2 * 2
                    a[i] += float(x[b] or 0) + float(x[b + 1] or 0)
    os.remove(p)
    n = len(days)
    return {d: [[v / n for v in H[d]], [v / n / 6 for v in A[d]]] for d in H}


def seoul():
    with concurrent.futures.ThreadPoolExecutor(3) as x:
        return list(x.map(lambda m: cached("seoul%s.json" % m, lambda: seoul_month(m)), MONTHS))


def busan():
    """{행정동: [달마다 24시간], [남, 여], [나이 6칸]}. 사는 사람, 일하는 사람, 찾아온 사람을 더함."""
    import openpyxl
    site = "https://data.busan.go.kr/bdip/"
    jar = "/tmp/busan.jar"
    subprocess.run(["curl", "-sSL", "-m", "40", "-A", "Mozilla/5.0", "-c", jar, "-o", os.devnull, site], stderr=subprocess.DEVNULL)
    R = {}
    for k, no in (("sex", "670"), ("age", "790"), ("hour", "840")):
        p = fetch("/tmp/busan_%s.xlsx" % k, "-b", jar, "-c", jar, site + "opendata/DATA_202411250501368" + no)
        R[k] = list(openpyxl.load_workbook(p, read_only=True).active.iter_rows(min_row=2, values_only=True))
        os.remove(p)
    ms = sorted({r[0] for r in R["hour"]})[-12:]
    AG = ["20대미만", "20대", "30대", "40대", "50대", "60대이상"]
    out = {"months": ms, "d": {}}
    new = lambda: [[[0] * 24 for _ in ms], [0, 0], [0] * 6]
    n = lambda r: sum(float(x or 0) for x in r[4:7])
    D = collections.defaultdict(new)
    for r in R["hour"]:
        if r[0] in ms:
            D[r[1][:8]][0][ms.index(r[0])][int(r[3][:2])] += n(r)
    for r in R["sex"]:
        if r[0] in ms:
            D[r[1][:8]][1][r[3] != "남성"] += n(r)
    for r in R["age"]:
        if r[0] in ms:
            D[r[1][:8]][2][AG.index(r[3])] += n(r)
    out["d"] = D
    return out


KIND = {"한식": "CS100001", "중식": "CS100002", "일식": "CS100003", "분식": "CS100008", "치킨": "CS100007", "카페": "CS100010"}


def sale_rows():
    """{업종: {행정동: [[분기, 가게 수, 매출, 요일 7, 시간대 6, 남녀 2, 나이 6]]}} 2024~2025년 여덟 분기."""
    out = {k: collections.defaultdict(list) for k in KIND}
    code = {v: k for k, v in KIND.items()}
    for seq in ("6", "7"):
        N = {}
        for inf, name in (("OA-22172", "shop"), ("OA-22175", "sale")):
            p = fetch("/tmp/%s%s.zip" % (name, seq), "-d", "infId=%s&seqNo=&seq=%s&infSeq=3" % (inf, seq), DATA)
            with zipfile.ZipFile(p) as z:
                r = csv.reader(io.TextIOWrapper(z.open(z.infolist()[0]), "cp949"))
                h = next(r)
                if name == "shop":
                    i = h.index("유사_업종_점포_수")
                    N = {(x[0], x[1], x[3]): int(float(x[i] or 0)) for x in r if x[3] in code}
                else:
                    a, b, c, d = (h.index(x) for x in ("월요일_매출_금액", "시간대_00~06_매출_금액", "남성_매출_금액", "연령대_10_매출_금액"))
                    for x in r:
                        if x[3] in code:
                            f = lambda i, n: [int(float(v or 0)) for v in x[i:i + n]]
                            out[code[x[3]]][x[1]].append([x[0], N.get((x[0], x[1], x[3]), 0), int(float(x[5] or 0))] + f(a, 7) + f(b, 6) + f(c, 2) + f(d, 6))
            os.remove(p)
    return out


def sale_of(R):
    """[가게 수, 한 곳 한 달 만원, 요일 %, 시간대 %, 남녀 %, 나이 %, 분기마다 한 곳 한 달 만원]. R은 여러 행정동의 줄들."""
    Q = sorted({x[0] for x in R})
    last = [x for x in R if x[0][:4] == Q[-1][:4]]
    n, s = sum(x[1] for x in last) / 4, sum(x[2] for x in last)
    if n < 3 or not s:
        return None
    pc = lambda a, k: [round(v / (sum(T) or 1) * 100, 1) for T in [[sum(x[a + i] for x in last) for i in range(k)]] for v in T]
    tr = [[q, round(sum(x[2] for x in R if x[0] == q) / max(1, sum(x[1] for x in R if x[0] == q)) / 3e4)] for q in Q]
    return [round(n), round(s / n / 12e4), pc(3, 7), pc(10, 6), pc(16, 2), pc(18, 6), tr]


def main():
    with open(os.path.join(OUT, "rows.json"), encoding="utf-8") as f:
        keys = [r[0] for r in json.load(f)["rows"]]
    HD, out, sale = hdongs(), {}, {"d": {}, "avg": {}}
    k1 = lambda L: [round(x / 1000, 1) for x in L]
    pct = lambda L: [round(x / (sum(L) or 1) * 100, 1) for x in L]
    add = lambda L: [sum(x) for x in zip(*L)]
    of = lambda r: [k for k in keys if k.startswith(r + " ")]

    def daegu_all():
        if not get():
            raise OSError("대구 자료를 못 받음")
        H, A0, M = read()
        # 대구 자료는 행정동 이름만 있어 행정동 번호로 바꿔 이음. 나뉘기 전 이름으로 낸 동은 합친 동으로
        plain = lambda n: re.sub(r"제(?=\d)|[.,·]", "", n)
        old = {"안심3동": "안심34동", "안심4동": "안심34동", "혁신동": "안심34동", "유천동": "진천동"}
        N = {plain(n): n for n in H}
        for d in of("대구"):
            gu = d.rpartition(" ")[0]
            A = match(HD, d)
            L = {n: c for c in A for n in [N.get(plain(HD[gu][c][0])) or N.get(old.get(plain(HD[gu][c][0])))] if n}
            if L:
                out[d] = [k1(add([H[a] for a in L])), pct(add([A0[a] for a in L])), k1(add([M[a] for a in L])), "s4u", "202501", "" if [d.split()[-1]] == list(L) else "·".join(L).replace(".", "·")]

    def seoul_all():
        S = seoul()
        for d in of("서울"):
            A = [c for c in match(HD, d) if all(c in m for m in S)]
            if A:
                hm = [add([m[c][0] for c in A]) for m in S]
                out[d] = [k1([x / 12 for x in add(hm)]), pct(add([m[c][1] for c in A for m in S])), k1([sum(h[i] for i in MEAL) / 6 for h in hm]), "seoul", MONTHS[0], lab(HD, d, A)]

    def busan_all():
        B = cached("busan.json", busan)
        for d in of("부산"):
            A = [c for c in match(HD, d) if c in B["d"]]
            if A:
                hm = [add([B["d"][c][0][m] for c in A]) for m in range(12)]
                out[d] = [k1([x / 12 for x in add(hm)]), pct(add([B["d"][c][1] for c in A])) + pct(add([B["d"][c][2] for c in A])), k1([sum(h[i] for i in MEAL) / 6 for h in hm]), "busan", B["months"][0], lab(HD, d, A)]

    def sale_all():
        R = cached("sale2025.json", sale_rows)
        for k, D in R.items():
            sale["avg"][k] = sale_of([x for L in D.values() for x in L])
            for d in of("서울"):
                A = [c for c in match(HD, d) if c in D]
                v = A and sale_of([x for c in A for x in D[c]])
                if v:
                    sale["d"].setdefault(d, {"n": lab(HD, d, A)})[k] = v

    for f in (daegu_all, seoul_all, busan_all, sale_all):
        t = time.time()
        try:
            f()
        except Exception as e:  # 한 지역이 안 되어도 나머지는 올림
            print("::warning::%s 실패: %s %s" % (f.__name__, type(e).__name__, str(e)[:120]))
        print("%s %.0f초" % (f.__name__, time.time() - t))
    if not out:
        raise SystemExit("사람 수를 하나도 못 받아 올리지 않음(지금 사이트를 그대로 둠)")
    for n, v in (("people.json", out), ("sale.json", sale)):
        with open(os.path.join(OUT, n), "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
    for r in ("대구", "서울", "부산"):
        L = of(r)
        print("%s: 동 %d곳 가운데 사람 수 %d곳, 매출 %d곳. 빠진 곳 %s" % (r, len(L), sum(k in out for k in L), sum(k in sale["d"] for k in L), [k.split(" ", 1)[1] for k in L if k not in out][:12]))


if __name__ == "__main__":
    sys.exit(main())
