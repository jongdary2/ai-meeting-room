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

## 배포 (3분)

```bash
# 1) 새 저장소 (예: jongdary2/ai-meeting-room) 를 Public 으로 만든다
# 2) 파일 올린다
git init ai-meeting-room && cd ai-meeting-room
# index.html 만 있어도 동작합니다
git add index.html README.md
git commit -m "AI 회의실 1단계"
git branch -M main
git remote add origin git@github.com:jongdary2/ai-meeting-room.git
git push -u origin main
# 3) GitHub → Settings → Pages → Source: Deploy from a branch → main / (root)
```
주소: `https://jongdary2.github.io/ai-meeting-room/`
(GitHub Pages 무료: 사이트당 1GB · 월 100GB 트래픽 · 파일 1개 100MB — 이 앱은 34KB라 전혀 부담 없음)

## 처음 한 번만 하는 설정

1. 주소를 열고 오른쪽 위 `설정`
2. 아래 4곳에 키를 붙여넣습니다(넣은 즉시 이 브라우저에만 저장).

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
4. `설정 내보내기`로 JSON 백업(키 포함이므로 안전한 곳에). 다른 기기에서는 `설정 가져오기`.

> **주의**: 내보낸 JSON에는 키가 들어 있습니다. 공개 저장소·메신저에 올리지 마세요.

## 기본 참석자 12명 (2026-12 기준 실측 모델 id)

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

기본값은 1·3·4·5·6·7·8 = **7명 ON**. 나머지는 설정에서 켜면 됩니다.
엔비디아·GLM 모델은 **OpenRouter 무료 모델로도 들어와 있어서**, 중계 없이도 9명까지 늘릴 수 있습니다.

## 중계가 필요한 3곳 (선택)

브라우저에서 막히는 API는 `relay/relay.py`(표준 라이브러리만, 유휴 RSS 약 22MB)로 대신 부릅니다.
키는 서버 환경변수에만 있고 브라우저로 내려가지 않습니다.

```bash
export RELAY_TOKEN='길고-랜덤한-문자열'
export NVIDIA_API_KEY='...'
export HASA_API_KEY='...'
export EXAONE_API_KEY='...'
export ALLOW_ORIGIN='https://jongdary2.github.io'
python3 relay.py 8890
```
그리고 회의실 `설정 → 중계 주소`에 `https://<공개주소>` , `중계 토큰`에 `RELAY_TOKEN`을 넣습니다.
공개로 열 때는 `http://IP:8890`보다 cloudflared 퀵터널 같은 https 주소가 안전합니다.

## 알려진 한계

- 키를 브라우저에 두는 방식의 숙명: **그 브라우저를 쓰는 사람은 키를 쓸 수 있습니다.** 개인 기기에서만 쓰세요.
- 공용 와이파이·남의 PC에서 열면 키가 그 기기에 남습니다. `전체 초기화`로 지울 수 있습니다.
- 무료 한도는 공급자 정책이라 예고 없이 바뀝니다. 429가 나면 잠시 뒤 다시 보내거나 참석자를 줄이세요.
- 응답이 길면 `max_tokens 700`에서 잘립니다. 필요하면 코드의 값을 올리세요.
- `gemini-3.8-flash`는 혼잡 시 503이 잦습니다(과거 실측). 기본은 라이트 모델로 두었습니다.
