# claude-korean-guard

답변이나 도구 호출 앞 진행 문장이 한국어가 아니면 한국어로 다시 쓰게 하는 훅입니다. 동작과 설정은 [플러그인 README](./plugins/korean-guard/README.md)에 있습니다.

판정 기준(한글 비율 23% 등)은 제가 5개월 동안 개발 실무에 쓴 세션 기록으로 백테스트해 정했습니다. 수치를 정한 방법과 바꾸는 방법은 [판정 기준](./plugins/korean-guard/README.md#판정-기준)에 있습니다.

## 설치

```text
/plugin marketplace add M1nu0x0/claude-korean-guard
/plugin install korean-guard@claude-korean-guard
```
