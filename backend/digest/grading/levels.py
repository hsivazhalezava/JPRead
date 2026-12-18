"""JLPT level arithmetic. N5 is easiest. A higher number means an easier level."""

from __future__ import annotations

import math

LEVELS = ("N5", "N4", "N3", "N2", "N1")
UNADAPTED_LEVEL = "N1"  # its lessons keep the original text
LEVEL_NUM = {"N5": 5, "N4": 4, "N3": 3, "N2": 2, "N1": 1}

# Target length as a share of source characters for the whole text, per target level.
# For example, N4 should be 50%-60% of the original length
LENGTH_BANDS: dict[str, tuple[float, float]] = {
    "N4": (0.50, 0.60),
    "N3": (0.70, 0.85),
    "N2": (0.90, 1.00),
    "N1": (1.00, 1.00),
}
LENGTH_TOLERANCE = 0.05
# Short texts are simplified but not shortened. Easier wording can make them a little longer.
FULL_LENGTH_BAND = (0.90, 1.10)


def length_band(target: str, source_chars: int, full_length_chars: int) -> tuple[float, float]:
    """Target length as a share of the source.

    Args:
        target: Target level.
        source_chars: Length of the source text.
        full_length_chars: Sources up to this length are not shortened.

    Returns:
        Lowest and highest share.

    Raises:
        KeyError: If the target level has no length band.
    """
    band = LENGTH_BANDS[target]
    return FULL_LENGTH_BAND if source_chars <= full_length_chars else band


def length_range(band: tuple[float, float], source_chars: int) -> tuple[int, int]:
    """A length band in characters, as the simplifier is told it.

    Args:
        band: Lowest and highest share of the source.
        source_chars: Length of the source text.

    Returns:
        Lowest and highest number of characters.
    """
    low, high = band
    return math.floor(source_chars * low), math.ceil(source_chars * high)


def steps_above(word_level: str, target: str) -> int:
    """How many levels harder than the target a word is.

    Args:
        word_level: Level of the word.
        target: Target level.

    Returns:
        Number of steps. 0 or less means at or below target.
    """
    return LEVEL_NUM[target] - LEVEL_NUM[word_level]
