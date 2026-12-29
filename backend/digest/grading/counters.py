"""Readings of a number with its counter: 1本 いっぽん, 3本 さんぼん, 四時 よじ.

The rules are adapted from ichiran's dict-counters.lisp, (c) 2014 Timofei Shatrov, MIT licence
(ichiran.LICENSE beside this file). Where they differ from it, and why, is in
docs/areas/speech.md, D45.
"""

from __future__ import annotations

import re

_ONES = ["", "いち", "に", "さん", "よん", "ご", "ろく", "なな", "はち", "きゅう"]
_HUNDREDS = {1: "ひゃく", 3: "さんびゃく", 6: "ろっぴゃく", 8: "はっぴゃく"}
_THOUSANDS = {1: "せん", 3: "さんぜん", 8: "はっせん"}

# Days of the month with their own reading, split into number and 日: ふつ + か.
_DAYS = {
    2: ("ふつ", "か"),
    3: ("みっ", "か"),
    4: ("よっ", "か"),
    5: ("いつ", "か"),
    6: ("むい", "か"),
    7: ("なの", "か"),
    8: ("よう", "か"),
    9: ("ここの", "か"),
    10: ("とお", "か"),
    14: ("じゅうよっ", "か"),
    20: ("はつ", "か"),
    24: ("にじゅうよっ", "か"),
}

# Counters by their reading without a sound change. か月 stands for ヶ月, カ月, 箇月 and so on.
_COUNTERS = {
    # Time
    "時": "じ", "時間": "じかん", "時半": "じはん", "分": "ふん", "分間": "ふんかん",
    "秒": "びょう", "秒間": "びょうかん", "週": "しゅう", "週間": "しゅうかん", "月": "がつ",
    "か月": "かげつ", "年": "ねん", "年間": "ねんかん", "年度": "ねんど", "年代": "ねんだい",
    "周年": "しゅうねん", "世紀": "せいき", "泊": "はく", "晩": "ばん",
    # People, age and school
    "名": "めい", "班": "はん", "歳": "さい", "才": "さい", "代": "だい",
    "年生": "ねんせい", "世帯": "せたい",
    # Things
    "本": "ほん", "匹": "ひき", "杯": "はい", "個": "こ", "枚": "まい", "台": "だい", "冊": "さつ",
    "足": "そく", "着": "ちゃく", "羽": "わ", "頭": "とう", "隻": "せき", "機": "き", "基": "き",
    "体": "たい", "点": "てん", "件": "けん", "通": "つう", "票": "ひょう", "種": "しゅ",
    "種類": "しゅるい", "巻": "かん", "曲": "きょく", "面": "めん", "箱": "はこ", "袋": "ふくろ",
    "皿": "さら", "組": "くみ", "束": "たば", "株": "かぶ", "口": "くち", "粒": "つぶ",
    "切れ": "きれ", "缶": "かん", "球": "きゅう", "対": "つい", "層": "そう", "列": "れつ",
    "柱": "はしら", "例": "れい", "カップ": "かっぷ",
    # Places
    "階": "かい", "軒": "けん", "戸": "こ", "棟": "むね", "丁目": "ちょうめ", "社": "しゃ",
    "校": "こう", "店舗": "てんぽ", "駅": "えき", "区": "く", "か国": "かこく", "か所": "かしょ",
    "畳": "じょう", "部屋": "へや",
    # Order and times
    "回": "かい", "回目": "かいめ", "度": "ど", "度目": "どめ", "番": "ばん", "番目": "ばんめ",
    "号": "ごう", "位": "い", "次": "じ", "期": "き", "等": "とう", "章": "しょう", "条": "じょう",
    "話": "わ", "部": "ぶ", "編": "へん", "版": "はん", "便": "びん", "課": "か", "巡": "じゅん",
    "周": "しゅう", "段": "だん", "桁": "けた", "通り": "とおり", "派": "は", "軍": "ぐん",
    # Sport
    "勝": "しょう", "敗": "はい", "連勝": "れんしょう", "戦": "せん", "回戦": "かいせん",
    "試合": "しあい", "冠": "かん", "塁": "るい",
    # Amounts and others
    "円": "えん", "倍": "ばい", "割": "わり", "歩": "ほ", "発": "はつ", "拍": "はく",
}  # fmt: skip
_KA = re.compile("[カヵヶケ箇](?=[月国所]$)")

# Another reading of the last digit: 四時 よじ, not よんじ.
_FOUR = {4: "よ"}
_CLOCK = {4: "よ", 7: "しち", 9: "く"}
_LAST_DIGIT = {
    "時": _CLOCK,
    "時間": _CLOCK,
    "時半": _CLOCK,
    "月": {4: "し", 7: "しち", 9: "く"},
    "年": _FOUR,
    "年間": _FOUR,
    "年度": _FOUR,
    "年生": _FOUR,
    "円": _FOUR,
    "畳": _FOUR,
    "晩": _FOUR,
}
# Counters read ひと and ふた after 1 and 2: 一箱 ひとはこ.
_NATIVE = frozenset(
    [
        "箱", "袋", "皿", "組", "束", "株", "口", "粒", "切れ", "棟", "桁", "通り", "駅", "晩",
        "柱", "部屋",
    ]
)  # fmt: skip
# More numbers with their own reading: 三柱 みはしら.
_OWN_NUMBERS = {
    "柱": {3: "み", 4: "よ", 6: "む", 8: "や", 10: "と"},
    "部屋": {10: "じゅっ"},
}

# The general rule. A number that ends in one of these places ends in っ before the first sound of
# the counter, and は becomes ぱ: 1本 いっぽん, 6回 ろっかい.
_K, _S, _T, _H = "かきくけこ", "さしすせそ", "たちつてと", "はひふへほ"
_SMALL_TSU = {1: _K + _S + _T + _H, 6: _K + _H, 8: _K + _S + _T + _H}
_SMALL_TSU |= {10: _SMALL_TSU[1], 100: _K + _H}
# After ん, は becomes ぱ as well (3分 さんぷん), or the counter is voiced (3本 さんぼん).
_AFTER_N = (3, 1000, 10000)
_VOICED = dict.fromkeys("本匹杯票軒足", _AFTER_N) | {"階": (3,)}
_P_AFTER_FOUR = frozenset(["分", "分間", "泊", "敗"])  # 4分 よんぷん, but 4本 よんほん
# Places where a counter does not follow the general rule: 3袋 さんふくろ, 8切れ はちきれ.
_ALL_PLACES = (1, 3, 6, 8, 10, 100, 1000, 10000)
_UNCHANGED = {"袋": _AFTER_N, "切れ": (8,), "カップ": (1, 6, 8)}
_UNCHANGED |= {"柱": _ALL_PLACES, "部屋": _ALL_PLACES}
_TO_P = str.maketrans(_H, "ぱぴぷぺぽ")
_TO_VOICED = str.maketrans(_K + _S + _H, "がぎぐげござじずぜぞばびぶべぼ")

# Pairs that are another word than a number and its counter: 四足 is four-legged.
_WORDS = {"四足": ("し", "そく")}


def number_reading(n: int) -> str | None:
    """Reading of a number when counting: 4 よん, 300 さんびゃく, 8000 はっせん.

    Args:
        n: The number.

    Returns:
        The reading in hiragana, or None outside 1 to 999,999,999,999.
    """
    if not 0 < n < 10**12:
        return None
    out = []
    for size, unit in ((10**8, "おく"), (10**4, "まん"), (1, "")):
        group, n = divmod(n, size)
        if group:
            out.append(_below_10000(group) + unit)
    return "".join(out)


def _below_10000(n: int) -> str:
    thousands, hundreds, tens, ones = n // 1000, n // 100 % 10, n // 10 % 10, n % 10
    out = []
    if thousands:
        out.append(_THOUSANDS.get(thousands, f"{_ONES[thousands]}せん"))
    if hundreds:
        out.append(_HUNDREDS.get(hundreds, f"{_ONES[hundreds]}ひゃく"))
    if tens:
        out.append("じゅう" if tens == 1 else f"{_ONES[tens]}じゅう")
    out.append(_ONES[ones])
    return "".join(out)


def _last_place(n: int) -> int:
    """What the end of a number is read as: 21 -> 1, 30 -> 10, 300 -> 100, 50000 -> 10000."""
    if n % 10:
        return n % 10
    if n % 10**8 == 0:  # ends in おく, which changes no counter
        return 10**8
    return next((place for place in (10, 100, 1000) if n % (place * 10)), 10000)


def _day(n: int, after_month: bool) -> tuple[str | None, str]:
    """Number and 日 readings of a day: 2 ふつ + か, 1 after a month つい + たち, 17 じゅうしち
    + にち."""
    if n == 1 and after_month:
        return "つい", "たち"
    if n in _DAYS:
        return _DAYS[n]
    reading = number_reading(n)
    if reading and n % 10 == 7:
        reading = reading.removesuffix("なな") + "しち"
    elif reading and n % 10 == 9:
        reading = reading.removesuffix("きゅう") + "く"
    return reading, "にち"


def _people(n: int) -> tuple[str | None, str]:
    """Number and 人 readings: 1 ひと + り, 2 ふた + り, 4 よ + にん."""
    if n in (1, 2):
        return ("ひと" if n == 1 else "ふた"), "り"
    reading = number_reading(n)
    if reading and n % 10 == 4:
        reading = reading.removesuffix("よん") + "よ"
    return reading, "にん"


def counts_things(word: str) -> bool:
    """Whether a word after 何 is a counter, as in 何種類 (how many kinds).

    駅 is one after a number (二駅 ふたえき), but 何駅 mostly asks which station, read なに.

    Args:
        word: The word as written.

    Returns:
        True if it is a counter.
    """
    word = _KA.sub("か", word)
    return word != "駅" and word in _COUNTERS


def word_reading(number: str, counter: str) -> tuple[str, str] | None:
    """Readings of a number and a counter that are another word together.

    Args:
        number: The number as written.
        counter: The counter as written.

    Returns:
        The readings of both in hiragana, such as し + そく for 四足, or None for other pairs.
    """
    return _WORDS.get(number + counter)


def counter_reading(
    n: int, counter: str, *, after_month: bool = False
) -> tuple[str | None, str] | None:
    """Readings of a number and the counter after it.

    Args:
        n: The number.
        counter: The counter as written.
        after_month: Whether a month comes before, which makes 1日 ついたち.

    Returns:
        The readings of both in hiragana, that of the number None if number_reading has none.
        None if there are no rules for the counter.
    """
    if counter == "日":
        return _day(n, after_month)
    if counter == "日間":
        number, day = _day(n, after_month=False)
        return number, f"{day}かん"
    if counter == "人":
        return _people(n)
    counter = _KA.sub("か", counter)
    reading = _COUNTERS.get(counter)
    if reading is None:
        return None
    number = number_reading(n)
    if number is None:
        return None, reading
    if n in (1, 2) and counter in _NATIVE:
        return ("ひと" if n == 1 else "ふた"), reading
    if own := _OWN_NUMBERS.get(counter, {}).get(n):
        return own, reading
    if n == 20 and counter in ("歳", "才"):
        return "はた", "ち"
    place = _last_place(n)
    if last := _LAST_DIGIT.get(counter, {}).get(place):
        return number.removesuffix(_ONES[place]) + last, reading
    if place in _UNCHANGED.get(counter, ()):
        return number, reading
    first, rest = reading[0], reading[1:]
    if place in _VOICED.get(counter, ()):
        return number, first.translate(_TO_VOICED) + rest
    if first in _SMALL_TSU.get(place, ""):
        return f"{number[:-1]}っ", first.translate(_TO_P) + rest
    if place in _AFTER_N or (place == 4 and counter in _P_AFTER_FOUR):
        return number, first.translate(_TO_P) + rest
    return number, reading
