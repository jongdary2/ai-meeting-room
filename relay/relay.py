#!/usr/bin/env python3
"""
AI 회의실 중계기 (relay) — 0원 · 0의존성(표준 라이브러리만) · 유휴 RSS 약 22MB

브라우저에서 CORS로 막히거나 불안정한 AI API를 대신 호출한다.
키는 ① 요청 헤더 X-Provider-Key(브라우저가 그 요청에만 실어 보낸 개인 키) 또는
     ② 서버 환경변수(/etc/ai-relay/relay.env) 순서로 쓰고, 브라우저로 내려보내지 않는다.

지원 경로(모두 OpenAI 호환 /chat/completions · /models):
    /zai  /gemini  /groq  /openrouter  /nvidia  /hasa  /exaone
예) POST /zai/chat/completions   (Authorization: Bearer <RELAY_TOKEN>)

실행 예 (오라클 1GB 서버):
    export RELAY_TOKEN='아무거나-길게'
    export ZAI_API_KEY='...'
    export GEMINI_API_KEY='...'
    export GROQ_API_KEY='...'
    export OPENROUTER_API_KEY='...'
    export NVIDIA_API_KEY='...'
    export HASA_API_KEY='...'
    export EXAONE_API_KEY='...'
    export ALLOW_ORIGIN='https://jongdary2.github.io'   # 또는 *
    python3 relay.py 8890

상태 확인: GET /health (같은 토큰 필요) → 어떤 공급자 키가 서버에 있는지 boolean만 알려준다.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "2.0"

# 경로 이름 → 업스트림. env 는 서버 환경변수 이름(값이 없으면 빈 문자열).
UPSTREAM = {
    "zai":        {"base": "https://api.z.ai/api/paas/v4",
                   "env": "ZAI_API_KEY"},
    "gemini":     {"base": "https://generativelanguage.googleapis.com/v1beta/openai",
                   "env": "GEMINI_API_KEY"},
    "groq":       {"base": "https://api.groq.com/openai/v1",
                   "env": "GROQ_API_KEY"},
    "openrouter": {"base": "https://openrouter.ai/api/v1",
                   "env": "OPENROUTER_API_KEY",
                   "headers": {"HTTP-Referer": "https://jongdary2.github.io",
                               "X-Title": "AI Meeting Room"}},
    "nvidia":     {"base": "https://integrate.api.nvidia.com/v1",
                   "env": "NVIDIA_API_KEY"},
    "hasa":       {"base": "https://open.hasa.re.kr/v1",
                   "env": "HASA_API_KEY"},
    "exaone":     {"base": "https://api.exaone.ai/v1",
                   "env": "EXAONE_API_KEY"},
}
# 자주 틀리는 경로 이름 별칭
ALIASES = {
    "open-router": "openrouter",
    "open_router": "openrouter",
    "google": "gemini",
    "k-exaone": "exaone",
    "lg-exaone": "exaone",
    "openaiservicehub": "hasa",
    "ai-service-hub": "hasa",
}

RELAY_TOKEN = os.environ.get("RELAY_TOKEN", "")
ALLOW_ORIGIN = os.environ.get("ALLOW_ORIGIN", "*")
TIMEOUT = int(os.environ.get("UPSTREAM_TIMEOUT", "90"))


def server_key(prov):
    """서버 환경변수에 설정된 키(없으면 \"\"). 값은 절대 출력하지 않는다."""
    return (os.environ.get(UPSTREAM[prov]["env"], "") or "").strip()


class Handler(BaseHTTPRequestHandler):
    server_version = "ai-relay/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 조용히
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def cors(self):
        self.send_header("Access-Control-Allow-Origin", ALLOW_ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "authorization,content-type,x-provider-key")
        self.send_header("Access-Control-Max-Age", "3600")
        self.send_header("Vary", "Origin")

    def reply(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _authed(self):
        if not RELAY_TOKEN:
            return True
        got = (self.headers.get("Authorization") or "").replace("Bearer ", "").strip()
        return got == RELAY_TOKEN

    def do_GET(self):
        self.handle_any("GET")

    def do_POST(self):
        self.handle_any("POST")

    def handle_any(self, method):
        # 본문을 먼저 끝까지 읽는다: 거부 응답 뒤에 본문이 남으면 다음 요청으로 오인된다(keep-alive)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else None
        if not self._authed():
            return self.reply(401, {"error": {"message": "relay token 필요"}})

        path, _, query = self.path.partition("?")
        parts = [p for p in path.split("/") if p]
        head = (parts[0] if parts else "").lower()
        head = ALIASES.get(head, head)

        if head == "health" or (not parts and method == "GET"):
            provs = {p: bool(server_key(p)) for p in UPSTREAM}
            return self.reply(200, {"ok": True, "service": "ai-relay", "version": VERSION,
                                    "providers": provs,
                                    "serverKeys": sum(1 for v in provs.values() if v)})
        if head not in UPSTREAM:
            return self.reply(404, {"error": {"message": "지원하지 않는 경로. /{%s}/... 형태로 호출하세요."
                                              % "|".join(UPSTREAM)}})

        prov = head
        up = UPSTREAM[prov]
        rest = "/".join(parts[1:]) or "models"
        # 키 우선순위: 브라우저가 이 요청에 실어 보낸 키 > 서버 환경변수. (어느 쪽도 없으면 503)
        upstream_key = (self.headers.get("X-Provider-Key") or "").strip() or server_key(prov)
        if not upstream_key:
            return self.reply(503, {"error": {"message": prov + " 키가 서버에 설정되지 않았습니다"
                                                           " (설정에서 개인 키를 넣으면 중계가 그 키로 대신 부릅니다)"}})

        url = up["base"].rstrip("/") + "/" + rest + (("?" + query) if query else "")
        headers = {"Authorization": "Bearer " + upstream_key,
                   "Content-Type": "application/json",
                   "Accept": "application/json",
                   # Cloudflare 앞단을 둔 공급자(Groq)는 Python-urllib UA를 1010으로 차단한다 → 정상 UA로 호출
                   "User-Agent": "AI-Meeting-Room-Relay/" + VERSION}
        headers.update(up.get("headers") or {})
        req = urllib.request.Request(url, data=raw, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return self.passthrough(r.status, r.read())
        except urllib.error.HTTPError as e:
            return self.passthrough(e.code, e.read())
        except Exception as e:  # noqa: BLE001
            self.log_message("upstream %s error: %s", prov, type(e).__name__)
            return self.reply(502, {"error": {"message": "upstream error: " + type(e).__name__}})

    def passthrough(self, code, data):
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8890
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print("relay %s listening on :%d (allow-origin=%s, providers=%s)"
          % (VERSION, port, ALLOW_ORIGIN, ",".join(UPSTREAM)), flush=True)
    srv.serve_forever()
