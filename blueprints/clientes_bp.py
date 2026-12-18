from __future__ import annotations

import logging

import azure.functions as func
from azure.core.exceptions import AzureError

from services.tables_service import get_tables_service
from shared.http_responses import error_response, json_response

bp = func.Blueprint()


@bp.route(route="clientes/{merchantId}", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def get_cliente(req: func.HttpRequest) -> func.HttpResponse:
    merchant_id = (req.route_params.get("merchantId") or "").strip()
    if not merchant_id:
        return error_response("Parâmetro merchantId é obrigatório.", status_code=400)

    try:
        clientes = get_tables_service().listar_clientes(merchant_id)
        if not clientes:
            return error_response(
                f"Cliente '{merchant_id}' não encontrado.", status_code=404
            )
        return json_response(clientes, status_code=200)
    except AzureError as exc:
        logging.exception("Erro ao consultar cliente %s.", merchant_id)
        return error_response(f"Erro ao consultar cliente: {exc}", status_code=500)


@bp.route(route="clientes/{merchantId}/socios", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def get_socios(req: func.HttpRequest) -> func.HttpResponse:
    merchant_id = (req.route_params.get("merchantId") or "").strip()
    if not merchant_id:
        return error_response("Parâmetro merchantId é obrigatório.", status_code=400)

    try:
        socios = get_tables_service().listar_socios(merchant_id)
        return json_response(socios, status_code=200)
    except AzureError as exc:
        logging.exception("Erro ao consultar sócios do cliente %s.", merchant_id)
        return error_response(f"Erro ao consultar sócios: {exc}", status_code=500)
