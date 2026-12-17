"""Assemble an offline, single-SCO module. Python 3.10 or later."""

from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ASSETS = ("index.html", "lesson.css", "course.js", "session.js")
PACKAGE = HERE / "sign-off-scorm12.zip"


def build(target):
    with ZipFile(target, "w") as archive:
        for name in ("imsmanifest.xml", *ASSETS):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (HERE / name).read_text(encoding="utf-8").encode())


if __name__ == "__main__":
    build(PACKAGE)
