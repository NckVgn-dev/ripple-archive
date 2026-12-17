from types import SimpleNamespace

import pytest

from tuby import TubyError
from tuby.models import Claim, Scene
from tuby.writer import ScriptDraft, write_script


class FakeMessages:
    def __init__(self, response):
        self.response = response
        self.kwargs = None

    def parse(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def fake_client(response):
    msgs = FakeMessages(response)
    return SimpleNamespace(beta=SimpleNamespace(messages=msgs)), msgs


DRAFT = ScriptDraft(
    title="The Typo", hook="One error.", scenes=[Scene(text="A probe.", queries=["Mars probe 1999"])],
    claims=[Claim(claim="Lost 1999", source="NASA")], description="d", tags=["t"],
)


def test_write_script_returns_script_with_format_and_language():
    client, msgs = fake_client(SimpleNamespace(stop_reason="end_turn", parsed_output=DRAFT))
    s = write_script("Mars Climate Orbiter", fmt="doc", language="nl", client=client)
    assert s.title == "The Typo" and s.format == "doc" and s.language == "nl"
    assert "Mars Climate Orbiter" in msgs.kwargs["messages"][0]["content"]


def test_write_script_uses_opus_with_adaptive_thinking_and_fallback():
    client, msgs = fake_client(SimpleNamespace(stop_reason="end_turn", parsed_output=DRAFT))
    write_script("x", client=client)
    k = msgs.kwargs
    assert k["model"] == "claude-opus-5-5"
    assert k["thinking"] == {"type": "adaptive"}
    assert k["output_config"] == {"effort": "high"}
    assert k["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in k["betas"]
    assert k["output_format"] is ScriptDraft


def test_short_prompt_asks_for_short_word_count():
    client, msgs = fake_client(SimpleNamespace(stop_reason="end_turn", parsed_output=DRAFT))
    write_script("x", fmt="short", client=client)
    assert "130" in msgs.kwargs["messages"][0]["content"]


def test_refusal_raises_tuby_error():
    client, _ = fake_client(SimpleNamespace(stop_reason="refusal", parsed_output=None))
    with pytest.raises(TubyError):
        write_script("x", client=client)
