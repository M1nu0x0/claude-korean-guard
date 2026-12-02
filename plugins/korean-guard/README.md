# korean-guard

답변이나 도구 호출 앞 진행 문장이 한국어가 아니면 한국어로 다시 쓰게 하는 훅입니다. Claude Code와 Codex가 같은 [hooks.json](./hooks/hooks.json)을 씁니다.

## 설치

설치 방법은 [레포 README](../../README.md#설치)에 있습니다.

## Codex에서 쓰기

- **훅 승인**: Codex는 설치만으로 훅을 신뢰하지 않습니다. 설치한 뒤 CLI에서는 `/hooks`, 데스크톱 앱에서는 Settings > Hooks를 열어 korean-guard 훅을 승인하세요. 승인하기 전에는 훅이 실행되지 않습니다.
- **업데이트 뒤 다시 승인**: Codex는 승인을 훅 정의와 플러그인 파일의 해시에 묶어 둡니다. 플러그인을 업데이트해 `korean_guard.py`만 바뀌어도 훅이 승인 전 상태로 돌아가 실행되지 않으니, 업데이트할 때마다 `/hooks`에서 다시 승인하세요.
- **Windows**: Codex는 Windows에서 `commandWindows`에 적힌 `py -3`(Python 런처)로 훅을 실행합니다. [python.org 설치 파일](https://www.python.org/downloads/windows/)로 Python을 설치하면 `py`가 함께 깔립니다.
- **마켓플레이스 파일**: Codex용 `.agents/plugins/marketplace.json`과 Claude Code용 `.claude-plugin/marketplace.json`을 함께 둡니다. 두 파일의 마켓플레이스 이름이 같아서 어느 쪽으로 읽어도 플러그인 ID는 `korean-guard@claude-korean-guard`입니다.

## 동작

| 이벤트 | 동작 |
| - | - |
| `UserPromptSubmit` | 프롬프트마다 한국어(존댓말) 응답 지침을 넣습니다 |
| `PostToolUse` | 도구 호출 바로 앞 문장이 한국어가 아니면 이후 문장을 한국어로 쓰라고 알립니다 |
| `Stop` | 마지막 답변이 한국어가 아니면 한국어로 다시 써서 끝내게 합니다 |

## 판정 기준

코드 블록, 인라인 코드, URL, 표 행을 뺀 나머지 글자(`str.isalpha`가 참인 글자)를 셉니다. 한글이 아닌 글자가 최소 개수 이상이고, 그중 한글 비율이 기준보다 낮으면 한국어가 아닌 것으로 봅니다.

| 값 | 기본값 | 뜻 | 바꾸는 곳 |
| - | - | - | - |
| `DEFAULT_HANGUL_MIN_RATIO` | `0.23` | 한글이 글자의 23% 미만이면 한국어가 아님 | 환경변수 `KOREAN_GUARD_HANGUL_MIN_RATIO` |
| `PROGRESS_MIN_NON_HANGUL` | `20` | `PostToolUse`: 도구 호출 앞 문장에 한글 아닌 글자가 20개 미만이면 판정하지 않음 | `hooks/korean_guard.py` |
| `ANSWER_MIN_NON_HANGUL` | `40` | `Stop`: 마지막 답변에 한글 아닌 글자가 40개 미만이면 판정하지 않음 | `hooks/korean_guard.py` |

### 수치를 정한 방법

이 수치는 제가 5개월 동안 개발 실무에 쓴 Claude Code 세션 기록으로 백테스트해서 정했습니다.

### 수치 바꾸기

한글 비율 기준은 환경변수로 바꿉니다. Claude Code는 `~/.claude/settings.json`의 `env`에 넣고, Codex는 실행하는 셸에서 `export`합니다. 새 세션부터 적용됩니다.

```json
{
  "env": {
    "KOREAN_GUARD_HANGUL_MIN_RATIO": "0.3"
  }
}
```

- 값을 올리면 더 엄격해집니다. 영어가 섞인 답변을 더 많이 잡지만, 명령 출력·식별자가 많은 한국어 답변도 더 자주 걸립니다.
- 값을 내리면 느슨해집니다. 한국어 답변이 걸리는 일이 줄지만, 영어 답변을 놓칠 수 있습니다.
- 0–1 밖의 값이나 숫자가 아닌 값은 무시하고 `0.23`을 씁니다.

최소 글자 수(`20`, `40`)는 `hooks/korean_guard.py` 위쪽의 상수를 직접 고쳐야 합니다. 고친 뒤에는 `python3 hooks/korean_guard_test.py`로 테스트를 돌려 보세요.

## 참고

- 코드 블록, 인라인 코드, URL, 표 행은 판정에서 뺍니다. 기준 수치와 바꾸는 방법은 [판정 기준](#판정-기준)에 있습니다.
- `Stop`에 걸리면 한글이 적은 줄을 예시로 최대 3개 쓴 그대로 인용하고, 모델이 답변 전체를 다시 읽고 판단합니다. 설명 문장은 한국어이고 명령 출력·식별자를 그대로 옮긴 목록 때문에 걸렸다면 답변을 다시 쓰지 않고 `(한국어 답변이 맞아 다시 쓰지 않습니다.)` 한 줄만 남깁니다. Claude Code는 빈 응답으로 끝내면 다시 응답하게 해서, 한 줄도 없으면 답변 전체가 반복됩니다.
- `python3`(3.8 이상)이 필요합니다. Codex를 Windows에서 쓸 때는 `py -3`으로 실행합니다([Codex에서 쓰기](#codex에서-쓰기) 참고). 훅은 `python3 -I -S`로 실행해 `PYTHON*` 환경변수와 user site, `site` 모듈의 영향을 받지 않습니다.
- `~/.claude/settings.json`이나 `~/.codex/hooks.json`에 같은 훅을 직접 등록해 두었다면 지우세요. 남겨 두면 두 번 실행됩니다.
