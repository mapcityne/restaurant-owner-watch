# -*- coding: utf-8 -*-
"""
회차 사이에 넘기는 기록(state 폴더)을 암호화해 state.enc 한 파일로 만들고, 다시 푸는 프로그램 (GitHub Actions용).
저장소가 공개라 GitHub 임시 저장 공간(cache)은 남이 꺼내 볼 수 있어서, 암호화한 파일만 넣음.

  python seal_state.py pack   state 폴더 → state.enc
  python seal_state.py open   state.enc → state 폴더

열쇠: 회차마다 새로 만든 무작위 열쇠로 잠그고, 그 열쇠를 아래 시크릿(정부 인증키)마다 따로 잠가 파일 앞에 넣음.
시크릿 중 하나만 그대로여도 풀리므로 인증키를 바꿔도 되지만, 셋을 한꺼번에 바꾸면 못 풂(하나씩, 갱신이 한 번 돈 뒤에 바꿀 것).
사이트 비밀번호(APP_PASSWORD)는 쓰지 않으니 언제 바꿔도 괜찮음.
"""
import json
import os
import struct
import subprocess
import sys

import run_log  # noqa: F401  (작업 이력에 남김)
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SECRETS = ("FSK_API_KEY", "DATA_GO_KR_KEY", "REB_KEY")
MAGIC, ITER, CHUNK = b"JBST1", 200000, 8 * 1024 * 1024
SRC, OUT = "state", "state.enc"


def keys():
    return [v for v in ((os.environ.get(k) or "").strip() for k in SECRETS) if len(v) >= 16]


def _kek(secret, salt):
    return AESGCM(PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(secret.encode("utf-8")))


def _aad(i, last):  # 조각의 순서가 바뀌거나 뒤가 잘리면 풀리지 않게
    return struct.pack(">QB", i, last)


def pack(src=SRC, out=OUT):
    secrets = keys()
    if not secrets:
        raise SystemExit("암호화에 쓸 시크릿이 없습니다: " + ", ".join(SECRETS))
    if not os.path.exists(os.path.join(src, "watch.db")):
        raise SystemExit("기록(watch.db)이 없어 저장하지 않습니다.")
    data_key, salt = os.urandom(32), os.urandom(16)
    wraps = []
    for s in secrets:
        iv = os.urandom(12)
        wraps.append((iv + _kek(s, salt).encrypt(iv, data_key, MAGIC)).hex())
    head = json.dumps({"salt": salt.hex(), "wraps": wraps}).encode()
    box, tmp = AESGCM(data_key), out + ".tmp"
    p = subprocess.Popen(["tar", "--zstd", "-cf", "-", "-C", src, "."], stdout=subprocess.PIPE)
    with open(tmp, "wb") as f:
        f.write(MAGIC + struct.pack(">I", len(head)) + head)
        i, cur = 0, p.stdout.read(CHUNK)
        while True:
            nxt = p.stdout.read(CHUNK) if cur else b""
            f.write(box.encrypt(struct.pack(">IQ", 0, i), cur, _aad(i, not nxt)))
            if not nxt:
                break
            i, cur = i + 1, nxt
    if p.wait():
        raise SystemExit("기록 묶기(tar) 실패")
    os.replace(tmp, out)
    print("기록 암호화: %.0f MB" % (os.path.getsize(out) / 1024 / 1024))


def unpack(src=OUT, out=SRC):
    with open(src, "rb") as f:
        if f.read(len(MAGIC)) != MAGIC:
            raise SystemExit("이 프로그램이 만든 파일이 아닙니다.")
        head = json.loads(f.read(struct.unpack(">I", f.read(4))[0]))
        salt, data_key = bytes.fromhex(head["salt"]), None
        for s in keys():
            kek = _kek(s, salt)
            for w in map(bytes.fromhex, head["wraps"]):
                try:
                    data_key = kek.decrypt(w[:12], w[12:], MAGIC)
                except InvalidTag:
                    pass
        if not data_key:
            raise SystemExit("기록을 풀 열쇠가 없습니다. 정부 인증키 시크릿을 한꺼번에 바꿨다면 하나를 예전 값으로 되돌려 주세요.")
        os.makedirs(out, exist_ok=True)
        box = AESGCM(data_key)
        p = subprocess.Popen(["tar", "--zstd", "-xf", "-", "-C", out], stdin=subprocess.PIPE)
        i, cur = 0, f.read(CHUNK + 16)
        while True:
            nxt = f.read(CHUNK + 16)
            try:
                p.stdin.write(box.decrypt(struct.pack(">IQ", 0, i), cur, _aad(i, not nxt)))
            except InvalidTag:
                p.kill()
                raise SystemExit("기록 파일이 깨졌습니다.")
            if not nxt:
                break
            i, cur = i + 1, nxt
        p.stdin.close()
        if p.wait():
            raise SystemExit("기록 풀기(tar) 실패")
    print("기록 풀기 완료")


if __name__ == "__main__":
    {"pack": pack, "open": unpack}[sys.argv[1]]()
