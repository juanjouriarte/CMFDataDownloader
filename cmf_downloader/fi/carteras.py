from __future__ import annotations

import csv
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests
from bs4 import BeautifulSoup

from ..base import BaseDownloader, DownloadResult
from ..config import CMFUrl, DOWNLOADS_DIR
from ..http import make_session

FI_FONDOS_CSV = DOWNLOADS_DIR / "fi_fondos" / "fi_fondos.csv"

CARTERA_TYPES = ["nac", "ext", "met_part", "bie_rai", "op", "fut_fw"]

_ENDPOINTS: Dict[str, str] = {
    "nac":      "ifrs_cartera_nac.php",
    "ext":      "ifrs_cartera_ext.php",
    "met_part": "ifrs_cartera_met_part.php",
    "bie_rai":  "ifrs_cartera_bie_rai.php",
    "op":       "ifrs_cartera_op.php",
    "fut_fw":   "ifrs_cartera_fut_fw.php",
}

QUARTERS = (3, 6, 9, 12)


class FICarterasDownloader(BaseDownloader):
    """
    Descarga las carteras de inversión de todos los FI (6 tipos) desde CMF.
    Genera un CSV por (tipo, periodo): downloads/fi_carteras/{tipo}/{tipo}_{YYYYMM}.csv
    """

    def __init__(
        self,
        output_dir: Path = DOWNLOADS_DIR / "fi_carteras",
        force: bool = False,
        cartera_types: Optional[List[str]] = None,
        workers: int = 4,
        start_year: int = 2020,
        start_q: int = 3,
        end_year: Optional[int] = None,
        end_q: Optional[int] = None,
        rut_filter: Optional[str] = None,
    ) -> None:
        super().__init__(output_dir, force)
        self.cartera_types = cartera_types or CARTERA_TYPES
        self.workers = workers
        self.start_year = start_year
        self.start_q = start_q
        today = date.today()
        self.end_year = end_year or today.year
        valid_qs = [q for q in QUARTERS if q <= today.month]
        self.end_q = end_q or (valid_qs[-1] if valid_qs else 12)
        self.rut_filter = rut_filter

        for ct in self.cartera_types:
            (self.output_dir / ct).mkdir(parents=True, exist_ok=True)

    def run(self) -> DownloadResult:
        df_funds = pd.read_csv(FI_FONDOS_CSV, encoding="utf-8-sig")
        if self.rut_filter:
            df_funds = df_funds[df_funds["rut"].astype(str) == str(self.rut_filter)]

        funds = df_funds[["rut", "nombre_fondo"]].to_dict("records")
        periods = _generate_periods(self.start_year, self.start_q, self.end_year, self.end_q)

        self.logger.info(
            "%d fondos | %s → %s | tipos=%s | workers=%d",
            len(funds), periods[0], periods[-1],
            ",".join(self.cartera_types), self.workers,
        )

        result = DownloadResult()
        total = len(self.cartera_types) * len(periods)
        done = 0

        for periodo in periods:
            for ct in self.cartera_types:
                done += 1
                out_path = self.output_dir / ct / f"{ct}_{periodo}.csv"

                if self._should_skip(out_path, min_bytes=10):
                    result.skipped += 1
                    self.logger.debug("[%d/%d] %s %s: saltado", done, total, ct, periodo)
                    continue

                all_records, col_names, errors = self._fetch_all(funds, periodo, ct)

                if col_names is None:
                    out_path.write_text("rut,periodo\n", encoding="utf-8-sig")
                    result.empty += 1
                    self.logger.info("[%d/%d] %s %s: sin datos (%d err)", done, total, ct, periodo, errors)
                    continue

                with out_path.open("w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.DictWriter(f, fieldnames=col_names, extrasaction="ignore")
                    writer.writeheader()
                    writer.writerows(all_records)

                result.downloaded += 1
                result.errors += errors
                self.logger.info(
                    "[%d/%d] %s %s: %d filas (%d err)",
                    done, total, ct, periodo, len(all_records), errors,
                )

        return result

    def _fetch_all(
        self, funds: List[Dict], periodo: str, ct: str
    ) -> Tuple[List[Dict], Optional[List[str]], int]:
        all_records: List[Dict] = []
        col_names: Optional[List[str]] = None
        errors = 0

        def fetch_one(fund: Dict) -> Tuple[List[Dict], Optional[Exception]]:
            session = make_session(headers={"Accept": "text/html,*/*"})
            try:
                return _fetch_cartera(session, str(fund["rut"]), periodo, ct), None
            except Exception as exc:
                return [], exc

        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            futures = {executor.submit(fetch_one, f): f for f in funds}
            for future in as_completed(futures):
                records, exc = future.result()
                if exc:
                    errors += 1
                    self.logger.debug("RUT %s %s %s: %s", futures[future]["rut"], ct, periodo, exc)
                elif records:
                    if col_names is None:
                        col_names = list(records[0].keys())
                    all_records.extend(records)

        return all_records, col_names, errors


# ── helpers ──────────────────────────────────────────────────────────────────

def _sanitize_col(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = re.sub(r"[^a-z0-9]+", "_", text.lower())
    return text.strip("_") or "col"


def _fetch_cartera(
    session: requests.Session, rut: str, periodo: str, cartera_type: str
) -> List[Dict]:
    url = CMFUrl.FI_CARTERA_BASE + _ENDPOINTS[cartera_type]
    resp = session.get(url, params={"rut": rut, "periodo": periodo}, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    table = soup.find("table")
    if not table:
        return []

    rows = table.find_all("tr")
    if len(rows) < 3:
        return []

    raw_headers = [c.get_text(strip=True) for c in rows[1].find_all(["td", "th"])]
    seen: Dict[str, int] = {}
    cols: List[str] = []
    for h in raw_headers:
        c = _sanitize_col(h)
        if c in seen:
            seen[c] += 1
            c = f"{c}_{seen[c]}"
        else:
            seen[c] = 0
        cols.append(c)

    records = []
    for row in rows[2:]:
        cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
        if len(cells) != len(cols) or any(cell == "TOTAL" for cell in cells):
            continue
        rec = {"rut": rut, "periodo": periodo}
        rec.update(zip(cols, cells))
        records.append(rec)

    return records


def _generate_periods(sy: int, sq: int, ey: int, eq: int) -> List[str]:
    out = []
    for year in range(sy, ey + 1):
        for q in QUARTERS:
            if year == sy and q < sq:
                continue
            if year == ey and q > eq:
                break
            out.append(f"{year}{q:02d}")
    return out
