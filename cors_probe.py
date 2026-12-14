#!/usr/bin/env python3
"""CORS feasibility probe: does each free LLM API answer browser calls from a GitHub Pages origin?

Sends (a) an OPTIONS preflight and (b) a POST with a deliberately invalid key,
both with Origin: https://jongdary2.github.io, and reports the CORS headers plus status.
No real credentials are used, so nothing secret leaves this machine.
"""
import json
import ssl
import urllib.request
import urllib.error

ORIGIN = "https://jongdary2.github.io"

TARGETS = [
    ("Google Gemini", "POST", "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=INVALID_CORS_TEST", None),
    ("Groq", "POST", "https://api.groq.com/openai/v1/chat/completions", {"model": "openai/gpt-oss-120b", "messages": [{"role": "user", "content": "hi"}]}),
    ("OpenRouter", "POST", "https://openrouter.ai/api/v1/chat/completions", {"model": "openrouter/free", "messages": [{"role": "user", "content": "hi"}]}),
    ("NVIDIA NIM", "POST", "https://integrate.api.nvidia.com/v1/chat/completions", {"model": "nvidia/nemotron-3.5-super-vl-120b-a12b", "messages": [{"role": "user", "content": "hi"}]}),
    ("HASA Open AI Service Hub", "POST", "https://open.hasa.re.kr/v1/chat/completions", {"model": "qwen3-coder", "messages": [{"role": "user", "content": "hi"}]}),
    ("Z.ai", "POST", "https://api.z.ai/api/paas/v4/chat/completions", {"model": "glm-4.6-flash", "messages": [{"role": "user", "content": "hi"}]}),
]

CORS_KEYS = (
    "access-control-allow-origin",
    "access-control-allow-methods",
    "access-control-allow-headers",
    "access-control-expose-headers",
    "access-control-allow-credentials",
    "access-control-max-age",
)


def do(method, url, body=None, headers=None):
    h = {
        "Origin": ORIGIN,
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Safari/604.1",
        "Accept": "application/json",
    }
    if headers:
        h.update(headers)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
            return r.status, dict(r.headers), r.read(300)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read(300)
    except Exception as e:  # noqa: BLE001
        return None, {}, str(e).encode()


out = {}
for name, method, url, body in TARGETS:
    entry = {"url": url}
    st, hd, txt = do("OPTIONS", url, None, {
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    entry["preflight"] = {"status": st, "cors": {k: v for k, v in ((k.lower(), v) for k, v in hd.items()) if k.lower() in CORS_KEYS},
                          "allow": hd.get("Allow") or hd.get("allow")}
    st2, hd2, txt2 = do(method, url, body, {"Authorization": "Bearer INVALID_CORS_TEST"})
    entry["post"] = {"status": st2, "cors": {k: v for k, v in ((k.lower(), v) for k, v in hd2.items()) if k.lower() in CORS_KEYS},
                     "body": txt2.decode("utf-8", "replace")[:150]}
    out[name] = entry

print(json.dumps(out, ensure_ascii=False, indent=2))
