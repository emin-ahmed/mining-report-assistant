"""Download reports. Some hosts cut long transfers, so every file is resumed and then checked."""

import hashlib
import subprocess
from pathlib import Path

from .catalog import Report


class IncompleteDownload(Exception):
    pass


def check_pdf(path: Path, sha256: str | None) -> None:
    data = path.read_bytes()
    if not data.startswith(b"%PDF") or b"%%EOF" not in data[-2048:]:
        raise IncompleteDownload(f"{path.name}: the file is cut off or is not a PDF")
    if sha256 and hashlib.sha256(data).hexdigest() != sha256:
        raise IncompleteDownload(f"{path.name}: the file differs from the version this project was checked against")


def fetch(report: Report, attempts: int = 6) -> str:
    """Download one report unless a checked copy is already here. Returns what happened."""
    if report.pdf.exists():
        check_pdf(report.pdf, report.sha256)
        return "already here"
    report.pdf.parent.mkdir(parents=True, exist_ok=True)
    part = report.pdf.with_suffix(".part")
    for _ in range(attempts):
        done = subprocess.run(["curl", "-sfL", "-C", "-", "--speed-limit", "2000", "--speed-time", "40",
                               "-A", "Mozilla/5.0", "-o", str(part), report.url])
        if done.returncode == 0:
            break
    if not part.exists():
        raise IncompleteDownload(f"{report.id}: nothing could be downloaded from {report.url}")
    check_pdf(part, report.sha256)
    part.rename(report.pdf)
    return "downloaded"
