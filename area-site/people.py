# -*- coding: utf-8 -*-
"""
대구시 서비스인구 통계(s4u.daegu.go.kr, 2025년 월별 엑셀)를 동마다 평균으로 줄임 → public/data/people.json
{동: [시간대별 천 명 24칸, 성·연령 % 12칸(10대 남, 10대 여, …), 달마다 점심·저녁 천 명 12칸]}
한 번 받은 파일은 people_cache/에 두고 다시 받지 않음. 이용 조건이 적혀 있지 않아 저장소에는 올리지 않음.
"""
import collections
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


def main():
    with open(os.path.join(OUT, "rows.json"), encoding="utf-8") as f:
        dongs = [r[0] for r in json.load(f)["rows"] if r[0].startswith("대구 ")]
    out = {}
    if get():
        H, A, M = read()
        by = collections.defaultdict(list)
        for n in H:
            by[name_of(n)].append(n)
        for d in dongs:
            k = d.split()[-1]
            g = re.fullmatch(r"(.+)동(\d)가", k)
            L = by.get(k)
            if g:  # 수성동4가 = 수성4가동. 없으면 칠성동2가 = 칠성동
                L = [n for n in H if re.fullmatch(re.escape(g[1]) + r"[\d·.,]*" + g[2] + r"[\d·.,]*가동", n)] or by.get(g[1] + "동")
            if L:
                s = lambda X, n: [sum(X[a][i] for a in L) for i in range(n)]
                a = s(A, 12)
                out[d] = [[round(x / 1000, 1) for x in s(H, 24)], [round(x / sum(a) * 100, 1) for x in a], [round(x / 1000, 1) for x in s(M, 12)]]
    else:
        raise SystemExit("서비스인구를 못 받아 올리지 않음(지금 사이트를 그대로 둠)")
    with open(os.path.join(OUT, "people.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("서비스인구: 동 %d곳 가운데 %d곳" % (len(dongs), len(out)))


if __name__ == "__main__":
    sys.exit(main())
