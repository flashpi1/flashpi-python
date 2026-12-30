# pyright: reportUnnecessaryTypeIgnoreComment=error
"""What a type checker sees of the resources (Node: test/types/consumer.ts).

Pyright checks this module: `assert_type` lines must hold, and every `pyright: ignore` must hide
a real error (a misuse the types refuse). The functions are only type-checked, never run.
"""

import asyncio
from typing import assert_type

from flashpi import APIResponse, AsyncFlashpi, AsyncPage, AsyncPaginator, Flashpi, Page
from flashpi.types import (
    Certificate,
    CertificateUpload,
    CertificateUploadLink,
    CompletedIssuerOnboarding,
    CreateCreditNote,
    CreateExport,
    CreateInvoice,
    CreateWithholding,
    Document,
    DocumentPayment,
    DocumentXml,
    EmissionPoint,
    Event,
    Export,
    ExportDownload,
    Issuer,
    IssuerOnboarding,
    Status,
    WebhookDeliveryDetail,
    WebhookEndpointSecret,
    WithholdingPayment,
)


def uses_the_sync_client(flashpi: Flashpi, invoice: CreateInvoice, note: CreateCreditNote) -> None:
    assert_type(flashpi.invoices.create(invoice), Document)
    assert_type(flashpi.credit_notes.create(note), Document)
    assert_type(flashpi.invoices.create(invoice, idempotency_key="order-1", timeout=90), Document)
    assert_type(flashpi.invoices.with_response.create(invoice), APIResponse[Document])
    assert_type(flashpi.documents.list({"status": "authorized", "limit": 50}), Page[Document])
    assert_type(flashpi.documents.xml("id"), DocumentXml)
    assert_type(flashpi.documents.pdf("id"), bytes)
    assert_type(flashpi.documents.send_email("id"), Document)
    assert_type(flashpi.issuers.get("id"), Issuer)
    assert_type(flashpi.issuers.delete("id"), None)
    assert_type(flashpi.issuers.with_response.list(), APIResponse[Page[Issuer]])
    assert_type(flashpi.issuers.establishments.emission_points.get("i", "e", "p"), EmissionPoint)
    upload: CertificateUpload = {"file": b"...", "password": "secret"}
    assert_type(flashpi.issuers.certificates.upload("id", upload), Certificate)
    assert_type(flashpi.issuers.certificates.delete("i", "c"), Certificate)
    links = flashpi.issuers.certificate_upload_links
    assert_type(links.create("i", idempotency_key="link-1"), CertificateUploadLink)
    assert_type(links.list("i", {"limit": 5}), Page[CertificateUploadLink])
    assert_type(links.get("i", "l"), CertificateUploadLink)
    assert_type(links.revoke("i", "l"), CertificateUploadLink)
    assert_type(links.with_response.create("i"), APIResponse[CertificateUploadLink])
    assert_type(flashpi.issuer_onboardings.create(upload), IssuerOnboarding)
    assert_type(flashpi.issuer_onboardings.complete("id"), CompletedIssuerOnboarding)
    assert_type(flashpi.webhook_endpoints.get_secret("id"), WebhookEndpointSecret)
    assert_type(flashpi.webhook_endpoints.deliveries.replay("w", "d"), WebhookDeliveryDetail)
    assert_type(flashpi.events.get("id"), Event)
    assert_type(flashpi.status.get(language="es"), Status)
    new_export: CreateExport = {
        "issuerId": "i",
        "issueDateFrom": "2026-11-01",
        "issueDateTo": "2026-11-30",
    }
    assert_type(flashpi.exports.create(new_export, idempotency_key="export-1"), Export)
    assert_type(flashpi.exports.list({"issuerId": "i", "status": "completed"}), Page[Export])
    assert_type(flashpi.exports.get("id"), Export)
    assert_type(flashpi.exports.download_link("id"), ExportDownload)
    assert_type(flashpi.exports.with_response.download_link("id"), APIResponse[ExportDownload])
    for document in flashpi.documents.list():
        assert_type(document, Document)

    flashpi.invoices.create(note)  # pyright: ignore[reportArgumentType]
    flashpi.documents.list({"state": "authorized"})  # pyright: ignore[reportArgumentType]
    flashpi.documents.list({"status": "approved"})  # pyright: ignore[reportArgumentType]
    flashpi.status.get(language="fr")  # pyright: ignore[reportArgumentType]
    flashpi.status.get(retries=1)  # pyright: ignore[reportCallIssue]
    flashpi.issuers.get()  # pyright: ignore[reportCallIssue]
    links.create("i", {})  # pyright: ignore[reportCallIssue]
    flashpi.exports.list({"status": "done"})  # pyright: ignore[reportArgumentType]
    flashpi.exports.create({"issuerId": "i"})  # pyright: ignore[reportArgumentType]


async def uses_the_async_client(flashpi: AsyncFlashpi, invoice: CreateInvoice) -> None:
    assert_type(await flashpi.invoices.create(invoice), Document)
    assert_type(await flashpi.invoices.with_response.create(invoice), APIResponse[Document])
    assert_type(flashpi.documents.list(), AsyncPaginator[Document])
    assert_type(await flashpi.documents.list(), AsyncPage[Document])
    assert_type(await flashpi.issuers.with_response.list(), APIResponse[AsyncPage[Issuer]])
    assert_type(await flashpi.documents.pdf("id"), bytes)
    assert_type(await flashpi.webhook_endpoints.delete("id"), None)
    assert_type(await flashpi.issuers.certificates.delete("i", "c"), Certificate)
    links = flashpi.issuers.certificate_upload_links
    assert_type(await links.create("i"), CertificateUploadLink)
    assert_type(links.list("i"), AsyncPaginator[CertificateUploadLink])
    assert_type(await links.get("i", "l"), CertificateUploadLink)
    assert_type(await links.revoke("i", "l"), CertificateUploadLink)
    assert_type(await flashpi.exports.get("id"), Export)
    assert_type(await flashpi.exports.download_link("id"), ExportDownload)
    assert_type(flashpi.exports.list(), AsyncPaginator[Export])
    async for export in flashpi.exports.list({"issuerId": "id"}):
        assert_type(export, Export)
    async for document in flashpi.documents.list({"issuerId": "id"}):
        assert_type(document, Document)

    await flashpi.status.get(timeout="5")  # pyright: ignore[reportArgumentType]


async def runs_with_response_calls_as_tasks(flashpi: AsyncFlashpi, invoice: CreateInvoice) -> None:
    task = asyncio.create_task(flashpi.documents.with_response.get("id"))
    assert_type(task, asyncio.Task[APIResponse[Document]])
    pages = asyncio.create_task(flashpi.issuers.with_response.list())
    assert_type(pages, asyncio.Task[APIResponse[AsyncPage[Issuer]]])
    async with asyncio.TaskGroup() as group:
        grouped = group.create_task(flashpi.invoices.with_response.create(invoice))
        assert_type(grouped, asyncio.Task[APIResponse[Document]])


def leaves_out_the_last_payments_amount(
    invoice: CreateInvoice, withholding: CreateWithholding
) -> None:
    invoice["payments"] = [{"method": "credit_card", "amount": "10.00"}, {"method": "cash"}]
    withholding["supportingDocuments"][0]["payments"] = [{"method": "other_financial_system"}]
    payment: DocumentPayment = {"method": "cash"}
    withheld: WithholdingPayment = {"method": "cash"}
    assert_type(payment.get("amount"), str | None)
    assert_type(withheld.get("amount"), str | None)

    payment["amount"] = 10.35  # pyright: ignore[reportGeneralTypeIssues]
    withheld = {"amount": "1.00"}  # pyright: ignore[reportAssignmentType]
