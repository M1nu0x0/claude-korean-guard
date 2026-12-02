#!/usr/bin/env python3
# 답변의 주 언어가 한국어가 아닐 때(한글이 전체 글자의 23% 미만, KOREAN_GUARD_HANGUL_MIN_RATIO로 조정)를 감지한다.
from __future__ import annotations

import sys

HANGUL_MIN_RATIO_ENV = "KOREAN_GUARD_HANGUL_MIN_RATIO"
DEFAULT_HANGUL_MIN_RATIO = 0.23
PROGRESS_MIN_NON_HANGUL = 20
ANSWER_MIN_NON_HANGUL = 40
TAIL_BYTES = 4 * 1024 * 1024
KOREAN_ANSWER_ACK = "(한국어 답변이 맞아 다시 쓰지 않습니다.)"
PROMPT_CONTEXT = (
    "응답 언어: 한국어(존댓말). 도구 호출 사이의 짧은 진행 문장도 한국어로 쓴다. 기술 용어·식별자·명령만 원문으로 둔다."
)


def not_korean(text: str | None, min_non_hangul: int) -> bool:
    import re

    prose = re.sub(
        r"```.*?```|`[^`\n]*`|https?://\S+|^[ \t]*\|[^\n]*",
        "",
        text or "",
        flags=re.DOTALL | re.MULTILINE,
    )
    hangul = len(re.findall("[가-힣]", prose))
    non_hangul = sum(map(str.isalpha, prose)) - hangul
    return non_hangul >= min_non_hangul and hangul < (hangul + non_hangul) * hangul_min_ratio()


def foreign_lines(text: str | None) -> list[str]:
    # 걸린 줄을 눈앞에 보여 줘야 모델이 답을 다시 읽지 않고 ACK로 넘기지 못한다. 판정은 줄마다, 인용은 쓴 그대로.
    import re

    unfenced = re.sub(r"```.*?```", "", text or "", flags=re.DOTALL)
    lines = dict.fromkeys(line.strip() for line in unfenced.splitlines() if not_korean(line, 1))
    # 짝 없는 surrogate가 있으면 json.dumps(ensure_ascii=False) 출력에서 훅이 죽는다.
    return [line[:120].encode("utf-8", "replace").decode() for line in list(lines)[:3]]


def hangul_min_ratio() -> float:
    # import os(약 1ms)는 not_korean이 비율을 실제로 비교할 때만 치른다.
    import os

    try:
        ratio = float(os.environ.get(HANGUL_MIN_RATIO_ENV, DEFAULT_HANGUL_MIN_RATIO))
    except ValueError:
        return DEFAULT_HANGUL_MIN_RATIO
    return ratio if 0 <= ratio <= 1 else DEFAULT_HANGUL_MIN_RATIO


def tail(path: str) -> bytes:
    with open(path, "rb") as f:
        f.seek(max(0, f.seek(0, 2) - TAIL_BYTES))
        return f.read()


def text_before(transcript: bytes, tool_use_id: str) -> str:
    import json

    def messages_with_id(item_id):
        needle, pos = f'"id":"{item_id}"'.encode(), len(transcript)
        while (pos := transcript.rfind(needle, 0, pos)) >= 0:
            pos = transcript.rfind(b"\n", 0, pos) + 1
            end = transcript.find(b"\n", pos)
            entry = json.loads(transcript[pos : end if end >= 0 else None])
            if entry.get("type") == "assistant":
                yield entry["message"]

    message_id = next(
        (
            message["id"]
            for message in messages_with_id(tool_use_id)
            if any(block.get("id") == tool_use_id for block in message["content"])
        ),
        None,
    )
    if not message_id:
        return ""
    return "\n".join(
        block.get("text", "")
        for message in messages_with_id(message_id)
        if message.get("id") == message_id
        for block in message["content"]
    )


def codex_text_before(transcript: bytes, tool_use_id: str) -> str:
    # Code Mode에서 tool_use_id는 call_id가 아니라 item_completed의 item.id로만 나오므로 레코드 종류를 가리지 않고 찾는다.
    import json

    end = transcript.find(f'"{tool_use_id}"'.encode())
    if end < 0:
        return ""
    texts = []
    for line in reversed(transcript[:end].splitlines()[:-1]):
        try:
            entry = json.loads(line)
        except ValueError:
            # tail의 첫 줄은 중간부터 잘려 있을 수 있다.
            break
        if entry.get("type") != "response_item":
            continue
        item = entry["payload"]
        if item.get("role") == "assistant":
            texts.extend(content.get("text", "") for content in item.get("content", []))
        elif not item.get("type", "").endswith("_call"):
            break
    return "\n".join(texts)


def main() -> None:
    raw = sys.stdin.read()
    # PROMPT_CONTEXT에는 따옴표·역슬래시가 없어 JSON 문자열에 그대로 넣는다.
    if '"hook_event_name":"UserPromptSubmit"' in raw:
        print('{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":"' + PROMPT_CONTEXT + '"}}')
        return

    # json·re는 위 빠른 경로가 import(약 4ms)를 건너뛰도록 쓰는 함수 안에서 불러온다.
    import json

    payload = json.loads(raw)
    event = payload.get("hook_event_name")
    # Claude Code 훅 입력에는 turn_id가 없고 Codex는 모든 이벤트에 넣는다.
    codex = "turn_id" in payload

    if event == "UserPromptSubmit":
        context = PROMPT_CONTEXT
    elif (
        event == "PostToolUse"
        and payload.get("tool_use_id")
        and payload.get("transcript_path")
        and not_korean(
            (codex_text_before if codex else text_before)(tail(payload["transcript_path"]), payload["tool_use_id"]),
            PROGRESS_MIN_NON_HANGUL,
        )
    ):
        context = "방금 도구 호출 앞에 쓴 문장이 한국어가 아니었습니다. 이후 진행 문장과 답변은 한국어(존댓말)로 쓰세요."
    elif (
        event == "Stop"
        and not payload.get("stop_hook_active")
        and not_korean(payload.get("last_assistant_message"), ANSWER_MIN_NON_HANGUL)
    ):
        # 명령 출력·식별자를 옮긴 줄도 글자 수에 들어가므로 한국어 답변인지는 모델이 문장을 보고 판단한다.
        # Claude Code는 빈 응답을 받으면 다시 응답하게 해서 답변 전체가 반복되므로, 한 줄을 남기게 한다.
        quoted = "".join(f"\n> {line}" for line in foreign_lines(payload.get("last_assistant_message")))
        context = (
            "마지막 답변에서 코드 블록·인라인 코드·표 행을 뺀 글자 중 한글이 적습니다."
            " 설명 문장이 한국어가 아닌 언어로 쓰였다면 같은 내용을 한국어(존댓말)로 다시 써서 끝내세요."
            " 설명 문장은 한국어이고 명령 출력·식별자·로그를 그대로 옮긴 줄 때문에 걸렸다면,"
            " 답변을 다시 쓰거나 반복하지 말고 `"
            + KOREAN_ANSWER_ACK
            + "` 한 줄만 쓰고 끝내세요."
            + (f"\n\n한글이 적은 줄 예시(전부가 아닐 수 있으니 답변 전체를 다시 읽고 판단하세요):{quoted}" if quoted else "")
        )
    else:
        return

    if codex and event == "Stop":
        # Codex Stop은 additionalContext를 무시하고 decision·reason만 모델에 넘긴다.
        output = {"decision": "block", "reason": context}
    else:
        output = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": context}}
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
