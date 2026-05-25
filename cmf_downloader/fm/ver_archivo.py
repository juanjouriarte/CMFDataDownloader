from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Iterator, Optional, Tuple

from ..base import BaseDownloader, DownloadResult
from ..config import CMFUrl, DOWNLOADS_DIR
from ..http import make_session

QUARTERS = (3, 6, 9, 12)


class FMVerArchivoDownloader(BaseDownloader):
    """
    Descarga trimestral de archivos estadísticos de Fondos Mutuos desde CMF.
    Genera un .txt por trimestre: downloads/ver_archivo/ver_archivo_{YYYYQQ}.txt
    """

    def __init__(
        self,
        output_dir: Path = DOWNLOADS_DIR / "ver_archivo",
        force: bool = False,
        start_year: int = 2010,
        start_q: int = 3,
        end_year: Optional[int] = None,
        end_q: Optional[int] = None,
    ) -> None:
        super().__init__(output_dir, force)
        today = date.today()
        self.start_year = start_year
        self.start_q = start_q
        self.end_year = end_year or today.year
        valid_qs = [q for q in QUARTERS if q <= today.month]
        self.end_q = end_q or (valid_qs[-1] if valid_qs else 12)

    def run(self) -> DownloadResult:
        session = make_session(
            headers={"Referer": "https://www.cmfchile.cl/institucional/estadisticas/"}
        )
        result = DownloadResult()

        for year, q in _iter_quarters(self.start_year, self.start_q, self.end_year, self.end_q):
            param = f"{year}{q:02d}"
            path = self.output_dir / f"ver_archivo_{param}.txt"

            if self._should_skip(path, min_bytes=0):
                result.skipped += 1
                continue

            try:
                resp = session.get(
                    CMFUrl.FM_VER_ARCHIVO,
                    params={"inicio": param, "termino": param},
                    timeout=30,
                )
                resp.raise_for_status()
            except Exception as exc:
                self.logger.warning("%s: %s", param, exc)
                result.errors += 1
                continue

            if not resp.content or "html" in resp.headers.get("Content-Type", "").lower():
                self.logger.debug("%s: sin datos", param)
                result.empty += 1
                continue

            path.write_bytes(resp.content)
            result.downloaded += 1
            self.logger.info("%s: %.0f KB", param, len(resp.content) / 1024)

        return result


def _iter_quarters(sy: int, sq: int, ey: int, eq: int) -> Iterator[Tuple[int, int]]:
    q_list = list(QUARTERS)
    y, q = sy, sq
    while (y, q) <= (ey, eq):
        yield y, q
        idx = q_list.index(q)
        if idx < len(q_list) - 1:
            q = q_list[idx + 1]
        else:
            q, y = q_list[0], y + 1
