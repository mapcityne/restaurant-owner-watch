# -*- coding: utf-8 -*-
"""
관리자 페이지(store.k-apts.co.kr/ljh.html)를 모두의 점빵 관리자 페이지(site/ljh.html)에서 만듦 → area-site/public/ljh.html, ljh.js
기록은 이 사이트만의 저장소(D1 store-log)에 따로 쌓임. 모두의 점빵에만 있는 메뉴(수집·호출 이력, 의견, 소식, 엑셀)는 숨김.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
HIDE = '<style>nav.menu,.reqs,.tabs [data-t="xl"],.tile:has(#tXl),#kind option[value="xl"],#kind option[value="search"]{display:none!important}</style>'


def main():
    with open(os.path.join(HERE, "..", "site", "ljh.html"), encoding="utf-8") as f:
        h = f.read()
    h, n = re.subn(r"모두의 <i>점빵</i>|모두의 점빵", "상권분석", h)
    m = re.search(r'<script src="log-config\.js"></script>\s*<script>(.*?)</script>', h, re.S)
    if n < 3 or not m or h.count("<script") != 2:
        raise SystemExit("관리자 페이지 모양이 달라져서 만들지 못함(site/ljh.html을 확인)")
    h = h[:m.start()] + '<script src="ljh.js"></script>' + h[m.end():]
    h = h.replace("</head>", '<meta name="robots" content="noindex,nofollow">' + HIDE + "</head>", 1)
    for name, v in (("ljh.html", h), ("ljh.js", "window.LOG_URL=location.origin;\nlocalStorage.setItem('jrg-boss','1');\n" + m.group(1))):
        with open(os.path.join(HERE, "public", name), "w", encoding="utf-8") as f:
            f.write(v)
    print("관리자 페이지 만듦")


if __name__ == "__main__":
    main()
