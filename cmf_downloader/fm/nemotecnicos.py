from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import pandas as pd
from bs4 import BeautifulSoup

from ..base import BaseDownloader, DownloadResult
from ..config import CMFUrl, DOWNLOADS_DIR
from ..http import make_session

OUTPUT_FILE = "fm_nemotecnicos.csv"
_SKIP_HEADERS = {"rut", "run"}


class FMNemotecnicosDownloader(BaseDownloader):
    """Descarga los códigos nemotécnicos de Fondos Mutuos desde CMF."""

    def __init__(
        self,
        output_dir: Path = DOWNLOADS_DIR / "nemotecnicos",
        force: bool = False,
    ) -> None:
        super().__init__(output_dir, force)

    def run(self) -> DownloadResult:
        path = self.output_dir / OUTPUT_FILE

        if self._should_skip(path):
            self.logger.info("fm_nemotecnicos.csv ya existe — usa --force para re-descargar")
            return DownloadResult(skipped=1)

        session = make_session(
            headers={"Accept": "text/html,*/*", "Referer": "https://www.cmfchile.cl/institucional/seil/"}
        )
        resp = session.get(CMFUrl.FM_NEMOTECNICOS, timeout=30)
        resp.raise_for_status()

        df = _parse_html(resp.text)
        df.to_csv(path, index=False, encoding="utf-8-sig")

        self.logger.info(
            "Nemotécnicos FM: %d series, %d administradoras → %s",
            len(df), df["admin_rut"].nunique(), path,
        )
        return DownloadResult(downloaded=1)


class FINemotecnicosDownloader(BaseDownloader):
    """Descarga los códigos nemotécnicos de Fondos de Inversión desde CMF."""

    def __init__(
        self,
        output_dir: Path = DOWNLOADS_DIR / "nemotecnicos_fi",
        force: bool = False,
    ) -> None:
        super().__init__(output_dir, force)

    def run(self) -> DownloadResult:
        path = self.output_dir / "fi_nemotecnicos.csv"

        if self._should_skip(path):
            self.logger.info("fi_nemotecnicos.csv ya existe — usa --force para re-descargar")
            return DownloadResult(skipped=1)

        session = make_session(
            headers={"Accept": "text/html,*/*", "Referer": "https://www.cmfchile.cl/institucional/seil/"}
        )
        resp = session.get(CMFUrl.FI_NEMOTECNICOS, timeout=30)
        resp.raise_for_status()

        df = _parse_fi_html(resp.text)
        df.to_csv(path, index=False, encoding="utf-8-sig")

        with_nemo = df["nemotecnico"].notna().sum()
        self.logger.info(
            "Nemotécnicos FI: %d series (%d con nemotécnico), %d administradoras → %s",
            len(df), with_nemo, df["admin_rut"].nunique(), path,
        )
        return DownloadResult(downloaded=1)


# ── parsers ──────────────────────────────────────────────────────────────────

def _parse_html(html: str) -> pd.DataFrame:
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        raise ValueError("No se encontró ninguna tabla en la página")

    records: List[Dict] = []
    current_admin: Dict = {"rut": None, "dv": None, "nombre": None}

    for row in table.find_all("tr"):
        cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
        if len(cells) != 6 or cells[0].lower() in _SKIP_HEADERS:
            continue
        if cells[0].isdigit() and cells[3] == "" and cells[4] == "" and cells[5] == "":
            current_admin = {"rut": cells[0], "dv": cells[1], "nombre": " ".join(cells[2].split())}
            continue
        if all(cells):
            records.append({
                "admin_rut": current_admin["rut"], "admin_dv": current_admin["dv"],
                "admin_nombre": current_admin["nombre"],
                "run": cells[0], "dv": cells[1], "razon_social": cells[2],
                "nombre_fondo": cells[3], "serie": cells[4], "nemotecnico": cells[5],
            })

    if not records:
        raise ValueError("Sin filas de datos en la página")
    return pd.DataFrame(records)


def _parse_fi_html(html: str) -> pd.DataFrame:
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if not table:
        raise ValueError("No se encontró ninguna tabla en la página")

    records: List[Dict] = []
    current_admin: Dict = {"rut": None, "dv": None, "nombre": None}

    for row in table.find_all("tr"):
        cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
        if not cells or cells[0].lower() in _SKIP_HEADERS:
            continue
        if len(cells) == 5 and cells[0].isdigit() and cells[3] == "" and cells[4] == "":
            current_admin = {"rut": cells[0], "dv": cells[1], "nombre": " ".join(cells[2].split())}
            continue
        if len(cells) == 6 and cells[0] and cells[1] and cells[2] and cells[3] and cells[4]:
            records.append({
                "admin_rut": current_admin["rut"], "admin_dv": current_admin["dv"],
                "admin_nombre": current_admin["nombre"],
                "run": cells[0], "dv": cells[1], "razon_social": cells[2],
                "nombre_fondo": cells[3], "serie": cells[4],
                "nemotecnico": cells[5] or None,
            })

    if not records:
        raise ValueError("Sin filas de datos en la página")
    return pd.DataFrame(records)
