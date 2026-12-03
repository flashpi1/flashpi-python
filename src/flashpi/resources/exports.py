"""Bulk exports of an issuer's documents: a ZIP with the authorized XML and the RIDE (PDF) of each
authorized document issued between two dates, and an index.csv of every document of those dates.
Creating one needs a read_write API key; any API key of the mode reads them and gets their
download link."""

from functools import cached_property
from typing import Unpack

from flashpi._http import RequestOptions, RequestSpec, path_of
from flashpi._pagination import AsyncPaginator, ListBody, Page
from flashpi._resource import AsyncAPIResource, SyncAPIResource
from flashpi._response import async_response_wrapper, response_wrapper
from flashpi.types import CreateExport, Export, ExportDownload, ExportListParams

EXPORTS = "/v1/exports"
EXPORT = "/v1/exports/{}"
DOWNLOAD = "/v1/exports/{}/download"


# The operations, shared by both clients.


def create_export(body: CreateExport, options: RequestOptions) -> RequestSpec[Export]:
    return RequestSpec[Export](method="POST", path=EXPORTS, body=body, options=options)


def list_exports(
    params: ExportListParams | None, options: RequestOptions
) -> RequestSpec[ListBody[Export]]:
    return RequestSpec[ListBody[Export]](method="GET", path=EXPORTS, query=params, options=options)


def get_export(export_id: str, options: RequestOptions) -> RequestSpec[Export]:
    return RequestSpec[Export](method="GET", path=path_of(EXPORT, export_id), options=options)


def get_download_link(export_id: str, options: RequestOptions) -> RequestSpec[ExportDownload]:
    path = path_of(DOWNLOAD, export_id)
    return RequestSpec[ExportDownload](method="GET", path=path, options=options)


# Flashpi


class Exports(SyncAPIResource):
    """Bulk exports of an issuer's documents as a ZIP. Creating one needs a read_write API key;
    any API key of the mode reads them."""

    def create(self, body: CreateExport, **options: Unpack[RequestOptions]) -> Export:
        """Queues an export of one issuer's documents of the API key's mode issued between
        `issueDateFrom` and `issueDateTo` (calendar dates in Ecuador, both inclusive, at most one
        year, none after today). Flashpi builds it in the background (`queued`, then
        `processing`): follow it with the `export.completed` and `export.failed` events or with
        `get()`, then ask for its link with `download_link()`. An issuer has at most one export
        of each mode queued or being built (ConflictError `export_in_progress`). Exports are
        free: they use no credits."""
        return self._request(create_export(body, options))

    def list(
        self, params: ExportListParams | None = None, **options: Unpack[RequestOptions]
    ) -> Page[Export]:
        """Lists the exports of the API key's mode, newest first, optionally by issuer or
        status."""
        return self._list(list_exports(params, options))

    def get(self, export_id: str, **options: Unpack[RequestOptions]) -> Export:
        """Retrieves an export: its progress (`processedCount` of `documentCount`) and, once
        `completed`, what its ZIP holds and until when (`expiresAt`)."""
        return self._request(get_export(export_id, options))

    def download_link(self, export_id: str, **options: Unpack[RequestOptions]) -> ExportDownload:
        """A link to the ZIP of a `completed` export: `url`, `expiresAt` and `filename`. It works
        for 5 minutes (a download that started finishes): ask for a new one whenever you need
        it, until the export expires 7 days after it was built. Fetch `url` with a plain HTTP
        client and no Authorization header: the link carries its own signature, straight to
        storage, and the API key must never go there.

        ConflictError `export_not_ready` while the export is queued or being built, or when it
        failed; APIError 410 `export_expired` once its ZIP was deleted."""
        return self._request(get_download_link(export_id, options))

    @cached_property
    def with_response(self) -> "ExportsWithResponse":
        """The same methods, returning an `APIResponse` with the HTTP response and request id."""
        return ExportsWithResponse(self)


class ExportsWithResponse:
    def __init__(self, exports: Exports) -> None:
        self.create = response_wrapper(exports.create)
        self.list = response_wrapper(exports.list)
        self.get = response_wrapper(exports.get)
        self.download_link = response_wrapper(exports.download_link)


# AsyncFlashpi


class AsyncExports(AsyncAPIResource):
    """Bulk exports of an issuer's documents as a ZIP. Creating one needs a read_write API key;
    any API key of the mode reads them."""

    async def create(self, body: CreateExport, **options: Unpack[RequestOptions]) -> Export:
        """Queues an export of one issuer's documents of the API key's mode issued between
        `issueDateFrom` and `issueDateTo` (calendar dates in Ecuador, both inclusive, at most one
        year, none after today). Flashpi builds it in the background (`queued`, then
        `processing`): follow it with the `export.completed` and `export.failed` events or with
        `get()`, then ask for its link with `download_link()`. An issuer has at most one export
        of each mode queued or being built (ConflictError `export_in_progress`). Exports are
        free: they use no credits."""
        return await self._request(create_export(body, options))

    def list(
        self, params: ExportListParams | None = None, **options: Unpack[RequestOptions]
    ) -> AsyncPaginator[Export]:
        """Lists the exports of the API key's mode, newest first, optionally by issuer or
        status."""
        return self._list(list_exports(params, options))

    async def get(self, export_id: str, **options: Unpack[RequestOptions]) -> Export:
        """Retrieves an export: its progress (`processedCount` of `documentCount`) and, once
        `completed`, what its ZIP holds and until when (`expiresAt`)."""
        return await self._request(get_export(export_id, options))

    async def download_link(
        self, export_id: str, **options: Unpack[RequestOptions]
    ) -> ExportDownload:
        """A link to the ZIP of a `completed` export: `url`, `expiresAt` and `filename`. It works
        for 5 minutes (a download that started finishes): ask for a new one whenever you need
        it, until the export expires 7 days after it was built. Fetch `url` with a plain HTTP
        client and no Authorization header: the link carries its own signature, straight to
        storage, and the API key must never go there.

        ConflictError `export_not_ready` while the export is queued or being built, or when it
        failed; APIError 410 `export_expired` once its ZIP was deleted."""
        return await self._request(get_download_link(export_id, options))

    @cached_property
    def with_response(self) -> "AsyncExportsWithResponse":
        """The same methods, returning an `APIResponse` with the HTTP response and request id."""
        return AsyncExportsWithResponse(self)


class AsyncExportsWithResponse:
    def __init__(self, exports: AsyncExports) -> None:
        self.create = async_response_wrapper(exports.create)
        self.list = async_response_wrapper(exports.list)
        self.get = async_response_wrapper(exports.get)
        self.download_link = async_response_wrapper(exports.download_link)
