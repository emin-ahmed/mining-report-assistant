import shutil

import pytest

from mra.page import Word, boxes, find_quote, read_words, render


def line(y, *texts):
    """Words of one printed line, each 0.1 wide."""
    return [Word(0.1 * n, y, 0.1 * n + 0.08, y + 0.02, text) for n, text in enumerate(texts)]


TABLE = line(0.1, "Proven", "51,002", "1.10") + line(0.2, "Total", "102,831", "1.42") + line(0.3, "Notes", "to", "the", "table")


def found(quote, words=TABLE):
    return [w.text for w in find_quote(quote, words)]


def test_a_quoted_row_is_found_whatever_its_spacing():
    assert found("Total     102,831    1.42") == ["Total", "102,831", "1.42"]


def test_a_row_is_found_when_the_pdf_stores_the_table_by_columns():
    by_columns = sorted(TABLE, key=lambda w: (w.x0, w.y0))
    assert found("Total 102,831 1.42", by_columns) == ["Total", "102,831", "1.42"]


def test_a_quote_over_two_lines_is_found():
    assert found("1.42\n Notes to") == ["1.42", "Notes", "to"]


def test_a_footnote_mark_does_not_hide_the_row():
    assert found("Total^2  102,831 1.42", line(0.1, "Total2", "102,831", "1.42")) == ["Total2", "102,831", "1.42"]


def test_words_that_are_not_on_the_page_mark_nothing():
    assert found("Total 999,999 1.42") == []
    assert found("") == [] and found("Total", []) == []


def test_a_short_number_is_not_marked_inside_a_longer_one():
    assert found("831") == []


def test_a_quote_can_stop_before_the_punctuation():
    assert found("33 km to Obotan", line(0.1, "(33", "km", "to", "Obotan,", "where")) == ["(33", "km", "to", "Obotan,"]
    assert found("102", line(0.1, "102,", "831")) == ["102,"]


def test_each_line_gets_one_box():
    marked = boxes(find_quote("1.42 Notes to", TABLE))
    assert [(round(b.x0, 2), round(b.x1, 2), b.y0) for b in marked] == [(0.2, 0.28, 0.2), (0.0, 0.18, 0.3)]


@pytest.fixture
def pdf(tmp_path):
    """A one-page PDF written by hand, 200 by 100 points, with the words 'Gold reserves' near the top."""
    text = b"BT /F1 20 Tf 20 60 Td (Gold reserves) Tj ET"
    parts = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
             b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 100]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
             b"<</Length %d>>stream\n%s\nendstream" % (len(text), text), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, places = b"%PDF-1.4\n", []
    for n, part in enumerate(parts, 1):
        places.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (n, part)
    table = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % p for p in places)
    out += b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % table
    path = tmp_path / "one.pdf"
    path.write_bytes(out)
    return path


@pytest.mark.skipif(not shutil.which("pdftoppm"), reason="Poppler is not installed")
def test_a_page_is_drawn_and_its_words_are_placed(pdf):
    assert render(pdf, 1).startswith(b"\x89PNG")
    words = read_words(pdf, 1)
    assert [w.text for w in words] == ["Gold", "reserves"]
    assert 0.05 < words[0].x0 < 0.15 and 0.1 < words[0].y0 < words[0].y1 < 0.6


@pytest.mark.skipif(not shutil.which("pdftoppm"), reason="Poppler is not installed")
def test_a_page_that_does_not_exist_is_an_error(pdf):
    with pytest.raises(ValueError):
        render(pdf, 2)
