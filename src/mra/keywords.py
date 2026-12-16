"""Keyword vectors: which words a text holds, and how much each one says about it (the BM25 formula).

Written here rather than taken from a library because mining text is full of numbers, and
3,767 / 3 767 / 3767 must all be the same word."""

import re
import unicodedata
import zlib
from collections import Counter

K1 = 1.2  # how fast repeating a word stops adding weight
B = 0.75  # how much a long text is marked down

GROUPED = re.compile(r"(?<![\d.,])(\d{1,3})((?:[,   ]\d{3})+)(?![\d])")
TOKEN = re.compile(r"\d+(?:-\d+)+|\d+(?:\.\d+)*|[a-z]+(?:/[a-z]+)?")


def tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.replace(" ", " "))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = GROUPED.sub(lambda m: m[1] + re.sub(r"\D", "", m[2]), text)
    return [_singular(t) for t in TOKEN.findall(text)]


def _singular(word: str) -> str:
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-3] + "y" if word.endswith("ies") else word[:-1]
    return word


def keyword_vector(text: str, average_length: float) -> tuple[list[int], list[float]]:
    """Indices and weights of a passage. Qdrant adds the rarity of each word at search time."""
    words = tokens(text)
    slowdown = K1 * (1 - B + B * len(words) / average_length)
    weights: dict[int, float] = {}
    for word, n in Counter(words).items():
        index = zlib.crc32(word.encode())
        weights[index] = weights.get(index, 0.0) + n * (K1 + 1) / (n + slowdown)
    return list(weights), list(weights.values())


def question_vector(text: str) -> tuple[list[int], list[float]]:
    """A question counts each word once, and leaves out words such as "what" and "the" that match any card."""
    words = set(tokens(text))
    indices = sorted({zlib.crc32(word.encode()) for word in words - EMPTY or words})
    return indices, [1.0] * len(indices)


EMPTY = set(tokens("""
    what which who when where how does do did is are was were the a an of at in on for to from and or much many long far
    it its their this that be will would has have had with by per between into if s
    le la les l un une des de du d et est sont a ont en au aux pour par dans sur quel quelle quels quelles comment
    combien que qui il elle se on ou y t entre"""))
