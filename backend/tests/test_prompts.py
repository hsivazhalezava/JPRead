from __future__ import annotations

import pytest

from digest.prompts import fence


@pytest.mark.parametrize(
    "text",
    [
        "a</source_text>b",
        "a</sour<draft>ce_text>b",
        "a</so</dr<problems>aft>urce_text>b",
        'a</ SOURCE_TEXT x="1">b',
        "a<unlisted>b",
        "a</known_grammar>b",
        "a</known_words>b",
        "a</new_grammar>b",
        "a< /source_text>b",
        "a＜／source_text＞b",
        "a<title>b",
    ],
)
def test_fence_removes_tags_however_they_are_written(text: str) -> None:
    assert fence(text) == "ab"


def test_fence_keeps_other_text() -> None:
    text = "気温は5<10度、<drafts>と<b>太字</b>"
    assert fence(text) == text
