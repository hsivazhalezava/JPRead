from __future__ import annotations

import pytest

from digest.grading.grammar import distinct_patterns, is_known, same_pattern


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("〜によると", "〜によると / 〜によれば"),
        ("〜によると / 〜によれば", "〜によれば"),
        ("〜によると", "によると"),
        ("〜によると", "～によると／～によれば"),
        ("〜ようとする と", "〜ようとすると"),
        ("〜上で (when doing / after)", "〜上で （when doing／after）"),
    ],
)
def test_spellings_of_one_pattern_match(a: str, b: str) -> None:
    assert same_pattern(a, b) and same_pattern(b, a)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("〜のに", "〜に"),
        ("〜ので", "〜で"),
        ("〜の疑いがある", "〜疑いがある"),
        ("〜上で (when doing)", "〜上で (after)"),
        ("〜上で (when doing / after)", "〜上で (before / after)"),
        ("〜ことになった", "〜ことになっている"),
        ("〜", "/"),
    ],
)
def test_different_patterns_do_not_match(a: str, b: str) -> None:
    assert not same_pattern(a, b) and not same_pattern(b, a)


def test_a_pattern_is_known_if_any_in_the_list_is_the_same() -> None:
    assert is_known("〜によれば", ["〜ため", "〜によると / 〜によれば"])
    assert not is_known("〜によれば", [])


def test_other_spellings_of_a_pattern_are_counted_once() -> None:
    patterns = ["〜に加え", "〜ものの", "〜に加え / 〜に加えて"]
    assert distinct_patterns(patterns) == ["〜に加え", "〜ものの"]
