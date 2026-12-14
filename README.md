# AI 회의실 — 무료 API 직결 (GitHub Pages 단일 페이지)

> 오라클 서버·kvdb·봇·FreeLLMAPI 같은 중간 다리 없이, 브라우저가 무료 AI API를 **직접** 부르는 회의실입니다.
> 키는 **접속한 브라우저(localStorage)에만** 저장되고, 공개 저장소 코드에는 아무 비밀도 들어가지 않습니다.

## 구성

```
ai-meeting-room/
├─ index.html          ← 전부 여기 하나. 빌드 없음. 그대로 GitHub Pages에 올리면 끝.
├─ README.md           ← 이 문서
├─ cors-report.md      ← 무료 API별 브라우저 직결(CORS) 실측 결과표
├─ cors_probe.py       ← 위 표를 다시 뽑는 실측 스크립트
└─ relay/
   └─ relay.py         ← (선택) 브라우저에서 막히는 API용 초경량 중계기
```

## 한 일

1. 질문을 입력하면 켜 둔 참석자들이 **동시에(병렬)** 답합니다.
2. 답마다 `공급자 · 모델 · 응답시간(ms) · 토큰 · 성공/실패 · HTTP 코드 · 실제 에러 문구`가 그대로 보입니다.
   ("어디서 성공했고 어디서 막혔는지"를 눈으로 확인하는 것이 1순위)
3. 2명 이상 성공하면 **요약 담당**이 `핵심 결론 3줄 + AI별로 갈린 지점 + 지금 할 일`로 정리합니다.
4. 상단 `회의록`을 누르면 지금까지의 회의가 **Markdown 파일**로 저장됩니다.
5. 상단 `진단`을 누르면 공급자별로 1토큰짜리 요청을 보내 **정상 / 도달은 됨(키·모델 문제) / 차단(CORS)** 을 구분해 보여줍니다.
6. `설정`에서 키 입력 → `모델 목록 불러오기`로 실제 모델 id를 확인 → 참석자별 모델을 고를 수 있습니다.
7. `키 없이 화면 미리보기(데모)` — 키를 넣기 전에 `index.html?demo=1` 로 화면과 흐름을 먼저 확인.
8. 429(무료 한도·혼잡)·5xx는 **1.5초 → 4초 간격으로 자동 2회 더 재시도**하고, 그래도 실패하면 카드에 이유를 그대로 보여줍니다. 재시도로 성공하면 `재시도 N회` 칩이 붙습니다.
9. 무료가 아닌 모델을 고르면 설정 화면에 `유료 과금될 수 있음` 경고 칩이 붙습니다(Z.ai는 Flash 3종, OpenRouter는 `:free` 모델만 무료).

## 배포 — 완료 (2026-12-15)

| 항목 | 값 |
|---|---|
| 저장소 | https://github.com/jongdary2/ai-meeting-room (Public) |
| 라이브 주소 | **https://jongdary2.github.io/ai-meeting-room/** (HTTP 200 확인) |
| Pages 소스 | **`gh-pages` 브랜치 / (root)** — 내용은 `main`과 같습니다 |

> **왜 gh-pages인가**: 이 저장소를 처리한 자동화 계정(Pickle GitHub App)에는 Pages API 권한이 없어
> `POST/PUT /repos/.../pages`가 `403 Resource not accessible by integration`이었습니다.
> 대신 `gh-pages` 브랜치를 만들자 GitHub이 Pages를 자동으로 켰고, 같은 주소로 서비스됩니다.
> `main / (root)`로 맞추고 싶다면 저장소 → Settings → Pages → Source를 `main / (root)`로 한 번 바꾸면 됩니다.

### 앞으로 수정할 때 (중요)

`main`에만 푸시하면 **라이브에는 반영되지 않습니다.** 두 브랜치를 함께 올리세요.

```bash
git push origin main
git push origin main:gh-pages
```

(GitHub Pages 무료: 사이트당 1GB · 월 100GB 트래픽 · 파일 1개 100MB — 이 앱은 37KB라 전혀 부담 없음)

## 실서비스 검증 기록 (2026-12-15 01:29 KST, 배포된 페이지에서 실측)

`진단` 버튼으로 공급자별 1토큰 요청을 실제로 보낸 결과 — 가짜 키를 넣어 "도달/차단"만 구분했습니다.

| 공급자 | 경로 | 결과 |
|---|---|---|
| Google Gemini | 직결 | `HTTP 400` 도달 · Please pass a valid API key |
| Groq | 직결 | `HTTP 401` 도달 · Invalid API Key |
| OpenRouter | 직결 | `HTTP 401` 도달 · Missing Authentication header |
| NVIDIA NIM | 중계 | `HTTP 401` 도달 · Invalid JWT serialization (엔비디아가 직접 준 응답) |
| Open AI Service Hub | 중계 | `HTTP 503` 도달 · hasa 키가 서버에 설정되지 않았습니다 |
| LG K-EXAONE | 중계 | `HTTP 503` 도달 · exaone 키가 서버에 설정되지 않았습니다 |

→ 직결 4곳·중계 3곳 모두 `차단(CORS)`이 아니라 **도달**했습니다.
→ 중계 경로는 페이지 → `https://…trycloudflare.com` → 오라클 중계기 → 업스트림까지 이어진 것이 확인됩니다
  (NVIDIA 응답이 엔비디아 자체 문구로 돌아옴).
→ 실제 "정상 응답"은 각 공급자 키를 넣은 뒤 확인됩니다.

스크린샷: `preview/04-실서비스-진단-직결4+중계3.png` · `preview/05-실서비스-중계-엔비디아-실응답.png` · `preview/06-실서비스-회의-데모.png`

## 처음 한 번만 하는 설정

1. 주소를 열고 오른쪽 위 `설정`
2. 브라우저 직결 4곳(제미나이·그록·OpenRouter·**Z.ai**)에 키를 붙여넣습니다(넣은 즉시 이 브라우저에만 저장).
   중계가 필요한 3곳은 아래 `중계 서버` 항목에 주소·토큰을 넣습니다.

| 공급자 | 키 발급 위치 | 무료 한도(계정 정책에 따라 변동) |
|---|---|---|
| Google Gemini | aistudio.google.com | 분당 15회 · 일 수백회 수준 |
| Groq | console.groq.com | 모델별 분당 10회 · 일 100회 |
| OpenRouter | openrouter.ai | `:free` 모델, 일 50회 |
| Z.ai (GLM) | z.ai | 계정 정책 따름 |
| NVIDIA NIM | build.nvidia.com | 분당 40회 (브라우저 차단 → 중계 필요) |
| Open AI Service Hub | open.hasa.re.kr | 일 500건 · RPM 10 (브라우저 차단 → 중계 필요) |
| LG K-EXAONE | docs.exaone.ai | 30일 만료 · 분당 60회 (브라우저 차단 → 중계 필요) |

3. `모델 목록 불러오기` → 참석자별 모델 확인 → `진단 실행`으로 정상/차단 확인.
   Z.ai 키를 넣으면 **⚡ GLM 플래시**(`glm-4.7-flash`)가 참석자 목록에 자동으로 보이고 기본 ON 입니다.
4. `설정 내보내기`로 JSON 백업(키 포함이므로 안전한 곳에). 다른 기기에서는 `설정 가져오기`.

> **주의**: 내보낸 JSON에는 키가 들어 있습니다. 공개 저장소·메신저에 올리지 마세요.

## 기본 참석자 13명 (2026-12 기준 실측 모델 id)

| # | 이름 | 공급자 | 모델 | 직결 |
|---|---|---|---|---|
| 1 | 제미나이 라이트 | Gemini | `gemini-3.5-flash-lite` | ✅ |
| 2 | 제미나이 플래시 | Gemini | `gemini-3.8-flash` | ✅ (혼잡 시 503) |
| 3 | 그록 CTO | Groq | `openai/gpt-oss-120b` | ✅ |
| 4 | 그록 개발 | Groq | `qwen/qwen3.8-27b` | ✅ |
| 5 | GLM 비판자 | OpenRouter | `z-ai/glm-5.3:free` | ✅ |
| 6 | 네모트론 분석 | OpenRouter | `nvidia/nemotron-3.5-super-vl:free` | ✅ |
| 7 | 뮤즈 카피 | OpenRouter | `meta/muse-ember-1.1:free` | ✅ |
| 8 | 젬마 교사 | OpenRouter | `google/gemma-4-31b-it:free` | ✅ |
| 9 | 울트라 추론 | OpenRouter | `nvidia/nemotron-3-ultra-550b-a55b:free` | ✅ |
| 10 | 엔비디아 NIM | NIM | `nvidia/nemotron-3.5-super-vl-120b-a12b` | ⛔ 중계 |
| 11 | HASA 큐웬 | HASA | `qwen3-coder` | ⛔ 중계 |
| 12 | 엑사원 | EXAONE | `k-exaone_v2.5` | ⛔ 중계 |
| 13 | **⚡ GLM 플래시** | **Z.ai** | **`glm-4.7-flash`** | ✅ |

기본값은 1·3·4·5·6·7·8·13 = **8명 ON**. 나머지는 설정에서 켜면 됩니다.
엔비디아·GLM 모델은 **OpenRouter 무료 모델로도 들어와 있어서**, 중계 없이도 9명까지 늘릴 수 있습니다.

### Z.ai 직결 (13번 · 2026-12-15 실측)

| 항목 | 값 |
|---|---|
| 엔드포인트 | `https://api.z.ai/api/paas/v4` (OpenAI 호환 · `POST /chat/completions`) |
| 무료 모델 | `glm-4.7-flash` · `glm-4.5-flash` · `glm-4.6v-flash` — **이 3종만 $0** |
| 유료 | `glm-5.x`·`glm-5.3-flash`·`glm-4.7`(플래시 아님) 등 나머지 (설정에서 고르면 경고 칩) |
| CORS | `POST`/`GET`은 `ACAO: <origin>` 반사 · 다만 **프리플라이트(OPTIONS)는 33회 중 10회만 헤더를 붙여줌** → 앱이 자동 재시도(최대 6회) |
| 실측 | `GET /models` → **200**, `POST /chat/completions` + `glm-4.7-flash` → **200 정상 응답**(3회 중 1회, 나머지 2회는 아래 429) |
| 프리플라이트 | `OPTIONS`가 200이면서 CORS 헤더를 빠뜨리는 일이 잦다(2/3). 그때 브라우저는 요청을 보내기 전에 막히므로 **Z.ai만 최대 6회 즉시 재시도**한다. 6회면 약 91%. |
| 현재 상태(2026-12-15 02:50) | 실서비스 Chrome에서 직결 호출이 반복 차단됨(재시도 12회 모두 `전송 0바이트·status 0` = 프리플라이트 거부). 서버(curl)에서는 같은 요청이 200으로 정상 응답. → 직결은 **키는 맞지만 브라우저에서 신뢰할 수 없음** |
| 무료 모델 혼잡 | `code 1305 · temporarily overloaded`(HTTP 429)가 시간대에 따라 연속으로 난다(2026-12-15 01:00~02:25 실측: `glm-4.7-flash` 12회 연속 429, 같은 시각 `glm-4.5-flash` 200). 앱은 1.5s·4s 재시도 후 실패 카드에 이유와 `glm-4.5-flash` 대안을 표시 |
| 대안(택1) | ① 같은 모델을 **OpenRouter `z-ai/glm-5.3:free`**로(이미 p05, 중계 0대) ② **중계 패스스루** — `relay/relay.py`에 `zai` 패스스루를 넣어 두었다(로컬 검증 완료, **아직 서버 미배포**) |
| 429 | `{"code":"1305","message":"The service may be temporarily overloaded…"}` — 무료 Flash 혼잡. 앱이 자동 재시도하지만 계속 뜨면 잠시 뒤 다시 |
| 모델 목록 주의 | `/models` 응답에 `glm-4.7-flash`가 **없습니다**(최신 유료 계열만 나옴). 그래서 앱이 무료 3종을 datalist 맨 앞에 직접 넣습니다. |

키는 `설정 → 1. 열쇠` 의 `Z.ai (GLM)` 칸에 넣습니다. 입력 즉시 그 브라우저(localStorage)에만 저장되고 코드·저장소에는 들어가지 않습니다.

**혼잡할 때**: `glm-4.7-flash`가 429(과부하)를 돌려주면 설정 → 참석자 → `GLM 플래시` 모델을 `glm-4.5-flash`로 바꾸면 된다(둘 다 무료, 2026-12-15 02:25 실측 `200 안녕하세요…`).
`glm-4.5-flash`는 기본값이 "사고(thinking)" 켜짐이라 답이 reasoning에 쓰이고 본문이 빈 채로 끝날 수 있는데,
앱은 Z.ai 호출에 `thinking:{type:"disabled"}`를 보내므로 이 문제가 없다(실측 확인).

## Z.ai를 중계로 돌리는 길 (준비만 됨 · 서버 미배포)

Z.ai 직결이 브라우저에서 계속 막힐 때의 해결책이다. `relay/relay.py`에 **패스스루 모드**를 넣어 두었다:
브라우저가 `X-Provider-Key` 헤더로 자기 Z.ai 키를 실어 보내면, 중계가 그 키로 Z.ai를 대신 부른다.
키는 서버 파일·환경변수에 **저장되지 않고** 그 요청 한 번에만 쓰인다(서버 키가 있으면 그것을 우선).

로컬 검증(2026-12-15 02:55, `relay/test_relay.py` — `ZAI_API_KEY` 환경변수가 있으면 실제 호출까지 확인):

| 항목 | 결과 |
|---|---|
| `OPTIONS /zai/chat/completions` | 204 · `ACAO` · `Allow-Headers: authorization,content-type,x-provider-key` |
| 토큰 없이 호출 | 401 `relay token 필요` |
| 토큰만 있고 `X-Provider-Key` 없음 | 503 `zai 키가 서버에 설정되지 않았습니다` |
| 토큰 + `X-Provider-Key`(실키) | Z.ai까지 도달 → `429 code 1305`(혼잡) 또는 `200` |
| 기존 `/nvidia` 경로 | 그대로 503(서버 키 없음) — 기존 동작 보존 |

### 배포하려면 (사람 손이 필요 · 아직 실행 안 함)

1. 오라클 1호기(`168.107.24.17`)의 `~/ai-relay/relay.py`를 이 파일로 교체(백업 먼저).
   - SSH 키: `downloads/ssh-key-2026-11-01.key` (워크스페이스 셸에는 `ssh` 바이너리가 없고 `paramiko`로 붙는다)
2. `sudo systemctl restart ai-relay` → `sudo systemctl status ai-relay`
3. 페이지 쪽: Z.ai를 중계 경유로 보내는 스위치(설정 사항 + `X-Provider-Key` 전송)를 추가해야 한다 — **지금은 직결만 한다**.
4. `설정 → 중계 토큰`에 `AI_RELAY_TOKEN`(금고)을 넣어야 중계가 열린다.

> 정리: 키 문제가 아니라 **Z.ai 엣지(WAF)의 프리플라이트 처리 + 무료 모델 혼잡(429)** 문제다.
> 둘 다 이 앱 안에서 고칠 수 없고, 서버 중계 또는 OpenRouter 무료 GLM이 현실적인 우회로다.

## 중계가 필요한 3곳 — 이미 켜 둠 (오라클 1호기)

브라우저에서 막히는 API(NVIDIA NIM · HASA · LG K-EXAONE)는 오라클 1호기의 초경량 중계기
(`relay/relay.py`, 표준 라이브러리만 · 유휴 RSS 약 22MB)가 대신 부릅니다.
키는 서버 환경변수(`/etc/ai-relay/relay.env`, root:ubuntu 0640)에만 있고 브라우저로 내려가지 않습니다.

| 항목 | 값 |
|---|---|
| 중계 HTTPS 주소 | `https://vector-tracker-openings-browse.trycloudflare.com` |
| 인증 | `Authorization: Bearer <중계 토큰>` (없으면 401) |
| 허용 오리진 | `https://jongdary2.github.io` |
| 서버 | 오라클 1호기 `168.107.24.17` (VM.Standard.E2.1.Micro · Ubuntu 24.04 · RAM 1GB) |
| 서비스 | `ai-relay.service`(중계) + `ai-relay-tunnel.service`(cloudflared) + `ai-relay-url.timer`(주소 기록) |

`설정 → 중계 주소`에 위 주소를, `중계 토큰`에 발급받은 토큰을 넣으면
NVIDIA NIM · HASA 큐웬 · 엑사원 참석자까지 켜집니다. (중계 주소는 기본값으로도 들어 있습니다.)

### 서버 관리 명령

```bash
cat ~/ai-relay/public-url.txt              # 지금 쓰는 터널 주소(재시작하면 바뀜)
sudo systemctl status ai-relay ai-relay-tunnel
sudo journalctl -u ai-relay -n 50
sudo systemctl restart ai-relay-tunnel     # 재시작하면 주소가 바뀐다
sudo nano /etc/ai-relay/relay.env          # NVIDIA_API_KEY / HASA_API_KEY / EXAONE_API_KEY 채우기
sudo systemctl restart ai-relay            # 키를 채운 뒤
```

**퀵터널 주의**: `trycloudflare.com` 주소는 cloudflared가 재시작하면 바뀝니다(주소는 `public-url.txt`에 자동 기록).
바뀌면 ① 이 문서의 표 ② `index.html`의 `DEFAULT_RELAY_URL` 두 곳을 새 주소로 고쳐 푸시하세요.
고정 주소가 필요하면 Cloudflare 계정 + 도메인으로 named tunnel을 만들어 `ai-relay-tunnel.service`를 그 터널로 바꾸면 됩니다.

## 알려진 한계

- 키를 브라우저에 두는 방식의 숙명: **그 브라우저를 쓰는 사람은 키를 쓸 수 있습니다.** 개인 기기에서만 쓰세요.
- 공용 와이파이·남의 PC에서 열면 키가 그 기기에 남습니다. `전체 초기화`로 지울 수 있습니다.
- 무료 한도는 공급자 정책이라 예고 없이 바뀝니다. 429가 나면 잠시 뒤 다시 보내거나 참석자를 줄이세요.
- 응답이 길면 `max_tokens 700`에서 잘립니다. 필요하면 코드의 값을 올리세요.
- `gemini-3.8-flash`는 혼잡 시 503이 잦습니다(과거 실측). 기본은 라이트 모델로 두었습니다.
