# -*- coding: utf-8 -*-
"""
다음 갱신을 부를 때까지 기다리기 (GitHub Actions의 next 단계용).
  평소: 낮 18분, 저녁 8시~새벽 6시(한국 시간)는 다음 짝수 시 정각까지
  새 가게 이름이 남았으면(MODE=names): 밤에도 쉬지 않고 바로 다음 회차. 제한당한 뒤(slow)는 13분 간격
  새 건이 몰리는 시간(owner_watch.WATCH_WINDOWS): 3분마다 정부 API에 오늘치만 1번 물어보고, 새 건이 보이면 바로 끝냄
업체검색 사이트에는 요청하지 않음.
"""
import datetime as dt
import os
import time

import owner_watch as ow

REST = 1080          # 평소 쉬는 시간(초)
SLOW_REST = 540      # 천천히: 20곳 확인(약 4분)까지 더해 13분 남짓
WATCH_EVERY = 180
MAX_FAIL = 3         # 이 컴퓨터에서 정부 서버 접속이 연달아 안 되면 감시를 접고 다음 회차(다른 컴퓨터)로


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


def count_today(key, now):
    return len(ow.owner_keys(ow.fetch_changes(key, now.strftime("%Y%m%d"))))


def wait(mode, seen, key, clock=dt.datetime.now, sleep=time.sleep, count=count_today):
    """기다린 이유를 돌려줌."""
    end = clock() + dt.timedelta(seconds=rest_seconds(clock(), mode))
    fails = 0
    while True:
        now = clock()
        win = ow.watch_window(now) if mode == "" and key else None
        if win:
            try:
                n = count(key, now)
                fails = 0
                if seen is not None and n > seen:
                    return "새 건 보임(%d → %d)" % (seen, n)
                seen = n if seen is None else seen
            except Exception as ex:
                fails += 1
                print("새 건 확인 실패 %d번째: %s" % (fails, type(ex).__name__), flush=True)
                if fails >= MAX_FAIL:
                    return "정부 서버 접속이 안 돼 다른 컴퓨터로"
            left = (win[1] - clock()).total_seconds()
            if left <= WATCH_EVERY:
                sleep(max(0, left))
                return "몰리는 시간 끝"
            sleep(WATCH_EVERY)
            continue
        if now >= end:
            return "쉬는 시간 끝"
        start = next_window_start(now) if mode == "" and key else None
        until = min(end, start) if start else end
        sleep(max(1, (until - now).total_seconds()))


def main():
    mode, seen = os.environ.get("MODE", ""), os.environ.get("TODAY_SEEN", "")
    print("다음 회차 방식: %s, 오늘 본 대표자 변경 %s건" % (mode or "평소", seen or "?"), flush=True)
    print(wait(mode, int(seen) if seen.isdigit() else None, os.environ.get("FSK_API_KEY", "").strip()), flush=True)


if __name__ == "__main__":
    main()
