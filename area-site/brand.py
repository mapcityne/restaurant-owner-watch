# -*- coding: utf-8 -*-
"""
공정거래위원회 가맹정보(정보공개서)에서 음식 브랜드별 가맹점 수, 폐점률, 평균 매출, 창업비를 받음 → public/data/brand.json
python brand.py probe : 쓸 수 있는지만 확인(열쇠는 찍지 않음)
"""
import json
import os
import sys
import urllib.parse
import urllib.request

BASE = "https://apis.data.go.kr/1130000/"
STAT = "FftcBrandFrcsStatsService/getBrandFrcsStats"   # 가맹점 수, 새로 연 곳, 계약 종료·해지, 명의 변경, 평균 매출
IND = "FftcIndutyFrcsCntOpclStatsService/getIndutyFrcsCntOpclStats"  # 업종별 개점률, 폐점률
COST = "FftcBrandFntnStatsService/getBrandFntnStats"   # 가맹비, 교육비, 보증금, 그 밖의 비용


def call(path, **q):
    key = os.environ["DATA_GO_KR_KEY"]
    u = BASE + path + "?" + urllib.parse.urlencode(dict(q, resultType="json", _type="json")) + "&serviceKey=" + (key if "%" in key else urllib.parse.quote(key, safe=""))
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except OSError as e:
        return 0, type(e).__name__


def probe():
    for p in (STAT, COST, IND):
        for y in (2024, 2025):
            s, t = call(p, pageNo=1, numOfRows=3, yr=y, jngBizCrtraYr=y)
            print(p.split("/")[1], y, s, t.replace(os.environ["DATA_GO_KR_KEY"], "***")[:1200].replace('\n', ''))


if __name__ == "__main__":
    sys.exit(probe())
