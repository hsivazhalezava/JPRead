from __future__ import annotations

import gzip
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from digest.grading import jmdict
from digest.grading.jmdict import (
    WordDataMissing,
    ensure_index,
    index_path,
    jmdict_path,
    lookup_meanings,
)

XML = """<JMdict>
<entry><k_ele><keb>会見</keb></k_ele><r_ele><reb>かいけん</reb></r_ele>
<sense><gloss>interview</gloss></sense></entry>
</JMdict>""".encode()


def test_index_is_built_once_and_again_when_the_download_changes(tmp_path: Path) -> None:
    download = jmdict_path(tmp_path)
    download.parent.mkdir(parents=True)
    download.write_bytes(gzip.compress(XML))
    assert lookup_meanings(tmp_path, {"会見": "かいけん"}) == {"会見": "interview"}
    built = index_path(tmp_path).stat().st_mtime_ns

    ensure_index(tmp_path)
    assert index_path(tmp_path).stat().st_mtime_ns == built  # not rebuilt

    download.write_bytes(gzip.compress(XML.replace(b"interview", b"press conference")))
    os.utime(download, ns=(built + 10**9, built + 10**9))
    assert lookup_meanings(tmp_path, {"会見": "かいけん"}) == {"会見": "press conference"}
    assert [p.name for p in download.parent.iterdir() if p.suffix == ".part"] == []


def test_lookups_at_the_same_time_build_the_index_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    download = jmdict_path(tmp_path)
    download.parent.mkdir(parents=True)
    download.write_bytes(gzip.compress(XML))
    build, builds = jmdict.build_index, []

    def slow_build(*args) -> None:
        builds.append(args)
        time.sleep(0.05)
        build(*args)

    monkeypatch.setattr(jmdict, "build_index", slow_build)
    with ThreadPoolExecutor(8) as pool:
        found = list(pool.map(lambda _: lookup_meanings(tmp_path, {"会見": "かいけん"}), range(8)))

    assert found == [{"会見": "interview"}] * 8
    assert len(builds) == 1


def test_without_a_download_the_index_fails_and_meanings_are_empty(tmp_path: Path) -> None:
    with pytest.raises(WordDataMissing, match="digest wordlist fetch"):
        ensure_index(tmp_path)
    assert lookup_meanings(tmp_path, {"会見": "かいけん"}) == {}
