from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Union


@dataclass
class DownloadResult:
    downloaded: int = 0
    skipped: int = 0
    errors: int = 0
    empty: int = 0

    def __str__(self) -> str:
        return (
            f"downloaded={self.downloaded}  skipped={self.skipped}  "
            f"errors={self.errors}  empty={self.empty}"
        )

    def __add__(self, other: "DownloadResult") -> "DownloadResult":
        return DownloadResult(
            downloaded=self.downloaded + other.downloaded,
            skipped=self.skipped + other.skipped,
            errors=self.errors + other.errors,
            empty=self.empty + other.empty,
        )


class BaseDownloader(ABC):
    def __init__(self, output_dir: Union[str, Path], force: bool = False) -> None:
        self.output_dir = Path(output_dir)
        self.force = force
        self.logger = logging.getLogger(self.__class__.__name__)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @abstractmethod
    def run(self) -> DownloadResult:
        ...

    def _should_skip(self, path: Path, min_bytes: int = 100) -> bool:
        """Return True if file already exists and is large enough to skip."""
        return not self.force and path.exists() and path.stat().st_size > min_bytes
