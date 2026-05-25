from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).parent.parent
DOWNLOADS_DIR = ROOT / "downloads"
LOGS_DIR = ROOT / "logs"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"
)


class CMFUrl:
    BASE = "https://www.cmfchile.cl"

    # Fondos de Inversión
    FI_FONDOS       = f"{BASE}/institucional/mercados/consulta.php"
    FI_DETAIL_BASE  = f"{BASE}/institucional/mercados/"
    FI_CUOTAS       = f"{BASE}/institucional/mercados/entidad.php"
    FI_CARTERA_BASE = f"{BASE}/institucional/inc/inf_financiera/ifrs_xml/"

    # Fondos Mutuos
    FM_IDENTIDAD    = f"{BASE}/institucional/estadisticas/fm_ident2.php"
    FM_CARTERAS     = f"{BASE}/institucional/estadisticas/ffm_download.php"
    FM_NEMOTECNICOS = f"{BASE}/institucional/seil/certificacion_cir1835_fmutuos.php"
    FI_NEMOTECNICOS = f"{BASE}/institucional/seil/certificacion_cir1835_finversion.php"
    FM_VER_ARCHIVO  = f"{BASE}/institucional/estadisticas/ver_archivo.php"
    FM_BONOS        = f"{BASE}/institucional/estadisticas/listado_tasa_fiscal.php"


class BolsaUrl:
    DIVIDENDOS = "https://www.bolsadesantiago.com/api/RV_ResumenMercado/getDividendos"


# Bolsa de Santiago session — set via .env or environment variables.
# Update BOLSA_COOKIES and BOLSA_CSRF when the session expires.
BOLSA_COOKIES: str = os.getenv("BOLSA_COOKIES", "")
BOLSA_CSRF: str = os.getenv("BOLSA_CSRF", "")
