# -*- coding: utf-8 -*-
"""
원본 보관과 백업 (GitHub Actions용). 저장소가 공개라 모두 APP_PASSWORD로 암호화해 Releases에 올림.

  원본: 어제까지 새로 들어온 정부 자료(raw_log)를 날짜별 파일로      → archive-2026 / raw-2026-12-22.enc
  백업: 기록(state) 전체를 7일에 한 번, 최근 것 4번치만 남김          → backup / state-2026-12-22.part1.enc …

풀어 보기 (비밀번호는 그 파일을 만들 때의 APP_PASSWORD. 비밀번호를 바꿔도 옛 파일은 옛 비밀번호로 풀림)
  python archive.py open raw-2026-12-22.enc out.jsonl
  python archive.py open state-2026-12-22.part1.enc state-2026-12-22.part2.enc … state.tar
"""
import datetime as dt
import gzip
import json
import os
import re
import sqlite3
import subprocess
import sys
import tarfile
import tempfile

import collect_log
import run_log  # noqa: F401  (작업 이력에 남김)
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

STATE = os.environ.get("DATA_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
DB_PATH = os.path.join(STATE, "watch.db")
MAGIC, ITER = b"JBPA1", 200000
PART = 40 * 1024 * 1024   # 한 파일 크기 한도(구글 Apps Script가 한 번에 50MB까지만 받을 수 있어 그보다 작게)
BACKUP_DAYS, BACKUP_KEEP = 7, 4
BACKUP_TAG = "backup"


def _key(password, salt):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(password.encode("utf-8"))


def seal(data, password):
    salt, iv = os.urandom(16), os.urandom(12)
    return MAGIC + salt + iv + AESGCM(_key(password, salt)).encrypt(iv, data, MAGIC)


def unseal(blob, password):
    n = len(MAGIC)
    if blob[:n] != MAGIC:
        raise ValueError("이 프로그램이 만든 파일이 아닙니다.")
    return AESGCM(_key(password, blob[n:n + 16])).decrypt(blob[n + 16:n + 28], blob[n + 28:], MAGIC)


def gh(*args):
    r = subprocess.run(("gh",) + args, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("gh %s: %s" % (" ".join(args[:2]), (r.stderr or r.stdout).strip()[:200]))
    return r.stdout


def ensure_release(tag, title):
    try:
        gh("release", "view", tag, "--json", "tagName")
    except RuntimeError as ex:
        if "not found" not in str(ex):
            raise
        gh("release", "create", tag, "--title", title, "--latest=false",
           "--notes", "자동으로 쌓는 보관 파일입니다(암호화됨). 여는 방법은 archive.py 맨 위에 있습니다.")


def upload(tag, title, name, blob):
    ensure_release(tag, title)
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, name)
        with open(path, "wb") as f:
            f.write(blob)
        gh("release", "upload", tag, path, "--clobber")
    print("올림: %s/%s (%.0f KB)" % (tag, name, len(blob) / 1024))


def get_meta(con, k):
    r = con.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return r[0] if r else None


def set_meta(con, k, v):
    con.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, v))
    con.commit()


def daily(con, password, today, done_rows):
    """마지막으로 올린 날 다음부터 어제까지. 오늘 것은 아직 더 들어오므로 내일 올림."""
    done = get_meta(con, "raw_done") or ""
    days = [r[0] for r in con.execute(
        "SELECT DISTINCT substr(first_seen,1,10) d FROM raw_log WHERE d>? AND d<? ORDER BY d", (done, today))]
    for d in days:
        rows = con.execute("SELECT src, first_seen, raw FROM raw_log WHERE first_seen>=? AND first_seen<? "
                           "ORDER BY src, first_seen, h", (d, d + "~")).fetchall()
        text = "".join('{"src":%s,"seen":%s,"row":%s}\n' % (json.dumps(s), json.dumps(t), raw) for s, t, raw in rows)
        upload("archive-" + d[:4], "원본 보관 " + d[:4], "raw-%s.enc" % d, seal(gzip.compress(text.encode("utf-8")), password))
        print("원본 %s: %d건" % (d, len(rows)))
        done_rows.append((collect_log.stamp(), "archive", len(rows), None, 1, "%s 하루치" % d))
        set_meta(con, "raw_done", d)


def backup(con, password, today, done_rows):
    last = get_meta(con, "backup_at")
    if last and (dt.date.fromisoformat(today) - dt.date.fromisoformat(last)).days < BACKUP_DAYS:
        return
    with tempfile.TemporaryDirectory() as d:
        snap = os.path.join(d, "watch.db")
        dst = sqlite3.connect(snap)
        con.backup(dst)
        dst.close()
        tar_path = os.path.join(d, "state.tar.gz")
        with tarfile.open(tar_path, "w:gz", compresslevel=6) as t:
            t.add(snap, "watch.db")
            for name in ("runs.json", "alerts.json"):
                if os.path.exists(os.path.join(STATE, name)):
                    t.add(os.path.join(STATE, name), name)
        with open(tar_path, "rb") as f:
            data = f.read()
    parts = [data[i:i + PART] for i in range(0, len(data), PART)]
    for i, p in enumerate(parts, 1):
        upload(BACKUP_TAG, "전체 백업", "state-%s.part%d.enc" % (today, i), seal(p, password))
    # 새 백업이 다 올라간 뒤에만 오래된 것을 지움
    names = [a["name"] for a in json.loads(gh("release", "view", BACKUP_TAG, "--json", "assets"))["assets"]]
    day = lambda n: (re.fullmatch(r"state-(\d{4}-\d\d-\d\d)\.part\d+\.enc", n) or [None, None])[1]
    keep = sorted({day(n) for n in names if day(n)})[-BACKUP_KEEP:]
    for n in names:
        if day(n) and day(n) not in keep:
            gh("release", "delete-asset", BACKUP_TAG, n, "--yes")
            print("오래된 백업 지움:", n)
    set_meta(con, "backup_at", today)
    done_rows.append((collect_log.stamp(), "backup", None, None, 1, "%.0fMB, 파일 %d개" % (len(data) / 1024 / 1024, len(parts))))


def main():
    password = os.environ.get("APP_PASSWORD", "")
    if not password:
        sys.exit("APP_PASSWORD 시크릿이 필요합니다.")
    today = dt.date.today().isoformat()
    con = sqlite3.connect(DB_PATH, timeout=30)
    bad, done_rows = [], []
    for name, src, fn in (("원본 보관", "archive", daily), ("전체 백업", "backup", backup)):
        try:
            fn(con, password, today, done_rows)
        except Exception as ex:  # 한쪽이 안 돼도 다른 쪽은 함. 다음 회차에 다시 시도
            print("::warning::%s 실패: %s" % (name, ex))
            bad.append(name)
            done_rows.append((collect_log.stamp(), src, None, None, 0, "못 올림, 다음 회차에 다시"))
    if bad and get_meta(con, "archive_alert") != today:  # 알림은 하루 한 번만
        set_meta(con, "archive_alert", today)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write("alert_text=%s에 실패했어요. 자료는 임시 기록에 그대로 있고 다음 갱신 때 다시 올려요. 이 알림이 며칠 이어지면 확인이 필요해요.\n" % ", ".join(bad))
    con.close()
    if done_rows:
        collect_log.add(done_rows)


def open_files(paths, out):
    password = os.environ.get("APP_PASSWORD") or __import__("getpass").getpass("비밀번호: ")
    order = sorted(paths, key=lambda p: int((re.search(r"\.part(\d+)\.", p) or [0, 0])[1]))
    data = b""
    for p in order:
        with open(p, "rb") as f:
            data += unseal(f.read(), password)
    with open(out, "wb") as f:
        f.write(gzip.decompress(data))
    print("풀었어요:", out)


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "open":
        open_files(sys.argv[2:-1], sys.argv[-1])
    else:
        main()
