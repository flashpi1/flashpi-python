"""The public types. Pyright checks the static parts (`assert_type`, narrowing) of this file."""

import json
from pathlib import Path
from typing import Any, assert_type, get_args

import flashpi.types
from flashpi.types import (
    AccountEmailSending,
    AccountEventType,
    ApiFieldErrorCode,
    Certificate,
    CertificateEventType,
    CertificateWarning,
    Document,
    DocumentEventType,
    DocumentListParams,
    DocumentXml,
    Environment,
    ErrorCode,
    Event,
    EventType,
    FieldError,
    FieldErrorCode,
    IssuerOnboardingHolder,
    Problem,
    SriEnvironmentStatus,
    SriStatus,
    Status,
    ThinWebhookEvent,
    WebhookEndpointVerificationEventData,
    WebhookEvent,
)
from flashpi.types._generated import (
    CertificateWarningCode,
    DocumentFailureCode,
    EventThinType,
    SriEnvironmentStatusStatus,
)

ROOT = Path(__file__).resolve().parent.parent
CONTRACT: dict[str, Any] = json.loads((ROOT / "openapi" / "openapi.json").read_text("utf-8"))


def literals(annotation: object) -> list[str]:
    """The values of a Literal, or of a union of Literals."""
    arguments = get_args(annotation)
    if all(isinstance(argument, str) for argument in arguments):
        return [str(argument) for argument in arguments]
    return [value for argument in arguments for value in literals(argument)]


def test_event_types_cover_every_webhook_the_api_documents() -> None:
    webhooks = set(CONTRACT["webhooks"]) - {"webhook_endpoint.verification"}
    event_types = literals(EventType)
    assert set(event_types) == webhooks
    assert len(event_types) == len(webhooks)
    assert set(literals(EventThinType)) == webhooks
    by_group = literals(DocumentEventType) + literals(CertificateEventType)
    assert sorted(by_group + literals(AccountEventType)) == sorted(webhooks)


def test_environments_and_list_params() -> None:
    assert get_args(Environment) == ("test", "live")
    params: DocumentListParams = {"status": "authorized", "issueDateFrom": "2026-11-01"}
    assert params["status"] == "authorized"


def test_field_error_codes_include_zero_payment() -> None:
    assert "zero_payment" in get_args(FieldErrorCode)


# Pyright refuses these assignments if a code is missing from its union.
NEW_ERROR_CODES: list[ErrorCode] = ["live_key_required", "webhook_endpoint_limit_reached"]
NEW_FIELD_ERROR_CODES: list[FieldErrorCode] = [
    "certificate_ruc_missing",
    "demo_issuer_description_too_long",
    "demo_issuer_free_text_not_allowed",
]
NEW_FAILURE_CODES: list[DocumentFailureCode] = [
    "certificate_ruc_mismatch",
    "sri_authorization_mismatch",
]


def test_knows_the_live_key_endpoint_limit_and_certificate_ruc_codes() -> None:
    assert set(NEW_ERROR_CODES) <= set(get_args(ErrorCode))
    assert set(NEW_FIELD_ERROR_CODES) <= set(get_args(FieldErrorCode))
    assert set(NEW_FAILURE_CODES) <= set(get_args(DocumentFailureCode))
    assert get_args(CertificateWarningCode) == ("ruc_mismatch",)


def test_a_certificate_always_carries_its_warnings() -> None:
    assert "warnings" in Certificate.__required_keys__
    assert CertificateWarning.__required_keys__ == {"code", "message"}


def test_an_onboarding_holder_always_carries_its_company_and_job_title() -> None:
    assert IssuerOnboardingHolder.__required_keys__ == {
        "commonName",
        "organization",
        "companyName",
        "jobTitle",
    }


def test_the_status_always_carries_the_sri_of_each_environment() -> None:
    assert Status.__required_keys__ == {"status", "sri"}
    assert SriStatus.__required_keys__ == {"test", "production"}
    assert SriEnvironmentStatus.__required_keys__ == {"status", "since", "checkedAt", "latencyMs"}
    assert get_args(SriEnvironmentStatusStatus) == ("operational", "degraded", "outage", "unknown")


def test_every_public_name_is_exported() -> None:
    for name in flashpi.types.__all__:
        assert getattr(flashpi.types, name) is not None


# Static checks: narrowing on "type" gives the matching "data".


def narrows_an_event(event: Event) -> None:
    if event["type"] == "withholding.rejected":
        assert_type(event["data"], Document)
    if event["type"] == "certificate.pending":
        assert_type(event["data"], Certificate)
    if event["type"] == "account.email_resumed":
        assert_type(event["data"], AccountEmailSending)


def narrows_a_webhook(event: WebhookEvent) -> str | None:
    if event["type"] == "webhook_endpoint.verification":
        assert_type(event["data"], WebhookEndpointVerificationEventData)
        return event["data"]["challenge"]
    if event["type"] == "invoice.authorized" or event["type"] == "document.email.bounced":
        assert_type(event["data"], Document)
        return event["data"]["accessKey"]
    return None


def reads_a_thin_webhook(event: ThinWebhookEvent) -> str:
    if event["type"] == "webhook_endpoint.verification":
        return event["data"]["challenge"]
    return event["id"]


def reads_certificate_warnings(certificate: Certificate) -> list[str]:
    assert_type(certificate["warnings"], list[CertificateWarning])
    for warning in certificate["warnings"]:
        assert_type(warning["code"], CertificateWarningCode)
        assert_type(warning["message"], str)
    return [f"{warning['code']}: {warning['message']}" for warning in certificate["warnings"]]


def names_the_company_of_a_holder(holder: IssuerOnboardingHolder) -> str | None:
    assert_type(holder["organization"], str | None)
    assert_type(holder["companyName"], str | None)
    assert_type(holder["jobTitle"], str | None)
    company = holder["companyName"]
    return f"{company} ({holder['jobTitle']})" if company and holder["jobTitle"] else company


def reads_the_sri_status(status: Status) -> dict[str, str]:
    assert_type(status["sri"], SriStatus)
    readings: dict[str, str] = {}
    for name, sri in (("test", status["sri"]["test"]), ("production", status["sri"]["production"])):
        assert_type(sri, SriEnvironmentStatus)
        assert_type(sri["status"], SriEnvironmentStatusStatus)
        assert_type(sri["since"], str | None)
        assert_type(sri["checkedAt"], str | None)
        assert_type(sri["latencyMs"], int | None)
        latency = "" if sri["latencyMs"] is None else f" {sri['latencyMs']} ms"
        readings[name] = sri["status"] + latency
    return readings


def keeps_field_error_codes_open(error: FieldError, problem: Problem) -> None:
    assert_type(error["code"], ApiFieldErrorCode)
    code: ApiFieldErrorCode = "a_code_added_later"
    assert code
    assert_type(problem.get("documentId"), str | None)
    assert_type(problem.get("limit"), int | None)


def test_the_static_checks_run() -> None:
    document: Document = json.loads('{"accessKey": "1"}')
    xml: DocumentXml = {"xml": "<factura/>", "kind": None}
    challenge: WebhookEvent = {
        "id": "1",
        "type": "webhook_endpoint.verification",
        "environment": "test",
        "createdAt": "2026-10-16T17:20:00.000Z",
        "data": {"webhookEndpointId": "2", "challenge": "c"},
    }
    assert narrows_a_webhook(challenge) == "c"
    assert reads_a_thin_webhook(challenge) == "c"
    narrows_an_event(
        {
            "id": "1",
            "type": "invoice.authorized",
            "environment": "test",
            "createdAt": "2026-10-16T17:20:00.000Z",
            "data": document,
        }
    )
    keeps_field_error_codes_open(
        {"field": "items[0]", "code": "required", "message": "Required"},
        json.loads('{"code": "not_found"}'),
    )
    certificate: Certificate = json.loads(
        '{"id": "1", "status": "accepted", "warnings": [{"code": "ruc_mismatch", "message": "M"}]}'
    )
    assert reads_certificate_warnings(certificate) == ["ruc_mismatch: M"]
    holder: IssuerOnboardingHolder = {
        "commonName": "MARIA PEREZ",
        "organization": "SECURITY DATA S.A.",
        "companyName": "SUPERMERCADOS LA PRADERA S.A.",
        "jobTitle": "REPRESENTANTE LEGAL",
    }
    assert names_the_company_of_a_holder(holder) == (
        "SUPERMERCADOS LA PRADERA S.A. (REPRESENTANTE LEGAL)"
    )
    person: IssuerOnboardingHolder = {
        "commonName": "MARIA PEREZ",
        "organization": None,
        "companyName": None,
        "jobTitle": None,
    }
    assert names_the_company_of_a_holder(person) is None
    status: Status = json.loads(
        '{"status": "operational", "sri": {'
        '"test": {"status": "degraded", "since": "2026-11-27T19:02:11.000Z",'
        ' "checkedAt": "2026-11-27T19:30:05.000Z", "latencyMs": 3140},'
        ' "production": {"status": "unknown", "since": null, "checkedAt": null,'
        ' "latencyMs": null}}}'
    )
    assert reads_the_sri_status(status) == {"test": "degraded 3140 ms", "production": "unknown"}
    assert xml["kind"] is None
