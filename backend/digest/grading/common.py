"""JMdict: common words from its newspaper frequency bands, and English meanings
(docs/decisions.md D5, D13).

JMdict is (c) EDRDG, CC BY-SA 4.0. It is downloaded, not committed. The file changes daily
and has no checksum, so the download is verified by TLS only.

Parsing the whole file takes over a second, so it is done once: `ensure_index` builds a small
SQLite index next to the download, and lookups read only the rows they need. The index is
rebuilt when the download changes.
"""

from __future__ import annotations

import gzip
import json
import os
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator
from contextlib import closing
from dataclasses import dataclass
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
# Bump when the index tables or what goes into them change, so old indexes are rebuilt.
INDEX_VERSION = 1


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


def require_jmdict(downloads_dir: Path) -> Path:
    """Check that JMdict has been downloaded.

    Args:
        downloads_dir: Downloads directory.

    Returns:
        Path of the download.

    Raises:
        WordDataMissing: If it is not there.
    """
    download = common_words_path(downloads_dir)
    if not download.exists():
        raise WordDataMissing(f"{download} is missing. Run `digest wordlist fetch` first.")
    return download


def fetch_jmdict(downloads_dir: Path, user_agent: str, *, refresh: bool = False) -> Path:
    """Download JMdict unless it is already there, and build its index.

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
    if refresh or not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        r = httpx.get(URL, headers={"User-Agent": user_agent}, timeout=300)
        r.raise_for_status()
        partial = path.with_suffix(".part")
        partial.write_bytes(r.content)
        partial.replace(path)
    ensure_index(downloads_dir)
    return path


def index_path(downloads_dir: Path) -> Path:
    """Where the JMdict index lives.

    Args:
        downloads_dir: Downloads directory.

    Returns:
        Path of jmdict.sqlite.
    """
    return downloads_dir / "jmdict" / "jmdict.sqlite"


@dataclass(frozen=True)
class Sense:
    only_kanji: frozenset[str]  # stagk: the sense applies only to these spellings
    only_reading: frozenset[str]  # stagr, in hiragana
    glosses: tuple[str, ...]


@dataclass(frozen=True)
class Entry:
    kanji: frozenset[str]
    kana: frozenset[str]
    senses: tuple[Sense, ...]

    def to_json(self) -> str:
        """Compact JSON for the index.

        Returns:
            The entry as JSON.
        """
        return json.dumps(
            {
                "k": sorted(self.kanji),
                "r": sorted(self.kana),
                "s": [
                    {"k": sorted(s.only_kanji), "r": sorted(s.only_reading), "g": list(s.glosses)}
                    for s in self.senses
                ],
            },
            ensure_ascii=False,
        )

    @classmethod
    def from_json(cls, text: str) -> Entry:
        """Read an entry written by to_json.

        Args:
            text: JSON from the index.

        Returns:
            The entry.
        """
        data = json.loads(text)
        return cls(
            kanji=frozenset(data["k"]),
            kana=frozenset(data["r"]),
            senses=tuple(
                Sense(frozenset(s["k"]), frozenset(s["r"]), tuple(s["g"])) for s in data["s"]
            ),
        )


def _xml_entries(source: IO[bytes]) -> Iterator[ET.Element]:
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


def _common_forms(entry: ET.Element, wanted: set[str]) -> set[str]:
    """Written forms in the wanted bands. Readings count only for entries written in kana."""
    kanji = entry.findall("k_ele")
    tag, form, priority = ("k_ele", "keb", "ke_pri") if kanji else ("r_ele", "reb", "re_pri")
    return {
        element.findtext(form)
        for element in entry.findall(tag)
        if wanted & {p.text for p in element.findall(priority)}
    }


def _entry(element: ET.Element) -> Entry:
    return Entry(
        kanji=frozenset(e.text for e in element.iter("keb") if e.text),
        kana=frozenset(e.text for e in element.iter("reb") if e.text),
        senses=tuple(
            Sense(
                only_kanji=frozenset(e.text for e in sense.findall("stagk") if e.text),
                only_reading=frozenset(
                    katakana_to_hiragana(e.text) for e in sense.findall("stagr") if e.text
                ),
                glosses=tuple(g.text for g in sense.findall("gloss") if g.text),
            )
            for sense in element.findall("sense")
        ),
    )


_SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE common (form TEXT PRIMARY KEY) WITHOUT ROWID;
CREATE TABLE entries (id INTEGER PRIMARY KEY, data TEXT NOT NULL);  -- in JMdict order
CREATE TABLE forms (form TEXT NOT NULL, entry_id INTEGER NOT NULL);
"""


def build_index(source: IO[bytes], path: Path, stamp: str, top_bands: int = TOP_BANDS) -> None:
    """Write the index of a JMdict file. The old index stays readable until the new one is done.

    Args:
        source: JMdict XML, read as a stream.
        path: Index file to write.
        stamp: Identifies the download, so a changed one is noticed.
        top_bands: Number of nf bands that count as common.
    """
    wanted = {f"nf{n:02}" for n in range(1, top_bands + 1)}
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".part", dir=path.parent)
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        with closing(sqlite3.connect(tmp)) as conn:
            conn.executescript(_SCHEMA)
            common: set[str] = set()
            entries: list[tuple[int, str]] = []
            forms: list[tuple[str, int]] = []
            for entry_id, element in enumerate(_xml_entries(source)):
                common |= _common_forms(element, wanted)
                entry = _entry(element)
                entries.append((entry_id, entry.to_json()))
                forms.extend((form, entry_id) for form in entry.kanji | entry.kana)
            conn.executemany("INSERT INTO entries (id, data) VALUES (?, ?)", entries)
            conn.executemany("INSERT INTO forms (form, entry_id) VALUES (?, ?)", forms)
            conn.executemany("INSERT INTO common (form) VALUES (?)", ((f,) for f in common))
            conn.execute("CREATE INDEX forms_form ON forms (form)")
            conn.execute("INSERT INTO meta (key, value) VALUES ('stamp', ?)", (stamp,))
            conn.commit()
        tmp.chmod(0o644)  # mkstemp makes it private; the CLI and the server share data/
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _stamp(download: Path) -> str:
    stat = download.stat()
    return f"{INDEX_VERSION}:{TOP_BANDS}:{stat.st_size}:{stat.st_mtime_ns}"


def _stored_stamp(path: Path) -> str | None:
    if not path.exists():
        return None
    try:
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as conn:
            row = conn.execute("SELECT value FROM meta WHERE key = 'stamp'").fetchone()
    except sqlite3.DatabaseError:
        return None  # damaged or from an older layout: rebuilt
    return row[0] if row else None


def ensure_index(downloads_dir: Path) -> Path:
    """The index of the downloaded JMdict, built if it is missing or older than the download.

    Args:
        downloads_dir: Downloads directory.

    Returns:
        Path of the index.

    Raises:
        WordDataMissing: If JMdict has not been downloaded.
    """
    download = require_jmdict(downloads_dir)
    path = index_path(downloads_dir)
    stamp = _stamp(download)
    if _stored_stamp(path) != stamp:
        with gzip.open(download) as f:
            build_index(f, path, stamp)
    return path


def _open_index(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def common_words(index: Path) -> frozenset[str]:
    """Written forms in the top frequency bands.

    Args:
        index: Index file from build_index.

    Returns:
        The forms.
    """
    with closing(_open_index(index)) as conn:
        return frozenset(row[0] for row in conn.execute("SELECT form FROM common"))


def load_common_words(downloads_dir: Path) -> frozenset[str]:
    """Common words of the downloaded JMdict.

    Args:
        downloads_dir: Downloads directory.

    Returns:
        The common written forms.

    Raises:
        WordDataMissing: If JMdict has not been downloaded.
    """
    return common_words(ensure_index(downloads_dir))


def _senses(entry: Entry, word: str, reading: str) -> list[str]:
    """Meanings of an entry that apply to this spelling and reading, in JMdict order."""
    out = []
    for sense in entry.senses:
        if sense.only_kanji and word not in sense.only_kanji:
            continue
        if sense.only_reading and reading not in sense.only_reading:
            continue
        if sense.glosses:
            out.append(", ".join(sense.glosses[:MAX_GLOSSES]))
    return out


def best_meanings(entries: Iterable[Entry], wanted: dict[str, str]) -> dict[str, str]:
    """Meanings of some words, from the entries that fit them best.

    An entry written that way beats one only read that way (けが: a kana entry before 怪我), and
    then one with the word's reading beats one without (方 read ほう, not かた). Meanings come
    from the best entries only, in JMdict order.

    Args:
        entries: Candidate entries, in JMdict order.
        wanted: Reading of each word, by dictionary form.

    Returns:
        Up to MAX_SENSES meanings per word, joined with "; ".
    """
    readings = {w: katakana_to_hiragana(r) for w, r in wanted.items()}
    found: dict[str, list[tuple[tuple[bool, bool], list[str]]]] = {}
    for entry in entries:
        kana = {katakana_to_hiragana(k) for k in entry.kana}
        for word in wanted.keys() & (entry.kanji | entry.kana):
            written = word in entry.kanji or not entry.kanji
            read = readings[word] in kana
            senses = _senses(entry, word, readings[word])
            if senses:
                found.setdefault(word, []).append(((written, read), senses))
    out = {}
    for word, matches in found.items():
        best = max(rank for rank, _ in matches)
        senses = [s for rank, entry_senses in matches if rank == best for s in entry_senses]
        out[word] = "; ".join(senses[:MAX_SENSES])
    return out


def meanings(index: Path, wanted: dict[str, str]) -> dict[str, str]:
    """Meanings of some words, reading only their entries from the index.

    Args:
        index: Index file from build_index.
        wanted: Reading of each word, by dictionary form.

    Returns:
        As best_meanings.
    """
    if not wanted:
        return {}
    marks = ", ".join("?" * len(wanted))
    with closing(_open_index(index)) as conn:
        rows = conn.execute(
            f"""
            SELECT data FROM entries
            WHERE id IN (SELECT entry_id FROM forms WHERE form IN ({marks}))
            ORDER BY id
            """,
            list(wanted),
        ).fetchall()
    return best_meanings((Entry.from_json(r[0]) for r in rows), wanted)


def lookup_meanings(downloads_dir: Path, wanted: dict[str, str]) -> dict[str, str]:
    """English meanings from the downloaded JMdict.

    Args:
        downloads_dir: Downloads directory.
        wanted: Reading of each word, by dictionary form.

    Returns:
        Up to MAX_SENSES meanings per word. Words that were not found are missing, and the
        result is empty if JMdict has not been downloaded.
    """
    try:
        index = ensure_index(downloads_dir)
    except WordDataMissing:
        return {}
    return meanings(index, wanted)
