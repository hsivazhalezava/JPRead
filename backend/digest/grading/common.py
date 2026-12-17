"""Common words from JMdict's newspaper frequency bands (docs/decisions.md D5, D13).

JMdict is (c) EDRDG, CC BY-SA 4.0. It is downloaded, not committed. The file changes daily
and has no checksum, so the download is verified by TLS only.
"""

from __future__ import annotations

import gzip
import io
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx

URL = "https://www.edrdg.org/pub/Nihongo/JMdict_e.gz"
# Bands nf01, nf02, ... hold 500 words each, so 4 is the top 2,000.
TOP_BANDS = 4
CREDIT = "JMdict (c) Electronic Dictionary Research and Development Group, CC BY-SA 4.0"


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


def parse_common_words(xml: bytes, top_bands: int = TOP_BANDS) -> frozenset[str]:
    """Written forms in the top bands. Readings count only for entries written in kana.

    Args:
        xml: JMdict XML.
        top_bands: Number of nf bands to include.

    Returns:
        The forms.
    """
    wanted = {f"nf{n:02}" for n in range(1, top_bands + 1)}
    out: set[str] = set()
    for _, entry in ET.iterparse(io.BytesIO(xml)):
        if entry.tag != "entry":
            continue
        kanji = entry.findall("k_ele")
        tag, form, priority = ("k_ele", "keb", "ke_pri") if kanji else ("r_ele", "reb", "re_pri")
        for element in entry.findall(tag):
            if wanted & {p.text for p in element.findall(priority)}:
                out.add(element.findtext(form))
        entry.clear()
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
        return parse_common_words(f.read())
