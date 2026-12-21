# -*- coding: utf-8 -*-
"""
새로 들어온 가게가 있을 때 휴대폰으로 알림 보내기 (GitHub Actions용).

  python notify.py send            # NEW_TOTAL 이 1 이상일 때만 보냄
  python notify.py kakao-connect   # 카카오 인가 코드(KAKAO_CODE)로 처음 연결 + 시험 메시지

알림 방법 (시크릿이 들어 있는 것만 씀, 둘 다 넣으면 둘 다 보냄)
  카카오톡 '나에게 보내기': KAKAO_REST_KEY, (켜 두었다면) KAKAO_CLIENT_SECRET
  텔레그램 봇:             TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

카카오 토큰은 몇 달마다 새로 바뀌므로, 받은 토큰은 APP_PASSWORD 로 암호화해
kakao/refresh.enc 에 두고 Actions 캐시로 다음 실행에 넘긴다(공개 저장소라 평문 저장 안 함).
메시지에는 건수와 사이트 주소만 넣는다(대표자 이름 등은 넣지 않음).
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SITE_URL = os.environ.get("SITE_URL") or "https://res.k-apts.co.kr/"
TOKEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kakao", "refresh.enc")
REDIRECT_URI = os.environ.get("KAKAO_REDIRECT_URI") or "https://res.k-apts.co.kr/kakao.html"


def env(k):
    return (os.environ.get(k) or "").strip()


def mask(v):
    if v:
        print("::add-mask::" + v)


def post(url, data, headers=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded;charset=utf-8",
                                          **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise RuntimeError("%s 실패 (%s): %s" % (url.split("/")[2], e.code, body[:300]))


# ---------- 카카오 토큰 보관 (암호화) ----------
def _key(salt):
    pw = env("APP_PASSWORD")
    if not pw:
        raise RuntimeError("APP_PASSWORD 시크릿이 필요합니다.")
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=100000).derive(pw.encode())


def save_refresh(token):
    salt, iv = os.urandom(16), os.urandom(12)
    ct = AESGCM(_key(salt)).encrypt(iv, token.encode(), None)
    os.makedirs(os.path.dirname(TOKEN_FILE), exist_ok=True)
    with open(TOKEN_FILE, "w") as f:
        f.write(base64.b64encode(salt + iv + ct).decode())
    set_output("kakao_saved", "1")


def load_refresh():
    try:
        raw = base64.b64decode(open(TOKEN_FILE).read().strip())
        return AESGCM(_key(raw[:16])).decrypt(raw[16:28], raw[28:], None).decode()
    except FileNotFoundError:
        return ""
    except Exception as e:
        print("::warning::저장된 카카오 토큰을 못 읽음(비밀번호가 바뀌었나요?): %s" % e)
        return ""


def set_output(k, v):
    p = env("GITHUB_OUTPUT")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write("%s=%s\n" % (k, v))


def kakao_token_params():
    d = {"client_id": env("KAKAO_REST_KEY")}
    if env("KAKAO_CLIENT_SECRET"):
        d["client_secret"] = env("KAKAO_CLIENT_SECRET")
    return d


def kakao_access_token():
    refresh = load_refresh() or env("KAKAO_REFRESH_TOKEN")
    if not refresh:
        raise RuntimeError("카카오 연결이 아직 안 됐어요. Actions의 '카톡 알림 연결'을 먼저 실행해 주세요.")
    r = post("https://kauth.kakao.com/oauth/token",
             {"grant_type": "refresh_token", "refresh_token": refresh, **kakao_token_params()})
    mask(r.get("access_token"))
    if r.get("refresh_token"):  # 만료가 가까우면 새 토큰을 줌 → 저장
        mask(r["refresh_token"])
        save_refresh(r["refresh_token"])
        print("카카오 토큰을 새로 받아 저장했어요.")
    return r["access_token"]


def kakao_send(text, access=None):
    access = access or kakao_access_token()
    tpl = {"object_type": "text", "text": text, "button_title": "사이트 열기",
           "link": {"web_url": SITE_URL, "mobile_web_url": SITE_URL}}
    r = post("https://kapi.kakao.com/v2/api/talk/memo/default/send",
             {"template_object": json.dumps(tpl, ensure_ascii=False)},
             {"Authorization": "Bearer " + access})
    if r.get("result_code") != 0:
        raise RuntimeError("카카오 메시지 실패: %s" % r)


def telegram_send(text):
    r = post("https://api.telegram.org/bot%s/sendMessage" % env("TELEGRAM_BOT_TOKEN"),
             {"chat_id": env("TELEGRAM_CHAT_ID"), "text": text + "\n" + SITE_URL})
    if not r.get("ok"):
        raise RuntimeError("텔레그램 실패: %s" % r)


def message():
    total, mine = int(env("NEW_TOTAL") or 0), int(env("NEW_MINE") or 0)
    regions = env("REGIONS") or "대구"
    when = env("RUN_AT")
    t = "[모두의 점빵] 새로 들어온 가게 %d건" % total
    if mine != total:
        t += "\n(그중 %s %d건)" % (regions, mine)
    if when:
        t += "\n%s 갱신" % when
    return t


def cmd_send():
    if int(env("NEW_TOTAL") or 0) < 1:
        print("새로 들어온 건이 없어 알림을 보내지 않아요.")
        return 0
    text, sent, fails = message(), [], []
    channels = []
    if env("KAKAO_REST_KEY"):
        channels.append(("카카오톡", kakao_send))
    if env("TELEGRAM_BOT_TOKEN") and env("TELEGRAM_CHAT_ID"):
        channels.append(("텔레그램", telegram_send))
    if not channels:
        print("알림 시크릿이 없어 건너뜀 (KAKAO_REST_KEY 또는 TELEGRAM_BOT_TOKEN).")
        return 0
    for name, fn in channels:
        try:
            fn(text)
            sent.append(name)
        except Exception as e:
            fails.append("%s: %s" % (name, e))
    print("보냄: %s" % (", ".join(sent) or "없음"))
    for f in fails:
        print("::warning::알림 실패 " + f)
    return 1 if fails and not sent else 0


def cmd_kakao_connect():
    code = env("KAKAO_CODE")
    if not env("KAKAO_REST_KEY"):
        sys.exit("KAKAO_REST_KEY 시크릿을 먼저 넣어 주세요.")
    if not code:
        sys.exit("인가 코드를 넣어 주세요.")
    if "code=" in code:  # 주소를 통째로 붙여 넣은 경우
        code = urllib.parse.parse_qs(urllib.parse.urlparse(code).query).get("code", [""])[0]
    mask(code)
    r = post("https://kauth.kakao.com/oauth/token",
             {"grant_type": "authorization_code", "redirect_uri": REDIRECT_URI, "code": code,
              **kakao_token_params()})
    mask(r.get("access_token"))
    mask(r.get("refresh_token"))
    if "talk_message" not in (r.get("scope") or ""):
        print("::warning::'카카오톡 메시지 전송' 동의가 빠져 있어요. 동의항목을 켜고 다시 연결해 주세요.")
    save_refresh(r["refresh_token"])
    kakao_send("[모두의 점빵] 카톡 알림이 연결됐어요.\n앞으로 새로 들어온 가게가 있을 때만 알려 드릴게요.",
               r["access_token"])
    print("연결 완료, 시험 메시지를 보냈어요.")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "send"
    if what == "kakao-connect":
        cmd_kakao_connect()
    else:
        sys.exit(cmd_send())
