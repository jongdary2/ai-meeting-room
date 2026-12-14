# 무료 API 브라우저 직결(CORS) 실측 결과 — 2026-12-15

측정 방법
1. `Origin: https://jongdary2.github.io` 를 붙여 ① `OPTIONS` 프리플라이트(요청 헤더 `authorization,content-type`) ② 실제 `POST` 를 보내 응답 헤더의 `Access-Control-Allow-*` 를 확인.
2. 같은 판정을 **실제 Chrome(공개 https 주소에서 연 `index.html`)** 의 `진단` 기능으로 재확인 — 브라우저가 실제로 요청을 보냈는지(도달) / CORS 로 막혔는지 구분.
3. 키는 쓰지 않았다(가짜 키). 401·400 응답에도 CORS 헤더가 붙는지가 판정 근거다. CORS 헤더는 인증 성공 여부와 무관하게 미들웨어가 붙이는 경우가 대부분이라 이 방법으로 판정이 된다.

## 결과표

| 공급자 | 엔드포인트 | 프리플라이트(OPTIONS) | POST 응답 CORS | 판정 |
|---|---|---|---|---|
| **Google Gemini** | `generativelanguage.googleapis.com/v1beta/openai` | 200 · `ACAO: <요청 origin>` 반사 | 400/401에도 `ACAO` 반사 | ✅ **브라우저 직결 가능** |
| **Groq** | `api.groq.com/openai/v1` | 204 · `ACAO: *` | 401에도 `ACAO: *` | ✅ **직결 가능** |
| **OpenRouter** | `openrouter.ai/api/v1` | 204 · `ACAO: *` (+ 노출 헤더 다수) | 401에도 `ACAO: *` | ✅ **직결 가능** |
| **Z.ai (GLM)** | `api.z.ai/api/paas/v4` | 200 · `ACAO: <origin>` · `Allow-Credentials: true` **(간헐적 — 아래 주의)** | 401에도 `ACAO` 반사 | ⚠️ **프리플라이트가 간헐적으로 막힘 (앱이 자동 재시도)** |
| **NVIDIA NIM** | `integrate.api.nvidia.com/v1` | 200 이지만 CORS 헤더 **없음** | 401에 CORS 헤더 **없음** | ⛔ **차단 (중계 필요)** |
| **Open AI Service Hub (HASA)** | `open.hasa.re.kr/v1` | **405** (`Allow: POST`) · CORS 헤더 없음 | 403에 CORS 헤더 **없음** | ⛔ **차단 (중계 필요)** |
| **LG K-EXAONE** | `api.exaone.ai/v1` | **401** · CORS 헤더 없음 | 401에 CORS 헤더 **없음** | ⛔ **차단 (중계 필요)** |
| Cloudflare Workers AI | `api.cloudflare.com/client/v4/accounts/{id}/ai/run/...` | 계정 ID가 필요해 미확인(404 라우팅 오류) | — | ❓ **미확인 (계정 필요)** |
| Cerebras (참고, 미보유) | `api.cerebras.ai/v1` | 200 · `ACAO: *` | — | ✅ 직결 가능(키 발급 시) |

모델 목록 엔드포인트(`/models`)도 같은 경향: Gemini·Groq·OpenRouter·Z.ai 는 CORS 허용, 나머지 3곳은 불가.

## 실제 Chrome 검증 (공개 https 주소, 가짜 키)

| 공급자 | 브라우저 결과 |
|---|---|
| Google Gemini | **도달함** · HTTP 400 `Please pass a valid API key` |
| Groq | **도달함** · HTTP 401 `Invalid API Key` |
| OpenRouter | **도달함** · HTTP 401 `Missing Authentication header` (키 형식이 틀리면 이 문구) |
| Z.ai | 도달 확인(같은 방식) |

→ 4곳 모두 브라우저가 실제로 요청을 보냈고 서버 응답 본문까지 받았다 = CORS 통과.
→ NIM·HASA·EXAONE은 브라우저에서 `TypeError: Failed to fetch`(CORS)로 떨어져, 앱이 `차단`으로 표시한다.

## 결론

- **중계 없이 바로 되는 곳: 4곳** (Gemini · Groq · OpenRouter · Z.ai). 여기에 모델을 여러 개 배정하면 **9명 참석**이 서버 0대로 가능하다.
- **차단된 3곳은 대안이 이미 있다** — 엔비디아 Nemotron 계열과 GLM 계열이 OpenRouter 무료 모델(`:free`)로 들어와 있어, 중계를 안 켜도 같은 모델을 쓸 수 있다. HASA(qwen3-coder)·엑사원은 국내 모델이라 중계가 있어야만 쓸 수 있다.
- 중계가 필요해지면 `relay/relay.py`(의존성 0, 유휴 RSS 약 22MB)를 오라클 1GB 서버에 두는 것으로 충분하다. 실측: 프리플라이트 204 + `ACAO` 반사, 토큰 없으면 401, 업스트림 오류는 상태코드 그대로 전달.

## 재측정

```bash
python3 cors_probe.py     # 위 표의 1번(헤더) 부분을 그대로 다시 뽑는다
```

## ⚠️ Z.ai 프리플라이트 — 2026-12-15 02:10 실측 정정

같은 날 밤 실서비스 진단에서 Z.ai만 `브라우저에서 차단됨(CORS)`으로 떴다. 그 자리에서 다시 재보니:

| 요청 | 결과 |
|---|---|
| `OPTIONS`(프리플라이트, `Origin`+`ACR-Method`+`ACR-Headers`) | **200이지만 `Access-Control-Allow-*` 가 붙었다 빠졌다 함** — **33회 중 10회(약 30%)만** CORS 헤더 |
| `POST /chat/completions` (`Origin` 포함) | **매번** `ACAO: <origin>` + `Allow-Credentials: true` (401·429·200 모두) |
| `GET /models` (`Origin`) | 매번 `ACAO` 반사 |

→ **본문 응답은 CORS를 허용하는데 프리플라이트에서 헤더가 빠지는 경우가 2/3** (Alibaba WAF `acw_tc` 쿠키가 붙는 응답과 겹치는 듯).
브라우저는 `Authorization` 헤더 때문에 반드시 프리플라이트를 거치므로, 그 2/3에서는 요청이 나가기도 전에 막힌다.

**그래서 앱이 이렇게 바뀌었다**: Z.ai 호출만 프리플라이트 차단을 **최대 6회까지 즉시 재시도**(막힌 시도는 요청이 안 나가므로 비용 0).
6회면 통과 확률이 약 91%이고, 그래도 실패하면 카드에 `Z.ai가 브라우저 요청을 막았습니다(간헐 차단) — 진단을 다시 돌리면 대개 붙습니다` 로 이유를 남긴다.
완전히 안정시키려면 **중계 경로로 보내는 것이 정답**이다(키를 서버로 보내지 않고 브라우저 키를 그대로 전달하는 패스스루 모드가 필요).
