#!/usr/bin/env python3
"""relay.py 로컬 검증 — 7개 공급자 경로 · X-Provider-Key 우선순위 · 서버 키 폴백 · 토큰/프리플라이트.

시나리오
  A) 서버 키 없음  : 7경로 모두 503(도달해서 키 없음만 알림), 토큰 없으면 401, /health 는 전부 false
  B) 서버 키 있음  : 부모 환경의 ZAI_API_KEY 를 자식 릴레이에만 넘겨 /health zai=true,
                     /zai/chat/completions 을 glm-4.5-flash 로 실제 호출(200 또는 429)까지 확인
  C) 패스스루      : ZAI_API_KEY 없이 X-Provider-Key 로 보낸 요청도 업스트림까지 도달(401/200/429)

실행:  ZAI_API_KEY="$ZAI_API_KEY" python3 relay/test_relay.py
       (키가 없으면 실제 호출 부분은 건너뛴다)
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT_A, PORT_B = 8891, 8892
TOKEN = "test-relay-token"
ORIGIN = "https://jongdary2.github.io"
REAL_KEY = os.environ.get("ZAI_API_KEY", "")
PROVIDERS = ["zai", "gemini", "groq", "openrouter", "nvidia", "hasa", "exaone"]
FAIL = []


def boot(port, extra_env):
    env = dict(os.environ)
    for name in ["ZAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
                 "NVIDIA_API_KEY", "HASA_API_KEY", "EXAONE_API_KEY"]:
        env.pop(name, None)
    env.update({"RELAY_TOKEN": TOKEN, "ALLOW_ORIGIN": ORIGIN})
    env.update(extra_env)
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, "relay", "relay.py"), str(port)],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for _ in range(40):
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/health" % port, timeout=1)
        except urllib.error.HTTPError:
            return p
        except Exception:
            time.sleep(0.2)
    return p


def req(port, method, path, body=None, headers=None, timeout=70):
    h = {"Origin": ORIGIN}
    if headers:
        h.update(headers)
    data = json.dumps(body).encode() if body is not None else None
    if data:
        h["Content-Type"] = "application/json"
    r = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, dict(resp.headers), resp.read(600)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read(600)


def check(label, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + label + ((" · " + detail) if detail else ""))
    if not cond:
        FAIL.append(label)


def scenario_a():
    print("== A) 서버 키 없음 (port %d)" % PORT_A)
    p = boot(PORT_A, {})
    try:
        st, hd, _ = req(PORT_A, "OPTIONS", "/zai/chat/completions", None, {
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type,x-provider-key"})
        check("OPTIONS /zai → 204 + ACAO + allow x-provider-key",
              st == 204 and hd.get("Access-Control-Allow-Origin") == ORIGIN
              and "x-provider-key" in (hd.get("Access-Control-Allow-Headers") or ""))
        st, _, b = req(PORT_A, "POST", "/zai/chat/completions", {"model": "x", "messages": []})
        check("토큰 없음 → 401", st == 401, b.decode(errors="replace")[:200])
        st, _, b = req(PORT_A, "GET", "/health", headers={"Authorization": "Bearer " + TOKEN})
        ok = st == 200 and all(v is False for v in json.loads(b)["providers"].values())
        check("GET /health(토큰) → 200 · 모든 공급자 키 false", ok, b.decode(errors="replace")[:300])
        for prov in PROVIDERS:
            st, _, b = req(PORT_A, "POST", "/%s/chat/completions" % prov,
                           {"model": "x", "messages": []},
                           {"Authorization": "Bearer " + TOKEN}, timeout=30)
            check("/%s 토큰만(키 없음) → 503" % prov, st == 503, b.decode(errors="replace")[:300])
        st, _, b = req(PORT_A, "POST", "/unknownpath/chat/completions", {},
                       {"Authorization": "Bearer " + TOKEN}, timeout=10)
        check("모르는 경로 → 404(지원 목록 안내)", st == 404, b.decode(errors="replace")[:300])
    finally:
        p.terminate(); p.wait(timeout=5)


def scenario_b():
    print("== B) 서버 키 있음 — ZAI_API_KEY 를 릴레이 환경에만 주입 (port %d)" % PORT_B)
    if not REAL_KEY:
        print("  skip (부모 환경에 ZAI_API_KEY 없음)")
        return
    p = boot(PORT_B, {"ZAI_API_KEY": REAL_KEY})
    try:
        st, _, b = req(PORT_B, "GET", "/health", headers={"Authorization": "Bearer " + TOKEN})
        data = json.loads(b)
        check("/health → zai=true, 나머지 false",
              st == 200 and data["providers"]["zai"] is True
              and sum(1 for k, v in data["providers"].items() if v) == 1, b.decode(errors="replace")[:300])

        for model in ["glm-4.5-flash", "glm-4.7-flash"]:
            st, b = 0, b""
            for attempt in range(4):          # 무료 Flash는 혼잡 429가 잦다 — 잠시 두고 4번까지
                st, _, b = req(PORT_B, "POST", "/zai/chat/completions", {
                    "model": model,
                    "messages": [{"role": "user", "content": "한 단어로 인사해라."}],
                    "max_tokens": 40, "thinking": {"type": "disabled"}},
                    {"Authorization": "Bearer " + TOKEN}, timeout=90)
                if st == 200:
                    break
                time.sleep(2 + attempt * 3)
            body = b.decode(errors="replace")[:200]
            check("/zai 서버키 %s → 200 정상" % model, st == 200,
                  ("HTTP %d " % st) + body.replace("\n", " "))

        st, _, b = req(PORT_B, "GET", "/zai/models", headers={"Authorization": "Bearer " + TOKEN})
        check("/zai/models → 200 (경로·쿼리 전달)", st == 200, "HTTP %d · %d bytes" % (st, len(b)))
    finally:
        p.terminate(); p.wait(timeout=5)


def scenario_c():
    print("== C) 패스스루 — 서버 키 없이 X-Provider-Key 만 (port %d)" % PORT_A)
    p = boot(PORT_A, {})
    try:
        if REAL_KEY:
            st, _, b = req(PORT_A, "POST", "/zai/chat/completions", {
                "model": "glm-4.5-flash",
                "messages": [{"role": "user", "content": "핑"}],
                "max_tokens": 20, "thinking": {"type": "disabled"}},
                {"Authorization": "Bearer " + TOKEN, "X-Provider-Key": REAL_KEY}, timeout=90)
            check("/zai 패스스루 실키 → 200/429 (업스트림 도달)", st in (200, 429),
                  ("HTTP %d " % st) + b.decode(errors="replace")[:150].replace("\n", " "))
        # 업스트림이 "그 키는 아니다"라고 대꾸하면 키가 전달된 것 (릴레이 자체 오류 502/503과 구분)
        for prov in ["groq", "openrouter", "gemini", "nvidia", "hasa", "exaone"]:
            st, _, b = req(PORT_A, "POST", "/%s/chat/completions" % prov,
                           {"model": "x", "messages": [{"role": "user", "content": "ping"}]},
                           {"Authorization": "Bearer " + TOKEN, "X-Provider-Key": "dummy-key-for-test"},
                           timeout=45)
            check("/%s 더미 X-Provider-Key → 업스트림이 거절(400/401/403/404/429) — 키 전달됨" % prov,
                  st in (400, 401, 403, 404, 422, 429),
                  ("HTTP %d " % st) + b.decode(errors="replace")[:100].replace("\n", " "))
    finally:
        p.terminate(); p.wait(timeout=5)


if __name__ == "__main__":
    scenario_a()
    scenario_b()
    scenario_c()
    print()
    print("실패 %d건" % len(FAIL) + (": " + ", ".join(FAIL) if FAIL else " — 전부 통과"))
    sys.exit(1 if FAIL else 0)
