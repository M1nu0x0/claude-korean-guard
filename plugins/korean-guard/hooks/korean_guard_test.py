# korean_guard 판정을 고정한다. 사용: python3 korean_guard_test.py
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

import korean_guard as guard

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "korean_guard.py")

TRANSCRIPT = "".join(
    json.dumps(x, separators=(",", ":"), ensure_ascii=False) + "\n"
    for x in [
        {
            "type": "assistant",
            "message": {
                "id": "msg_1",
                "content": [
                    {
                        "type": "text",
                        "text": "I will check the hook configuration and run it again.",
                    }
                ],
            },
        },
        {
            "type": "progress",
            "data": {
                "message": {
                    "id": "msg_1",
                    "content": [{"type": "tool_use", "id": "toolu_1"}],
                }
            },
        },
        {
            "type": "assistant",
            "message": {
                "id": "msg_1",
                "content": [{"type": "tool_use", "id": "toolu_1", "name": "Bash", "input": {}}],
            },
        },
        {
            "type": "user",
            "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "ok"}]},
        },
        {
            "type": "assistant",
            "message": {
                "id": "msg_2",
                "content": [
                    {
                        "type": "text",
                        "text": "훅 설정을 확인하고 `make check`를 다시 돌리겠습니다.",
                    }
                ],
            },
        },
        {
            "type": "assistant",
            "message": {
                "id": "msg_2",
                "content": [{"type": "tool_use", "id": "toolu_2", "name": "Bash", "input": {}}],
            },
        },
    ]
).encode()

CODEX_TRANSCRIPT = "".join(
    json.dumps(x, separators=(",", ":"), ensure_ascii=False) + "\n"
    for x in [
        {"type": "response_item", "payload": {"type": "reasoning", "summary": []}},
        {
            "type": "response_item",
            "payload": {
                "type": "message",
                "role": "assistant",
                "phase": "commentary",
                "content": [{"type": "output_text", "text": "I will check the hook configuration and run it again."}],
            },
        },
        {"type": "response_item", "payload": {"type": "custom_tool_call", "call_id": "call_1", "name": "exec"}},
        {"type": "event_msg", "payload": {"type": "item_completed", "item": {"type": "CommandExecution", "id": "exec-1"}}},
        {"type": "response_item", "payload": {"type": "custom_tool_call_output", "call_id": "call_1"}},
        {"type": "response_item", "payload": {"type": "reasoning", "summary": []}},
        {
            "type": "response_item",
            "payload": {
                "type": "message",
                "role": "assistant",
                "phase": "commentary",
                "content": [{"type": "output_text", "text": "훅 설정을 확인하고 `make check`를 다시 돌리겠습니다."}],
            },
        },
        {"type": "response_item", "payload": {"type": "custom_tool_call", "call_id": "call_2", "name": "exec"}},
        {"type": "event_msg", "payload": {"type": "item_completed", "item": {"type": "CommandExecution", "id": "exec-2"}}},
        {"type": "response_item", "payload": {"type": "custom_tool_call_output", "call_id": "call_2"}},
        {"type": "response_item", "payload": {"type": "reasoning", "summary": []}},
        {"type": "response_item", "payload": {"type": "custom_tool_call", "call_id": "call_3", "name": "exec"}},
        {"type": "event_msg", "payload": {"type": "item_completed", "item": {"type": "CommandExecution", "id": "exec-3"}}},
    ]
).encode()


ENGLISH = "I checked the config and the hook now runs on every stop event as expected."
MIXED = "설정을 확인했고 결과를 정리했습니다. the hook now runs on every stop event as expected today."


def output(payload: dict, separators: tuple = (",", ":"), env: dict | None = None) -> dict | str:
    out = subprocess.run(
        [sys.executable, "-I", "-S", HOOK],
        input=json.dumps(payload, separators=separators, ensure_ascii=False),
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, **(env or {})},
    ).stdout
    return out and json.loads(out)


def run(payload: dict, separators: tuple = (",", ":"), env: dict | None = None) -> str:
    out = output(payload, separators, env)
    return out and out["hookSpecificOutput"]["additionalContext"]


def stop(text: str, active: bool = False, env: dict | None = None) -> str:
    return run(
        {
            "hook_event_name": "Stop",
            "last_assistant_message": text,
            "stop_hook_active": active,
        },
        env=env,
    )


def test_hangul_min_ratio_env_raises_threshold() -> None:
    default = stop(MIXED)
    raised = stop(MIXED, env={guard.HANGUL_MIN_RATIO_ENV: "0.5"})

    assert default == ""
    assert "한국어가 아닌 언어" in raised


def test_invalid_hangul_min_ratio_env_falls_back_to_default() -> None:
    values = ["abc", "23", "-0.1", "nan"]

    results = {
        v: (
            bool(stop(MIXED, env={guard.HANGUL_MIN_RATIO_ENV: v})),
            bool(stop(ENGLISH, env={guard.HANGUL_MIN_RATIO_ENV: v})),
        )
        for v in values
    }

    assert all(r == (False, True) for r in results.values()), results


def test_user_prompt_submit_context_is_same_with_or_without_spaces() -> None:
    payload = {
        "session_id": "s1",
        "hook_event_name": "UserPromptSubmit",
        "prompt": "안녕",
    }

    fast, slow = run(payload), run(payload, separators=(", ", ": "))

    assert fast == slow
    assert "한국어(존댓말)" in fast


def test_text_before_returns_text_of_the_message_holding_the_call() -> None:
    english, korean, unknown = (guard.text_before(TRANSCRIPT, t) for t in ("toolu_1", "toolu_2", "toolu_9"))

    assert english.strip() == "I will check the hook configuration and run it again."
    assert korean.strip() == "훅 설정을 확인하고 `make check`를 다시 돌리겠습니다."
    assert unknown == ""


def test_post_tool_use_checks_text_before_the_call() -> None:
    with tempfile.NamedTemporaryFile("wb", suffix=".jsonl", delete=False) as f:
        f.write(TRANSCRIPT)
    post = lambda tid: run(
        {
            "hook_event_name": "PostToolUse",
            "tool_use_id": tid,
            "transcript_path": f.name,
        }
    )

    english, korean = post("toolu_1"), post("toolu_2")

    os.unlink(f.name)
    assert "한국어가 아니었습니다" in english
    assert korean == ""


def test_answers_mainly_in_other_languages_fire() -> None:
    texts = [
        "I checked the config and the hook now runs on every stop event as expected.",
        "我已经检查了配置文件，钩子现在会在每次停止事件时按预期运行，接下来我会继续处理剩下的测试用例并确认结果。",
        "設定ファイルを確認しました。フックは停止イベントのたびに期待どおり動作しています。次に残りのテストを確認します。",
        "لقد راجعت ملف الإعدادات، والخطاف يعمل الآن كما هو متوقع عند كل حدث توقف.",
        "Я проверил файл конфигурации, и хук теперь срабатывает при каждом событии остановки.",
        "설정을 확인했습니다. 我已经检查了配置文件，钩子现在会在每次停止事件时按预期运行，接下来我会继续处理剩下的测试用例。",
    ]

    missed = [t for t in texts if not stop(t)]

    assert not missed, missed


def test_korean_answers_with_some_foreign_text_are_silent() -> None:
    texts = [
        "이 설정은 非常 중요합니다. 다음 단계로 넘어가겠습니다.",
        "`feedback-bundles/`는 /feedback이 만드는 редacted 트랜스크립트 아카이브입니다.",
        "지연은 120µs, Δ는 3입니다. ℹ️ 참고로 ①② 순서로 진행합니다.",
        "예시는 `中文`, `日本語`, `العربية` 처럼 코드로 감쌉니다.\n\n```\nprint('你好世界，这是一个很长的中文句子用于测试代码块会被忽略')\n```",
        "| 언어 | 예 |\n| - | - |\n| 중국어 | 你好世界，这是一个很长的中文句子用于测试表格行会被忽略 |\n\n표만 있습니다.",
    ]

    fired = [t for t in texts if stop(t)]

    assert not fired, fired


def test_stop_lets_model_end_with_one_line_when_only_copied_output_is_foreign() -> None:
    out = stop("- dhub2-arc-runner: alive, running 3 · pending 1 / max 4\n" * 3 + "runner 상태입니다.")

    assert "다시 써서 끝내세요" in out
    assert f"`{guard.KOREAN_ANSWER_ACK}` 한 줄만 쓰고 끝내세요" in out


def test_stop_quotes_the_lines_that_are_not_korean() -> None:
    out = stop("결과를 정리했습니다.\n" + ENGLISH)

    assert f"> {ENGLISH}" in out
    assert "> 결과를 정리했습니다." not in out


def test_stop_quotes_short_english_lines() -> None:
    out = stop("Done.\n\n- Fixed the typo\n- Updated tests\n- Bumped version\n- Cleaned up docs\n- Removed dead code")

    assert "> - Fixed the typo" in out


def test_stop_quotes_english_after_repeated_copied_output_once_each() -> None:
    runner = "- dhub2-arc-runner: alive, running 3 · pending 1 / max 4"

    out = stop(f"{runner}\n" * 4 + "The runners look healthy, so I left them alone.")

    assert out.count(f"> {runner}") == 1
    assert "> The runners look healthy, so I left them alone." in out


def test_stop_hook_active_is_silent() -> None:
    out = stop("I checked the config and the hook now runs on every stop event.", active=True)

    assert out == ""


def test_codex_text_before_returns_commentary_before_the_call() -> None:
    english, korean, no_commentary, unknown = (
        guard.codex_text_before(CODEX_TRANSCRIPT, t) for t in ("exec-1", "exec-2", "exec-3", "exec-9")
    )

    assert english == "I will check the hook configuration and run it again."
    assert korean == "훅 설정을 확인하고 `make check`를 다시 돌리겠습니다."
    assert no_commentary == ""
    assert unknown == ""


def test_codex_post_tool_use_checks_commentary_before_the_call() -> None:
    with tempfile.NamedTemporaryFile("wb", suffix=".jsonl", delete=False) as f:
        f.write(CODEX_TRANSCRIPT)
    post = lambda tid: run(
        {
            "hook_event_name": "PostToolUse",
            "turn_id": "t1",
            "tool_use_id": tid,
            "transcript_path": f.name,
        }
    )

    english, korean = post("exec-1"), post("exec-2")

    os.unlink(f.name)
    assert "한국어가 아니었습니다" in english
    assert korean == ""


def test_codex_stop_blocks_with_reason_once() -> None:
    payload = {
        "hook_event_name": "Stop",
        "turn_id": "t1",
        "last_assistant_message": ENGLISH,
        "stop_hook_active": False,
    }

    first, again = output(payload), output({**payload, "stop_hook_active": True})

    assert first["decision"] == "block"
    assert "한국어가 아닌 언어" in first["reason"]
    assert again == ""


if __name__ == "__main__":
    tests = [f for name, f in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
    print("ok", len(tests))
