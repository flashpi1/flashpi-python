"""Every resource method sends its operation (Node: test/resources.test.ts)."""

import gc
import io
import os
import warnings
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from email.parser import BytesParser
from email.policy import HTTP
from pathlib import Path
from typing import Any

import httpx
import pytest

from flashpi import (
    APIError,
    APIResponse,
    APITimeoutError,
    ConflictError,
    FlashpiError,
    InternalServerError,
    PermissionDeniedError,
    RateLimitError,
    UnprocessableEntityError,
)
from flashpi.types import CreateInvoice, CreateWithholding
from tests.conftest import MakeApi
from tests.support import (
    ID,
    OTHER_ID,
    Clock,
    document_body,
    json_response,
    page,
    problem,
    secret_in_frames,
    sent_json,
    timeout_after,
)

pytestmark = pytest.mark.anyio

ISSUER = "iss_1"
ESTABLISHMENT = "est_1"
POINT = "pt_1"
CERTIFICATE = "cert_1"
UPLOAD_LINK = "lnk_1"
ONBOARDING = "onb_1"
DOCUMENT = "doc_1"
ENDPOINT = "whe_1"
DELIVERY = "del_1"
EVENT = "evt_1"
EXPORT = "exp_1"

NO_BODY: Any = object()


def no_content() -> httpx.Response:
    return httpx.Response(204)


def empty_page() -> httpx.Response:
    return page([])


def empty_object() -> httpx.Response:
    return json_response({})


@dataclass(frozen=True)
class Case:
    """A resource method, what it is called with and the request it must send."""

    name: str
    args: tuple[Any, ...]
    method: str
    path: str
    body: Any = NO_BODY
    query: Mapping[str, str] = field(default_factory=dict[str, str])
    reply: Callable[[], httpx.Response] = empty_object
    label: str = ""


CASES = [
    Case("status.get", (), "GET", "/v1/status"),
    Case(
        "events.list",
        ({"documentId": DOCUMENT},),
        "GET",
        "/v1/events",
        query={"documentId": DOCUMENT},
        reply=empty_page,
    ),
    Case("events.get", (EVENT,), "GET", f"/v1/events/{EVENT}"),
    Case(
        "exports.create",
        ({"issuerId": ISSUER, "issueDateFrom": "2026-11-01", "issueDateTo": "2026-11-30"},),
        "POST",
        "/v1/exports",
        body={"issuerId": ISSUER, "issueDateFrom": "2026-11-01", "issueDateTo": "2026-11-30"},
    ),
    Case(
        "exports.list",
        ({"issuerId": ISSUER, "status": "completed"},),
        "GET",
        "/v1/exports",
        query={"issuerId": ISSUER, "status": "completed"},
        reply=empty_page,
    ),
    Case("exports.get", (EXPORT,), "GET", f"/v1/exports/{EXPORT}"),
    Case("exports.download_link", (EXPORT,), "GET", f"/v1/exports/{EXPORT}/download"),
    Case("invoices.create", ({"a": 1},), "POST", "/v1/invoices", body={"a": 1}),
    Case("credit_notes.create", ({"a": 1},), "POST", "/v1/credit-notes", body={"a": 1}),
    Case("debit_notes.create", ({"a": 1},), "POST", "/v1/debit-notes", body={"a": 1}),
    Case(
        "purchase_settlements.create",
        ({"a": 1},),
        "POST",
        "/v1/purchase-settlements",
        body={"a": 1},
    ),
    Case("waybills.create", ({"a": 1},), "POST", "/v1/waybills", body={"a": 1}),
    Case("withholdings.create", ({"a": 1},), "POST", "/v1/withholdings", body={"a": 1}),
    Case("documents.list", (), "GET", "/v1/documents", reply=empty_page),
    Case("documents.get", (DOCUMENT,), "GET", f"/v1/documents/{DOCUMENT}"),
    Case("documents.send_email", (DOCUMENT,), "POST", f"/v1/documents/{DOCUMENT}/email", body={}),
    Case("issuers.create", ({"ruc": "1"},), "POST", "/v1/issuers", body={"ruc": "1"}),
    Case("issuers.list", (), "GET", "/v1/issuers", reply=empty_page),
    Case("issuers.get", (ISSUER,), "GET", f"/v1/issuers/{ISSUER}"),
    Case(
        "issuers.update",
        (ISSUER, {"tradeName": "X"}),
        "PATCH",
        f"/v1/issuers/{ISSUER}",
        body={"tradeName": "X"},
    ),
    Case("issuers.delete", (ISSUER,), "DELETE", f"/v1/issuers/{ISSUER}", reply=no_content),
    Case(
        "issuers.establishments.create",
        (ISSUER, {"code": "002"}),
        "POST",
        f"/v1/issuers/{ISSUER}/establishments",
        body={"code": "002"},
    ),
    Case(
        "issuers.establishments.list",
        (ISSUER,),
        "GET",
        f"/v1/issuers/{ISSUER}/establishments",
        reply=empty_page,
    ),
    Case(
        "issuers.establishments.get",
        (ISSUER, ESTABLISHMENT),
        "GET",
        f"/v1/issuers/{ISSUER}/establishments/{ESTABLISHMENT}",
    ),
    Case(
        "issuers.establishments.update",
        (ISSUER, ESTABLISHMENT, {"address": "Quito"}),
        "PATCH",
        f"/v1/issuers/{ISSUER}/establishments/{ESTABLISHMENT}",
        body={"address": "Quito"},
    ),
    Case(
        "issuers.establishments.delete",
        (ISSUER, ESTABLISHMENT),
        "DELETE",
        f"/v1/issuers/{ISSUER}/establishments/{ESTABLISHMENT}",
        reply=no_content,
    ),
    Case(
        "issuers.establishments.emission_points.create",
        (ISSUER, ESTABLISHMENT, {"code": "002"}),
        "POST",
        f"/v1/issuers/{ISSUER}/establishments/{ESTABLISHMENT}/emission-points",
        body={"code": "002"},
    ),
    Case(
        "issuers.establishments.emission_points.list",
        (ISSUER, ESTABLISHMENT),
        "GET",
        f"/v1/issuers/{ISSUER}/establishments/{ESTABLISHMENT}/emission-points",
        reply=empty_page,
    ),
    Case(
        "issuers.establishments.emission_points.get",
        (ISSUER, ESTABLISHMENT, POINT),
        "GET",
        f"/v1/issuers/{ISSUER}/establishments/{ESTABLISHMENT}/emission-points/{POINT}",
    ),
    Case(
        "issuers.establishments.emission_points.delete",
        (ISSUER, ESTABLISHMENT, POINT),
        "DELETE",
        f"/v1/issuers/{ISSUER}/establishments/{ESTABLISHMENT}/emission-points/{POINT}",
        reply=no_content,
    ),
    Case(
        "issuers.certificates.list",
        (ISSUER,),
        "GET",
        f"/v1/issuers/{ISSUER}/certificates",
        reply=empty_page,
    ),
    Case(
        "issuers.certificates.get",
        (ISSUER, CERTIFICATE),
        "GET",
        f"/v1/issuers/{ISSUER}/certificates/{CERTIFICATE}",
    ),
    Case(
        "issuers.certificates.delete",
        (ISSUER, CERTIFICATE),
        "DELETE",
        f"/v1/issuers/{ISSUER}/certificates/{CERTIFICATE}",
    ),
    Case(
        "issuers.certificate_upload_links.create",
        (ISSUER,),
        "POST",
        f"/v1/issuers/{ISSUER}/certificate-upload-links",
    ),
    Case(
        "issuers.certificate_upload_links.list",
        (ISSUER,),
        "GET",
        f"/v1/issuers/{ISSUER}/certificate-upload-links",
        reply=empty_page,
    ),
    Case(
        "issuers.certificate_upload_links.get",
        (ISSUER, UPLOAD_LINK),
        "GET",
        f"/v1/issuers/{ISSUER}/certificate-upload-links/{UPLOAD_LINK}",
    ),
    Case(
        "issuers.certificate_upload_links.revoke",
        (ISSUER, UPLOAD_LINK),
        "DELETE",
        f"/v1/issuers/{ISSUER}/certificate-upload-links/{UPLOAD_LINK}",
    ),
    Case("issuer_onboardings.get", (ONBOARDING,), "GET", f"/v1/issuer-onboardings/{ONBOARDING}"),
    Case(
        "issuer_onboardings.complete",
        (ONBOARDING,),
        "POST",
        f"/v1/issuer-onboardings/{ONBOARDING}/complete",
        body={},
        label="issuer_onboardings.complete (empty body by default)",
    ),
    Case(
        "issuer_onboardings.complete",
        (ONBOARDING, {"ruc": "1790012345001"}),
        "POST",
        f"/v1/issuer-onboardings/{ONBOARDING}/complete",
        body={"ruc": "1790012345001"},
    ),
    Case(
        "webhook_endpoints.create",
        ({"url": "https://x"},),
        "POST",
        "/v1/webhook-endpoints",
        body={"url": "https://x"},
    ),
    Case("webhook_endpoints.list", (), "GET", "/v1/webhook-endpoints", reply=empty_page),
    Case("webhook_endpoints.get", (ENDPOINT,), "GET", f"/v1/webhook-endpoints/{ENDPOINT}"),
    Case(
        "webhook_endpoints.update",
        (ENDPOINT, {"disabled": True}),
        "PATCH",
        f"/v1/webhook-endpoints/{ENDPOINT}",
        body={"disabled": True},
    ),
    Case(
        "webhook_endpoints.delete",
        (ENDPOINT,),
        "DELETE",
        f"/v1/webhook-endpoints/{ENDPOINT}",
        reply=no_content,
    ),
    Case(
        "webhook_endpoints.get_secret",
        (ENDPOINT,),
        "GET",
        f"/v1/webhook-endpoints/{ENDPOINT}/secret",
    ),
    Case(
        "webhook_endpoints.rotate_secret",
        (ENDPOINT, {"previousSecretExpiresInHours": 0}),
        "POST",
        f"/v1/webhook-endpoints/{ENDPOINT}/rotate-secret",
        body={"previousSecretExpiresInHours": 0},
    ),
    Case(
        "webhook_endpoints.rotate_secret",
        (ENDPOINT,),
        "POST",
        f"/v1/webhook-endpoints/{ENDPOINT}/rotate-secret",
        label="webhook_endpoints.rotate_secret (no body)",
    ),
    Case(
        "webhook_endpoints.verify",
        (ENDPOINT,),
        "POST",
        f"/v1/webhook-endpoints/{ENDPOINT}/verify",
    ),
    Case(
        "webhook_endpoints.deliveries.list",
        (ENDPOINT, {"status": "failed"}),
        "GET",
        f"/v1/webhook-endpoints/{ENDPOINT}/deliveries",
        query={"status": "failed"},
        reply=empty_page,
    ),
    Case(
        "webhook_endpoints.deliveries.get",
        (ENDPOINT, DELIVERY),
        "GET",
        f"/v1/webhook-endpoints/{ENDPOINT}/deliveries/{DELIVERY}",
    ),
    Case(
        "webhook_endpoints.deliveries.replay",
        (ENDPOINT, DELIVERY),
        "POST",
        f"/v1/webhook-endpoints/{ENDPOINT}/deliveries/{DELIVERY}/replay",
    ),
]


def test_covers_the_54_operations_of_the_api() -> None:
    # issuers.certificates.upload, issuer_onboardings.create, documents.xml and documents.pdf
    # have their own tests below; test_operations.py checks every one against the contract.
    operations = {(case.method, case.path) for case in CASES}
    assert len(operations) + 4 == 54


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.label or case.name)
async def test_sends_its_operation(make: MakeApi, case: Case) -> None:
    api = make(case.reply())
    await api.op(case.name, *case.args)
    assert len(api.sent) == 1
    request = api.sent[0]
    assert request.method == case.method
    assert request.url.path == case.path
    assert dict(request.url.params) == case.query
    if case.body is NO_BODY:
        assert request.content == b""
        assert "content-type" not in request.headers
    else:
        assert sent_json(request) == case.body
        assert request.headers["content-type"] == "application/json"
    assert ("idempotency-key" in request.headers) == (case.method == "POST")


async def test_returns_the_api_status_with_the_sri_of_each_environment(make: MakeApi) -> None:
    test = {
        "status": "operational",
        "since": "2026-11-27T19:02:11.000Z",
        "checkedAt": "2026-11-27T19:30:05.000Z",
        "latencyMs": 140,
    }
    production = {"status": "unknown", "since": None, "checkedAt": None, "latencyMs": None}
    api = make(
        json_response({"status": "operational", "sri": {"test": test, "production": production}})
    )
    status = await api.op("status.get")
    assert status["sri"] == {"test": test, "production": production}
    assert (status["sri"]["test"]["latencyMs"], status["sri"]["production"]["status"]) == (
        140,
        "unknown",
    )
    assert api.sent[0].url.path == "/v1/status"


async def test_walks_every_event_across_pages_with_the_same_filters(make: MakeApi) -> None:
    api = make(page([{"id": "evt_1"}], "c1"), page([{"id": "evt_2"}]))
    first = await api.op("events.list", {"documentId": DOCUMENT, "limit": 1})
    assert [event["id"] for event in await api.iterate(first)] == ["evt_1", "evt_2"]
    assert [dict(request.url.params) for request in api.sent] == [
        {"documentId": DOCUMENT, "limit": "1"},
        {"documentId": DOCUMENT, "limit": "1", "cursor": "c1"},
    ]


@pytest.mark.parametrize(("name", "args"), [("status.get", ()), ("events.get", (EVENT,))])
async def test_returns_the_response_with_with_response(
    make: MakeApi, name: str, args: tuple[str, ...]
) -> None:
    api = make(json_response({"id": EVENT}, 200, {"x-request-id": "req_event"}))
    result = await api.op_with_response(name, *args)
    assert isinstance(result, APIResponse)
    assert result.data == {"id": EVENT}
    assert result.request_id == "req_event"
    assert result.response.status_code == 200


DOCUMENT_TYPES = [
    ("invoices", "/v1/invoices"),
    ("credit_notes", "/v1/credit-notes"),
    ("debit_notes", "/v1/debit-notes"),
    ("purchase_settlements", "/v1/purchase-settlements"),
    ("waybills", "/v1/waybills"),
    ("withholdings", "/v1/withholdings"),
]


def read_timeout(request: httpx.Request) -> float:
    """The per-attempt timeout the SDK gave httpx for a request."""
    return request.extensions["timeout"]["read"]


class TestIssuingDocuments:
    async def test_returns_the_document_of_a_200_and_of_a_202(self, make: MakeApi) -> None:
        api = make(
            json_response(document_body(DOCUMENT, "authorized")),
            json_response(document_body(DOCUMENT), 202),
        )
        assert (await api.op("invoices.create", {}))["status"] == "authorized"
        assert (await api.op("invoices.create", {}))["status"] == "processing"

    @pytest.mark.parametrize(("resource", "path"), DOCUMENT_TYPES)
    async def test_waits_for_the_sri_longer_than_the_client_timeout_in_sync_mode(
        self, make: MakeApi, resource: str, path: str
    ) -> None:
        api = make(json_response(document_body(DOCUMENT, "authorized")), timeout=5, max_retries=0)
        body = {"options": {"waitForAuthorization": True, "waitTimeoutSeconds": 10}}
        assert (await api.op(f"{resource}.create", body))["status"] == "authorized"
        assert api.sent[0].url.path == path
        assert read_timeout(api.sent[0]) == 25

    @pytest.mark.parametrize(
        ("options", "timeout"),
        [
            ({"waitForAuthorization": True}, 30),
            ({"waitForAuthorization": True, "waitTimeoutSeconds": 1.5}, 16.5),
            ({"waitForAuthorization": True, "waitTimeoutSeconds": None}, 30),
            ({"waitForAuthorization": True, "waitTimeoutSeconds": "20"}, 30),
            ({"waitForAuthorization": True, "waitTimeoutSeconds": True}, 30),
            ({"waitForAuthorization": False, "waitTimeoutSeconds": 30}, 5),
            ({"waitForAuthorization": "yes"}, 5),
            ({}, 5),
            (None, 5),
            ("sync", 5),
        ],
    )
    async def test_raises_the_timeout_only_for_a_sync_wait(
        self, make: MakeApi, options: object, timeout: float
    ) -> None:
        api = make(json_response(document_body(), 202), timeout=5)
        await api.op("invoices.create", {"options": options})
        assert read_timeout(api.sent[0]) == timeout

    async def test_keeps_a_longer_client_or_request_timeout(self, make: MakeApi) -> None:
        api = make(json_response({}), json_response({}), timeout=90)
        body = {"options": {"waitForAuthorization": True}}
        await api.op("invoices.create", body)
        await api.op("invoices.create", body, timeout=45)
        assert [read_timeout(request) for request in api.sent] == [90, 45]

    async def test_keeps_the_client_timeout_when_not_waiting(
        self, make: MakeApi, clock: Clock
    ) -> None:
        api = make(timeout_after(clock, 5), timeout=5, max_retries=0)
        with pytest.raises(APITimeoutError, match="timed out after 5 seconds"):
            await api.op("invoices.create", {"options": {"waitTimeoutSeconds": 30}})
        assert read_timeout(api.sent[0]) == 5

    async def test_sends_a_last_payment_without_amount_for_flashpi_to_fill(
        self, make: MakeApi
    ) -> None:
        api = make(json_response(document_body(), 202))
        body: CreateInvoice = {
            "issuerId": ISSUER,
            "establishment": "001",
            "emissionPoint": "001",
            "customer": {"idType": "final_consumer"},
            "items": [
                {
                    "code": "P-001",
                    "description": "Test service",
                    "quantity": "1",
                    "unitPrice": "10.00",
                    "taxes": [{"type": "vat", "rate": "15"}],
                }
            ],
            "payments": [{"method": "credit_card", "amount": "10.00"}, {"method": "cash"}],
        }
        await api.op("invoices.create", body)
        payments = sent_json(api.sent[0])["payments"]
        assert payments == [{"method": "credit_card", "amount": "10.00"}, {"method": "cash"}]
        assert "amount" not in payments[1]

    async def test_sends_an_income_tax_withholding_without_its_rate(self, make: MakeApi) -> None:
        api = make(json_response(document_body(), 202))
        body: CreateWithholding = {
            "issuerId": ISSUER,
            "establishment": "001",
            "emissionPoint": "001",
            "subject": {
                "idType": "ruc",
                "id": "0990000000001",
                "name": "Distribuidora del Pacífico S.A.",
                "relatedParty": False,
            },
            "supportingDocuments": [
                {
                    "taxSupportCode": "01",
                    "documentTypeCode": "01",
                    "number": "001-002-000004567",
                    "issueDate": "2026-10-10",
                    "subtotal": "1000.00",
                    "total": "1150.00",
                    "taxes": [{"type": "vat", "rate": "15", "taxableBase": "1000.00"}],
                    "withholdings": [
                        {"tax": "income_tax", "code": "312", "taxableBase": "1000.00"}
                    ],
                    "payments": [{"method": "other_financial_system", "amount": "1150.00"}],
                }
            ],
        }
        await api.op("withholdings.create", body)
        withholding = sent_json(api.sent[0])["supportingDocuments"][0]["withholdings"][0]
        assert withholding == {"tax": "income_tax", "code": "312", "taxableBase": "1000.00"}

    async def test_lists_the_sri_rule_codes_of_a_credit_note_together(self, make: MakeApi) -> None:
        errors = [
            {"field": "modifiedDocument.number", "code": "modified_document_not_authorized"},
            {"field": "modifiedDocument.issueDate", "code": "date_mismatch"},
            {"field": "modifiedDocument.number", "code": "final_consumer_invoice"},
            {"field": "modifiedDocument.number", "code": "credit_exceeds_invoice"},
        ]
        errors = [{**error, "message": "Rule"} for error in errors]
        api = make(problem(422, "validation_failed", {"errors": errors}))
        with pytest.raises(UnprocessableEntityError) as caught:
            await api.op("credit_notes.create", {})
        assert caught.value.code == "validation_failed"
        assert caught.value.errors == errors
        assert len(api.sent) == 1

    async def test_sends_a_body_that_is_not_a_dict_as_it_is(self, make: MakeApi) -> None:
        api = make(json_response({}, 202))
        await api.op("invoices.create", [1, 2])
        assert sent_json(api.sent[0]) == [1, 2]

    @pytest.mark.parametrize(("resource", "path"), DOCUMENT_TYPES)
    async def test_returns_the_document_an_earlier_attempt_created(
        self, make: MakeApi, resource: str, path: str
    ) -> None:
        api = make(
            httpx.ConnectError("reset"),
            problem(422, "idempotency_key_reused", {"documentId": OTHER_ID}),
            json_response(document_body(OTHER_ID, "authorized")),
        )
        assert (await api.op(f"{resource}.create", {}))["id"] == OTHER_ID
        assert [f"{request.method} {request.url.path}" for request in api.sent] == [
            f"POST {path}",
            f"POST {path}",
            f"GET /v1/documents/{OTHER_ID}",
        ]
        assert api.sent[0].headers["idempotency-key"] == api.sent[1].headers["idempotency-key"]

    @pytest.mark.parametrize(("resource", "path"), DOCUMENT_TYPES)
    async def test_returns_the_response_with_with_response(
        self, make: MakeApi, resource: str, path: str
    ) -> None:
        api = make(json_response(document_body(), 202, {"x-request-id": "req_issue"}))
        result = await api.op_with_response(f"{resource}.create", {})
        assert result.data["id"] == ID
        assert result.response.status_code == 202
        assert result.request_id == "req_issue"
        assert api.sent[0].url.path == path


class TestDocuments:
    async def test_returns_the_xml_and_which_stage_it_is(self, make: MakeApi) -> None:
        api = make(
            httpx.Response(
                200,
                content=b"<autorizacion/>",
                headers={"content-type": "application/xml", "flashpi-xml-kind": "authorized"},
            ),
            httpx.Response(200, content=b"<factura/>", headers={"content-type": "application/xml"}),
            httpx.Response(200, content=b"<factura/>", headers={"flashpi-xml-kind": "draft"}),
        )
        assert await api.op("documents.xml", DOCUMENT) == {
            "xml": "<autorizacion/>",
            "kind": "authorized",
        }
        assert api.sent[0].url.path == f"/v1/documents/{DOCUMENT}/xml"
        assert api.sent[0].headers["accept"] == "application/xml, application/problem+json"
        result = await api.op_with_response("documents.xml", DOCUMENT)
        assert result.data == {"xml": "<factura/>", "kind": None}
        assert result.request_id is None
        assert result.response.status_code == 200
        assert (await api.op("documents.xml", DOCUMENT))["kind"] is None

    @pytest.mark.parametrize("kind", ["authorized", "signed", "unsigned"])
    async def test_reads_every_xml_stage(self, make: MakeApi, kind: str) -> None:
        api = make(httpx.Response(200, content=b"<x/>", headers={"flashpi-xml-kind": kind}))
        assert (await api.op("documents.xml", DOCUMENT))["kind"] == kind

    async def test_returns_the_ride_as_bytes(self, make: MakeApi) -> None:
        pdf = b"%PDF\x00\xff"
        api = make(httpx.Response(200, content=pdf, headers={"content-type": "application/pdf"}))
        assert await api.op("documents.pdf", DOCUMENT) == pdf
        assert api.sent[0].url.path == f"/v1/documents/{DOCUMENT}/pdf"
        assert api.sent[0].headers["accept"] == "application/pdf, application/problem+json"

    async def test_raises_ride_not_available_as_a_conflict_error_with_the_ride_status(
        self, make: MakeApi
    ) -> None:
        api = make(problem(409, "ride_not_available", {"rideStatus": "pending"}))
        with pytest.raises(ConflictError) as caught:
            await api.op("documents.pdf", DOCUMENT)
        assert caught.value.code == "ride_not_available"
        assert caught.value.problem is not None
        assert caught.value.problem.get("rideStatus") == "pending"
        assert len(api.sent) == 1

    async def test_lists_documents_with_their_filters(self, make: MakeApi) -> None:
        api = make(page([document_body()]))
        params = {"status": "authorized", "issueDateFrom": "2026-11-01", "limit": 50}
        first = await api.op("documents.list", params)
        assert [document["id"] for document in first.data] == [ID]
        assert dict(api.sent[0].url.params) == {
            "status": "authorized",
            "issueDateFrom": "2026-11-01",
            "limit": "50",
        }

    @pytest.mark.parametrize("name", ["list", "get", "pdf", "send_email"])
    async def test_returns_the_response_with_with_response(self, make: MakeApi, name: str) -> None:
        reply = page([]) if name == "list" else json_response({}, 202)
        api = make(reply)
        args = () if name == "list" else (DOCUMENT,)
        result = await api.op_with_response(f"documents.{name}", *args)
        assert result.request_id == "req_123"


P12 = bytes([0x30, 0x82, 0x01, 0x02])
"""The start of a .p12 (a DER sequence): enough for the SDK, which never parses it."""

Part = tuple[str | None, str | None, str | None, bytes]


def sent_form(request: httpx.Request) -> list[Part]:
    """The parts of a multipart request: (name, file name, content type, content)."""
    content_type = request.headers["content-type"]
    assert content_type.startswith("multipart/form-data; boundary=")
    head = f"Content-Type: {content_type}\r\n\r\n".encode()
    message = BytesParser(policy=HTTP).parsebytes(head + request.content)
    parts: list[Part] = []
    for part in message.iter_parts():
        payload = part.get_payload(decode=True)
        assert isinstance(payload, bytes)
        name = part.get_param("name", header="content-disposition")
        parts.append(
            (
                name if isinstance(name, str) else None,
                part.get_filename(),
                part["content-type"],
                payload,
            )
        )
    return parts


class CountingReader:
    """A binary file that records the sizes asked for, and returns at most `piece` bytes per
    read (a raw stream may return fewer bytes than asked before its end)."""

    def __init__(self, content: bytes, piece: int | None = None) -> None:
        self.content = content
        self.piece = piece
        self.asked: list[int] = []
        self.given = 0

    def read(self, size: int = -1) -> bytes:
        self.asked.append(size)
        end = len(self.content) if size < 0 else self.given + size
        if self.piece is not None:
            end = min(end, self.given + self.piece)
        chunk = self.content[self.given : end]
        self.given += len(chunk)
        return chunk


class TestCertificateUploads:
    async def test_uploads_a_certificate_as_multipart_with_the_file_and_the_password(
        self, make: MakeApi
    ) -> None:
        api = make(json_response({"id": CERTIFICATE, "status": "processing"}, 202))
        certificate = await api.op(
            "issuers.certificates.upload", ISSUER, {"file": P12, "password": "secret ñ"}
        )
        assert certificate["id"] == CERTIFICATE
        request = api.sent[0]
        assert request.method == "POST"
        assert request.url.path == f"/v1/issuers/{ISSUER}/certificates"
        assert "idempotency-key" in request.headers
        assert sent_form(request) == [
            ("password", None, None, "secret ñ".encode()),
            ("file", "certificate.p12", "application/x-pkcs12", P12),
        ]

    @pytest.mark.parametrize(
        "file",
        [bytearray(P12), memoryview(P12), io.BytesIO(P12)],
        ids=["bytearray", "memoryview", "binary file"],
    )
    async def test_takes_bytes_like_values_and_binary_files(
        self, make: MakeApi, file: object
    ) -> None:
        if isinstance(file, io.BytesIO):
            file.seek(0)
        api = make(json_response({"id": CERTIFICATE}, 202))
        upload = {"file": file, "password": "x", "filename": "firma.p12"}
        await api.op("issuers.certificates.upload", ISSUER, upload)
        assert sent_form(api.sent[0])[1] == ("file", "firma.p12", "application/x-pkcs12", P12)

    async def test_reads_a_file_opened_from_disk(self, make: MakeApi, tmp_path: Path) -> None:
        path = tmp_path / "firma.p12"
        path.write_bytes(P12)
        api = make(json_response({"id": CERTIFICATE}, 202))
        with path.open("rb") as file:
            await api.op("issuers.certificates.upload", ISSUER, {"file": file, "password": "x"})
        assert sent_form(api.sent[0])[1][3] == P12

    async def test_sends_the_same_file_again_on_a_retry(self, make: MakeApi) -> None:
        api = make(problem(500, "internal_error"), json_response({"id": CERTIFICATE}, 202))
        upload = {"file": io.BytesIO(P12), "password": "x"}
        await api.op("issuers.certificates.upload", ISSUER, upload)
        assert len(api.sent) == 2
        assert api.sent[0].headers["idempotency-key"] == api.sent[1].headers["idempotency-key"]
        assert [sent_form(request)[1][3] for request in api.sent] == [P12, P12]

    async def test_accepts_a_file_of_exactly_1_mib(self, make: MakeApi) -> None:
        api = make(json_response({"id": CERTIFICATE}, 202))
        upload = {"file": bytes(1_048_576), "password": "x"}
        await api.op("issuers.certificates.upload", ISSUER, upload)
        assert len(sent_form(api.sent[0])[1][3]) == 1_048_576

    async def test_reads_no_more_than_one_byte_past_the_limit_of_a_big_file(
        self, make: MakeApi
    ) -> None:
        file = CountingReader(bytes(50 * 1_048_576))
        api = make()
        with pytest.raises(FlashpiError, match="more than 1048576 bytes"):
            await api.op("issuers.certificates.upload", ISSUER, {"file": file, "password": "x"})
        assert file.asked == [1_048_577]
        assert file.given == 1_048_577
        assert api.sent == []

    async def test_reads_a_stream_that_returns_fewer_bytes_than_asked_to_its_end(
        self, make: MakeApi
    ) -> None:
        file = CountingReader(P12 * 100, piece=7)
        api = make(json_response({"id": CERTIFICATE}, 202))
        await api.op("issuers.certificates.upload", ISSUER, {"file": file, "password": "x"})
        assert sent_form(api.sent[0])[1][3] == P12 * 100
        assert file.asked[0] == 1_048_577
        assert file.asked[1] == 1_048_577 - 7

    @pytest.mark.parametrize("buffering", [0, -1], ids=["raw", "buffered"])
    @pytest.mark.parametrize("ready", [b"", P12], ids=["empty", "partly read"])
    async def test_refuses_a_non_blocking_stream_with_no_data_ready(
        self, make: MakeApi, buffering: int, ready: bytes
    ) -> None:
        reading, writing = os.pipe()
        os.set_blocking(reading, False)
        os.write(writing, ready)
        api = make()
        refused = pytest.raises(FlashpiError, match="non-blocking stream with no data ready")
        try:
            with open(reading, "rb", buffering=buffering) as file, refused:
                await api.op("issuers.certificates.upload", ISSUER, {"file": file, "password": "x"})
        finally:
            os.close(writing)
        assert api.sent == []

    async def test_refuses_an_async_reader_without_calling_it(self, make: MakeApi) -> None:
        class AsyncReader:
            async def read(self, size: int = -1) -> bytes:  # pragma: no cover (never called)
                return P12

        api = make()
        with warnings.catch_warnings(record=True) as seen:
            warnings.simplefilter("always")
            with pytest.raises(TypeError, match="binary mode"):
                await api.op(
                    "issuers.certificates.upload", ISSUER, {"file": AsyncReader(), "password": "x"}
                )
            gc.collect()
        assert [str(warning.message) for warning in seen] == []
        assert api.sent == []

    async def test_closes_a_coroutine_returned_by_a_reader_and_refuses_it(
        self, make: MakeApi
    ) -> None:
        async def content() -> bytes:  # pragma: no cover (closed, never run)
            return P12

        pending = content()

        class LooksSync:
            def read(self, size: int = -1) -> object:
                return pending

        api = make()
        with pytest.raises(TypeError, match="got LooksSync"):
            await api.op(
                "issuers.certificates.upload", ISSUER, {"file": LooksSync(), "password": "x"}
            )
        assert pending.cr_frame is None

    @pytest.mark.parametrize(
        ("upload", "error", "message"),
        [
            ({"file": b"", "password": "x"}, FlashpiError, "empty"),
            ({"file": io.BytesIO(), "password": "x"}, FlashpiError, "empty"),
            ({"file": bytes(1_048_577), "password": "x"}, FlashpiError, "1048577 bytes.*1048576"),
            ({"file": P12}, FlashpiError, "password must be a string"),
            ({"file": P12, "password": None}, FlashpiError, "password must be a string"),
            ({"file": P12, "password": b"x"}, FlashpiError, "password must be a string"),
            ({"password": "x"}, TypeError, "got NoneType"),
            ({"file": "firma.p12", "password": "x"}, TypeError, "binary mode"),
            ({"file": io.StringIO("x"), "password": "x"}, TypeError, "got StringIO"),
            ({"file": P12, "password": "x", "filename": 1}, TypeError, "filename"),
            (P12, TypeError, "must be a dict"),
        ],
    )
    async def test_refuses_a_bad_upload_before_sending(
        self, make: MakeApi, upload: object, error: type[Exception], message: str
    ) -> None:
        api = make()
        with pytest.raises(error, match=message):
            await api.op("issuers.certificates.upload", ISSUER, upload)
        assert api.sent == []


SECRET_P12 = b"0\x82PRIVATE-KEY-OF-THE-ISSUER"
PASSWORD = "Passw0rd-of-the-p12"  # noqa: S105 (a test value)


class Unreadable:
    """A binary file whose read() fails (a network share that went away)."""

    def read(self, size: int = -1) -> bytes:
        raise OSError("Stale file handle")


def closed_file() -> io.BytesIO:
    file = io.BytesIO(SECRET_P12)
    file.close()
    return file


class TestTheFramesOfAnUploadError:
    """Error trackers record the local variables of the frames an error passes through: none of
    the SDK's keeps the .p12 or its password, however the upload fails."""

    @pytest.mark.parametrize("name", ["issuers.certificates.upload", "issuer_onboardings.create"])
    @pytest.mark.parametrize("with_response", [False, True], ids=["plain", "with_response"])
    @pytest.mark.parametrize(
        ("file", "answered", "error"),
        [
            (lambda: SECRET_P12, True, FlashpiError),
            (lambda: io.BytesIO(SECRET_P12), True, FlashpiError),
            (lambda: SECRET_P12 * 40_000, False, FlashpiError),
            (closed_file, False, ValueError),
            (Unreadable, False, OSError),
        ],
        ids=["answer", "file answer", "too big", "closed file", "read fails"],
    )
    async def test_none_of_its_frames_keeps_the_file_or_the_password(
        self,
        make: MakeApi,
        name: str,
        with_response: bool,
        file: Callable[[], object],
        answered: bool,
        error: type[Exception],
    ) -> None:
        api = make(*([problem(422, "invalid_certificate")] if answered else []))
        upload = {"file": file(), "password": PASSWORD, "filename": "firma.p12"}
        args = (upload,) if name == "issuer_onboardings.create" else (ISSUER, upload)
        call = api.op_with_response if with_response else api.op
        with pytest.raises(error) as caught:
            await call(name, *args)
        assert secret_in_frames(caught.value, PASSWORD) == []
        assert secret_in_frames(caught.value, SECRET_P12) == []

    async def test_keeps_the_traceback_down_to_the_files_own_read(self, make: MakeApi) -> None:
        api = make()
        upload = {"file": Unreadable(), "password": PASSWORD}
        with pytest.raises(OSError, match="Stale file handle") as caught:
            await api.op("issuers.certificates.upload", ISSUER, upload)
        names = [entry.name for entry in caught.traceback]
        assert names[-3:] == ["_certificate_form", "_read", "read"]
        assert secret_in_frames(caught.value, PASSWORD) == []


EMPTY: dict[str, Any] = {}

ISSUER_CALLS: list[tuple[str, tuple[Any, ...], Callable[[], httpx.Response]]] = [
    ("issuers.create", (EMPTY,), empty_object),
    ("issuers.list", (), empty_page),
    ("issuers.get", (ISSUER,), empty_object),
    ("issuers.update", (ISSUER, EMPTY), empty_object),
    ("issuers.delete", (ISSUER,), no_content),
    ("issuers.establishments.create", (ISSUER, EMPTY), empty_object),
    ("issuers.establishments.list", (ISSUER,), empty_page),
    ("issuers.establishments.get", (ISSUER, ESTABLISHMENT), empty_object),
    ("issuers.establishments.update", (ISSUER, ESTABLISHMENT, EMPTY), empty_object),
    ("issuers.establishments.delete", (ISSUER, ESTABLISHMENT), no_content),
    (
        "issuers.establishments.emission_points.create",
        (ISSUER, ESTABLISHMENT, EMPTY),
        empty_object,
    ),
    ("issuers.establishments.emission_points.list", (ISSUER, ESTABLISHMENT), empty_page),
    (
        "issuers.establishments.emission_points.get",
        (ISSUER, ESTABLISHMENT, POINT),
        empty_object,
    ),
    (
        "issuers.establishments.emission_points.delete",
        (ISSUER, ESTABLISHMENT, POINT),
        no_content,
    ),
    ("issuers.certificates.upload", (ISSUER, {"file": P12, "password": "x"}), empty_object),
    ("issuers.certificates.list", (ISSUER,), empty_page),
    ("issuers.certificates.get", (ISSUER, CERTIFICATE), empty_object),
    ("issuers.certificates.delete", (ISSUER, CERTIFICATE), empty_object),
    ("issuers.certificate_upload_links.create", (ISSUER,), empty_object),
    ("issuers.certificate_upload_links.list", (ISSUER,), empty_page),
    ("issuers.certificate_upload_links.get", (ISSUER, UPLOAD_LINK), empty_object),
    ("issuers.certificate_upload_links.revoke", (ISSUER, UPLOAD_LINK), empty_object),
]


def certificate_body(status: str = "accepted", deleted_at: str | None = None) -> dict[str, Any]:
    """A certificate as the API returns it (only the members the tests read)."""
    return {
        "id": CERTIFICATE,
        "issuerId": ISSUER,
        "environment": "test",
        "allModes": False,
        "status": status,
        "usable": status == "accepted",
        "warnings": [],
        "deletedAt": deleted_at,
    }


class TestIssuers:
    @pytest.mark.parametrize(
        ("name", "args"),
        [
            ("issuers.list", ()),
            ("issuers.establishments.list", (ISSUER,)),
            ("issuers.establishments.emission_points.list", (ISSUER, ESTABLISHMENT)),
            ("issuers.certificates.list", (ISSUER,)),
            ("issuers.certificate_upload_links.list", (ISSUER,)),
        ],
    )
    async def test_lists_with_paging(self, make: MakeApi, name: str, args: tuple[str, ...]) -> None:
        api = make(page([{"id": "a"}], "next"), page([{"id": "b"}]))
        first = await api.op(name, *args, {"limit": 1})
        assert [item["id"] for item in await api.iterate(first)] == ["a", "b"]
        assert [dict(request.url.params) for request in api.sent] == [
            {"limit": "1"},
            {"limit": "1", "cursor": "next"},
        ]

    @pytest.mark.parametrize(("name", "args", "reply"), ISSUER_CALLS)
    async def test_returns_the_response_with_with_response(
        self, make: MakeApi, name: str, args: tuple[Any, ...], reply: Callable[[], httpx.Response]
    ) -> None:
        api = make(reply())
        result = await api.op_with_response(name, *args)
        assert isinstance(result, APIResponse)
        assert result.response.request.url.path == api.sent[0].url.path

    async def test_reads_the_warnings_of_an_accepted_certificate(self, make: MakeApi) -> None:
        warning = {"code": "ruc_mismatch", "message": "Not for the issuer's RUC"}
        api = make(json_response({"id": CERTIFICATE, "status": "accepted", "warnings": [warning]}))
        certificate = await api.op("issuers.certificates.get", ISSUER, CERTIFICATE)
        assert certificate["warnings"] == [warning]

    async def test_deletes_a_certificate_and_returns_it_deleted(self, make: MakeApi) -> None:
        deleted = certificate_body("deleted", "2026-12-02T15:04:11.218Z")
        api = make(json_response(deleted))
        certificate = await api.op("issuers.certificates.delete", ISSUER, CERTIFICATE)
        assert certificate == deleted
        assert (certificate["status"], certificate["deletedAt"]) == (
            "deleted",
            "2026-12-02T15:04:11.218Z",
        )
        assert not certificate["usable"]
        request = api.sent[0]
        assert (request.method, request.url.path) == (
            "DELETE",
            f"/v1/issuers/{ISSUER}/certificates/{CERTIFICATE}",
        )
        assert request.content == b""
        assert "idempotency-key" not in request.headers

    async def test_reads_a_certificate_that_is_not_deleted_with_a_null_deleted_at(
        self, make: MakeApi
    ) -> None:
        api = make(json_response(certificate_body()))
        certificate = await api.op("issuers.certificates.get", ISSUER, CERTIFICATE)
        assert (certificate["status"], certificate["deletedAt"]) == ("accepted", None)

    async def test_keeps_a_certificate_status_this_package_does_not_know(
        self, make: MakeApi
    ) -> None:
        api = make(json_response(certificate_body("archived")))
        certificate = await api.op("issuers.certificates.get", ISSUER, CERTIFICATE)
        assert certificate["status"] == "archived"

    async def test_raises_certificate_in_use_as_a_conflict_error_without_retrying(
        self, make: MakeApi
    ) -> None:
        api = make(problem(409, "certificate_in_use"))
        with pytest.raises(ConflictError) as caught:
            await api.op("issuers.certificates.delete", ISSUER, CERTIFICATE)
        assert caught.value.code == "certificate_in_use"
        assert len(api.sent) == 1

    async def test_retries_a_delete_whose_p12_is_not_erased_yet(
        self, make: MakeApi, clock: Clock
    ) -> None:
        deleted = certificate_body("deleted", "2026-12-02T15:04:11.218Z")
        api = make(problem(503, "service_unavailable"), json_response(deleted))
        assert await api.op("issuers.certificates.delete", ISSUER, CERTIFICATE) == deleted
        assert [request.method for request in api.sent] == ["DELETE", "DELETE"]
        assert clock.elapsed > 0

    async def test_raises_service_unavailable_once_the_retries_run_out(self, make: MakeApi) -> None:
        api = make(problem(503, "service_unavailable"), max_retries=0)
        with pytest.raises(InternalServerError) as caught:
            await api.op("issuers.certificates.delete", ISSUER, CERTIFICATE)
        assert (caught.value.status, caught.value.code) == (503, "service_unavailable")

    @pytest.mark.parametrize(
        ("name", "args"),
        [
            ("issuers.update", (ISSUER, EMPTY)),
            ("issuers.establishments.create", (ISSUER, EMPTY)),
            ("issuers.certificates.upload", (ISSUER, {"file": P12, "password": "x"})),
            ("issuers.certificates.delete", (ISSUER, CERTIFICATE)),
        ],
    )
    async def test_raises_live_key_required_as_a_permission_error(
        self, make: MakeApi, name: str, args: tuple[Any, ...]
    ) -> None:
        api = make(problem(403, "live_key_required"))
        with pytest.raises(PermissionDeniedError) as caught:
            await api.op(name, *args)
        assert caught.value.code == "live_key_required"
        assert len(api.sent) == 1


def upload_link_body(**changes: object) -> dict[str, Any]:
    """An open certificate upload link as the API returns it from its creation."""
    return {
        "id": UPLOAD_LINK,
        "issuerId": ISSUER,
        "environment": "live",
        "status": "active",
        "url": "https://flashpi.com.ec/app/certificate-upload#token=t0k3n",
        "attemptsLeft": 10,
        "certificateId": None,
        "authorization": None,
        "expiresAt": "2027-01-06T15:00:00.000Z",
        "usedAt": None,
        "revokedAt": None,
        "createdAt": "2026-12-30T15:00:00.000Z",
        **changes,
    }


class TestCertificateUploadLinks:
    async def test_creates_a_link_with_its_url(self, make: MakeApi) -> None:
        api = make(json_response(upload_link_body(), 201))
        link = await api.op("issuers.certificate_upload_links.create", ISSUER)
        assert link["url"] == "https://flashpi.com.ec/app/certificate-upload#token=t0k3n"
        assert len(api.sent) == 1

    @pytest.mark.parametrize(
        "lost",
        [lambda: httpx.ReadError("Connection reset by peer"), lambda: httpx.Response(503)],
        ids=["network error", "503"],
    )
    async def test_has_no_url_when_the_first_response_was_lost_and_the_sdk_retried(
        self, make: MakeApi, lost: Callable[[], Exception | httpx.Response]
    ) -> None:
        api = make(lost(), json_response(upload_link_body(url=None), 201))
        link = await api.op("issuers.certificate_upload_links.create", ISSUER)
        assert (link["id"], link["url"]) == (UPLOAD_LINK, None)
        assert [request.method for request in api.sent] == ["POST", "POST"]
        assert len({request.headers["idempotency-key"] for request in api.sent}) == 1

    async def test_reads_the_authorization_the_holder_accepted(self, make: MakeApi) -> None:
        authorization = {
            "acceptedAt": "2026-12-31T10:00:00.000Z",
            "version": "2026-12-30",
            "text": "Autorizo a Ofertas S.A. a guardar esta firma.",
            "ipAddress": "203.0.113.7",
        }
        used = upload_link_body(
            url=None, status="used", certificateId=CERTIFICATE, authorization=authorization
        )
        api = make(json_response(used))
        link = await api.op("issuers.certificate_upload_links.get", ISSUER, UPLOAD_LINK)
        assert (link["status"], link["certificateId"]) == ("used", CERTIFICATE)
        assert link["authorization"] == authorization

    async def test_revokes_a_link_and_returns_it(self, make: MakeApi) -> None:
        revoked = upload_link_body(url=None, status="revoked", revokedAt="2026-12-30T16:00:00.000Z")
        api = make(json_response(revoked))
        link = await api.op("issuers.certificate_upload_links.revoke", ISSUER, UPLOAD_LINK)
        assert link == revoked
        assert api.sent[0].content == b""
        assert "idempotency-key" not in api.sent[0].headers


class TestIssuerOnboardings:
    async def test_starts_an_onboarding_with_a_binary_file_and_a_file_name(
        self, make: MakeApi
    ) -> None:
        api = make(json_response({"id": ONBOARDING}, 202), json_response({"id": ONBOARDING}, 202))
        upload = {"file": io.BytesIO(P12), "password": "x", "filename": "firma.p12"}
        assert (await api.op("issuer_onboardings.create", upload))["id"] == ONBOARDING
        await api.op("issuer_onboardings.create", {"file": P12, "password": "x"})
        assert [request.url.path for request in api.sent] == ["/v1/issuer-onboardings"] * 2
        assert all("idempotency-key" in request.headers for request in api.sent)
        assert sent_form(api.sent[0]) == [
            ("password", None, None, b"x"),
            ("file", "firma.p12", "application/x-pkcs12", P12),
        ]
        assert sent_form(api.sent[1])[1][1:] == ("certificate.p12", "application/x-pkcs12", P12)

    async def test_refuses_a_missing_password_before_sending(self, make: MakeApi) -> None:
        api = make()
        with pytest.raises(FlashpiError, match="password"):
            await api.op("issuer_onboardings.create", {"file": P12})
        assert api.sent == []

    @pytest.mark.parametrize(
        ("name", "args", "status_code"),
        [
            ("create", ({"file": P12, "password": "x"},), 202),
            ("get", (ONBOARDING,), 200),
        ],
    )
    async def test_reads_the_company_and_job_title_of_the_holder(
        self, make: MakeApi, name: str, args: tuple[Any, ...], status_code: int
    ) -> None:
        holder = {
            "commonName": "MARIA PEREZ",
            "organization": "SECURITY DATA S.A.",
            "companyName": "SUPERMERCADOS LA PRADERA S.A.",
            "jobTitle": "REPRESENTANTE LEGAL",
        }
        api = make(
            json_response({"id": ONBOARDING, "certificate": {"holder": holder}}, status_code)
        )
        onboarding = await api.op(f"issuer_onboardings.{name}", *args)
        read = onboarding["certificate"]["holder"]
        assert (read["companyName"], read["jobTitle"]) == (
            "SUPERMERCADOS LA PRADERA S.A.",
            "REPRESENTANTE LEGAL",
        )
        assert read["organization"] == "SECURITY DATA S.A."

    async def test_reads_a_holder_with_no_company_or_job_title(self, make: MakeApi) -> None:
        holder = {
            "commonName": "MARIA PEREZ",
            "organization": None,
            "companyName": None,
            "jobTitle": None,
        }
        api = make(json_response({"id": ONBOARDING, "certificate": {"holder": holder}}))
        onboarding = await api.op("issuer_onboardings.get", ONBOARDING)
        assert onboarding["certificate"]["holder"] == holder

    @pytest.mark.parametrize(
        ("name", "args"),
        [
            ("create", ({"file": P12, "password": "x"},)),
            ("get", (ONBOARDING,)),
            ("complete", (ONBOARDING,)),
        ],
    )
    async def test_returns_the_response_with_with_response(
        self, make: MakeApi, name: str, args: tuple[Any, ...]
    ) -> None:
        api = make(json_response({"id": ONBOARDING}, 201))
        result = await api.op_with_response(f"issuer_onboardings.{name}", *args)
        assert (result.data, result.response.status_code) == ({"id": ONBOARDING}, 201)


WEBHOOK_CALLS: list[tuple[str, tuple[Any, ...], Callable[[], httpx.Response]]] = [
    ("webhook_endpoints.create", (EMPTY,), empty_object),
    ("webhook_endpoints.list", (), empty_page),
    ("webhook_endpoints.get", (ENDPOINT,), empty_object),
    ("webhook_endpoints.update", (ENDPOINT, EMPTY), empty_object),
    ("webhook_endpoints.delete", (ENDPOINT,), no_content),
    ("webhook_endpoints.get_secret", (ENDPOINT,), empty_object),
    ("webhook_endpoints.rotate_secret", (ENDPOINT,), empty_object),
    ("webhook_endpoints.verify", (ENDPOINT,), empty_object),
    ("webhook_endpoints.deliveries.list", (ENDPOINT,), empty_page),
    ("webhook_endpoints.deliveries.get", (ENDPOINT, DELIVERY), empty_object),
    ("webhook_endpoints.deliveries.replay", (ENDPOINT, DELIVERY), empty_object),
]


class TestWebhookEndpoints:
    async def test_reads_the_signing_secret(self, make: MakeApi) -> None:
        secret = {"secret": "whsec_abc", "previousSecretExpiresAt": None}
        api = make(json_response(secret))
        assert await api.op("webhook_endpoints.get_secret", ENDPOINT) == secret

    async def test_walks_the_deliveries_of_an_endpoint(self, make: MakeApi) -> None:
        api = make(page([{"id": "del_1"}], "c1"), page([{"id": "del_2"}]))
        params = {"status": "failed", "eventType": "invoice.authorized", "eventId": EVENT}
        first = await api.op("webhook_endpoints.deliveries.list", ENDPOINT, params)
        assert [delivery["id"] for delivery in await api.iterate(first)] == ["del_1", "del_2"]
        assert dict(api.sent[1].url.params) == {**params, "cursor": "c1"}
        assert api.sent[1].url.path == f"/v1/webhook-endpoints/{ENDPOINT}/deliveries"

    async def test_raises_the_endpoint_limit_as_a_conflict_error_with_the_limit(
        self, make: MakeApi
    ) -> None:
        api = make(problem(409, "webhook_endpoint_limit_reached", {"limit": 20}))
        with pytest.raises(ConflictError) as caught:
            await api.op("webhook_endpoints.create", {"url": "https://example.com/hooks"})
        assert caught.value.code == "webhook_endpoint_limit_reached"
        assert caught.value.problem is not None
        assert caught.value.problem.get("limit") == 20
        assert len(api.sent) == 1

    @pytest.mark.parametrize(
        ("name", "args"),
        [
            ("webhook_endpoints.update", (ENDPOINT, {"url": "https://example.com/new"})),
            ("webhook_endpoints.verify", (ENDPOINT,)),
        ],
    )
    async def test_raises_the_hourly_verification_limit_without_waiting_for_it(
        self, make: MakeApi, clock: Clock, name: str, args: tuple[Any, ...]
    ) -> None:
        api = make(problem(429, "rate_limited", headers={"retry-after": "3600"}))
        with pytest.raises(RateLimitError) as caught:
            await api.op(name, *args)
        assert (caught.value.code, caught.value.retry_after) == ("rate_limited", 3600)
        assert len(api.sent) == 1
        assert clock.elapsed == 0

    @pytest.mark.parametrize(("name", "args", "reply"), WEBHOOK_CALLS)
    async def test_returns_the_response_with_with_response(
        self, make: MakeApi, name: str, args: tuple[Any, ...], reply: Callable[[], httpx.Response]
    ) -> None:
        api = make(reply())
        result = await api.op_with_response(name, *args)
        assert isinstance(result, APIResponse)
        assert result.response.request.url.path == api.sent[0].url.path


def export_body(status: str = "queued", **members: Any) -> dict[str, Any]:
    """An export as the API returns it: a queued one, with what `members` changes."""
    return {
        "id": EXPORT,
        "issuerId": ISSUER,
        "environment": "test",
        "status": status,
        "issueDateFrom": "2026-11-01",
        "issueDateTo": "2026-11-30",
        "documentCount": None,
        "processedCount": 0,
        "xmlCount": None,
        "pdfCount": None,
        "sizeBytes": None,
        "failureCode": None,
        "createdAt": "2026-12-02T15:04:11.218Z",
        "startedAt": None,
        "completedAt": None,
        "expiresAt": None,
        **members,
    }


COMPLETED = export_body(
    "completed",
    documentCount=124,
    processedCount=124,
    xmlCount=120,
    pdfCount=119,
    sizeBytes=5_242_880,
    startedAt="2026-12-02T15:04:12.000Z",
    completedAt="2026-12-02T15:05:40.000Z",
    expiresAt="2026-12-09T15:05:40.000Z",
)

LINK = {
    "url": "https://flashpi-exports.s3.us-east-1.amazonaws.com/test/a.zip?X-Amz-Signature=abc",
    "expiresAt": "2026-12-02T15:14:02.000Z",
    "filename": "flashpi-export-1790000000001-2026-11-01-2026-11-30-test.zip",
}

NEW_EXPORT = {"issuerId": ISSUER, "issueDateFrom": "2026-11-01", "issueDateTo": "2026-11-30"}

EXPORT_CALLS: list[tuple[str, tuple[Any, ...], Callable[[], httpx.Response]]] = [
    ("exports.create", (NEW_EXPORT,), empty_object),
    ("exports.list", (), empty_page),
    ("exports.get", (EXPORT,), empty_object),
    ("exports.download_link", (EXPORT,), empty_object),
]


class TestExports:
    async def test_queues_an_export_with_an_idempotency_key(self, make: MakeApi) -> None:
        api = make(json_response(export_body(), 202))
        export = await api.op("exports.create", NEW_EXPORT)
        assert export == export_body()
        request = api.sent[0]
        assert (request.method, request.url.path) == ("POST", "/v1/exports")
        assert sent_json(request) == NEW_EXPORT
        assert request.headers["idempotency-key"]

    async def test_sends_the_same_idempotency_key_on_a_retry(self, make: MakeApi) -> None:
        api = make(httpx.ConnectError("reset"), json_response(export_body(), 202))
        assert (await api.op("exports.create", NEW_EXPORT))["status"] == "queued"
        keys = [request.headers["idempotency-key"] for request in api.sent]
        assert len(keys) == 2
        assert keys[0] == keys[1]

    async def test_sends_the_callers_idempotency_key(self, make: MakeApi) -> None:
        api = make(json_response(export_body(), 202))
        await api.op("exports.create", NEW_EXPORT, idempotency_key="export-2026-11")
        assert api.sent[0].headers["idempotency-key"] == "export-2026-11"

    async def test_reads_a_queued_export_with_its_nulls(self, make: MakeApi) -> None:
        api = make(json_response(export_body()))
        export = await api.op("exports.get", EXPORT)
        assert api.sent[0].url.path == f"/v1/exports/{EXPORT}"
        assert export["processedCount"] == 0
        assert [
            export["documentCount"],
            export["xmlCount"],
            export["pdfCount"],
            export["sizeBytes"],
            export["failureCode"],
            export["startedAt"],
            export["completedAt"],
            export["expiresAt"],
        ] == [None] * 8

    async def test_reads_a_completed_export(self, make: MakeApi) -> None:
        api = make(json_response(COMPLETED))
        export = await api.op("exports.get", EXPORT)
        assert export == COMPLETED
        assert (export["xmlCount"], export["pdfCount"], export["sizeBytes"]) == (
            120,
            119,
            5_242_880,
        )
        assert export["expiresAt"] == "2026-12-09T15:05:40.000Z"

    async def test_reads_a_failed_export_with_its_failure_code(self, make: MakeApi) -> None:
        failed = export_body(
            "failed", documentCount=3, processedCount=1, failureCode="build_failed"
        )
        api = make(json_response(failed))
        export = await api.op("exports.get", EXPORT)
        assert (export["status"], export["failureCode"]) == ("failed", "build_failed")

    async def test_keeps_an_export_status_this_package_does_not_know(self, make: MakeApi) -> None:
        api = make(json_response(export_body("archived")))
        assert (await api.op("exports.get", EXPORT))["status"] == "archived"

    async def test_walks_every_export_across_pages_with_the_same_filters(
        self, make: MakeApi
    ) -> None:
        second = export_body("expired", id="exp_2")
        api = make(page([COMPLETED], "c1"), page([second]))
        params = {"issuerId": ISSUER, "status": "completed", "limit": 1}
        first = await api.op("exports.list", params)
        assert [export["id"] for export in first.data] == [EXPORT]
        assert [export["id"] for export in await api.iterate(first)] == [EXPORT, "exp_2"]
        assert [request.url.path for request in api.sent] == ["/v1/exports"] * 2
        assert [dict(request.url.params) for request in api.sent] == [
            {"issuerId": ISSUER, "status": "completed", "limit": "1"},
            {"issuerId": ISSUER, "status": "completed", "limit": "1", "cursor": "c1"},
        ]

    async def test_returns_only_the_download_link(self, make: MakeApi) -> None:
        api = make(json_response(LINK))
        assert await api.op("exports.download_link", EXPORT) == LINK
        assert len(api.sent) == 1
        request = api.sent[0]
        assert (request.method, request.url.path) == ("GET", f"/v1/exports/{EXPORT}/download")
        assert request.headers["accept"] == "application/json"

    async def test_raises_export_in_progress_as_a_conflict_error_without_retrying(
        self, make: MakeApi
    ) -> None:
        api = make(problem(409, "export_in_progress"))
        with pytest.raises(ConflictError) as caught:
            await api.op("exports.create", NEW_EXPORT)
        assert caught.value.code == "export_in_progress"
        assert caught.value.idempotency_key == api.sent[0].headers["idempotency-key"]
        assert len(api.sent) == 1

    async def test_raises_invalid_dates_as_a_validation_error(self, make: MakeApi) -> None:
        field = {"field": "issueDateTo", "code": "date_too_late", "message": "Too late"}
        api = make(problem(422, "validation_failed", {"errors": [field]}))
        with pytest.raises(UnprocessableEntityError) as caught:
            await api.op("exports.create", NEW_EXPORT)
        assert caught.value.errors == [field]

    async def test_raises_export_not_ready_as_a_conflict_error(self, make: MakeApi) -> None:
        api = make(problem(409, "export_not_ready"))
        with pytest.raises(ConflictError) as caught:
            await api.op("exports.download_link", EXPORT)
        assert (caught.value.status, caught.value.code) == (409, "export_not_ready")
        assert len(api.sent) == 1

    async def test_raises_export_expired_as_an_api_error_without_retrying(
        self, make: MakeApi
    ) -> None:
        api = make(problem(410, "export_expired"))
        with pytest.raises(APIError) as caught:
            await api.op("exports.download_link", EXPORT)
        assert type(caught.value) is APIError
        assert (caught.value.status, caught.value.code) == (410, "export_expired")
        assert len(api.sent) == 1

    @pytest.mark.parametrize(("name", "args", "reply"), EXPORT_CALLS)
    async def test_returns_the_response_with_with_response(
        self, make: MakeApi, name: str, args: tuple[Any, ...], reply: Callable[[], httpx.Response]
    ) -> None:
        api = make(reply())
        result = await api.op_with_response(name, *args)
        assert isinstance(result, APIResponse)
        assert result.request_id == "req_123"
        assert result.response.request.url.path == api.sent[0].url.path
