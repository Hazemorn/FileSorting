#!/usr/bin/env python3
"""Sort photo and video files into folders by month and year.

Usage:
    python sorter.py /path/to/folder

The script scans the given directory (non-recursively) for photo/video files,
determines the date each file was taken/created, and moves files into folders
named "<Month> <Year>" (for example, "March 2024").

Duplicates (identical file content) are detected by SHA-256 hash. The first
file encountered is sorted normally; subsequent duplicates are moved to a
"duplicates" folder.
"""

from __future__ import annotations

import argparse
import calendar
import hashlib
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

PHOTO_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".heic",
    ".heif",
    ".tif",
    ".tiff",
    ".bmp",
    ".gif",
    ".webp",
    ".raw",
    ".cr2",
    ".nef",
    ".arw",
    ".dng",
    ".orf",
    ".rw2",
}

VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".avi",
    ".mkv",
    ".wmv",
    ".flv",
    ".webm",
    ".m4v",
    ".3gp",
    ".mpg",
    ".mpeg",
    ".mts",
    ".m2ts",
    ".ts",
}

MEDIA_EXTENSIONS = PHOTO_EXTENSIONS | VIDEO_EXTENSIONS
DUPLICATES_FOLDER = "duplicates"


@dataclass
class SortReport:
    total_files: int = 0
    moved: int = 0
    duplicates: int = 0
    skipped: int = 0
    errors: List[str] = field(default_factory=list)
    folders: Dict[str, int] = field(default_factory=dict)

    def add_to_folder(self, folder: str) -> None:
        self.folders[folder] = self.folders.get(folder, 0) + 1


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sort photos and videos into folders by month and year."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        help="Path to the folder containing photo/video files.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without moving files.",
    )
    return parser.parse_args(argv)


def is_media_file(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in MEDIA_EXTENSIONS


def iter_media_files(directory: Path) -> Iterable[Path]:
    for entry in sorted(directory.iterdir()):
        # Skip the duplicates folder if it already exists in the source dir.
        if entry.is_dir() and entry.name.lower() == DUPLICATES_FOLDER:
            continue
        if is_media_file(entry):
            yield entry


def file_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _parse_exif_datetime(value: object) -> Optional[datetime]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    # Common EXIF format: "2024:03:15 14:22:01"
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def get_exif_date(path: Path) -> Optional[datetime]:
    """Try to read the capture date from image EXIF metadata."""
    if path.suffix.lower() not in PHOTO_EXTENSIONS:
        return None
    try:
        from PIL import Image, UnidentifiedImageError # type: ignore
        from PIL.ExifTags import TAGS  # type: ignore
    except Exception:
        return None

    try:
        with Image.open(path) as img:
            exif = img.getexif()
            if not exif:
                return None

            # Prefer DateTimeOriginal (36867) and DateTimeDigitized (36868).
            for tag_id in (36867, 36868, 306):
                value = exif.get(tag_id)
                parsed = _parse_exif_datetime(value)
                if parsed:
                    return parsed

            # Fallback: scan named tags.
            for tag_id, value in exif.items():
                name = TAGS.get(tag_id, tag_id)
                if name in {"DateTimeOriginal", "DateTimeDigitized", "DateTime"}:
                    parsed = _parse_exif_datetime(value)
                    if parsed:
                        return parsed
    except (OSError, UnidentifiedImageError, ValueError, TypeError):
        return None
    return None


def get_filesystem_date(path: Path) -> datetime:
    """Fallback date from filesystem metadata.

    On macOS, st_birthtime is usually the creation time. We pick the earliest
    available timestamp among creation and modification time to better reflect
    when the media was produced.
    """
    stat = path.stat()
    timestamps: List[float] = []
    for attr in ("st_birthtime", "st_mtime", "st_ctime"):
        value = getattr(stat, attr, None)
        if isinstance(value, (int, float)) and value > 0:
            timestamps.append(float(value))
    if not timestamps:
        # Should not happen, but keep a deterministic fallback.
        return datetime.now()
    return datetime.fromtimestamp(min(timestamps))


def get_media_date(path: Path) -> datetime:
    exif_date = get_exif_date(path)
    if exif_date is not None:
        return exif_date
    return get_filesystem_date(path)


def month_year_folder(dt: datetime) -> str:
    # Format: "Month Year", e.g. "March 2024".
    month_name = calendar.month_name[dt.month]
    return f"{month_name} {dt.year}"


def ensure_unique_destination(destination: Path) -> Path:
    """Return a non-conflicting destination path by adding a numeric suffix."""
    if not destination.exists():
        return destination
    stem = destination.stem
    suffix = destination.suffix
    parent = destination.parent
    counter = 1
    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def move_file(source: Path, destination_dir: Path, dry_run: bool = False) -> Path:
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = ensure_unique_destination(destination_dir / source.name)
    if not dry_run:
        shutil.move(str(source), str(destination))
    return destination


def sort_media(directory: Path, dry_run: bool = False) -> SortReport:
    report = SortReport()
    seen_hashes: Dict[str, Path] = {}

    files = list(iter_media_files(directory))
    report.total_files = len(files)

    duplicates_dir = directory / DUPLICATES_FOLDER

    for path in files:
        try:
            file_hash = file_sha256(path)
        except Exception as exc:
            report.skipped += 1
            report.errors.append(f"{path.name}: failed to hash file ({exc})")
            continue

        if file_hash in seen_hashes:
            try:
                move_file(path, duplicates_dir, dry_run=dry_run)
                report.duplicates += 1
                report.add_to_folder(DUPLICATES_FOLDER)
            except Exception as exc:
                report.skipped += 1
                report.errors.append(f"{path.name}: failed to move duplicate ({exc})")
            continue

        seen_hashes[file_hash] = path

        try:
            media_date = get_media_date(path)
            folder_name = month_year_folder(media_date)
            move_file(path, directory / folder_name, dry_run=dry_run)
            report.moved += 1
            report.add_to_folder(folder_name)
        except Exception as exc:
            report.skipped += 1
            report.errors.append(f"{path.name}: failed to sort ({exc})")

    return report


def format_report(report: SortReport, dry_run: bool = False) -> str:
    lines: List[str] = []
    mode = " (dry-run)" if dry_run else ""
    lines.append(f"Sorting complete{mode}.")
    lines.append(f"Total media files found: {report.total_files}")
    lines.append(f"Sorted files: {report.moved}")
    lines.append(f"Duplicates moved: {report.duplicates}")
    if report.skipped:
        lines.append(f"Skipped due to errors: {report.skipped}")

    if report.folders:
        lines.append("")
        lines.append("Files per folder:")
        # Sort folders chronologically when possible, duplicates last.
        def folder_sort_key(name: str) -> Tuple[int, int, str]:
            if name == DUPLICATES_FOLDER:
                return (9999, 99, name)
            parts = name.rsplit(" ", 1)
            if len(parts) == 2:
                month_name, year_text = parts
                try:
                    year = int(year_text)
                    month = list(calendar.month_name).index(month_name)
                    if month > 0:
                        return (year, month, name)
                except ValueError:
                    pass
            return (9998, 99, name)

        for folder_name in sorted(report.folders, key=folder_sort_key):
            count = report.folders[folder_name]
            lines.append(f"  - {folder_name}: {count}")
    else:
        lines.append("")
        lines.append("No files were moved.")

    if report.errors:
        lines.append("")
        lines.append("Errors:")
        for err in report.errors:
            lines.append(f"  - {err}")

    return "\n".join(lines)


def resolve_directory(arg: Optional[str]) -> Path:
    if arg:
        return Path(arg).expanduser().resolve()

    try:
        entered = input("Enter the path to the folder with photos/videos: ").strip()
    except EOFError:
        entered = ""

    if not entered:
        raise SystemExit("Error: no directory provided.")

    return Path(entered).expanduser().resolve()


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    directory = resolve_directory(args.directory)

    if not directory.exists():
        print(f"Error: directory does not exist: {directory}", file=sys.stderr)
        return 1
    if not directory.is_dir():
        print(f"Error: not a directory: {directory}", file=sys.stderr)
        return 1

    report = sort_media(directory, dry_run=args.dry_run)
    print(format_report(report, dry_run=args.dry_run))
    return 0 if not report.errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
