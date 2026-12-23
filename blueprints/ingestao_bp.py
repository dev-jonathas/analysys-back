from __future__ import annotations

import logging

import azure.functions as func
from azure.core.exceptions import AzureError

from services.tables_service import get_tables_service
from shared.http_responses import error_response, json_response

bp = func.Blueprint()


@bp.route(route="ingestao/ultima", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def get_ultima_ingestao(req: func.HttpRequest) -> func.HttpResponse:
    try:
        ultima = get_tables_service().obter_ultima_ingestao()
        return json_response({"ultima_ingestao_utc": ultima}, status_code=200)
    except AzureError as exc:
        logging.exception("Erro ao consultar última ingestão.")
        return error_response(
            f"Erro ao consultar última ingestão: {exc}", status_code=500
        )
