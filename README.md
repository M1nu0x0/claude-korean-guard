# claude-korean-guard

답변이나 도구 호출 앞 진행 문장이 한국어가 아니면 한국어로 다시 쓰게 하는 훅입니다. Claude Code와 Codex에서 함께 쓸 수 있습니다. 동작과 설정은 [플러그인 README](./plugins/korean-guard/README.md)에 있습니다.

판정 기준(한글 비율 23% 등)은 제가 5개월 동안 개발 실무에 쓴 세션 기록으로 백테스트해 정했습니다. 수치를 정한 방법과 바꾸는 방법은 [판정 기준](./plugins/korean-guard/README.md#판정-기준)에 있습니다.

## 설치

### Claude Code

```text
/plugin marketplace add M1nu0x0/claude-korean-guard
/plugin install korean-guard@claude-korean-guard
```

### Codex

```bash
codex plugin marketplace add M1nu0x0/claude-korean-guard
```

마켓플레이스를 추가한 뒤 Codex의 플러그인 목록에서 `korean-guard`를 설치하고, `/hooks`(데스크톱 앱은 Settings > Hooks)에서 korean-guard 훅을 승인하세요. Codex는 승인하기 전까지 훅을 실행하지 않습니다. 자세한 내용은 [Codex에서 쓰기](./plugins/korean-guard/README.md#codex에서-쓰기)에 있습니다.
