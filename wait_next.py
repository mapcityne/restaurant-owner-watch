# -*- coding: utf-8 -*-
"""
다음 갱신을 부를 때까지 기다리기 (GitHub Actions의 next 단계용).
  평소: 낮 18분, 저녁 8시~새벽 6시(한국 시간)는 다음 짝수 시 정각까지
  새 가게 이름이 남았으면(MODE=names): 밤에도 쉬지 않고 바로 다음 회차. 제한당한 뒤(slow)는 13분 간격
  새 건이 몰리는 시간(owner_watch.WATCH_WINDOWS): 3분마다 정부 API에 어제·오늘치만 물어보고, 새 건이 보이면 바로 끝냄.
    정부 서버에 접속이 안 되는 컴퓨터면 바로 끝내고 다음 회차(다른 컴퓨터)로 넘김
업체검색 사이트에는 요청하지 않음.
"""
import datetime as dt
import os
import time

import net_check
import owner_watch as ow
import run_log

REST = 1080          # 평소 쉬는 시간(초)
SLOW_REST = 540      # 천천히: 20곳 확인(약 4분)까지 더해 13분 남짓
WATCH_EVERY = 180
MAX_FAIL = 3         # 접속은 되는데 조회가 연달아 이만큼 실패하면 감시를 접고 다음 회차로


def rest_seconds(now, mode):
    if mode == "names":
        return 0
    if mode == "slow":
        return SLOW_REST
    if mode == "retry":
        return REST
    if now.hour >= 20 or now.hour < 6:
        return max(REST, ((2 - now.hour % 2) * 60 - now.minute) * 60)
    return REST


def next_window_start(now):
    """오늘 남은 감시 시간 중 가장 가까운 시작 시각(없으면 None)."""
    starts = [now.replace(hour=int(a[:2]), minute=int(a[3:]), second=0, microsecond=0) for a, _ in ow.WATCH_WINDOWS]
    return min((t for t in starts if t > now), default=None)


def count_recent(key, now):
    return len(ow.owner_keys(ow.fetch_changes(key, ow.peek_since())))


def can_connect():
    """정부 서버에 연결만 해 봄(API 호출 횟수에 안 들어감). 안 되는 컴퓨터는 기다려도 계속 안 되므로 25초 안에 판단."""
    return net_check.reachable(tries=2, timeout=10)


def wait(mode, seen, key, clock=dt.datetime.now, sleep=time.sleep, count=count_recent, connect=can_connect):
    """기다린 이유를 돌려줌."""
    end = clock() + dt.timedelta(seconds=rest_seconds(clock(), mode))
    fails = 0
    while True:
        now = clock()
        win = ow.watch_window(now) if mode == "" and key else None
        if win:
            # 접속이 안 되는 컴퓨터면 조회를 되풀이하지 않고 바로 다른 컴퓨터로 (12/23 낮에 17분 동안 감시를 못 함)
            # 단, 앞 회차도 정부 자료를 못 받았으면(seen 없음) 서버 자체 문제일 수 있어 3분 간격으로 MAX_FAIL번까지 기다려 봄
            linked = connect()
            if not linked and seen is not None:
                return "정부 서버 접속이 안 돼 바로 다른 컴퓨터로"
            try:
                if not linked:
                    raise ConnectionError
                n = count(key, now)
                fails = 0
                if seen is not None and n > seen:
                    return "새 건 보임(%d → %d)" % (seen, n)
                seen = n if seen is None else seen
            except Exception as ex:
                fails += 1
                print("새 건 확인 실패 %d번째: %s" % (fails, type(ex).__name__), flush=True)
                if fails >= MAX_FAIL:
                    return "새 건 확인이 계속 안 돼 다음 회차로"
            left = (win[1] - clock()).total_seconds()
            sleep(max(1, min(WATCH_EVERY, left)))  # 시간이 끝나면 아래에서, 원래 쉴 시각이 지났는지 보고 끝냄
            continue
        if now >= end:
            return "쉬는 시간 끝"
        start = next_window_start(now) if mode == "" and key else None
        until = min(end, start) if start else end
        sleep(max(1, (until - now).total_seconds()))


def main():
    mode, seen = os.environ.get("MODE", ""), os.environ.get("TODAY_SEEN", "")
    print("다음 회차 방식: %s, 어제·오늘 대표자 변경 %s건" % (mode or "평소", seen or "?"), flush=True)
    fmt = lambda t: t.strftime("%Y-%m-%d %H:%M:%S")
    until = dt.datetime.now() + dt.timedelta(seconds=rest_seconds(dt.datetime.now(), mode))

    def rest(sec):
        """쉬기 전에 다음에 부를 시각과 그동안 확인한 것을 관리자 '호출 이력'에 알림."""
        t = dt.datetime.now() + dt.timedelta(seconds=sec)
        run_log.waiting(fmt(t), fmt(max(t, until)), mode=mode)
        time.sleep(max(0, (t - dt.datetime.now()).total_seconds()))
    why = wait(mode, int(seen) if seen.isdigit() else None, os.environ.get("FSK_API_KEY", "").strip(), sleep=rest)
    print(why, flush=True)
    now = fmt(dt.datetime.now())
    run_log.waiting(now, now, why, mode)


if __name__ == "__main__":
    main()
