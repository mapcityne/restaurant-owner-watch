# -*- coding: utf-8 -*-
"""
정부 서버(식품안전나라)에 접속이 되는 컴퓨터인지 먼저 확인 (GitHub Actions용). 자료는 요청하지 않고 연결만 해 봄.
결과(GITHUB_OUTPUT)
  retry=1   접속 안 됨 → 이번 회차는 아무것도 안 하고 바로 다른 컴퓨터로 다시 부름
  no_gov=1  접속 안 됨 + (화면만 반영이거나 다시 부르기를 다 씀) → 조회 없이 지난 기록으로 화면만 올림
"""
import os
import socket
import time

import run_log

HOST = ("openapi.foodsafetykorea.go.kr", 80)
MAX_TRY = 6  # 이만큼 다시 불러도 안 되면 알림을 보내고 평소 간격으로 돌아감(12/29~30 접속 실패가 67번 중 16번이라 3 → 6)


def reachable(tries=3, timeout=10):
    for i in range(tries):
        t0 = time.time()
        try:
            socket.create_connection(HOST, timeout=timeout).close()
            run_log.call("net", "연결만 해 보기", True, time.time() - t0)
            return True
        except OSError as ex:
            run_log.call("net", "연결만 해 보기", False, time.time() - t0, err=run_log.why(ex), raw=run_log.raw_of(ex))
            print("접속 %d번째 실패: %s" % (i + 1, ex))
            if i < tries - 1:
                time.sleep(3)
    return False


def decide(ok, quick, n):
    """(retry, no_gov)"""
    if ok:
        return "", ""
    if quick or n >= MAX_TRY:
        return "", "1"
    return "1", ""


def main():
    n = os.environ.get("TRY", "0")
    n = int(n) if n.isdigit() else 0
    ok = reachable()
    retry, no_gov = decide(ok, os.environ.get("QUICK") == "1", n)
    print("정부 서버 접속: %s (다시 부른 횟수 %d)%s" % (
        "됨" if ok else "안 됨", n, " → 다른 컴퓨터로 다시 부름" if retry else " → 지난 기록으로 화면만 올림" if no_gov else ""))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("retry=%s\nno_gov=%s\n" % (retry, no_gov))


if __name__ == "__main__":
    main()
