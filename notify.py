# -*- coding: utf-8 -*-
"""
새로 들어온 가게가 있을 때 휴대폰으로 소리 나는 알림 보내기 (GitHub Actions용).
NEW_TOTAL 이 1 이상일 때만 보냄. 메시지엔 건수와 사이트 주소만 (대표자·가게 이름 없음).
ALERT_TEXT 가 있으면 그 내용(오류·차단·용량 등 알아야 할 점)을 보냄.

시크릿이 들어 있는 방법만 씀 (둘 다 있으면 둘 다 보냄)
  ntfy 앱:     NTFY_TOPIC (앱에서 구독할 주소 이름, 남이 못 맞히게 길게)
  텔레그램 봇: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

import run_log

SITE_URL = os.environ.get("SITE_URL") or "https://res.k-apts.co.kr/"


def env(k):
    return (os.environ.get(k) or "").strip()


def http(req):
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError("%s (%s): %s" % (req.full_url.split("/")[2], e.code, e.read().decode("utf-8", "replace")[:200]))


def message():
    total, mine = int(env("NEW_TOTAL") or 0), int(env("NEW_MINE") or 0)
    lines = ["새로 들어온 가게 %d건" % total]
    if mine != total:
        lines.append("그중 %s %d건" % (env("REGIONS") or "대구", mine))
    if env("NEW_NAMED") and int(env("NEW_NAMED")) < total:
        lines.append("사장 이름은 %d건 확인했고, 나머지는 이어서 채워요" % int(env("NEW_NAMED")))
    if env("RUN_AT"):
        lines.append("%s 갱신" % env("RUN_AT")[11:16])
    return "\n".join(lines)


def ntfy_send(text):
    body = {"topic": env("NTFY_TOPIC"), "title": "모두의 점빵", "message": text,
            "priority": 4, "tags": ["bell"], "click": SITE_URL}
    http(urllib.request.Request("https://ntfy.sh/", data=json.dumps(body).encode("utf-8"), method="POST",
                                headers={"Content-Type": "application/json"}))


def telegram_send(text):
    data = urllib.parse.urlencode({"chat_id": env("TELEGRAM_CHAT_ID"),
                                   "text": "[모두의 점빵] " + text + "\n" + SITE_URL}).encode()
    r = json.loads(http(urllib.request.Request(
        "https://api.telegram.org/bot%s/sendMessage" % env("TELEGRAM_BOT_TOKEN"), data=data, method="POST")))
    if not r.get("ok"):
        raise RuntimeError("텔레그램 실패: %s" % r)


def compose():
    """보낼 글."""
    if env("TEST") == "1":
        return "시험 알림이에요. 앞으로 새로 들어온 가게가 있을 때 이렇게 알려 드릴게요."
    if env("ALERT_TEXT"):
        return "⚠ 확인 필요\n" + env("ALERT_TEXT")
    return env("NOTE_TEXT") or message()


def main():
    test = env("TEST") == "1"
    alert = env("ALERT_TEXT")
    note = env("NOTE_TEXT")  # 확인할 일은 아니고 알려 주기만 하는 글
    if not test and not alert and not note and int(env("NEW_TOTAL") or 0) < 1:
        print("새로 들어온 건이 없어 알림을 보내지 않아요.")
        return 0
    channels = []
    if env("NTFY_TOPIC"):
        channels.append(("ntfy", ntfy_send))
    if env("TELEGRAM_BOT_TOKEN") and env("TELEGRAM_CHAT_ID"):
        channels.append(("텔레그램", telegram_send))
    if not channels:
        print("알림 시크릿이 없어 건너뜀 (NTFY_TOPIC 또는 TELEGRAM_BOT_TOKEN·TELEGRAM_CHAT_ID).")
        return 0
    text = compose()
    sent = []
    for name, fn in channels:
        try:
            fn(text)
            sent.append(name)
            run_log.alert(name, text, True)
        except Exception as e:
            print("::warning::알림 실패 %s: %s" % (name, e))
            run_log.alert(name, text, False, str(e))
    print("보냄: %s" % (", ".join(sent) or "없음"))
    return 0 if sent else 1


if __name__ == "__main__":
    sys.exit(main())
