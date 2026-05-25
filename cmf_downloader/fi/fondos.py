from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from ..base import BaseDownloader, DownloadResult
from ..config import CMFUrl, DOWNLOADS_DIR
from ..http import make_session

_TIPOS = [
    ("Rescatable",    {"consulta": "FIRES", "entidadT": "FIRES", "mercado": "V", "entidad": "FIRES"}),
    ("No Rescatable", {"mercado": "V", "entidad": "FINRE"}),
]
_ESTADOS = [("VI", "vigentes"), ("NV", "no vigentes")]

OUTPUT_FILE = "fi_fondos.csv"


class FIFondosDownloader(BaseDownloader):
    """Descarga el listado completo de Fondos de Inversión (FIRES + FINRE) desde CMF."""

    def __init__(self, output_dir: Path = DOWNLOADS_DIR / "fi_fondos", force: bool = False) -> None:
        super().__init__(output_dir, force)

    def run(self) -> DownloadResult:
        result = DownloadResult()
        path = self.output_dir / OUTPUT_FILE

        if self._should_skip(path):
            self.logger.info("fi_fondos.csv ya existe — usa --force para re-descargar")
            result.skipped = 1
            return result

        session = make_session(headers={"Accept": "text/html,application/xhtml+xml,*/*"})
        all_records: List[Dict] = []

        for tipo_label, base_params in _TIPOS:
            for estado_code, estado_label in _ESTADOS:
                records = self._scrape(session, tipo_label, {**base_params, "Estado": estado_code})
                self.logger.info("FI %s %s: %d fondos", tipo_label, estado_label, len(records))
                all_records.extend(records)

        if not all_records:
            self.logger.error("Sin datos — no se pudo obtener el listado de fondos")
            result.errors = 1
            return result

        df = pd.DataFrame(all_records)
        df.to_csv(path, index=False, encoding="utf-8-sig")
        self.logger.info("Total: %d fondos → %s", len(df), path)
        result.downloaded = 1
        return result

    def _scrape(self, session, tipo_label: str, params: Dict) -> List[Dict]:
        resp = session.get(CMFUrl.FI_FONDOS, params=params, timeout=30)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        table = soup.find("table")
        if not table:
            return []

        vigente = params.get("Estado") == "VI"
        records = []

        for row in table.find_all("tr")[1:]:
            cells = row.find_all(["td", "th"])
            if len(cells) < 3:
                continue

            rut_raw = cells[0].get_text(strip=True)
            rut, dv = rut_raw.split("-", 1) if "-" in rut_raw else (rut_raw, "")
            nombre = cells[1].get_text(strip=True)
            admin = cells[2].get_text(strip=True)

            link = cells[1].find("a")
            url_detalle = (
                urljoin(CMFUrl.FI_DETAIL_BASE, link["href"])
                if link and link.get("href")
                else None
            )

            records.append({
                "rut":           rut.strip(),
                "dv":            dv.strip(),
                "nombre_fondo":  nombre,
                "administrador": admin,
                "tipo":          tipo_label,
                "vigente":       vigente,
                "url_detalle":   url_detalle,
            })

        return records
