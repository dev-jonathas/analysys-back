from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from azure.core import MatchConditions
from azure.core.pipeline.transport import RequestsTransport
from azure.data.tables import TableClient, UpdateMode

from config import settings

STATUS_AGUARDANDO = "AGUARDANDO_TRATAMENTO"
VALID_CLOSE_STATUSES = {"GOOD", "FRAUDE"}
MAX_BATCH_SIZE = 100


def _escape_odata(value: str) -> str:
    return value.replace("'", "''")


def _serialize_value(value: Any) -> Any:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _entity_to_dict(entity: Any) -> dict[str, Any]:
    return {k: _serialize_value(v) for k, v in dict(entity).items()}


def _normalize_time_digits(hora_raw: Any) -> str:
    digits = "".join(ch for ch in str(hora_raw or "") if ch.isdigit())
    return digits.ljust(6, "0")[:6]


def _format_date_br(data_iso: str) -> str:
    raw = str(data_iso or "").strip()
    if len(raw) >= 10 and raw[4] == "-" and raw[7] == "-":
        return f"{raw[8:10]}/{raw[5:7]}/{raw[0:4]}"
    return raw


def _format_time_hm(hora_raw: Any) -> str:
    digits = _normalize_time_digits(hora_raw)
    return f"{digits[0:2]}:{digits[2:4]}"


def _alert_sort_key(entity: dict[str, Any]) -> tuple[str, str]:
    data = str(entity.get("data_formatada") or "")
    hora = _normalize_time_digits(entity.get("hora_formatada"))
    return (data, hora)


def _parse_iso_utc(raw: Any) -> datetime | None:
    if isinstance(raw, datetime):
        return raw.astimezone(timezone.utc) if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


class AzureTablesService:
    def __init__(self, connection_string: str | None = None) -> None:
        conn = connection_string or settings.AZURE_TABLES_CONNECTION_STRING
        if not conn:
            raise ValueError(
                "Variável de ambiente 'AZURE_TABLES_CONNECTION_STRING' não configurada."
            )
        self._connection_string = conn
        self._transport = (
            RequestsTransport(connection_verify=False) if settings.MODO_LOCAL else None
        )

    def _get_table(self, table_name: str) -> TableClient:
        return TableClient.from_connection_string(
            conn_str=self._connection_string,
            table_name=table_name,
            transport=self._transport,
        )

    def listar_filas(self) -> list[dict[str, Any]]:
        alertas_table = self._get_table(settings.TABLE_ALERTAS_TRATADOS)
        clientes_table = self._get_table(settings.TABLE_DADOS_CLIENTE)

        pending_alerts = alertas_table.query_entities(
            query_filter=f"status_tratamento eq '{STATUS_AGUARDANDO}'"
        )

        groups: dict[str, list[dict[str, Any]]] = {}
        for entity in pending_alerts:
            alert = _entity_to_dict(entity)
            merchant_id = str(alert.get("PartitionKey") or "")
            if not merchant_id:
                continue
            groups.setdefault(merchant_id, []).append(alert)

        if not groups:
            return []

        merchant_info: dict[str, dict[str, Any]] = {}
        for entity in clientes_table.list_entities(
            select=[
                "PartitionKey",
                "nome_comercio_merchant_id",
                "score_fraude",
                "pre_classificacao",
            ]
        ):
            pk = str(entity.get("PartitionKey") or "")
            if not pk:
                continue
            info = merchant_info.setdefault(pk, {})
            if entity.get("nome_comercio_merchant_id") and "nome" not in info:
                info["nome"] = str(entity.get("nome_comercio_merchant_id"))
            if entity.get("score_fraude") is not None and "score_fraude" not in info:
                info["score_fraude"] = entity.get("score_fraude")
            if entity.get("pre_classificacao") is not None and "pre_classificacao" not in info:
                info["pre_classificacao"] = entity.get("pre_classificacao")

        result: list[tuple[tuple[str, str], dict[str, Any]]] = []
        for merchant_id, alerts in groups.items():
            latest = max(alerts, key=_alert_sort_key)
            data_iso = str(latest.get("data_formatada") or "")
            hora_raw = latest.get("hora_formatada")
            info = merchant_info.get(merchant_id, {})
            comercio = (
                info.get("nome")
                or str(latest.get("comercio_desc") or "")
            )
            score_fraude = info.get("score_fraude")
            if score_fraude is None:
                score_fraude = latest.get("score_fraude")
            pre_classificacao = info.get("pre_classificacao")
            if pre_classificacao is None:
                pre_classificacao = latest.get("pre_classificacao")

            dto = {
                "merchant_id": merchant_id,
                "comercio": comercio,
                "data_iso": data_iso,
                "data_formatada": _format_date_br(data_iso),
                "hora_formatada": _format_time_hm(hora_raw),
                "alertas_pendentes": len(alerts),
                "score_fraude": score_fraude,
                "pre_classificacao": pre_classificacao,
            }
            result.append((_alert_sort_key(latest), dto))

        result.sort(key=lambda item: (item[0], item[1]["merchant_id"]), reverse=True)
        return [item[1] for item in result]

    def listar_clientes(self, merchant_id: str) -> list[dict[str, Any]]:
        table = self._get_table(settings.TABLE_DADOS_CLIENTE)
        safe_id = _escape_odata(merchant_id)
        entities = table.query_entities(query_filter=f"PartitionKey eq '{safe_id}'")

        clientes: list[dict[str, Any]] = []
        for entity in entities:
            data = _entity_to_dict(entity)
            resumo_raw = data.get("resumo_contas_bib")
            if isinstance(resumo_raw, str):
                text = resumo_raw.strip()
                if text:
                    try:
                        parsed = json.loads(text)
                        data["resumo_contas_bib"] = parsed if isinstance(parsed, dict) else {}
                    except json.JSONDecodeError:
                        data["resumo_contas_bib"] = {}
                else:
                    data["resumo_contas_bib"] = {}
            elif resumo_raw is None:
                data["resumo_contas_bib"] = {}
            clientes.append(data)

        return clientes

    def listar_socios(self, documento_cliente: str) -> list[dict[str, Any]]:
        table = self._get_table(settings.TABLE_QUADRO_SOCIETARIO)
        safe_id = _escape_odata(documento_cliente)
        entities = table.query_entities(query_filter=f"PartitionKey eq '{safe_id}'")
        return [_entity_to_dict(entity) for entity in entities]

    def listar_alertas(self, merchant_id: str) -> list[dict[str, Any]]:
        table = self._get_table(settings.TABLE_ALERTAS_TRATADOS)
        safe_id = _escape_odata(merchant_id)
        entities = table.query_entities(query_filter=f"PartitionKey eq '{safe_id}'")
        alerts = [_entity_to_dict(entity) for entity in entities]
        alerts.sort(key=_alert_sort_key, reverse=True)
        return alerts

    def encerrar_alertas(
        self,
        merchant_id: str,
        row_keys: list[str],
        novo_status: str,
        observacoes: str,
    ) -> None:
        table = self._get_table(settings.TABLE_ALERTAS_TRATADOS)

        # Deduplicate while preserving order to avoid duplicate keys in the same transaction
        unique_keys = list(dict.fromkeys(row_keys))

        for start in range(0, len(unique_keys), MAX_BATCH_SIZE):
            chunk = unique_keys[start : start + MAX_BATCH_SIZE]
            operations = [
                (
                    "update",
                    {
                        "PartitionKey": merchant_id,
                        "RowKey": row_key,
                        "status_tratamento": novo_status,
                        "observacoes": observacoes,
                    },
                    {
                        "mode": UpdateMode.MERGE,
                        "match_condition": MatchConditions.Unconditionally,
                    },
                )
                for row_key in chunk
            ]
            table.submit_transaction(operations)

    def obter_ultima_ingestao(self) -> str | None:
        max_dt: datetime | None = None
        max_raw: str | None = None

        for table_name in (
            settings.TABLE_DADOS_CLIENTE,
            settings.TABLE_ALERTAS_TRATADOS,
        ):
            table = self._get_table(table_name)
            for entity in table.list_entities(select=["timestamp_ingestao_utc"]):
                raw = entity.get("timestamp_ingestao_utc")
                dt = _parse_iso_utc(raw)
                if dt is None:
                    continue
                if max_dt is None or dt > max_dt:
                    max_dt = dt
                    if isinstance(raw, str):
                        max_raw = raw.strip()
                    else:
                        max_raw = dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")

        return max_raw


_service: AzureTablesService | None = None


def get_tables_service() -> AzureTablesService:
    global _service
    if _service is None:
        _service = AzureTablesService()
    return _service
