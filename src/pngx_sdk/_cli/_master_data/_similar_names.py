"""When two names probably mean the same thing."""

import os
import re
import unicodedata
from types import MappingProxyType

_UMLAUTS = MappingProxyType(
    str.maketrans({"\u00e4": "ae", "\u00f6": "oe", "\u00fc": "ue"})
)
_LEGAL_FORMS = frozenset(
    (
        *("gmbh", "ggmbh", "mbh", "ug", "haftungsbeschraenkt", "ag", "kgaa", "se"),
        *("kg", "ohg", "gbr", "co", "partg", "partgmbb", "eg", "ek", "ev", "vvag"),
        *("ltd", "limited", "inc", "llc", "plc", "corp", "sa", "sarl", "bv", "nv"),
    )
)
# "e.V." and "e. V." are one word, "E.ON" and "example.com" are not.
_DOTTED_LETTERS = re.compile(r"\b(?:[^\W\d_]\.\s?)+[^\W\d_]\b")
_WORD = re.compile(r"[^\W_]+")
_DIGITS = re.compile(r"\d+")
# A word needs this many letters before one or two slips count as a typo.
_ONE_SLIP = 5
_TWO_SLIPS = 10


def are_similar(one: str, other: str) -> bool:
    """Whether two names are so close that a new entry needs a confirmation.

    They are when they are equal after dropping case, spaces, punctuation,
    umlaut spelling and legal forms, when one holds the other as whole words, or
    when they differ by a small typo. Names with different numbers differ by
    more than a typo.

    Args:
        one: The first name.
        other: The second name.

    Returns:
        Whether to ask before creating the second next to the first.
    """
    words, others = _core_words(one), _core_words(other)
    if not words or not others:
        return False
    return (
        "".join(words) == "".join(others)
        or _holds(words, others)
        or _holds(others, words)
        or _is_typo(words, others)
    )


def _core_words(name: str) -> list[str]:
    folded = unicodedata.normalize("NFKC", name).casefold().translate(_UMLAUTS)
    joined = _DOTTED_LETTERS.sub(_without_dots, folded)
    words: list[str] = _WORD.findall(joined)
    # A tag may be called "AG" and nothing else.
    return [word for word in words if word not in _LEGAL_FORMS] or words


def _without_dots(letters: re.Match[str]) -> str:
    return re.sub(r"[.\s]", "", letters.group())


def _holds(longer: list[str], shorter: list[str]) -> bool:
    size = len(shorter)
    return any(
        longer[start : start + size] == shorter
        for start in range(len(longer) - size + 1)
    )


def _is_typo(words: list[str], others: list[str]) -> bool:
    """Compare word by word, so that "Account A" and "Account B" stay apart."""
    return len(words) == len(others) and all(
        map(_is_same_or_mistyped, words, others),
    )


def _is_same_or_mistyped(word: str, other: str) -> bool:
    if _DIGITS.findall(word) != _DIGITS.findall(other):
        return False
    length = min(len(word), len(other))
    return _differ_by(word, other, (length >= _ONE_SLIP) + (length >= _TWO_SLIPS))


def _differ_by(word: str, other: str, slips: int) -> bool:
    """Whether so many missing, extra, wrong or swapped letters explain it all."""
    same = len(os.path.commonprefix((word, other)))
    rest, target = word[same:], other[same:]
    if not rest or not target:
        return len(rest) + len(target) <= slips
    # How many letters to skip on each side: extra, missing, wrong, swapped.
    skips = [(1, 0), (0, 1), (1, 1)]
    if rest[1::-1] == target[:2]:
        skips.append((2, 2))
    return slips > 0 and any(
        _differ_by(rest[skip:], target[skip_other:], slips - 1)
        for skip, skip_other in skips
    )
