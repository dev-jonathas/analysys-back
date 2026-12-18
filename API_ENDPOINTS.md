# Endpoints da API — Prevenção e Análise de Fraude

Base URL local: `http://localhost:7071/api`

## Resumo

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `GET` | `/api/filas` | Lista filas com alertas pendentes agrupados por estabelecimento |
| `GET` | `/api/clientes/{merchantId}` | Retorna dados cadastrais e estatísticos de um estabelecimento |
| `GET` | `/api/clientes/{documentoCliente}/socios` | Lista os sócios e impedimentos do cliente (`CPF/CNPJ`) |
| `GET` | `/api/clientes/{merchantId}/alertas` | Lista todos os alertas do estabelecimento (mais recentes primeiro) |
| `POST` | `/api/clientes/{merchantId}/alertas/encerrar` | Encerra um ou mais alertas como `GOOD` ou `FRAUDE` |
| `GET` | `/api/ingestao/ultima` | Retorna o maior `timestamp_ingestao_utc` registrado |

---

## 1. `GET /api/filas`

- **Espera:** nenhum parâmetro ou body.
- **Devolve (`200 OK`):** lista de estabelecimentos com alertas em `AGUARDANDO_TRATAMENTO`.

```json
[
  {
    "merchantId": "555555562",
    "comercio": "EletroTech Comércio Digital S.A.",
    "dataIso": "2026-12-14",
    "dataFormatada": "14/12/2026",
    "horaFormatada": "18:24",
    "alertasPendentes": 6
  }
]
```

---

## 2. `GET /api/clientes/{merchantId}`

- **Espera:** `merchantId` na URL (ex.: `/api/clientes/555555555`).
- **Devolve:**
  - `200 OK`: lista de objetos com os dados da tabela `DadosCliente` vinculados ao `merchantId` (normalmente 1 item; pode retornar múltiplos caso existam diferentes `RowKey`/`CPF_CNPJ` sob o mesmo `PartitionKey`, com `resumo_contas_bib` já desserializado como objeto JSON).
  - `404 Not Found`: `{ "error": "Cliente '...' não encontrado." }`

```json
[
  {
    "PartitionKey": "555555555",
    "RowKey": "84219034512",
    "MCC": 5499,
    "nome_comercio_merchant_id": "Casa de Carnes 3 Irmãos",
    "nome_cliente": "Juliana dos Santos Silva",
    "faturamento_medio_mes": 150123.12,
    "resumo_contas_bib": {
      "Mastercard - débito": 1123,
      "Visa - débito": 221
    }
  }
]
```
*(Retorna todas as colunas presentes em cada entidade `DadosCliente`.)*

---

## 3. `GET /api/clientes/{documentoCliente}/socios`

- **Espera:** `documentoCliente` (`CPF_CNPJ` do cliente, correspondente ao `RowKey` de `DadosCliente` e à `PartitionKey` de `QuadroSocietario`) na URL.
- **Devolve (`200 OK`):** lista de sócios da tabela `QuadroSocietario` (ou `[]` se não houver), onde `RowKey` é o CPF/CNPJ do sócio.

```json
[
  {
    "PartitionKey": "84219034512",
    "RowKey": "84219034512",
    "NOME_SOCIO": "Juliana dos Santos Silva",
    "PERCENTUAL_PARTICIPACAO": 100,
    "FLAG_ADMINISTRADOR": 1,
    "FLAG_SOCIO_PEP": 1,
    "FLAG_SOCIO_COM_IMPEDIMENTO": 1,
    "IMPEDIMENTOS_SOCIO": "Pagamento com atraso, CPF irregular",
    "QTDE_IMPEDIMENTOS_SOCIO": 2,
    "FLAG_EMPRESA_COM_IMPEDIMENTO": 1,
    "IMPEDIMENTOS_EMPRESA": "Pagamento com atraso",
    "QTDE_IMPEDIMENTOS_EMPRESA": 1,
    "IND_PESSOA_FISCAL": "F"
  }
]
```

---

## 4. `GET /api/clientes/{merchantId}/alertas`

- **Espera:** `merchantId` na URL.
- **Devolve (`200 OK`):** lista de alertas da tabela `AlertasTratados` ordenados do mais recente para o mais antigo (ou `[]` se não houver).

```json
[
  {
    "PartitionKey": "555555555",
    "RowKey": "9001001",
    "documento_cliente": "84219034512",
    "valor_transac": 1291.23,
    "bandeira_cartao": "ELO DÉBITO",
    "transac_aprovada": false,
    "data_formatada": "2026-12-14",
    "hora_formatada": "181151",
    "status_tratamento": "AGUARDANDO_TRATAMENTO",
    "observacoes": "",
    "comercio_desc": "Casa de Carnes 3 Irmãos"
  }
]
```
*(Retorna todas as colunas presentes na entidade `AlertasTratados`.)*

---

## 5. `POST /api/clientes/{merchantId}/alertas/encerrar`

- **Espera:** `merchantId` na URL + body JSON (`Content-Type: application/json`):
  - `rowKeys`: lista obrigatória com ao menos 1 `RowKey` (strings não vazias).
  - `novoStatus`: `"GOOD"` ou `"FRAUDE"`.
  - `observacoes`: texto obrigatório (não pode ser vazio).

```json
{
  "rowKeys": ["9001001", "9001002"],
  "novoStatus": "GOOD",
  "observacoes": "Contato confirmado com o titular."
}
```

- **Devolve:**
  - `204 No Content`: alertas atualizados com sucesso.
  - `400 Bad Request`: `{ "error": "Motivo do erro de validação ou transação." }`

---

## 6. `GET /api/ingestao/ultima`

- **Espera:** nenhum parâmetro ou body.
- **Devolve (`200 OK`):** maior `timestamp_ingestao_utc` encontrado (ou `null` se não houver registros).

```json
{
  "ultimaIngestaoUtc": "2026-12-14T18:35:00.000Z"
}
```
