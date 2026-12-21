# -*- coding: utf-8 -*-
"""
GitHub Actions용: 조회 → 명부 → 결과를 비밀번호로 암호화해 site/data.enc.json 으로 저장.
환경변수: FSK_API_KEY(식품안전나라 인증키), APP_PASSWORD(화면 비밀번호),
          REGIONS(명부 지역, 쉼표로. 기본 '대구'), DATA_DIR(기록 저장 폴더)
"""
import base64
import datetime as dt
import json
import os
import sys

os.environ.setdefault("DATA_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "state"))
import owner_watch as ow  # noqa: E402
from cryptography.hazmat.primitives import hashes  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC  # noqa: E402

ITER = 200000
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site", "data.enc.json")


def encrypt(obj, password):
    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(password.encode("utf-8"))
    ct = AESGCM(key).encrypt(iv, json.dumps(obj, ensure_ascii=False).encode("utf-8"), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "iter": ITER, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


def main():
    password = os.environ.get("APP_PASSWORD", "")
    if not password or not os.environ.get("FSK_API_KEY"):
        sys.exit("FSK_API_KEY, APP_PASSWORD 시크릿이 필요합니다.")
    cfg = ow.load_config()
    cfg["regions"] = [r.strip() for r in os.environ.get("REGIONS", "대구").split(",") if r.strip()]
    cfg["roster_regions"] = cfg["regions"]
    cfg["site_delay_sec"] = 2.0
    # 화면만 빨리 바꿀 때: 사이트 이름 확인·명부 없이 정부 목록만 받아 바로 올림
    cfg["site_lookup"] = os.environ.get("QUICK") != "1"
    ow.save_config(cfg)  # run_* 함수들이 설정 파일을 다시 읽으므로 저장
    log = []
    if os.environ.get("SKIP_ROSTER") != "1" and os.environ.get("QUICK") != "1" and ow.load_config().get("edition") != "simple":
        log.append(ow.run_roster_safe())
    log.append(ow.run_poll_safe())
    # 간편판: 기존 대표자 이름 확보용 전국 명부를 뒤에서 조금씩 채움(화면 목록엔 안 나옴)
    if os.environ.get("QUICK") != "1" and os.environ.get("SKIP_ROSTER") != "1" and ow.load_config().get("edition") == "simple":
        m = ow.run_fill_safe()
        if m:
            log.append(m)
    if ow.STATE.get("last_error"):
        log.append("오류: " + ow.STATE["last_error"])
    # 확인한 시각을 모두 남겨 둠(새 건이 0건인 회차도 화면 목록에 보이게)
    runs_path = os.path.join(ow.DATA_DIR, "runs.json")
    try:
        with open(runs_path, encoding="utf-8") as f:
            runs = json.load(f)
    except Exception:
        runs = []
    if ow.STATE.get("last_poll"):
        t = ow.STATE["last_poll"][:16]
        if t not in runs:
            runs.append(t)
    runs = sorted(r for r in runs if r >= "2026-12-20")[-200:]  # 12/20부터 기록
    with open(runs_path, "w", encoding="utf-8") as f:
        json.dump(runs, f)
    rows = ow.query_events({})
    keep = ["lcns_no", "chng_dt", "bssh_nm", "induty", "addr", "owner_prev", "owner_now", "status",
            "instt", "name_before", "detected_at", "is_new", "region", "check_tries", "source"]
    payload = {
        "updated": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "regions": cfg["regions"],
        "edition": ow.load_config().get("edition", "compare"),
        "region_list": list(ow.REGIONS),
        "log": log,
        "runs": runs,
        "rows": [{k: r.get(k) for k in keep} for r in rows],
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(encrypt(payload, password), f)
    # 이번 갱신에서 새로 들어온 건수 → 알림 단계(notify.py)로 넘김
    last = ow.STATE.get("last_poll") or ""
    fresh = [r for r in rows if last and r.get("is_new") and (r.get("detected_at") or "") == last]
    mine = [r for r in fresh if ow.region_of(r.get("addr")) in cfg["regions"]]
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write("new_total=%d\nnew_mine=%d\nrun_at=%s\n" % (len(fresh), len(mine), last[:16]))
    print("이번 갱신 새로 들어온 건: %d건 (%s %d건)" % (len(fresh), ",".join(cfg["regions"]), len(mine)))
    print("\n".join(str(x) for x in log))
    print("저장:", OUT, len(rows), "건")


if __name__ == "__main__":
    main()
