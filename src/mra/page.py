"""Show the page of the report behind a claim: draw it, and find where the quoted words are printed."""

import html
import re
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .verify import plain

WIDTH = 1400  # pixels: sharp enough to read the notes under a table
WORD = re.compile(r'<word xMin="([-\d.]+)" yMin="([-\d.]+)" xMax="([-\d.]+)" yMax="([-\d.]+)">(.*?)</word>')
OPENING, CLOSING = "([\"'", ".,;:)]\"'"  # a quote can leave out the punctuation around its first and last words
SIZE = re.compile(r'<page width="([\d.]+)" height="([\d.]+)"')


@dataclass(frozen=True)
class Word:
    """A printed word, or a box around several. Places are parts of the page, from 0 at the top left to 1."""
    x0: float
    y0: float
    x1: float
    y1: float
    text: str = ""


@lru_cache(maxsize=64)
def render(pdf: Path, page: int) -> bytes:
    done = subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-scale-to-x", str(WIDTH), "-scale-to-y", "-1", "-png", str(pdf)],
                          capture_output=True)
    if done.returncode or not done.stdout:
        raise ValueError(f"page {page} of {pdf.name} cannot be drawn")
    return done.stdout


@lru_cache(maxsize=256)
def read_words(pdf: Path, page: int) -> list[Word]:
    out = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace")
    if not (size := SIZE.search(out)):
        return []
    width, height = map(float, size.groups())
    return [Word(float(x0) / width, float(y0) / height, float(x1) / width, float(y1) / height, html.unescape(text))
            for x0, y0, x1, y1, text in WORD.findall(out)]


def _lines(words: list[Word]) -> list[list[Word]]:
    """Words printed at the same height, from left to right. A PDF can store a table column by column."""
    lines: list[list[Word]] = []
    for word in sorted(words, key=lambda w: w.y0 + w.y1):
        middle = (word.y0 + word.y1) / 2
        if lines and lines[-1][0].y0 < middle < lines[-1][0].y1:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w.x0) for line in lines]


def _key(text: str) -> str:
    return plain(text).replace(" ", "")


def find_quote(quote: str, words: list[Word]) -> list[Word]:
    """The printed words of a quote, or nothing. Only whole words count, so 831 is not found inside 102,831."""
    with_marks = quote.replace("^", "")  # the page prints a footnote mark as an ordinary digit
    for wanted in dict.fromkeys((_key(quote), _key(with_marks))):
        for order in (words, [w for line in _lines(words) for w in line]):
            starts, ends, text = {}, {}, ""
            for n, word in enumerate(order):
                if key := _key(word.text):
                    for at in {len(text), len(text) + len(key) - len(key.lstrip(OPENING))}:
                        starts[at] = n
                    for at in {len(text) + len(key), len(text) + len(key.rstrip(CLOSING))}:
                        ends[at] = n
                    text += key
            place = text.find(wanted) if wanted else -1
            while place >= 0:
                if place in starts and place + len(wanted) in ends:
                    return order[starts[place]:ends[place + len(wanted)] + 1]
                place = text.find(wanted, place + 1)
    return []


def boxes(words: list[Word]) -> list[Word]:
    """One box for each printed line of the words found."""
    return [Word(line[0].x0, min(w.y0 for w in line), max(w.x1 for w in line), max(w.y1 for w in line)) for line in _lines(words)]
