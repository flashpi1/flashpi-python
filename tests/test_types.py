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
    CertificateUploadAuthorization,
    CertificateUploadLink,
    CertificateUploadLinkListParams,
    CertificateWarning,
    Document,
    DocumentEventType,
    DocumentListParams,
    DocumentXml,
    Environment,
    ErrorCode,
    Event,
    EventType,
    Export,
    ExportDownload,
    ExportEvent,
    ExportEventType,
    ExportListParams,
    ExportStatus,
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
    Withholding,
)
from flashpi.types._generated import (
    CertificateStatus,
    CertificateUploadLinkStatus,
    CertificateWarningCode,
    CreateWebhookEndpointEnabledEventsItem,
    DocumentFailureCode,
    EventsListQueryType,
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
    by_group += literals(AccountEventType) + literals(ExportEventType)
    assert sorted(by_group) == sorted(webhooks)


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


# Pyright refuses these assignments if a code or a type is missing from its union.
EXPORT_AND_CERTIFICATE_ERROR_CODES: list[ErrorCode] = [
    "certificate_in_use",
    "export_in_progress",
    "export_not_ready",
    "export_expired",
]
EXPORT_AND_CERTIFICATE_EVENT_TYPES: list[EventType] = [
    "certificate.deleted",
    "export.completed",
    "export.failed",
]


def test_knows_the_codes_and_events_of_exports_and_certificate_deletion() -> None:
    assert set(EXPORT_AND_CERTIFICATE_ERROR_CODES) <= set(get_args(ErrorCode))
    assert set(EXPORT_AND_CERTIFICATE_EVENT_TYPES) <= set(literals(EventType))
    assert get_args(ExportEventType) == ("export.completed", "export.failed")
    assert "certificate.deleted" in get_args(CertificateEventType)
    assert get_args(CertificateStatus) == ("processing", "accepted", "rejected", "deleted")
    statuses = ("queued", "processing", "completed", "failed", "expired")
    assert get_args(ExportStatus) == statuses


# Pyright refuses these assignments if a type is missing from its union.
CERTIFICATE_EXPIRY_EVENT_TYPES: list[CertificateEventType] = [
    "certificate.expiring",
    "certificate.expired",
]


def test_knows_the_events_of_a_certificate_that_expires_everywhere_events_are_named() -> None:
    for union in (
        CertificateEventType,
        EventType,
        EventThinType,
        EventsListQueryType,
        CreateWebhookEndpointEnabledEventsItem,
    ):
        assert set(CERTIFICATE_EXPIRY_EVENT_TYPES) <= set(literals(union))


# Pyright refuses these assignments if a code is missing from its union, or if an income tax
# withholding needed its rate.
CERTIFICATE_ERROR_CODES: list[ErrorCode] = [
    "certificate_required",
    "certificate_expired",
    "certificate_not_yet_valid",
    "certificate_blocked",
    "certificate_revoked",
]
SRI_RULE_FIELD_ERROR_CODES: list[FieldErrorCode] = [
    "final_consumer_limit_exceeded",
    "date_mismatch",
    "modified_document_not_authorized",
    "final_consumer_invoice",
    "credit_exceeds_invoice",
]
INCOME_TAX_WITHOUT_RATE: Withholding = {"tax": "income_tax", "code": "312", "taxableBase": "1.00"}


def test_knows_the_certificate_and_sri_rule_codes_and_the_optional_rate() -> None:
    assert set(CERTIFICATE_ERROR_CODES) <= set(get_args(ErrorCode))
    assert set(SRI_RULE_FIELD_ERROR_CODES) <= set(get_args(FieldErrorCode))
    assert "rate" in Withholding.__optional_keys__


def test_an_export_always_carries_every_member() -> None:
    assert Export.__required_keys__ == {
        "id",
        "issuerId",
        "environment",
        "status",
        "issueDateFrom",
        "issueDateTo",
        "documentCount",
        "processedCount",
        "xmlCount",
        "pdfCount",
        "sizeBytes",
        "failureCode",
        "createdAt",
        "startedAt",
        "completedAt",
        "expiresAt",
    }
    assert ExportDownload.__required_keys__ == {"url", "expiresAt", "filename"}
    assert ExportListParams.__optional_keys__ == {"limit", "cursor", "issuerId", "status"}
    assert ExportEvent.__required_keys__ == {"id", "type", "environment", "createdAt", "data"}


def test_a_certificate_always_carries_its_warnings() -> None:
    assert "warnings" in Certificate.__required_keys__
    assert "deletedAt" in Certificate.__required_keys__
    assert CertificateWarning.__required_keys__ == {"code", "message"}


def test_a_certificate_upload_link_always_carries_every_member() -> None:
    assert CertificateUploadLink.__required_keys__ == {
        "id",
        "issuerId",
        "environment",
        "status",
        "url",
        "attemptsLeft",
        "certificateId",
        "authorization",
        "expiresAt",
        "usedAt",
        "revokedAt",
        "createdAt",
    }
    assert get_args(CertificateUploadLinkStatus) == (
        "active",
        "verifying",
        "used",
        "expired",
        "revoked",
        "attempts_exhausted",
    )
    assert CertificateUploadAuthorization.__required_keys__ == {
        "acceptedAt",
        "version",
        "text",
        "ipAddress",
    }
    assert CertificateUploadLinkListParams.__optional_keys__ == {"limit", "cursor"}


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
    if event["type"] == "certificate.deleted":
        assert_type(event["data"], Certificate)
        assert_type(event["data"]["deletedAt"], str | None)
    if event["type"] == "certificate.expiring" or event["type"] == "certificate.expired":
        assert_type(event["data"], Certificate)
    if event["type"] == "export.completed" or event["type"] == "export.failed":
        assert_type(event, ExportEvent)
        assert_type(event["data"], Export)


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


def reads_a_certificate_upload_link(link: CertificateUploadLink) -> str | None:
    assert_type(link["status"], CertificateUploadLinkStatus)
    assert_type(link["url"], str | None)
    assert_type(link["certificateId"], str | None)
    assert_type(link["authorization"], CertificateUploadAuthorization | None)
    authorization = link["authorization"]
    return authorization["text"] if authorization else link["url"]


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


def describes_an_export(export: Export) -> str:
    assert_type(export["status"], ExportStatus)
    assert_type(export["documentCount"], int | None)
    assert_type(export["processedCount"], int)
    assert_type(export["xmlCount"], int | None)
    assert_type(export["pdfCount"], int | None)
    assert_type(export["sizeBytes"], int | None)
    assert_type(export["failureCode"], str | None)
    assert_type(export["expiresAt"], str | None)
    total = "?" if export["documentCount"] is None else str(export["documentCount"])
    return f"{export['status']} {export['processedCount']}/{total}"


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
    link: CertificateUploadLink = json.loads(
        '{"status": "active", "url": "https://x", "certificateId": null, "authorization": null}'
    )
    assert reads_a_certificate_upload_link(link) == "https://x"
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
    export: Export = json.loads(
        '{"status": "processing", "documentCount": null, "processedCount": 0, "xmlCount": null,'
        ' "pdfCount": null, "sizeBytes": null, "failureCode": null, "expiresAt": null}'
    )
    assert describes_an_export(export) == "processing 0/?"
    narrows_an_event(
        {
            "id": "1",
            "type": "export.completed",
            "environment": "live",
            "createdAt": "2026-12-02T15:05:40.000Z",
            "data": json.loads('{"status": "completed"}'),
        }
    )
