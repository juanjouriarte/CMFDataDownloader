#!/usr/bin/env python3
"""
CMF Data Downloader — CLI entry point.

Commands
--------
  daily           Download data that updates every business day (FM + FI cuotas)
  fi fondos       FI fund list (FIRES + FINRE)
  fi cuotas       FI daily valor cuota
  fi carteras     FI investment portfolios (6 types, quarterly)
  fi dividendos   Dividends from Bolsa de Santiago (requires session cookies)
  fm identidad    FM fund identity register
  fm nemotecnicos FM nemotecnicos
  fi nemotecnicos FI nemotecnicos
  fm carteras     FM investment portfolios (monthly)
  fm ver-archivo  FM quarterly statistical files
  fm bonos        Bond nemotecnicos with fiscal rate

Examples
--------
  python main.py daily
  python main.py fi cuotas --workers 8 --desde 2020-01-01
  python main.py fi carteras --tipo nac ext --desde 2020-03 --hasta 2026-03
  python main.py fm carteras --inicio 2020-01 --termino 2026-04
  python main.py fi dividendos --desde 2010
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from cmf_downloader.config import DOWNLOADS_DIR, LOGS_DIR
from cmf_downloader.fi.cuotas import FICuotasDownloader
from cmf_downloader.fi.fondos import FIFondosDownloader
from cmf_downloader.fi.carteras import FICarterasDownloader, CARTERA_TYPES as FI_CARTERA_TYPES
from cmf_downloader.fi.dividendos import DividendosDownloader
from cmf_downloader.fm.identidad import FMIdentidadDownloader
from cmf_downloader.fm.nemotecnicos import FMNemotecnicosDownloader, FINemotecnicosDownloader
from cmf_downloader.fm.carteras import FMCarterasDownloader, CARTERA_TYPES as FM_CARTERA_TYPES
from cmf_downloader.fm.ver_archivo import FMVerArchivoDownloader
from cmf_downloader.fm.bonos import FMBonosDownloader


def setup_logging(verbose: bool = False) -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s  %(name)-28s  %(levelname)-8s  %(message)s"
    logging.basicConfig(
        level=level,
        format=fmt,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(LOGS_DIR / "downloader.log", encoding="utf-8"),
        ],
    )


def _parse_ym(value: str):
    try:
        y, m = value.split("-")
        return int(y), int(m)
    except ValueError:
        raise argparse.ArgumentTypeError(f"Formato inválido '{value}'. Use YYYY-MM")


def _parse_yq(value: str):
    QUARTERS = (3, 6, 9, 12)
    try:
        y, q = value.split("-")
        y, q = int(y), int(q)
        if q not in QUARTERS:
            raise ValueError
        return y, q
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Formato inválido '{value}'. Use YYYY-QQ donde QQ ∈ {{03,06,09,12}}"
        )


# ── subcommand handlers ───────────────────────────────────────────────────────

def cmd_daily(args: argparse.Namespace) -> None:
    """Download everything that updates on business days."""
    today = date.today()
    log = logging.getLogger("daily")
    log.info("=== Descarga diaria ===")

    # 1. FM carteras — current month
    log.info("--- FM Carteras (mes actual) ---")
    r = FMCarterasDownloader(
        start_year=today.year, start_month=today.month,
        end_year=today.year, end_month=today.month,
        force=args.force,
    ).run()
    log.info("FM Carteras: %s", r)

    # 2. FI cuotas — today's data
    log.info("--- FI Cuotas ---")
    r = FICuotasDownloader(workers=args.workers, force=args.force).run()
    log.info("FI Cuotas: %s", r)


def cmd_fi_fondos(args: argparse.Namespace) -> None:
    r = FIFondosDownloader(force=args.force).run()
    logging.getLogger("fi.fondos").info(r)


def cmd_fi_cuotas(args: argparse.Namespace) -> None:
    start = date.fromisoformat(args.desde) if args.desde else date(2001, 1, 1)
    r = FICuotasDownloader(
        workers=args.workers, force=args.force, rut_filter=args.rut,
        start_date=start,
    ).run()
    logging.getLogger("fi.cuotas").info(r)


def cmd_fi_carteras(args: argparse.Namespace) -> None:
    sy, sq = _parse_yq(args.desde)
    ey, eq = _parse_yq(args.hasta) if args.hasta else (None, None)
    r = FICarterasDownloader(
        cartera_types=args.tipo or None,
        workers=args.workers, force=args.force,
        start_year=sy, start_q=sq, end_year=ey, end_q=eq,
        rut_filter=args.rut,
    ).run()
    logging.getLogger("fi.carteras").info(r)


def cmd_fi_dividendos(args: argparse.Namespace) -> None:
    r = DividendosDownloader(start_year=args.desde, force=args.force).run()
    logging.getLogger("fi.dividendos").info(r)


def cmd_fm_identidad(args: argparse.Namespace) -> None:
    r = FMIdentidadDownloader(force=args.force).run()
    logging.getLogger("fm.identidad").info(r)


def cmd_fm_nemotecnicos(args: argparse.Namespace) -> None:
    r = FMNemotecnicosDownloader(force=args.force).run()
    logging.getLogger("fm.nemotecnicos").info(r)


def cmd_fi_nemotecnicos(args: argparse.Namespace) -> None:
    r = FINemotecnicosDownloader(force=args.force).run()
    logging.getLogger("fi.nemotecnicos").info(r)


def cmd_fm_carteras(args: argparse.Namespace) -> None:
    sy, sm = _parse_ym(args.inicio)
    ey, em = _parse_ym(args.termino) if args.termino else (None, None)
    r = FMCarterasDownloader(
        cartera_types=[args.cartera] if args.cartera else None,
        force=args.force, start_year=sy, start_month=sm,
        end_year=ey, end_month=em,
    ).run()
    logging.getLogger("fm.carteras").info(r)


def cmd_fm_ver_archivo(args: argparse.Namespace) -> None:
    sy, sq = _parse_yq(args.inicio)
    ey, eq = _parse_yq(args.termino) if args.termino else (None, None)
    r = FMVerArchivoDownloader(
        force=args.force, start_year=sy, start_q=sq,
        end_year=ey, end_q=eq,
    ).run()
    logging.getLogger("fm.ver_archivo").info(r)


def cmd_fm_bonos(args: argparse.Namespace) -> None:
    r = FMBonosDownloader(force=args.force).run()
    logging.getLogger("fm.bonos").info(r)


# ── CLI definition ────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    today = date.today()

    root = argparse.ArgumentParser(
        prog="python main.py",
        description="CMF Data Downloader — Chilean financial data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    root.add_argument("--verbose", "-v", action="store_true", help="Debug logging")
    sub = root.add_subparsers(dest="command", required=True)

    # ── daily ────────────────────────────────────────────────────────────────
    p = sub.add_parser("daily", help="FM cuotas + FI cuotas (run every business day)")
    p.add_argument("--force", action="store_true")
    p.add_argument("--workers", type=int, default=4)
    p.set_defaults(func=cmd_daily)

    # ── fi ───────────────────────────────────────────────────────────────────
    fi = sub.add_parser("fi", help="Fondos de Inversión downloaders")
    fi_sub = fi.add_subparsers(dest="fi_command", required=True)

    p = fi_sub.add_parser("fondos", help="Fund list (FIRES + FINRE)")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fi_fondos)

    p = fi_sub.add_parser("cuotas", help="Daily valor cuota (DAILY)")
    p.add_argument("--desde", default=None, metavar="YYYY-MM-DD", help="Start date (default: 2001-01-01)")
    p.add_argument("--rut", default=None, help="Single fund RUT")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fi_cuotas)

    p = fi_sub.add_parser("carteras", help="Investment portfolios, 6 types (quarterly)")
    p.add_argument("--tipo", nargs="+", choices=FI_CARTERA_TYPES, metavar="TIPO")
    p.add_argument("--desde", default="2020-03", metavar="YYYY-QQ")
    p.add_argument("--hasta", default=None, metavar="YYYY-QQ")
    p.add_argument("--rut", default=None)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fi_carteras)

    p = fi_sub.add_parser("dividendos", help="Dividends from Bolsa de Santiago")
    p.add_argument("--desde", type=int, default=1973, metavar="YYYY")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fi_dividendos)

    p = fi_sub.add_parser("nemotecnicos", help="FI nemotecnicos")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fi_nemotecnicos)

    # ── fm ───────────────────────────────────────────────────────────────────
    fm = sub.add_parser("fm", help="Fondos Mutuos downloaders")
    fm_sub = fm.add_subparsers(dest="fm_command", required=True)

    p = fm_sub.add_parser("identidad", help="FM fund identity register")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fm_identidad)

    p = fm_sub.add_parser("nemotecnicos", help="FM nemotecnicos")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fm_nemotecnicos)

    p = fm_sub.add_parser("carteras", help="Investment portfolios (monthly)")
    p.add_argument("--inicio",  default="2010-01", metavar="YYYY-MM")
    p.add_argument("--termino", default=None, metavar="YYYY-MM")
    p.add_argument("--cartera", choices=FM_CARTERA_TYPES, default=None)
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fm_carteras)

    p = fm_sub.add_parser("ver-archivo", help="Quarterly statistical files")
    p.add_argument("--inicio",  default="2010-03", metavar="YYYY-QQ", type=_parse_yq)
    p.add_argument("--termino", default=None, metavar="YYYY-QQ", type=_parse_yq)
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fm_ver_archivo)

    p = fm_sub.add_parser("bonos", help="Bond nemotecnicos with fiscal rate")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_fm_bonos)

    return root


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    setup_logging(getattr(args, "verbose", False))

    # Route nested fi/fm subcommands
    if args.command == "fi":
        args.func = {
            "fondos":       cmd_fi_fondos,
            "cuotas":       cmd_fi_cuotas,
            "carteras":     cmd_fi_carteras,
            "dividendos":   cmd_fi_dividendos,
            "nemotecnicos": cmd_fi_nemotecnicos,
        }[args.fi_command]
    elif args.command == "fm":
        args.func = {
            "identidad":    cmd_fm_identidad,
            "nemotecnicos": cmd_fm_nemotecnicos,
            "carteras":     cmd_fm_carteras,
            "ver-archivo":  cmd_fm_ver_archivo,
            "bonos":        cmd_fm_bonos,
        }[args.fm_command]

    args.func(args)


if __name__ == "__main__":
    main()
