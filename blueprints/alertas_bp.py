from __future__ import annotations

import logging

import azure.functions as func
from azure.core.exceptions import AzureError
from azure.data.tables import TableTransactionError

from services.tables_service import VALID_CLOSE_STATUSES, get_tables_service
from shared.http_responses import error_response, json_response

bp = func.Blueprint()


@bp.route(route="clientes/{merchantId}/alertas", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def get_alertas(req: func.HttpRequest) -> func.HttpResponse:
    merchant_id = (req.route_params.get("merchantId") or "").strip()
    if not merchant_id:
        return error_response("Parâmetro merchantId é obrigatório.", status_code=400)

    try:
        alertas = get_tables_service().listar_alertas(merchant_id)
        return json_response(alertas, status_code=200)
    except AzureError as exc:
        logging.exception("Erro ao consultar alertas do cliente %s.", merchant_id)
        return error_response(f"Erro ao consultar alertas: {exc}", status_code=500)


@bp.route(route="clientes/{merchantId}/alertas/encerrar", methods=["POST"], auth_level=func.AuthLevel.ANONYMOUS)
def post_encerrar_alertas(req: func.HttpRequest) -> func.HttpResponse:
    merchant_id = (req.route_params.get("merchantId") or "").strip()
    if not merchant_id:
        return error_response("Parâmetro merchantId é obrigatório.", status_code=400)

    try:
        body = req.get_json()
    except ValueError:
        return error_response("Corpo da requisição deve ser um JSON válido.", status_code=400)

    if not isinstance(body, dict):
        return error_response("Corpo da requisição deve ser um objeto JSON.", status_code=400)

    row_keys_raw = body.get("row_keys")
    if not isinstance(row_keys_raw, list) or len(row_keys_raw) == 0:
        return error_response(
            "Campo 'row_keys' é obrigatório e deve conter ao menos 1 item.",
            status_code=400,
        )

    row_keys: list[str] = []
    for item in row_keys_raw:
        if not isinstance(item, str) or not item.strip():
            return error_response(
                "Todos os itens de 'row_keys' devem ser strings não vazias.",
                status_code=400,
            )
        row_keys.append(item.strip())

    novo_status = body.get("novo_status")
    if not isinstance(novo_status, str) or novo_status not in VALID_CLOSE_STATUSES:
        return error_response(
            "Campo 'novo_status' deve ser 'GOOD' ou 'FRAUDE'.",
            status_code=400,
        )

    observacoes_raw = body.get("observacoes")
    if not isinstance(observacoes_raw, str) or not observacoes_raw.strip():
        return error_response(
            "Campo 'observacoes' é obrigatório e não pode ser vazio.",
            status_code=400,
        )
    observacoes = observacoes_raw.strip()

    try:
        get_tables_service().encerrar_alertas(
            merchant_id=merchant_id,
            row_keys=row_keys,
            novo_status=novo_status,
            observacoes=observacoes,
        )
        return func.HttpResponse(status_code=204)
    except TableTransactionError as exc:
        logging.warning(
            "Falha na transação ao encerrar alertas de %s: %s", merchant_id, exc
        )
        return error_response(
            f"Falha ao atualizar alertas na transação: {exc.message}",
            status_code=400,
        )
    except AzureError as exc:
        logging.exception("Erro ao encerrar alertas do cliente %s.", merchant_id)
        return error_response(f"Erro ao encerrar alertas: {exc}", status_code=500)
