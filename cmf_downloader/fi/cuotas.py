from __future__ import annotations

import csv
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

from ..base import BaseDownloader, DownloadResult
from ..config import CMFUrl, DOWNLOADS_DIR
from ..http import make_session

FI_FONDOS_CSV = DOWNLOADS_DIR / "fi_fondos" / "fi_fondos.csv"

COLS = [
    "fecha", "serie", "moneda", "valor_libro", "valor_economico",
    "patrimonio_neto", "activo_total", "n_aportantes", "n_aportantes_inst",
    "agencia", "rut", "nombre_fondo", "tipoentidad",
]

_HTTP_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Content-Type": "application/x-www-form-urlencoded",
}


class FICuotasDownloader(BaseDownloader):
    """Descarga el historial diario de Valores Cuota de todos los Fondos de Inversión."""

    def __init__(
        self,
        output_dir: Path = DOWNLOADS_DIR / "fi_cuotas",
        force: bool = False,
        rut_filter: Optional[str] = None,
        workers: int = 4,
        start_date: date = date(2001, 1, 1),
        end_date: Optional[date] = None,
    ) -> None:
        super().__init__(output_dir, force)
        self.rut_filter = rut_filter
        self.workers = workers
        self.start_date = start_date
        self.end_date = end_date or date.today()

    def run(self) -> DownloadResult:
        df_funds = pd.read_csv(FI_FONDOS_CSV, encoding="utf-8-sig")
        if self.rut_filter:
            df_funds = df_funds[df_funds["rut"].astype(str) == str(self.rut_filter)]
            if df_funds.empty:
                self.logger.error("RUT %s no encontrado en fi_fondos.csv", self.rut_filter)
                return DownloadResult(errors=1)

        funds = df_funds.to_dict("records")
        self.logger.info(
            "%d fondos | %s → %s | workers=%d",
            len(funds), self.start_date, self.end_date, self.workers,
        )

        result = DownloadResult()

        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            futures = {executor.submit(self._download_fund, f): f for f in funds}
            for i, future in enumerate(as_completed(futures), 1):
                fund = futures[future]
                name = fund["nombre_fondo"][:45]
                status, payload = future.result()

                if status == "ok":
                    result.downloaded += 1
                    self.logger.info("[%d/%d] %s: %s filas", i, len(funds), name, payload)
                elif status == "skip":
                    result.skipped += 1
                elif status == "empty":
                    result.empty += 1
                    self.logger.debug("[%d/%d] %s: sin datos", i, len(funds), name)
                else:
                    result.errors += 1
                    self.logger.warning("[%d/%d] %s ERROR: %s", i, len(funds), name, payload)

        return result

    def _output_path(self, fund: Dict) -> Path:
        params = _extract_url_params(fund["url_detalle"])
        tipoentidad = params.get("tipoentidad", "FI")
        return self.output_dir / f"fi_cuotas_{fund['rut']}_{tipoentidad}.csv"

    def _download_fund(self, fund: Dict) -> Tuple[str, object]:
        path = self._output_path(fund)
        if self._should_skip(path, min_bytes=0):
            return "skip", 0

        session = make_session(headers=_HTTP_HEADERS)
        try:
            records = _fetch_cuotas(session, fund, self.start_date, self.end_date)
        except Exception as exc:
            return "error", str(exc)

        if not records:
            path.write_text("", encoding="utf-8-sig")
            return "empty", 0

        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=COLS)
            writer.writeheader()
            writer.writerows(records)

        return "ok", len(records)


# ── helpers ──────────────────────────────────────────────────────────────────

def _extract_url_params(url: str) -> Dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def _fetch_cuotas(
    session: requests.Session,
    fund: Dict,
    start: date,
    end: date,
) -> List[Dict]:
    params = _extract_url_params(fund["url_detalle"])
    params["pestania"] = "7"

    post_data = (
        f"dia1={start.day:02d}&mes1={start.month:02d}&anio1={start.year}"
        f"&dia2={end.day:02d}&mes2={end.month:02d}&anio2={end.year}"
        "&enviado=1"
    )

    resp = session.post(CMFUrl.FI_CUOTAS, params=params, data=post_data, timeout=60)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    if len(rows) <= 1:
        return []

    rut = str(fund["rut"])
    nombre = fund["nombre_fondo"]
    tipoentidad = params.get("tipoentidad", "")
    records = []

    for row in rows[1:]:
        cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
        if len(cells) != 10:
            continue
        records.append({
            "fecha":             cells[0],
            "serie":             cells[1],
            "moneda":            cells[2],
            "valor_libro":       cells[3],
            "valor_economico":   cells[4],
            "patrimonio_neto":   cells[5],
            "activo_total":      cells[6],
            "n_aportantes":      cells[7],
            "n_aportantes_inst": cells[8],
            "agencia":           cells[9],
            "rut":               rut,
            "nombre_fondo":      nombre,
            "tipoentidad":       tipoentidad,
        })

    return records
