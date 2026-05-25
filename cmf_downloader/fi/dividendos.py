from __future__ import annotations

import csv
import random
import time
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

from ..base import BaseDownloader, DownloadResult
from ..config import BolsaUrl, BOLSA_COOKIES, BOLSA_CSRF, DOWNLOADS_DIR
from ..http import make_session

START_YEAR = 1973

COLS = [
    "nemo", "descrip_vc", "fec_lim", "fec_pago", "val_acc", "moneda",
    "num_acc_ant", "num_acc_der", "num_acc_nue", "pre_ant_vc", "pre_ex_vc",
]


class DividendosDownloader(BaseDownloader):
    """
    Descarga el historial de dividendos y variaciones de capital desde Bolsa de Santiago.
    Una llamada por año, un CSV por año: downloads/dividendos/dividendos_{YYYY}.csv

    Requiere cookies de sesión activas. Configura BOLSA_COOKIES y BOLSA_CSRF en .env.
    """

    def __init__(
        self,
        output_dir: Path = DOWNLOADS_DIR / "dividendos",
        force: bool = False,
        start_year: int = START_YEAR,
        cookies: str = BOLSA_COOKIES,
        csrf: str = BOLSA_CSRF,
    ) -> None:
        super().__init__(output_dir, force)
        self.start_year = start_year
        self.cookies = cookies
        self.csrf = csrf

    def run(self) -> DownloadResult:
        if not self.cookies or not self.csrf:
            self.logger.error(
                "BOLSA_COOKIES y BOLSA_CSRF no configurados. "
                "Agrégalos al archivo .env y vuelve a intentarlo."
            )
            return DownloadResult(errors=1)

        end_year = date.today().year
        years = list(range(self.start_year, end_year + 1))
        pending = [y for y in years if self.force or not self._year_done(y)]

        self.logger.info(
            "Años: %d → %d | Total: %d | Pendientes: %d",
            self.start_year, end_year, len(years), len(pending),
        )

        if not pending:
            self.logger.info("Todo ya descargado. Usa --force para re-descargar.")
            return DownloadResult(skipped=len(years))

        session = self._make_bolsa_session()

        # Validate session with most recent year
        self.logger.info("Verificando sesión con año %d...", end_year)
        records, err = _fetch_year(session, end_year)
        if err:
            self.logger.error("Sesión inválida (%s). Actualiza BOLSA_COOKIES y BOLSA_CSRF.", err)
            return DownloadResult(errors=1)
        self.logger.info("Sesión OK — %d registros en %d", len(records), end_year)

        result = DownloadResult()

        if end_year in pending:
            self._save_year(end_year, records)
            result.downloaded += 1
            pending.remove(end_year)

        for year in pending:
            if not self.force and self._year_done(year):
                result.skipped += 1
                continue

            records, err = _fetch_year(session, year)

            if err:
                result.errors += 1
                self.logger.error("[%d] %s", year, err)
                if "302" in str(err) or "401" in str(err):
                    self.logger.error("Sesión expirada — actualiza BOLSA_COOKIES y BOLSA_CSRF")
                    break
                time.sleep(3)
                continue

            self._save_year(year, records)
            result.downloaded += 1
            self.logger.info("[%d] %d registros", year, len(records))
            time.sleep(random.uniform(1.0, 2.5))

        return result

    def _make_bolsa_session(self) -> requests.Session:
        return make_session(
            headers={
                "accept":             "application/json, text/plain, */*",
                "content-type":       "application/json;charset=UTF-8",
                "origin":             "https://www.bolsadesantiago.com",
                "referer":            "https://www.bolsadesantiago.com/",
                "x-csrf-token":       self.csrf,
                "cookie":             self.cookies,
                "sec-fetch-dest":     "empty",
                "sec-fetch-mode":     "cors",
                "sec-fetch-site":     "same-origin",
            }
        )

    def _year_done(self, year: int) -> bool:
        return self._should_skip(self.output_dir / f"dividendos_{year}.csv", min_bytes=10)

    def _save_year(self, year: int, records: List[Dict]) -> None:
        path = self.output_dir / f"dividendos_{year}.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
            writer.writeheader()
            for r in records:
                writer.writerow({col: r.get(col, "") for col in COLS})


# ── helpers ──────────────────────────────────────────────────────────────────

def _fetch_year(
    session: requests.Session, year: int
) -> Tuple[List[Dict], Optional[str]]:
    payload = {
        "fec_pagoini": f"{year}-01-01",
        "fec_pagofin": f"{year}-12-31",
        "nemo": "",
    }
    resp = session.post(BolsaUrl.DIVIDENDOS, json=payload, timeout=60, allow_redirects=False)
    if resp.status_code != 200:
        return [], f"HTTP {resp.status_code}"
    return resp.json().get("listaResult", []), None
