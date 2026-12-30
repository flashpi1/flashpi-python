# Flashpi for Python

The official Python SDK for [Flashpi](https://flashpi.com.ec), the electronic invoicing API for
Ecuador's SRI.

[Español](https://github.com/flashpi1/flashpi-python/blob/main/README.md)

- The 54 operations of the API: the six document types, documents (XML, RIDE PDF, email), ZIP
  exports, issuers with establishments, emission points and .p12 certificates, webhooks and
  events.
- A sync client (`Flashpi`) and an async one (`AsyncFlashpi`, asyncio) with the same methods.
- Types (`TypedDict`) generated from the API's OpenAPI document, so your editor and type checker
  know every field.
- Safe retries: every issuing request carries an `Idempotency-Key`, so a retry never issues a
  document twice.
- Typed errors (RFC 9457) with their `code`, field errors and `request_id`.
- Automatic pagination with `for` and `async for`.
- Webhook signature verification (Standard Webhooks) for Django, Flask, FastAPI or any framework.
- Python 3.11 or later. One dependency: [httpx](https://www.python-httpx.org/).

## Install

```bash
pip install flashpi
```

Or `uv add flashpi`, `poetry add flashpi`.

## Getting started

Create an API key in the [console](https://flashpi.com.ec/app/) and keep it in the
`FLASHPI_API_KEY` environment variable. An `fp_test_` key issues in the SRI's test environment;
an `fp_live_` key issues real documents in production.

```python
from flashpi import Flashpi

# Reads FLASHPI_API_KEY; you can also pass it: Flashpi("fp_test_...")
flashpi = Flashpi()

invoice = flashpi.invoices.create(
    {
        "issuerId": "<the demo issuer id or yours>",
        "establishment": "001",
        "emissionPoint": "001",
        "customer": {
            "idType": "ruc",
            "id": "1760013210001",
            "name": "PRUEBAS SERVICIO DE RENTAS INTERNAS",
            "address": "Av. Amazonas y Villalengua, Quito",
        },
        "items": [
            {
                "code": "P-001",
                "description": "Test service",
                "quantity": "1",
                "unitPrice": "1.00",
                "taxes": [{"type": "vat", "rate": "15"}],
            }
        ],
        "payments": [{"method": "cash", "amount": "1.15"}],
        "options": {"waitForAuthorization": True},
    }
)

print(invoice["status"], invoice["accessKey"])
```

Requests and answers are dictionaries with the API's own keys, in camelCase
(`invoice["accessKey"]`), typed with the `TypedDict`s of `flashpi.types`
(`from flashpi.types import CreateInvoice, Document`). Amounts and quantities are **strings**
(`"1.15"`), never numbers, so no decimals are lost.

The last payment may leave out `amount`: Flashpi gives it what the other payments leave of the
total, so `"payments": [{"method": "cash"}]` pays the whole 1.15 here. With several payments none
can be zero (`zero_payment`). See the [rules](https://flashpi.com.ec/docs/en/documents/#totals).

With the **demo issuer** you can issue test documents without uploading a certificate: its id is
on the console's Overview (up to 50 documents a day). See
[Sandbox and demo issuer](https://flashpi.com.ec/docs/en/sandbox/).

A client keeps a pool of connections: create one and reuse it. Close it with `flashpi.close()`,
or use it in a `with` block.

## Async

`AsyncFlashpi` has the same resources and methods; await them.

```python
import asyncio

from flashpi import AsyncFlashpi


async def main() -> None:
    async with AsyncFlashpi() as flashpi:
        status = await flashpi.status.get()
        # "operational", and the production SRI: operational, degraded, outage or unknown
        print(status["status"], status["sri"]["production"]["status"])

        async for document in flashpi.documents.list({"status": "authorized"}):
            print(document["accessKey"])


asyncio.run(main())
```

It runs on asyncio. To cancel a call, cancel its task (for example with `asyncio.timeout()`).
Without `async with`, close the client with `await flashpi.aclose()`.

## Issuing documents

| Document                                    | Method                                      |
| ------------------------------------------- | ------------------------------------------- |
| Invoice (factura)                           | `flashpi.invoices.create(body)`             |
| Credit note (nota de crédito)               | `flashpi.credit_notes.create(body)`         |
| Debit note (nota de débito)                 | `flashpi.debit_notes.create(body)`          |
| Purchase settlement (liquidación de compra) | `flashpi.purchase_settlements.create(body)` |
| Waybill (guía de remisión)                  | `flashpi.waybills.create(body)`             |
| Withholding (comprobante de retención)      | `flashpi.withholdings.create(body)`         |

They all return the document. By default the answer comes right away with the status
`processing`, and the SRI's outcome arrives by webhook. With
`"options": {"waitForAuthorization": True}` the API waits for the SRI (15 s by default, up to
30 s with `waitTimeoutSeconds`) and returns `authorized`, `rejected` or `failed`; if the SRI takes
longer, it returns `processing` or `pending_sri` and the document carries on.

## Documents

```python
from pathlib import Path

document = flashpi.documents.get(invoice["id"])

xml = flashpi.documents.xml(invoice["id"])  # xml["kind"]: "authorized" once the SRI authorized it
pdf = flashpi.documents.pdf(invoice["id"])  # the RIDE, as bytes
Path(f"{invoice['accessKey']}.pdf").write_bytes(pdf)

flashpi.documents.send_email(invoice["id"])  # emails the RIDE and XML to the buyer again
```

## Exports

An export puts in one ZIP the authorized XML and the RIDE of each authorized document of an
issuer issued between two dates (Ecuador dates, both inclusive, up to one year), plus an
`index.csv` of every document of those dates, in any status. It is free: it uses no credits. It
exports the documents of your key's mode (test or live).

```python
export = flashpi.exports.create(
    {"issuerId": "<your issuer's id>", "issueDateFrom": "2026-11-01", "issueDateTo": "2026-11-30"}
)
print(export["status"])  # "queued"; then "processing", and "completed" or "failed" at the end
```

Flashpi builds it in the background. To know when it is done, listen to the `export.completed`
and `export.failed` webhooks (their `data` is the export), or read it with
`flashpi.exports.get(export["id"])`. An issuer has one export queued or being built per mode at
most (`ConflictError` `export_in_progress`), and
`flashpi.exports.list({"issuerId": ..., "status": "completed"})` lists the exports, newest
first.

Once it is `completed`, `download_link()` gives you the ZIP's link (`url`, `expiresAt` and
`filename`); the SDK does not download the file for you. Fetch it with a plain HTTP request,
**without** the `Authorization` header: the link carries its own signature and goes straight to
storage, which must never get your API key.

```python
from pathlib import Path

import httpx

link = flashpi.exports.download_link(export["id"])
with httpx.stream("GET", link["url"]) as response:  # no Authorization, no API key
    response.raise_for_status()
    with Path(link["filename"]).open("wb") as file:
        for chunk in response.iter_bytes():
            file.write(chunk)
```

The link works for 5 minutes (a download that started finishes): ask for a new one whenever you
need it, while the ZIP is kept, 7 days after it was built. Before the export is ready, or when it
failed, `download_link()` raises a `ConflictError` `export_not_ready`; once the ZIP was deleted,
an `APIError` 410 `export_expired`. More in
[Export documents](https://flashpi.com.ec/docs/en/exports/).

## Lists and pagination

A list call returns a page. A `for` loop walks every page, fetching them as you go:

```python
for document in flashpi.documents.list({"status": "authorized", "issueDateFrom": "2026-11-01"}):
    print(document["accessKey"])

page = flashpi.documents.list({"limit": 50})
print(len(page.data))  # the documents of this page
if page.has_next_page():
    page = page.next_page()
```

The filters use the API's names (`issueDateFrom`, `issuerId`). With `AsyncFlashpi`,
`async for` walks every page, and `await flashpi.documents.list()` returns the first page
(`await page.next_page()` the next one).

## Errors

Every API error is an `APIError` subclass chosen by its HTTP status. Branch on `code`, which is
stable and in English; `message` follows the requested language.

```python
from flashpi import APIError, UnprocessableEntityError

try:
    flashpi.invoices.create(body)
except UnprocessableEntityError as error:
    print(error.code)  # "validation_failed", "total_mismatch", ...
    for field in error.errors:
        print(field["field"], field["message"])
    raise
except APIError as error:
    print(error.status, error.code, error.request_id)  # share request_id with support
    raise
```

| Class                      | Status | Example `code`s                                                                                                                 |
| -------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------- |
| `BadRequestError`          | 400    | `malformed_json`, `invalid_idempotency_key`                                                                                     |
| `AuthenticationError`      | 401    | `authentication_required`, `invalid_api_key`                                                                                    |
| `APIError`                 | 402    | `insufficient_credits`                                                                                                          |
| `PermissionDeniedError`    | 403    | `key_read_only`, `key_scope_mismatch`, `ip_not_allowed`, `live_key_required`, `credits_frozen`                                  |
| `NotFoundError`            | 404    | `not_found`                                                                                                                     |
| `ConflictError`            | 409    | `sequential_already_used`, `certificate_required`, `ride_not_available`, `webhook_endpoint_limit_reached`, `export_in_progress` |
| `APIError`                 | 410    | `export_expired`                                                                                                                |
| `UnprocessableEntityError` | 422    | `validation_failed`, `total_mismatch`                                                                                           |
| `RateLimitError`           | 429    | `demo_issuer_quota_exceeded`, `account_email_limit_reached`                                                                     |
| `InternalServerError`      | 5xx    | `internal_error`                                                                                                                |
| `APIConnectionError`       | —      | no answer (network); `APITimeoutError` when it timed out                                                                        |

All of them derive from `FlashpiError`. Some errors carry extra members in `error.problem`, such
as `documentId`, `limit`, `resetsAt` or `rideStatus`. For Spanish messages:
`Flashpi(language="es")`.

When issuing, a `ConflictError` with `certificate_required`, `certificate_expired`,
`certificate_not_yet_valid`, `certificate_blocked` or `certificate_revoked` means the issuer has no
certificate that can sign in your key's mode (none accepted, or the reason of the newest one).
Nothing was created and no sequential was used, and the SDK does not retry it: upload a valid
certificate (or wait until Flashpi accepts the one it is verifying; a blocked one is checked again
every hour), then issue again.

A `validation_failed` lists in `error.errors` every field that breaks an SRI rule, all together;
each one's `message` gives the value that applies:

| `code`                             | Field                        | What to do                                                                                                       |
| ---------------------------------- | ---------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `final_consumer_limit_exceeded`    | `customer.idType`            | An invoice to a final consumer totals at most USD 50.00 (VAT included): identify the buyer.                      |
| `modified_document_not_authorized` | `modifiedDocument.number`    | The invoice is not authorized (the message gives its status): a credit note only modifies an authorized invoice. |
| `date_mismatch`                    | `modifiedDocument.issueDate` | Send the invoice's issue date, the one in the message.                                                           |
| `final_consumer_invoice`           | `modifiedDocument.number`    | Since 1 January 2026, an invoice to a final consumer cannot be corrected with a credit note.                     |
| `credit_exceeds_invoice`           | `modifiedDocument.number`    | The credit notes would exceed the invoice's total: credit at most what the message says.                         |

The last four apply to a credit note on an invoice Flashpi issued (the same issuer, mode and
number, in your account); an invoice issued in another system is not checked.

## Retries and idempotency

The SDK retries network errors, timeouts, and 408, 429 (when asked to wait 60 s or less) and
5xx answers up to 2 times, with growing waits. Every POST carries an `Idempotency-Key` that its
retries repeat, so the API never issues twice:

- When a retry finds that the first attempt did create the document, the SDK returns that
  document.
- When the first attempt is still running on the API (for example, the connection dropped while
  it waited for the SRI), the SDK waits for it with the same key, up to the call's time limit,
  without using up retries.

To use your own key (for example your order id), pass it to the call:

```python
flashpi.invoices.create(body, idempotency_key=f"order-{order.id}")
```

If issuing still fails, the error (a `FlashpiError`) carries the key it used in
`error.idempotency_key`. Trying again with `idempotency_key=error.idempotency_key` never issues a
second document: within 24 hours the API returns the first answer again; after that (or if the
API lost track of the first attempt), the call fails with a 422 `idempotency_key_reused` whose
`error.problem["documentId"]` is the existing document (read it with `flashpi.documents.get`).

```python
from flashpi import FlashpiError

try:
    flashpi.invoices.create(body)
except FlashpiError as error:
    if error.idempotency_key:
        save_for_retry(body, error.idempotency_key)  # your retry queue
    raise
```

An `AsyncFlashpi` call whose task is cancelled raises `asyncio.CancelledError`, which is not a
`FlashpiError` and has no key: if you cancel issuing calls, pass your own `idempotency_key`.

Daily limits (such as the demo issuer's quota) are not retried: they are raised as a
`RateLimitError` with `retry_after` in seconds.

A 402 `insufficient_credits` (the account has no credits left for a live document; test
documents stay free) and a 403 `credits_frozen` (the account's credits are on hold while Flashpi
reviews a payment; contact soporte@flashpi.com.ec) are not retried either.

## Webhooks

Verify every webhook with the body **exactly as received** (not parsed) and the endpoint's
`whsec_` secret. `unwrap_webhook` needs no API key (it is also `flashpi.webhooks.unwrap`). It
does no I/O, so it is called without `await` in async views too.

With Django:

```python
import os

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from flashpi import WebhookVerificationError, unwrap_webhook


@csrf_exempt
@require_POST
def flashpi_webhook(request: HttpRequest) -> HttpResponse:
    try:
        event = unwrap_webhook(request.body, request.headers, os.environ["FLASHPI_WEBHOOK_SECRET"])
    except WebhookVerificationError:
        return HttpResponse(status=400)

    if event["type"] == "webhook_endpoint.verification":
        # The endpoint's activation: answer the challenge.
        return JsonResponse({"challenge": event["data"]["challenge"]})
    if event["type"] == "invoice.authorized":
        print("Authorized", event["data"]["accessKey"])  # event["data"] is the document
    elif event["type"] == "invoice.rejected":
        print("Rejected", event["data"]["sriMessages"])
    return HttpResponse(status=204)
```

With Flask (its `request.headers` is not a `Mapping`, so pass `dict(request.headers)`):

```python
import os

from flask import Flask, request

from flashpi import WebhookVerificationError, unwrap_webhook

app = Flask(__name__)


@app.post("/webhooks/flashpi")
def flashpi_webhook():
    try:
        event = unwrap_webhook(
            request.get_data(), dict(request.headers), os.environ["FLASHPI_WEBHOOK_SECRET"]
        )
    except WebhookVerificationError:
        return "", 400

    if event["type"] == "webhook_endpoint.verification":
        return {"challenge": event["data"]["challenge"]}
    handle_event(event)  # your code, like the branches of the Django example
    return "", 204
```

With FastAPI:

```python
import os

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from flashpi import WebhookVerificationError, unwrap_webhook

app = FastAPI()


@app.post("/webhooks/flashpi")
async def flashpi_webhook(request: Request) -> Response:
    try:
        event = unwrap_webhook(
            await request.body(), request.headers, os.environ["FLASHPI_WEBHOOK_SECRET"]
        )
    except WebhookVerificationError:
        return Response(status_code=400)

    if event["type"] == "webhook_endpoint.verification":
        return JSONResponse({"challenge": event["data"]["challenge"]})
    handle_event(event)  # your code, like the branches of the Django example
    return Response(status_code=204)
```

Store `event["id"]` and skip repeats: an event can arrive more than once. During a secret
rotation Flashpi signs with both the new and the previous secret, so either works. If the
endpoint uses `thin` mode (no `data`), use `cast(ThinWebhookEvent, unwrap_webhook(...))` and
fetch the event with `flashpi.events.get(event["id"])`.

## Issuers and certificates

These operations need an account-wide key with read and write access.

An issuer starts from its electronic signature (.p12): Flashpi checks it, reads the RUC and asks
the SRI, and returns a `prefill` with what it found so you can build the issuer.

```python
import os
import time
from pathlib import Path

onboarding = flashpi.issuer_onboardings.create(
    {"file": Path("firma.p12").read_bytes(), "password": os.environ["P12_PASSWORD"]}
)
while onboarding["status"] == "verifying":
    time.sleep(2)
    onboarding = flashpi.issuer_onboardings.get(onboarding["id"])
if onboarding["status"] != "ready":
    rejection = onboarding["rejection"]
    raise RuntimeError(rejection["message"] if rejection else onboarding["status"])

prefill = onboarding["prefill"]
if onboarding["existingIssuer"]:
    # You already have that RUC: the certificate is added to that issuer (a renewal).
    completed = flashpi.issuer_onboardings.complete(onboarding["id"])
else:
    # A new RUC: you confirm the issuer's data, starting from the prefill.
    legal_name = prefill and prefill["legalName"]
    address = prefill and prefill["headOfficeAddress"]
    tax_profile = prefill and prefill["taxProfile"]
    rimpe_regime = tax_profile and tax_profile["rimpeRegime"]
    completed = flashpi.issuer_onboardings.complete(
        onboarding["id"],
        {
            "legalName": legal_name or "MY COMPANY S.A.",
            "headOfficeAddress": address or "Av. Amazonas N24-100, Quito",
            "taxProfile": {
                "keepsAccounting": bool(tax_profile and tax_profile["keepsAccounting"]),
                "rimpeRegime": None if rimpe_regime == "general" else rimpe_regime,
                # For a special taxpayer or a withholding agent, add their resolution numbers.
            },
            # When onboarding["rucNeedsConfirmation"] is True, send "ruc" too.
        },
    )

for establishment in flashpi.issuers.establishments.list(completed["issuer"]["id"]):
    print(establishment["code"])
```

The `file` can be the bytes of the .p12 or a file opened in binary mode (`open("firma.p12", "rb")`),
up to 1 MiB.

To **renew an issuer's signature** for test and live mode at once, run the same flow with the
new .p12: Flashpi recognizes the RUC (`existingIssuer`) and `complete()` with no data adds the
certificate. `flashpi.issuers.certificates.upload(issuer_id, {"file": ..., "password": ...})`,
instead, uploads a certificate for the mode of the key you use only (test or live).

To **ask the holder for the signature** (a worker, a customer) without the .p12 or its password
going through your servers, create a link for the issuer and share it:

```python
link = flashpi.issuers.certificate_upload_links.create(issuer_id)
print(link["url"])  # share it: only this response has it
```

That person uploads the signature on a Flashpi page, with no user, and accepts an authorization you
can read later in `link["authorization"]`. The link works 7 days and for one signature of that
issuer's RUC, in the mode of your key, and creating another one revokes it. Flashpi does not keep
`url`: it is `None` in `get()` and `list()`, and also when the response was lost and the SDK
retried. In that case, create another link. `certificate_upload_links.get()` tells you its status,
and `revoke()` revokes it. When the signature is accepted you receive `certificate.verified` or
`certificate.pending`.

Flashpi tells you before a **signature expires**: the `certificate.expiring` event comes 30 and 7
days before, and `certificate.expired` when it expires. `event["data"]["validUntil"]` is the date.
There is no notice when the issuer already has another signature that lasts longer.

To **delete a certificate** Flashpi should no longer keep (a signature you replaced or one you
uploaded by mistake), call `flashpi.issuers.certificates.delete(issuer_id, certificate_id)`.
Flashpi erases the .p12 and its password at once and returns the certificate with `status`
`deleted` and `deletedAt`; its public data stays, so the documents it signed stay explainable.
The issuer cannot sign until another certificate is accepted, and issuing raises a
`ConflictError` `certificate_required`: when replacing a signature, upload the new one first.
While documents are being signed with it, or while it is still `processing`, it raises a
`ConflictError` `certificate_in_use`: try again in a few minutes. More in
[Delete a certificate](https://flashpi.com.ec/docs/en/certificates/#delete-a-certificate).

## Options

```python
import os

from flashpi import Flashpi

flashpi = Flashpi(
    api_key=os.environ["FLASHPI_API_KEY"],  # defaults to the FLASHPI_API_KEY variable
    language="es",  # language of the messages: "en" (default) or "es"
    timeout=60,  # seconds per attempt (at least the SRI wait + 15 s with waitForAuthorization)
    max_retries=2,  # 0 turns retries off
)
```

Every method also takes the options of that request as keyword arguments: `idempotency_key`,
`timeout`, `max_retries`, `language`, `correlation_id` (your own id, which Flashpi logs) and
`extra_headers`.

```python
document = flashpi.documents.get(document_id, timeout=10, language="es", correlation_id="order-42")
```

To see the HTTP response and the request id, call the method through `with_response`:

```python
result = flashpi.documents.with_response.get(document_id)
print(result.data["status"], result.response.status_code, result.request_id)
```

To send the requests through your own `httpx.Client` (`httpx.AsyncClient` for `AsyncFlashpi`),
for a proxy or a test transport, pass it as `http_client`. You close it; the SDK never follows
redirects.

```python
import httpx

from flashpi import Flashpi

flashpi = Flashpi(http_client=httpx.Client(proxy="http://proxy.internal:3128"))
```

In tests, an `httpx.MockTransport` answers in place of the API.

## Servers only

Your API key is a secret: use the SDK on your servers, never in code that runs on your users'
devices. `repr(flashpi)` shows the environment and the URL, never the key.

## License

[MIT](https://github.com/flashpi1/flashpi-python/blob/main/LICENSE) © 2026 SIGNIADIGITAL S.A.
