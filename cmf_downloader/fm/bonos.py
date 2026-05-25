from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import pandas as pd
from bs4 import BeautifulSoup

from ..base import BaseDownloader, DownloadResult
from ..config import CMFUrl, DOWNLOADS_DIR
from ..http import make_session

OUTPUT_FILE = "bonos_nemotecnicos.csv"
_DATE_COLS = ("fecha_ingreso", "fecha_inscripcion", "fecha_colocacion")


class FMBonosDownloader(BaseDownloader):
    """Descarga el registro de Bonos Nemotécnicos con Tasa de Interés Fiscal desde CMF."""

    def __init__(
        self,
        output_dir: Path = DOWNLOADS_DIR / "bonos",
        force: bool = False,
    ) -> None:
        super().__init__(output_dir, force)

    def run(self) -> DownloadResult:
        path = self.output_dir / OUTPUT_FILE

        if self._should_skip(path):
            self.logger.info("bonos_nemotecnicos.csv ya existe — usa --force para re-descargar")
            return DownloadResult(skipped=1)

        session = make_session(
            headers={
                "Accept": "text/html,*/*",
                "Referer": "https://www.cmfchile.cl/institucional/estadisticas/",
            }
        )
        resp = session.get(CMFUrl.FM_BONOS, timeout=30)
        resp.raise_for_status()

        df = _parse_html(resp.text)
        df.to_csv(path, index=False, encoding="utf-8-sig")

        self.logger.info(
            "Bonos: %d instrumentos, %s → %s → %s",
            len(df), df["fecha_ingreso"].min(), df["fecha_ingreso"].max(), path,
        )
        return DownloadResult(downloaded=1)


def _parse_html(html: str) -> pd.DataFrame:
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        raise ValueError("No se encontró ninguna tabla en la página")

    records: List[Dict] = []
    for row in table.find_all("tr")[1:]:
        cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
        if len(cells) != 8:
            continue
        records.append({
            "fecha_ingreso":      cells[0], "nombre_emisor":      cells[1],
            "rut_emisor":         cells[2], "numero_inscripcion":  cells[3],
            "fecha_inscripcion":  cells[4], "fecha_colocacion":    cells[5],
            "nemotecnico":        cells[6], "tasa_fiscal":         cells[7],
        })

    if not records:
        raise ValueError("Sin filas de datos en la página")

    df = pd.DataFrame(records)
    for col in _DATE_COLS:
        df[col] = pd.to_datetime(df[col], format="%d/%m/%Y", errors="coerce").dt.date
    df["tasa_fiscal"] = (
        df["tasa_fiscal"].str.replace(",", ".", regex=False).pipe(pd.to_numeric, errors="coerce")
    )
    return df
