"""Common words from JMdict's newspaper frequency bands (docs/decisions.md D5, D13).

JMdict is (c) EDRDG, CC BY-SA 4.0. It is downloaded, not committed. The file changes daily
and has no checksum, so the download is verified by TLS only.
"""

from __future__ import annotations

import gzip
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path
from typing import IO

import httpx

from digest.grading.tokeniser import katakana_to_hiragana

URL = "https://www.edrdg.org/pub/Nihongo/JMdict_e.gz"
# Bands nf01, nf02, ... hold 500 words each, so 4 is the top 2,000.
TOP_BANDS = 4
CREDIT = "JMdict (c) Electronic Dictionary Research and Development Group, CC BY-SA 4.0"
MAX_SENSES = 3  # meanings shown per word
MAX_GLOSSES = 2  # English words per meaning


class WordDataMissing(FileNotFoundError):
    pass


def common_words_path(downloads_dir: Path) -> Path:
    """Where the JMdict download lives.

    Args:
        downloads_dir: Downloads directory.

    Returns:
        Path of JMdict_e.gz.
    """
    return downloads_dir / "jmdict" / "JMdict_e.gz"


def fetch_jmdict(downloads_dir: Path, user_agent: str, *, refresh: bool = False) -> Path:
    """Download JMdict unless it is already there.

    Args:
        downloads_dir: Downloads directory.
        user_agent: User-Agent header.
        refresh: Download again even if the file exists.

    Returns:
        Path of the file.

    Raises:
        httpx.HTTPError: If the download fails.
    """
    path = common_words_path(downloads_dir)
    if path.exists() and not refresh:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    r = httpx.get(URL, headers={"User-Agent": user_agent}, timeout=300)
    r.raise_for_status()
    partial = path.with_suffix(".part")
    partial.write_bytes(r.content)
    partial.replace(path)
    return path


def _entries(source: IO[bytes]) -> Iterator[ET.Element]:
    """JMdict entries one at a time. Each is dropped once the next is read, so memory stays flat.

    Args:
        source: JMdict XML, read as a stream.

    Yields:
        The entry elements.
    """
    context = ET.iterparse(source, events=("start", "end"))
    _, root = next(context)
    for event, element in context:
        if event == "end" and element.tag == "entry":
            yield element
            root.clear()


def parse_common_words(source: IO[bytes], top_bands: int = TOP_BANDS) -> frozenset[str]:
    """Written forms in the top bands. Readings count only for entries written in kana.

    Args:
        source: JMdict XML, read as a stream.
        top_bands: Number of nf bands to include.

    Returns:
        The forms.
    """
    wanted = {f"nf{n:02}" for n in range(1, top_bands + 1)}
    out: set[str] = set()
    for entry in _entries(source):
        kanji = entry.findall("k_ele")
        tag, form, priority = ("k_ele", "keb", "ke_pri") if kanji else ("r_ele", "reb", "re_pri")
        for element in entry.findall(tag):
            if wanted & {p.text for p in element.findall(priority)}:
                out.add(element.findtext(form))
    return frozenset(out)


def load_common_words(downloads_dir: Path) -> frozenset[str]:
    """Read common words from the downloaded JMdict.

    Args:
        downloads_dir: Downloads directory.

    Returns:
        The common written forms.

    Raises:
        WordDataMissing: If JMdict has not been downloaded.
    """
    path = common_words_path(downloads_dir)
    if not path.exists():
        raise WordDataMissing(f"{path} is missing. Run `digest wordlist fetch` first.")
    with gzip.open(path) as f:
        return parse_common_words(f)


def lookup_meanings(downloads_dir: Path, wanted: dict[str, str]) -> dict[str, str]:
    """English meanings from the downloaded JMdict, read as a stream. Takes a few seconds.

    Args:
        downloads_dir: Downloads directory.
        wanted: Reading of each word, by dictionary form.

    Returns:
        Up to MAX_SENSES meanings per word. Words that were not found are missing, and the
        result is empty if JMdict has not been downloaded.
    """
    path = common_words_path(downloads_dir)
    if not path.exists():
        return {}
    with gzip.open(path) as f:
        return parse_meanings(f, wanted)


def _senses(entry: ET.Element, word: str, reading: str) -> list[str]:
    """Meanings of an entry that apply to this spelling and reading, in JMdict order."""
    out = []
    for sense in entry.findall("sense"):
        only_kanji = {e.text for e in sense.findall("stagk")}
        only_reading = {katakana_to_hiragana(e.text or "") for e in sense.findall("stagr")}
        if only_kanji and word not in only_kanji:
            continue
        if only_reading and reading not in only_reading:
            continue
        glosses = [g.text for g in sense.findall("gloss") if g.text][:MAX_GLOSSES]
        if glosses:
            out.append(", ".join(glosses))
    return out


def parse_meanings(source: IO[bytes], wanted: dict[str, str]) -> dict[str, str]:
    """Meanings of some words, from the entries that fit them best.

    An entry written that way beats one only read that way (けが: a kana entry before 怪我), and
    then one with the word's reading beats one without (方 read ほう, not かた). Meanings come
    from the best entries only, in JMdict order.

    Args:
        source: JMdict XML, read as a stream.
        wanted: Reading of each word, by dictionary form.

    Returns:
        Up to MAX_SENSES meanings per word, joined with "; ".
    """
    readings = {w: katakana_to_hiragana(r) for w, r in wanted.items()}
    found: dict[str, list[tuple[tuple[bool, bool], list[str]]]] = {}
    for entry in _entries(source):
        kanji = {e.text for e in entry.iter("keb")}
        kana = {e.text for e in entry.iter("reb")}
        for word in wanted.keys() & (kanji | kana):
            written = word in kanji or not kanji
            read = readings[word] in {katakana_to_hiragana(k or "") for k in kana}
            senses = _senses(entry, word, readings[word])
            if senses:
                found.setdefault(word, []).append(((written, read), senses))
    out = {}
    for word, matches in found.items():
        best = max(rank for rank, _ in matches)
        senses = [s for rank, entry_senses in matches if rank == best for s in entry_senses]
        out[word] = "; ".join(senses[:MAX_SENSES])
    return out
