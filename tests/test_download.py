import hashlib

import pytest

from mra.download import IncompleteDownload, check_pdf


def test_cut_off_pdf_is_rejected(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF-1.7 only the first half")
    with pytest.raises(IncompleteDownload):
        check_pdf(f, None)


def test_changed_file_is_rejected(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF-1.7 body\n%%EOF\n")
    with pytest.raises(IncompleteDownload):
        check_pdf(f, "0" * 64)


def test_complete_file_passes(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF-1.7 body\n%%EOF\n")
    check_pdf(f, hashlib.sha256(f.read_bytes()).hexdigest())
