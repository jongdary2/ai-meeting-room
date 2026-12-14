# AI 회의실 — 7개 AI를 오라클 중계기 하나로 (GitHub Pages 단일 페이지)

> 브라우저가 공급자 API를 **직접** 부르면 CORS 프리플라이트에서 막히거나(Z.ai 간헐 차단, NVIDIA·HASA·엑사원 상시 차단),
> 키를 브라우저에 들고 있어야 합니다. 이 앱은 **모든 호출을 오라클 1호기 중계기**를 지나게 바꿨습니다.
> **중계 토큰(`AI_RELAY_TOKEN`) 하나만** 넣으면 서버에 등록된 AI를 바로 쓰고, 개인 키는 넣었을 때만
> `X-Provider-Key` 헤더로 그 요청에만 실려 나갑니다. 저장소 코드에는 어떤 비밀도 없습니다.

## 구성

```
ai-meeting-room/
├─ index.html          ← 전부 여기 하나. 빌드 없음. 그대로 GitHub Pages에 올리면 끝.
├─ README.md           ← 이 문서
├─ cors-report.md      ← 공급자별 CORS 실측 + 중계기로 통일한 이유
├─ cors_probe.py       ← CORS 표를 다시 뽑는 실측 스크립트
├─ preview/            ← 실서비스 스크린샷
└─ relay/
   ├─ relay.py         ← 오라클 1호기에서 도는 초경량 중계기(표준 라이브러리만, RSS 약 11MB)
   └─ test_relay.py    ← 중계기 로컬 검증(7경로·토큰·패스스루·서버키)
```

## 구조 — 모두 중계기를 지난다

```
브라우저(https://jongdary2.github.io/ai-meeting-room/)
   │  POST /{provider}/chat/completions
   │  Authorization: Bearer <AI_RELAY_TOKEN>
   │  X-Provider-Key: <개인 키>   ← 설정에 넣었을 때만
   ▼
오라클 1호기 168.107.24.17  (cloudflared HTTPS 터널 → 127.0.0.1:8890)
   │  키 선택: X-Provider-Key(개인 키) → 없으면 /etc/ai-relay/relay.env(서버 키)
   ▼
Z.ai · Gemini · Groq · OpenRouter · NVIDIA NIM · Open AI Service Hub · LG K-EXAONE
```

| 항목 | 값 |
|---|---|
| 중계 HTTPS 주소 | `https://vector-tracker-openings-browse.trycloudflare.com` (`index.html`의 `DEFAULT_RELAY_URL`) |
| 인증 | `Authorization: Bearer <AI_RELAY_TOKEN>` (없으면 401) |
| 허용 오리진 | `https://jongdary2.github.io` |
| 서버 | 오라클 1호기 `168.107.24.17` (VM.Standard.E2.1.Micro · Ubuntu 24.04 · RAM 1GB) |
| 서비스 | `ai-relay.service`(중계) · `ai-relay-tunnel.service`(cloudflared) · `ai-relay-url.timer`(주소 기록) |

### 중계기 경로 (v2)

| 경로 | 업스트림 | 서버 환경변수 | 2026-12-15 서버 키 |
|---|---|---|---|
| `/zai/...` | `api.z.ai/api/paas/v4` | `ZAI_API_KEY` | ✅ **주입됨** |
| `/gemini/...` | `generativelanguage.googleapis.com/v1beta/openai` | `GEMINI_API_KEY` | — (개인 키 패스스루) |
| `/groq/...` | `api.groq.com/openai/v1` | `GROQ_API_KEY` | — |
| `/openrouter/...` | `openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | — |
| `/nvidia/...` | `integrate.api.nvidia.com/v1` | `NVIDIA_API_KEY` | — |
| `/hasa/...` | `open.hasa.re.kr/v1` | `HASA_API_KEY` | — |
| `/exaone/...` | `api.exaone.ai/v1` | `EXAONE_API_KEY` | — |

- 경로 별칭도 받습니다: `google`→gemini, `open-router`→openrouter, `k-exaone`/`lg-exaone`→exaone, `ai-service-hub`→hasa.
- `GET /health` (토큰 필요): `{"ok":true,"providers":{"zai":true,"gemini":false,...}}` — **키 값은 절대 나가지 않고** 있다/없다만 알려줍니다. 앱의 `설정 → 서버 키 상태 확인` 버튼이 이걸 부릅니다.
- 키 우선순위: **`X-Provider-Key`(그 요청의 개인 키) > 서버 환경변수**. 둘 다 없으면 `503 {provider} 키가 서버에 설정되지 않았습니다`.
- 업스트림 상태코드·본문을 그대로 전달합니다(429·401도 손대지 않음). 그래서 화면에서 "혼잡 429"와 "키 문제 401"이 구분됩니다.

## 한 일

1. 질문을 입력하면 켜 둔 참석자들이 **동시에(병렬)** 답합니다.
2. 답마다 `공급자 · 모델 · 응답시간(ms) · 토큰 · 성공/실패 · HTTP 코드 · 실제 에러 문구`가 그대로 보입니다.
3. 2명 이상 성공하면 **요약 담당**이 `핵심 결론 3줄 + AI별로 갈린 지점 + 지금 할 일`로 정리합니다.
4. 상단 `회의록` → 지금까지의 회의가 **Markdown 파일**로 저장됩니다.
5. 상단 `진단` → **7개 공급자 전부**에 1토큰 요청을 보내 `정상 / 도달(혼잡 429 · 서버 키 없음 503 · 키 문제 401) / 차단`을 구분해 보여줍니다. 모두 중계기를 지나므로 **차단 0건**이면 중계 경로가 살아 있다는 뜻입니다.
6. `설정` → **1번 중계 토큰**만 채우면 끝. 2번 개인 키는 선택(서버 키를 덮어쓸 때만), 3번에서 참석자·모델 조정.
7. `키 없이 화면 미리보기(데모)` — `index.html?demo=1` 로 실제 호출 없이 화면·흐름 확인.
8. 429(무료 한도·혼잡)·5xx는 **1.5초 → 3.5초 간격으로 자동 재시도**(Z.ai 4회, 나머지 2회)하고, 그래도 실패하면 카드에 이유를 남깁니다.
9. 무료가 아닌 모델을 고르면 설정 화면에 `유료 과금될 수 있음` 경고 칩(Z.ai Flash 3종, OpenRouter `:free` 모델만 무료).
10. **참석자 모델은 `<select>` 드롭다운**으로 고른다(2026-12-15). 무료는 `[무료]`, Z.ai 무료 3종 밖의 GLM은 `[유료 가능]`, 목록에 없는 모델은 맨 아래 `직접 입력…`을 골라 입력한다. `모델 목록 불러오기`를 누르면 모든 참석자 드롭다운이 그 자리에서 갱신된다.

## 배포 — 완료

| 항목 | 값 |
|---|---|
| 저장소 | https://github.com/jongdary2/ai-meeting-room (Public) |
| 라이브 주소 | **https://jongdary2.github.io/ai-meeting-room/** |
| Pages 소스 | **`gh-pages` 브랜치 / (root)** — 내용은 `main`과 같습니다 |

> **왜 gh-pages인가**: 처리 계정(Pickle GitHub App)에 Pages API 권한이 없어 `POST/PUT /repos/.../pages`가
> `403 Resource not accessible by integration`이었습니다. `gh-pages` 브랜치를 만들자 GitHub이 Pages를 자동으로 켰습니다.
> `main / (root)`로 맞추려면 저장소 → Settings → Pages → Source를 한 번 바꾸면 됩니다.

### 앞으로 수정할 때 (중요)

`main`에만 푸시하면 **라이브에 반영되지 않습니다.** 두 브랜치를 함께 올리세요.

```bash
git push origin main
git push origin main:gh-pages
```

## 실서비스 검증 기록 (2026-12-15 02:5x KST, 배포된 페이지에서 실측)

`진단` 버튼으로 7개 공급자에 1토큰 요청을 보낸 결과 — **브라우저 → Cloudflare 터널 → 오라클 중계기 → 업스트림**.
금고의 `AI_RELAY_TOKEN` 하나만 넣은 상태(개인 키·서버 키 중 Z.ai만 존재).

| 공급자 | 중계 경로 | 결과 |
|---|---|---|
| Z.ai (GLM) | `/zai` | **정상** — 서버 `ZAI_API_KEY` 로 `glm-4.7-flash` **2811ms** 응답(진단), 실제 회의 1문장 **2438ms·132토큰** |
| Google Gemini | `/gemini` | 도달 · 서버 키 없음(503) — 개인 키를 넣으면 그 키로 호출 |
| Groq | `/groq` | 도달 · 서버 키 없음(503) |
| OpenRouter | `/openrouter` | 도달 · 서버 키 없음(503) |
| NVIDIA NIM | `/nvidia` | 도달 · 서버 키 없음(503) |
| Open AI Service Hub | `/hasa` | 도달 · 서버 키 없음(503) |
| LG K-EXAONE | `/exaone` | 도달 · 서버 키 없음(503) |

→ **CORS 차단 0건.** 프리플라이트가 필요한 곳도 중계기가 `204 + ACAO` 로 답하므로 브라우저는 요청을 그대로 보냅니다.
→ 서버 키가 없는 6곳은 "도달은 했고 키만 없다"는 상태로, `설정 → 2. 개인 키`에 넣으면 즉시 그 키로 호출됩니다.

스크린샷: `preview/10-실서비스-중계진단-7공급자-Zai정상.png` (진단 7곳) · `preview/11-실서비스-Zai-실응답-회의.png` (실제 Z.ai 회의 응답)

## 서버 키 5종 등록 + Groq 403(UA) 수정 — 2026-12-15 04:4x KST

금고(`sites: any`)의 키를 오라클 1호기 `/etc/ai-relay/relay.env`에 넣어, 브라우저에는 **중계 토큰 하나만** 있으면 5개 공급자가 돌아가는 상태로 맞췄습니다. 키 값은 채팅·로그·파일에 남기지 않고 SSH stdin으로만 전달했습니다(백업 `relay.env.bak-*`).

| 공급자 | `/models` | 실호출 | 비고 |
|---|---|---|---|
| Z.ai (GLM) | 200 · 13개 | `glm-4.7-flash` 진단 정상(6.7~8.1초) | 무료 flash는 시각대 혼잡 429(`code 1305`) 잦음, `glm-5.x-flash`는 1113(유료 잔액 없음) |
| Groq | 200 · 11개 | `openai/gpt-oss-120b` 200 "OK" · 회의 1.9초 | **UA 수정 필요**(아래) |
| OpenRouter | 200 · 437개 | `meta/muse-ember-1.1:free`·`nvidia/nemotron-3.5-super-vl:free` 200 | `:free` 모델별 업스트림 429 혼잡 있음(키는 정상) |
| NVIDIA NIM | 200 · 33개 | `nemotron-3.5-super-vl-120b-a12b` 200 "OK" | — |
| Open AI Service Hub | 200 · 36개 | `qwen3-coder` 200 "OK" | — |

- **Groq 403 원인**: Cloudflare가 `Python-urllib` User-Agent를 `1010 browser_signature_banned`로 차단합니다(`/models` 403). 서버에서 UA만 바꿔 재현 확인(curl 200 / Python-urllib 403) 후 `relay.py`가 업스트림에 `User-Agent: AI-Meeting-Room-Relay/<VERSION>`을 붙이도록 고쳤습니다.
- 미등록 2곳: Gemini·LG K-EXAONE은 키가 없어 `/gemini`·`/exaone`이 503("키가 서버에 설정되지 않았습니다")으로 답합니다 — 금고에 유효한 키를 넣고 같은 방식으로 채우면 바로 붙습니다.
- 회의 요약(`회의 요약` 카드)의 기본 참석자는 Gemini라, Gemini 서버 키가 없는 동안은 "키 없음"으로 실패합니다. 요약도 중계로 돌리려면 요약 참석자를 Groq·Z.ai 등 키가 있는 공급자로 바꾸세요(설정 → 회의 요약).

스크린샷: `preview/14-실서비스-중계진단-5공급자-2026-12-15.png` (진단 7곳: 정상 4·혼잡 1·키 없음 2, CORS 차단 0) · `preview/15-실서비스-회의-7명-응답-2026-12-15.png` (실회의 7명 중 4명 성공)

## 서버 키 7종 — LG K-EXAONE·Gemini 등록과 추론형 대응 (2026-12-15 05:0x KST, 배포 페이지 실측)

- `/etc/ai-relay/relay.env` 에 `EXAONE_API_KEY`(금고 `LG_EXAONE_API_KEY`) · `GEMINI_API_KEY`(금고 `GEMINI_API_KEY`)를 추가했다(값은 SSH stdin으로만 전달, 백업 `relay.env.bak-*`). `/health` → `serverKeys: 7`, 7곳 모두 `true`.
- 터널 밖 실호출: `/exaone/models` 200(`k-exaone`), `/exaone/chat/completions` 200, `/gemini/chat/completions`(`gemini-3.5-flash-lite`) 200.
- **K-EXAONE은 사고를 끌 수 없는 추론형**(공식 문서)이고 `max_tokens`에 사고 토큰이 포함된다 → 앱 기본 700으로 보내면 **HTTP 200인데 본문이 빈 채** 돌아온다(실측: 사고만 2,200~2,500토큰). 그래서 엑사원만 `reasoning_effort:"low"` + `max_tokens` 하한 4,500 + 타임아웃 85초(중계기 업스트림 90초보다 짧게)로 보내고, 그래도 본문이 비면 한도를 두 배로 늘려 1회 재시도한다. `enable_thinking`은 400으로 거부된다.
- **회의 요약 담당 자동 대체**: 기본 요약 담당(제미나이)에 키가 없으면 요약이 늘 '키 없음'으로 실패했다 → 키가 없는 경우 실제로 답한 참석자로 대체.
- 실측(9명 회의): 제미나이·그록 2명·네모트론·뮤즈·엑사원·GLM 플래시 성공, 엑사원 30.5초·1,951토큰으로 정상 본문, 회의 요약은 `gemini-3.5-flash-lite` 7.8초에 성공. OpenRouter 무료 모델 2개는 429(일일 한도/혼잡).

## 참석자 모델 선택 — 드롭다운 개선 (2026-12-15 03:1x KST, 배포 페이지에서 실측)

기존의 `<input list="dl-…">` + datalist 조합을 **`<select>` 드롭다운 한 줄**로 바꿨습니다.
모바일에서는 iOS/Android가 띄우는 **네이티브 선택 피커**를 그대로 쓰므로 터치 한 번에 고를 수 있습니다.

| 항목 | 동작 |
|---|---|
| 목록 구성 | 공급자 무료 추천(`PROVIDERS[k].free`) + `모델 목록 불러오기`로 받은 `st.models` + 현재 모델을 **중복 없이** 합침 |
| 라벨 | Z.ai 무료 3종·OpenRouter `:free` → `[무료]`, Z.ai의 그 밖 모델 → `[유료 가능]`, 나머지 공급자는 모델 id 그대로 |
| 직접 입력 | 맨 아래 `직접 입력…`을 고른 뒤에만 입력칸이 열림(평소엔 드롭다운 1줄). 비운 채 나가면 드롭다운으로 복귀 |
| 저장 | 고르는 즉시 `localStorage`에 저장 — 3번 줄의 현재 모델 문구와 유료 경고 칩도 같이 갱신 |
| 목록 갱신 | 2번 카드에서 `모델 목록 불러오기` → **설정 창을 닫았다 열지 않아도** 모든 참석자 드롭다운이 즉시 갱신 |

실측(Z.ai 무료 Flash 3종 3 + `/zai/models` 13 = **16개**):

- `모델 목록 불러오기` → `13개 모델 확인` 토스트, `16개 확인됨` 표시, `⚡ GLM 플래시` 드롭다운에 16개 + `직접 입력…` = **17개 옵션**([무료] 3 · [유료 가능] 13).
- `[무료] glm-4.5-flash` 선택 → 줄 문구 `Z.ai (GLM) · glm-4.5-flash` 로 즉시 반영 → **페이지 새로고침 뒤에도 유지**(localStorage 저장 확인).
- 그 상태로 실제 회의 1회: **성공 · `glm-4.5-flash` · 4305ms · 94토큰** (중계기→Z.ai 경로·429 재시도 로직 그대로 동작).
- `직접 입력…` → 입력칸 열림·포커스, `glm-5.4` 입력 시 줄 문구/경고 칩 갱신, 다시 목록에서 고르면 입력칸이 닫힘.

스크린샷: `preview/12-설정-참석자-모델-드롭다운.png` (3번 영역) · `preview/13-설정-GLM플래시-모델목록-16개-무료표시.png` (GLM 플래시 목록 펼침)

## 처음 한 번만 하는 설정 (2분)

1. https://jongdary2.github.io/ai-meeting-room/ 접속 → 오른쪽 위 `설정`
2. **1번 `중계 토큰`** 에 `AI_RELAY_TOKEN` 값을 붙여넣습니다(중계 주소는 기본값이 이미 들어 있음).
   → 이걸로 **Z.ai(GLM 플래시)가 바로 동작**합니다. `서버 키 상태 확인` 버튼으로 서버가 가진 키를 확인할 수 있습니다.
3. 다른 공급자도 쓰려면 **2번 개인 키**에 해당 키를 넣습니다(선택). 넣은 키는 그 요청에만 `X-Provider-Key` 로 전달되고 서버에 저장되지 않습니다.
4. `모델 목록 불러오기` → 참석자별 모델 확인 → `진단 실행`으로 정상/도달 확인.
5. `설정 내보내기`로 JSON 백업(키 포함이므로 안전한 곳에).

> **서버에 키를 두고 싶다면**(권장: 개인 키를 브라우저에 두지 않음):
> `sudo nano /etc/ai-relay/relay.env` 에 `GEMINI_API_KEY=...` 처럼 채우고 `sudo systemctl restart ai-relay`.
> 그러면 설정에는 **중계 토큰만** 있으면 됩니다.

| 공급자 | 키 발급 위치 | 무료 한도(계정 정책에 따라 변동) |
|---|---|---|
| Google Gemini | aistudio.google.com | 분당 15회 · 일 수백회 수준 |
| Groq | console.groq.com | 모델별 분당 10회 · 일 100회 |
| OpenRouter | openrouter.ai | `:free` 모델, 일 50회 |
| Z.ai (GLM) | z.ai | 무료 Flash 3종 · 혼잡 429 잦음 |
| NVIDIA NIM | build.nvidia.com | 분당 40회 |
| Open AI Service Hub | open.hasa.re.kr | 일 500건 · RPM 10 |
| LG K-EXAONE | docs.exaone.ai | 30일 만료 · 분당 60회 |

## 기본 참석자 13명 (2026-12 기준 실측 모델 id)

| # | 이름 | 공급자 | 모델 | 비고 |
|---|---|---|---|---|
| 1 | 제미나이 라이트 | Gemini | `gemini-3.5-flash-lite` | 개인/서버 키 필요 |
| 2 | 제미나이 플래시 | Gemini | `gemini-3.8-flash` | 혼잡 시 503 |
| 3 | 그록 CTO | Groq | `openai/gpt-oss-120b` | 개인/서버 키 필요 |
| 4 | 그록 개발 | Groq | `qwen/qwen3.8-27b` | 〃 |
| 5 | GLM 비판자 | OpenRouter | `z-ai/glm-5.3:free` | `:free` 만 무료 |
| 6 | 네모트론 분석 | OpenRouter | `nvidia/nemotron-3.5-super-vl:free` | 〃 |
| 7 | 뮤즈 카피 | OpenRouter | `meta/muse-ember-1.1:free` | 〃 |
| 8 | 젬마 교사 | OpenRouter | `google/gemma-4-31b-it:free` | 〃 |
| 9 | 울트라 추론 | OpenRouter | `nvidia/nemotron-3-ultra-550b-a55b:free` | 〃 |
| 10 | 엔비디아 NIM | NVIDIA | `nvidia/nemotron-3.5-super-vl-120b-a12b` | `/nvidia` |
| 11 | HASA 큐웬 | HASA | `qwen3-coder` | `/hasa` |
| 12 | 엑사원 | EXAONE | `k-exaone_v2.5` | `/exaone` |
| 13 | **⚡ GLM 플래시** | **Z.ai** | **`glm-4.7-flash`** | **중계 토큰만으로 동작(서버 키)** |

기본값은 1·3·4·5·6·7·8·13 = **8명 ON**. 지금 서버 키가 Z.ai 하나뿐이라, 중계 토큰만 넣으면 실제로 응답하는 참석자는
`⚡ GLM 플래시` 1명이고 나머지는 `키 없음`으로 표시되어 회의에서 빠집니다. 개인 키를 넣은 공급자의 참석자가 자동으로 참석자 목록에 나타납니다.

## Z.ai (13번) 메모

| 항목 | 값 |
|---|---|
| 엔드포인트 | `https://api.z.ai/api/paas/v4` (OpenAI 호환) — 중계 경로 `/zai` |
| 무료 모델 | `glm-4.7-flash` · `glm-4.5-flash` · `glm-4.6v-flash` — **이 3종만 $0** |
| 유료 | `glm-5.x`·`glm-4.7`(플래시 아님) 등 (설정에서 고르면 경고 칩) |
| 직결 시 문제 | 프리플라이트(OPTIONS)가 CORS 헤더를 빠뜨리는 일이 2/3 → 브라우저 직결은 사실상 불안정 |
| 중계 후 | 해결. 2026-12-15 02:5x 터널 밖에서 `/zai/chat/completions`+`glm-4.7-flash` **200 `안녕하세요.`** |
| 무료 모델 혼잡 | `code 1305 · temporarily overloaded`(429)가 시간대에 따라 연속으로 난다. 앱이 재시도(4회) 후 실패 카드에 `glm-4.5-flash` 대안을 안내 |
| 모델 목록 주의 | `/models` 응답에 무료 Flash가 없다 → 앱이 무료 3종을 드롭다운 맨 앞에 직접 넣는다 |

## 중계기 관리 (오라클 1호기)

```bash
cat ~/ai-relay/public-url.txt              # 지금 쓰는 터널 주소(재시작하면 바뀜)
sudo systemctl status ai-relay ai-relay-tunnel
sudo journalctl -u ai-relay -n 50
sudo systemctl restart ai-relay            # relay.py·relay.env 바꾼 뒤
sudo nano /etc/ai-relay/relay.env          # ZAI/GEMINI/GROQ/OPENROUTER/NVIDIA/HASA/EXAONE 키
```

- 파일: `/home/ubuntu/ai-relay/relay.py` (백업 `relay.py.bak.*`), 환경변수 `/etc/ai-relay/relay.env` (root:ubuntu 0640).
- 로컬 검증: `python3 relay/test_relay.py` — 서버 키 없음/있음 두 시나리오 + 7경로 + 패스스루 + 토큰/프리플라이트를 확인합니다(`ZAI_API_KEY` 가 있으면 실제 200까지).
- **퀵터널 주의**: `trycloudflare.com` 주소는 cloudflared 재시작 때 바뀝니다(주소는 `public-url.txt` 자동 기록).
  바뀌면 `index.html`의 `DEFAULT_RELAY_URL` 과 이 문서 표를 고쳐 두 브랜치에 푸시하세요.
  고정 주소가 필요하면 Cloudflare 계정 + 도메인 named tunnel로 바꾸면 됩니다.

## 알려진 한계

- 중계기를 거치므로 **중계기가 꺼지면 7곳 모두 실패**합니다(`ai-relay.service` 는 `Restart=always`).
- 퀵터널 주소는 재시작 시 바뀝니다(위 관리 명령 참고).
- 중계 토큰을 가진 사람은 서버 키로 호출할 수 있습니다. 토큰은 금고에 두고 공개하지 마세요.
- 개인 키를 설정에 넣으면 그 브라우저(localStorage)에 남습니다. 공용 PC에서는 `전체 초기화`.
- 무료 한도는 공급자 정책이라 예고 없이 바뀝니다. 429가 나면 잠시 뒤 다시 보내거나 참석자를 줄이세요.
- 응답이 길면 `max_tokens 700`에서 잘립니다(엑사원만 4,500으로 보냅니다).
