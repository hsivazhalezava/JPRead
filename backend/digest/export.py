"""The word list as CSV (docs/areas/api-data.md). It holds single words and no lesson text."""

from __future__ import annotations

import csv
import io

from digest.grading.jmdict import CREDIT
from digest.models import SavedWord


def words_csv(words: list[SavedWord]) -> str:
    """The learner's words with reading and meaning, to import into Anki.

    Lines that start with # tell Anki 2.1.54 or newer how to read the file. A normal header row
    would become a card.

    Args:
        words: The words.

    Returns:
        The CSV text.
    """
    out = io.StringIO()
    out.write("#separator:Comma\n#html:false\n#columns:word,reading,meaning\n")
    if any(w.meaning_source in ("jmdict", "jmdict_parts") for w in words):
        out.write(f"# {CREDIT}\n")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerows((w.word, w.reading, w.meaning or "") for w in words)
    return out.getvalue()
