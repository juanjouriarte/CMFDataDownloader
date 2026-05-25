# CMF Data Downloader

Python package for downloading Chilean financial data from **CMF Chile** and **Bolsa de Santiago**.

## Data sources

| Command | Source | Frequency |
|---------|--------|-----------|
| `daily` | FM cuotas + FI cuotas | **Daily** (business days) |
| `fi fondos` | CMF — FI fund list | On demand |
| `fi cuotas` | CMF — FI daily valor cuota | **Daily** |
| `fi carteras` | CMF — FI portfolios (6 types) | Quarterly |
| `fi dividendos` | Bolsa de Santiago | On demand |
| `fi nemotecnicos` | CMF | On demand |
| `fm identidad` | CMF — FM fund register | On demand |
| `fm nemotecnicos` | CMF | On demand |
| `fm carteras` | CMF — FM portfolios | Monthly |
| `fm ver-archivo` | CMF — FM quarterly files | Quarterly |
| `fm bonos` | CMF — Bond nemotecnicos | On demand |

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with Bolsa de Santiago credentials (only needed for dividendos)
```

## Usage

```bash
# Run the daily job (FM + FI cuotas) — intended for automation
python main.py daily

# Download FI fund list first (required before cuotas/carteras)
python main.py fi fondos

# Download FI daily quotes since 2020
python main.py fi cuotas --desde 2020-01-01 --workers 8

# Download FI carteras (quarterly) from 2020
python main.py fi carteras --desde 2020-03 --workers 8

# Download FI carteras for a single fund (testing)
python main.py fi carteras --rut 7224 --desde 2025-12 --hasta 2025-12

# Download dividends from Bolsa de Santiago (requires .env)
python main.py fi dividendos --desde 2010

# Download FM carteras for a date range
python main.py fm carteras --inicio 2020-01 --termino 2026-04

# Download FM quarterly statistical files
python main.py fm ver-archivo --inicio 2020-03

# Download everything for a single month
python main.py fm carteras --inicio 2026-04 --termino 2026-04 --force
```

## Output structure

```
downloads/
├── fi_fondos/          fi_fondos.csv
├── fi_cuotas/          fi_cuotas_{rut}_{FIRES|FINRE}.csv
├── fi_carteras/
│   ├── nac/            nac_{YYYYMM}.csv
│   ├── ext/            ext_{YYYYMM}.csv
│   ├── met_part/       met_part_{YYYYMM}.csv
│   ├── bie_rai/        bie_rai_{YYYYMM}.csv
│   ├── op/             op_{YYYYMM}.csv
│   └── fut_fw/         fut_fw_{YYYYMM}.csv
├── dividendos/         dividendos_{YYYY}.csv
├── identidad/          fm_identidad.txt
├── nemotecnicos/       fm_nemotecnicos.csv
├── nemotecnicos_fi/    fi_nemotecnicos.csv
├── carteras/
│   ├── NACI/           cartera_NACI_{YYYYMM}.txt
│   ├── EXTR/           ...
│   ├── OPCI/           ...
│   ├── FUTU/           ...
│   └── OPLA/           ...
├── ver_archivo/        ver_archivo_{YYYYQQ}.txt
└── bonos/              bonos_nemotecnicos.csv
```

All downloads are **resumable** — re-running skips files that already exist.
Use `--force` to re-download.

## Automation (daily job)

```bash
# cron: Mon–Fri at 18:30 Chile time (UTC-4 summer / UTC-3 winter)
30 22 * * 1-5 cd /path/to/CMFDataDownloader && python main.py daily >> logs/cron.log 2>&1
```

## Bolsa de Santiago credentials

The `fi dividendos` command requires session cookies from Bolsa de Santiago.
When they expire:
1. Open `bolsadesantiago.com` in Chrome
2. DevTools → Network → filter `getDividendos`
3. Copy the `cookie` header → `BOLSA_COOKIES` in `.env`
4. Copy the `x-csrf-token` header → `BOLSA_CSRF` in `.env`
