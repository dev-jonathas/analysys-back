from __future__ import annotations

import os
from dataclasses import dataclass


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "sim", "on"}


@dataclass(frozen=True)
class Settings:
    # Padrão False (seguro para produção no Azure); localmente é ativado via local.settings.json (MODO_LOCAL=true)
    MODO_LOCAL: bool = _parse_bool(os.environ.get("MODO_LOCAL"), default=False)

    # Connection string do Azure Data Tables (definida em local.settings.json ou App Settings do Azure)
    AZURE_TABLES_CONNECTION_STRING: str = os.environ.get("AZURE_TABLES_CONNECTION_STRING", "")

    # Nomes das tabelas no Azure Data Tables
    TABLE_DADOS_CLIENTE: str = os.environ.get("TABLE_DADOS_CLIENTE", "DadosCliente")
    TABLE_QUADRO_SOCIETARIO: str = os.environ.get("TABLE_QUADRO_SOCIETARIO", "QuadroSocietario")
    TABLE_ALERTAS_TRATADOS: str = os.environ.get("TABLE_ALERTAS_TRATADOS", "AlertasTratados")


settings = Settings()
