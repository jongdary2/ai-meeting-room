#!/usr/bin/env python3
"""
AI 회의실 중계기 (relay) — 0원 · 0의존성 · 메모리 15MB 수준

브라우저에서 CORS로 막히는 API(NVIDIA NIM, HASA, LG K-EXAONE)를 대신 호출한다.
키는 이 서버(환경변수)에만 있고 브라우저로 내려가지 않는다.

실행 예 (오라클 1GB 서버):
    export RELAY_TOKEN='아무거나-길게'
    export NVIDIA_API_KEY='nvapi-...'
    export HASA_API_KEY='sk-dev-...'
    export EXAONE_API_KEY='sk-...'
    export ALLOW_ORIGIN='https://jongdary2.github.io'   # 또는 *
    python3 relay.py 8890

회의실 설정의 '중계 주소'에 http://서버:8890 을, '중계 토큰'에 RELAY_TOKEN을 넣는다.
공개로 열 때는 cloudflared 퀵터널 같은 https 주소를 쓰는 편이 안전하다.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = {
    "nvidia": {"base": "https://integrate.api.nvidia.com/v1", "key": os.environ.get("NVIDIA_API_KEY", "")},
    "hasa":   {"base": "https://open.hasa.re.kr/v1",          "key": os.environ.get("HASA_API_KEY", "")},
    "exaone": {"base": "https://api.exaone.ai/v1",            "key": os.environ.get("EXAONE_API_KEY", "")},
    # zai는 서버 키가 없어도 된다. 브라우저가 X-Provider-Key 로 자기 키를 실어 보내면 그 키로 대신 부른다
    # (Z.ai는 프리플라이트 CORS를 간헐적으로 빠뜨려 브라우저 직결이 자주 막힌다).
    "zai":    {"base": "https://api.z.ai/api/paas/v4",        "key": os.environ.get("ZAI_API_KEY", ""), "passthrough": True},
}
RELAY_TOKEN = os.environ.get("RELAY_TOKEN", "")
ALLOW_ORIGIN = os.environ.get("ALLOW_ORIGIN", "*")
TIMEOUT = int(os.environ.get("UPSTREAM_TIMEOUT", "90"))


class Handler(BaseHTTPRequestHandler):
    server_version = "ai-relay/1.0"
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
        parts = [p for p in self.path.split("?")[0].split("/") if p]
        if not parts or parts[0] not in UPSTREAM:
            return self.reply(404, {"error": {"message": "지원하지 않는 경로. /{nvidia|hasa|exaone}/... 형태로 호출하세요."}})
        prov = parts[0]
        rest = "/".join(parts[1:]) or "models"
        up = UPSTREAM[prov]
        # 패스스루: 브라우저가 X-Provider-Key 를 보냈으면 그 키를 쓴다(키는 서버에 저장되지 않는다).
        upstream_key = up["key"]
        if up.get("passthrough"):
            upstream_key = (self.headers.get("X-Provider-Key") or "").strip() or up["key"]
        if not upstream_key:
            return self.reply(503, {"error": {"message": prov + " 키가 서버에 설정되지 않았습니다"}})
        url = up["base"].rstrip("/") + "/" + rest
        headers = {"Authorization": "Bearer " + upstream_key, "Content-Type": "application/json", "Accept": "application/json"}
        req = urllib.request.Request(url, data=raw, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = r.read()
                self.send_response(r.status)
                self.cors()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        except urllib.error.HTTPError as e:
            data = e.read()
            self.send_response(e.code)
            self.cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:  # noqa: BLE001
            self.reply(502, {"error": {"message": "upstream error: " + type(e).__name__}})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8890
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print("relay listening on :%d (allow-origin=%s)" % (port, ALLOW_ORIGIN), flush=True)
    srv.serve_forever()
