# 무료 API 브라우저 직결(CORS) 실측 — 그리고 중계기로 통일한 이유 (2026-12-15)

> **결론(2026-12-15 02:5x 갱신): 앱은 이제 모든 공급자를 오라클 중계기(`/zai` `/gemini` `/groq` `/openrouter` `/nvidia` `/hasa` `/exaone`)로 보낸다.**
> 브라우저 직결은 Z.ai 프리플라이트가 2/3 확률로 막히고 NVIDIA·HASA·엑사원은 상시 차단이라, "어떤 날은 되고 어떤 날은 안 되는" 상태를 없앴다.
> 중계기를 거치면 브라우저는 **한 오리진(`trycloudflare.com`)만** 보므로 CORS 판정 자체가 사라진다(중계기가 `204 + ACAO` 로 답한다).

## 1. 중계기 경유 실측 (2026-12-15 02:5x, 터널 밖 + 실서비스 페이지)

`AI_RELAY_TOKEN` 하나만 넣은 상태(서버 키는 Z.ai만)에서 확인한 값이다.

| 공급자 | 중계 경로 | 프리플라이트(OPTIONS) | 1토큰 POST | 판정 |
|---|---|---|---|---|
| Z.ai (GLM) | `/zai` | 204 · `ACAO` | **정상 2811ms** (`glm-4.7-flash` 200) · 실제 회의에서 2438ms·132토큰 | ✅ **정상 응답** |
| Google Gemini | `/gemini` | 204 · `ACAO` | 503 서버 키 없음 / 개인 키 넣으면 400(가짜 키) | ✅ 도달 |
| Groq | `/groq` | 204 · `ACAO` | 503 / 403(가짜 키, Cloudflare WAF 문구까지 전달) | ✅ 도달 |
| OpenRouter | `/openrouter` | 204 · `ACAO` | 503 / 401 `Missing Authentication header` | ✅ 도달 |
| NVIDIA NIM | `/nvidia` | 204 · `ACAO` | 503 / 404 (엔비디아 게이트웨이 응답) | ✅ 도달 |
| Open AI Service Hub | `/hasa` | 204 · `ACAO` | 503 / 403 `security_policy_blocked` | ✅ 도달 |
| LG K-EXAONE | `/exaone` | 204 · `ACAO` | 503 / 401 `invalid api key format` | ✅ 도달 |

- **차단(CORS) 0건.** 503은 "중계기는 도달했고 그 키가 서버에 없다"는 뜻이고, 400/401/403/404는 **업스트림이 직접 대꾸한 것**이라 키가 실제로 전달된 증거다.
- 실서비스 페이지 진단(2026-12-15 02:33 KST)은 위와 같다: Z.ai `정상 2811ms · glm-4.7-flash · 중계·서버키`, 나머지 6곳 `도달 · 키 없음(중계기는 답함 503)`. 스크린샷 `preview/10-실서비스-중계진단-7공급자-Zai정상.png`.
- 토큰 없이 호출하면 401(`relay token 필요`), 모르는 경로는 404(지원 목록 안내).
- `GET /health`(토큰 필요)는 `{"providers":{"zai":true,...}}` 만 돌려준다 — **키 값은 나가지 않는다.**

## 2. (기록) 2026-12-15 01:00 직결 실측 — 중계기로 통일하기 전 상태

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

→ **2026-12-15 02:5x 해결.** 위에서 "정답"이라고 적은 중계 경로를 실제로 붙였다. 앱은 이제 Z.ai도 `/zai` 로 보내고
중계기가 서버 키(`/etc/ai-relay/relay.env`의 `ZAI_API_KEY`) 또는 브라우저가 실어 보낸 `X-Provider-Key` 로 대신 부른다.
브라우저가 프리플라이트를 하는 상대는 **중계기 한 곳**(204 + ACAO 고정)뿐이라 Z.ai 간헐 차단이 사라졌다.
Z.ai 전용 6회 재시도는 더 이상 필요 없어 429(혼잡) 대비 4회로 줄였다.
