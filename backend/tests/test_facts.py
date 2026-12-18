from __future__ import annotations

from datetime import date

from digest.grading.facts import check_facts

SOURCE = "厚生労働省は23日、東京都で患者が1万2000人になったと発表した。ジョンソン氏が会見した。"


def check(draft: str) -> list[str]:
    report = check_facts(
        draft,
        draft_number=1,
        source=SOURCE,
        title="新型インフルエンザ、患者増える",
        published_on=date(2009, 5, 24),
    )
    assert report.passed == (not report.problems)
    return report.problems


def test_faithful_draft_passes() -> None:
    # Names shortened, numbers in another form and a date completed from the publication date.
    draft = "2009年5月23日、厚生労働省が言った。東京の患者は12000人だ。ジョンソンさんが話した。"
    assert check(draft) == []


def test_added_or_changed_names_fail() -> None:
    problems = check("大阪で患者が1万2000人になった。スミス氏が話した。")
    assert [p.split(" is not")[0] for p in problems] == ["The name 大阪", "The name スミス"]


def test_a_number_is_not_taken_for_a_name() -> None:
    problems = check("月三千から一万二千人の患者が出た。")
    assert [p.split(" is not")[0] for p in problems] == ["The number 三千"]


def test_malformed_number_is_reported_once_and_says_how_to_fix_it() -> None:
    [problem] = check("二〇〇十九年に患者が増えた。")
    assert problem.startswith("二〇〇十九 is not a correct number") and "in digits" in problem


def test_wrong_number_fails() -> None:
    assert check("患者は1万3000人になった。") == [
        "The number 1万3000 is not in the source. Use the number the source gives, or leave it out."
    ]
