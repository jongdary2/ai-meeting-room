#!/usr/bin/env python3
"""relay.py 로컬 검증 — zai 패스스루(브라우저 키 전달), 토큰 검증, 프리플라이트 확인.

ZAI_API_KEY 는 부모 프로세스 환경에만 있고, 릴레이 자식 프로세스에는 넘기지 않는다.
(= 서버에 키를 저장하지 않는 패스스루 경로를 검증)
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8891
BASE = "http://127.0.0.1:%d" % PORT
TOKEN = "test-relay-token"
ORIGIN = "https://jongdary2.github.io"
KEY = os.environ.get("ZAI_API_KEY", "")

child_env = dict(os.environ)
child_env.pop("ZAI_API_KEY", None)  # 서버 키 없음 = 패스스루만 가능
child_env.update({"RELAY_TOKEN": TOKEN, "ALLOW_ORIGIN": ORIGIN})

proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "relay", "relay.py"), str(PORT)],
                        env=child_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
try:
    for _ in range(30):
        try:
            urllib.request.urlopen(BASE + "/", timeout=1)
        except urllib.error.HTTPError:
            break
        except Exception:
            time.sleep(0.2)

    def req(method, path, body=None, headers=None):
        h = {"Origin": ORIGIN}
        if headers:
            h.update(headers)
        data = json.dumps(body).encode() if body is not None else None
        if data:
            h["Content-Type"] = "application/json"
        r = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(r, timeout=60) as resp:
                return resp.status, dict(resp.headers), resp.read(400)
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read(400)

    print("== 1) preflight /zai ==")
    st, hd, _ = req("OPTIONS", "/zai/chat/completions", None, {
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type,x-provider-key"})
    print(" status", st, "| allow-origin:", hd.get("Access-Control-Allow-Origin"),
          "| allow-headers:", hd.get("Access-Control-Allow-Headers"))

    print("== 2) 토큰 없음 ==")
    st, _, b = req("POST", "/zai/chat/completions", {"model": "glm-4.7-flash", "messages": []},
                   {"X-Provider-Key": KEY})
    print(" status", st, b[:120].decode())

    print("== 3) 토큰 있음 + X-Provider-Key 없음 ==")
    st, _, b = req("POST", "/zai/chat/completions", {"model": "glm-4.7-flash", "messages": []},
                   {"Authorization": "Bearer " + TOKEN})
    print(" status", st, b[:120].decode())

    print("== 4) 패스스루 실제 호출 (키 있음:", bool(KEY), ") ==")
    if KEY:
        st, _, b = req("POST", "/zai/chat/completions",
                       {"model": "glm-4.7-flash",
                        "messages": [{"role": "user", "content": "한 문장으로 인사해라."}],
                        "max_tokens": 40, "thinking": {"type": "disabled"}},
                       {"Authorization": "Bearer " + TOKEN, "X-Provider-Key": KEY})
        print(" status", st)
        print(" body", b[:400].decode())
    else:
        print(" skip (ZAI_API_KEY 없음)")

    print("== 5) 기존 경로 보존 확인: /nvidia (서버 키 없음) ==")
    st, _, b = req("POST", "/nvidia/chat/completions", {"model": "x", "messages": []},
                   {"Authorization": "Bearer " + TOKEN})
    print(" status", st, b[:120].decode())
finally:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
