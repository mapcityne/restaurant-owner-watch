# -*- coding: utf-8 -*-
"""
사이트를 올리기 직전에 화면(site/*.html)에 '우리 코드만 실행' 설정(CSP)을 넣음 (GitHub Actions용, log-config.js를 만든 뒤에 부름).
화면 안의 <script> 내용으로 지문(sha256)을 계산해 넣으므로, 화면 코드를 고쳐도 여기는 손댈 것이 없음.
단, 태그 안에 onclick="…" 같은 코드를 쓰거나 다른 사이트의 그림·스크립트·주소를 새로 쓰면 막히니 아래 POLICY를 같이 고칠 것.
문제가 있으면 설정 없이 그대로 올림(사이트가 안 열리는 것보다 나음).
"""
import base64
import hashlib
import os
import re

import run_log  # noqa: F401  (작업 이력에 남김)

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
PAGES = ("index.html", "ljh.html")
MARK = '<meta charset="utf-8">'
POLICY = ("default-src 'none'; script-src 'self' %s; style-src 'unsafe-inline'; img-src 'self' data: blob:; "
          "connect-src 'self' %s; base-uri 'none'; form-action 'self'")


def log_url(site):
    try:
        with open(os.path.join(site, "log-config.js"), encoding="utf-8") as f:
            m = re.search(r'LOG_URL="(https?://[A-Za-z0-9.:-]+)"', f.read())
        return m.group(1) if m else ""
    except OSError:
        return ""


def apply(html, url):
    if "Content-Security-Policy" in html:
        return html
    codes = re.findall(r"<script>(.*?)</script>", html.replace("\r\n", "\n"), re.S)
    if not codes or html.count(MARK) != 1:
        raise ValueError("화면 모양이 예상과 다름")
    if re.search(r"<[a-z][^<>]*\son[a-z]+\s*=\s*[\"']", re.sub(r"<script>.*?</script>", "", html, flags=re.S)):
        raise ValueError("태그 안에 바로 쓴 코드(onclick 등)가 있음")
    sha = " ".join("'sha256-%s'" % base64.b64encode(hashlib.sha256(c.encode("utf-8")).digest()).decode() for c in codes)
    meta = '<meta http-equiv="Content-Security-Policy" content="%s">' % (POLICY % (sha, url)).replace(" ;", ";")
    return html.replace(MARK, MARK + "\n" + meta)


def main(site=SITE):
    for name in PAGES:
        path = os.path.join(site, name)
        try:
            with open(path, encoding="utf-8", newline="") as f:
                html = apply(f.read(), log_url(site))
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(html)
            print("외부 코드 차단 설정 넣음:", name)
        except Exception as ex:
            print("::warning::%s에 외부 코드 차단 설정을 못 넣음: %s" % (name, ex))


if __name__ == "__main__":
    main()
