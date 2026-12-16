from __future__ import annotations

import logging

import azure.functions as func
from azure.core.exceptions import AzureError

from services.tables_service import get_tables_service
from shared.http_responses import error_response, json_response

bp = func.Blueprint()


@bp.route(route="filas", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def get_filas(req: func.HttpRequest) -> func.HttpResponse:
    try:
        filas = get_tables_service().listar_filas()
        return json_response(filas, status_code=200)
    except AzureError as exc:
        logging.exception("Erro ao consultar filas no Azure Data Tables.")
        return error_response(f"Erro ao consultar filas: {exc}", status_code=500)
