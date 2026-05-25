from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

from ..base import BaseDownloader, DownloadResult
from ..config import CMFUrl, DOWNLOADS_DIR
from ..http import make_session

CARTERA_TYPES = ["NACI", "EXTR", "OPCI", "FUTU", "OPLA"]


class FMCarterasDownloader(BaseDownloader):
    """
    Descarga mensual de Carteras de Inversión de Fondos Mutuos desde CMF.
    Genera un .txt por (tipo, año-mes): downloads/carteras/{TIPO}/cartera_{TIPO}_{YYYYMM}.txt
    """

    def __init__(
        self,
        output_dir: Path = DOWNLOADS_DIR / "carteras",
        force: bool = False,
        cartera_types: Optional[List[str]] = None,
        start_year: int = 2010,
        start_month: int = 1,
        end_year: Optional[int] = None,
        end_month: Optional[int] = None,
    ) -> None:
        super().__init__(output_dir, force)
        self.cartera_types = cartera_types or CARTERA_TYPES
        today = date.today()
        self.start_year = start_year
        self.start_month = start_month
        self.end_year = end_year or today.year
        self.end_month = end_month or today.month

    def run(self) -> DownloadResult:
        session = make_session(
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Referer": "https://www.cmfchile.cl/institucional/estadisticas/ffm_cartera.php",
            }
        )

        result = DownloadResult()

        for year, month in _iter_months(self.start_year, self.start_month, self.end_year, self.end_month):
            for ct in self.cartera_types:
                type_dir = self.output_dir / ct
                type_dir.mkdir(parents=True, exist_ok=True)
                path = type_dir / f"cartera_{ct}_{year}{month:02d}.txt"

                if self._should_skip(path, min_bytes=0):
                    result.skipped += 1
                    continue

                try:
                    resp = session.post(
                        CMFUrl.FM_CARTERAS,
                        data={"mm": f"{month:02d}", "aa": str(year), "cartera": ct},
                        timeout=30,
                    )
                    resp.raise_for_status()
                except Exception as exc:
                    self.logger.warning("%d-%02d %s: %s", year, month, ct, exc)
                    result.errors += 1
                    continue

                if not resp.content or "html" in resp.headers.get("Content-Type", ""):
                    self.logger.debug("%d-%02d %s: sin datos", year, month, ct)
                    result.empty += 1
                    continue

                path.write_bytes(resp.content)
                result.downloaded += 1
                self.logger.info("%d-%02d %s: %.0f KB", year, month, ct, len(resp.content) / 1024)

        return result


def _iter_months(sy: int, sm: int, ey: int, em: int) -> Iterator[Tuple[int, int]]:
    y, m = sy, sm
    while (y, m) <= (ey, em):
        yield y, m
        m += 1
        if m > 12:
            m, y = 1, y + 1
