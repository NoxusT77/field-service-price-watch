"""A small field-service price watch with typed domain models."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping


class InfraiError(RuntimeError):
    """A business response returned by the Infrai API."""


@dataclass(frozen=True)
class WorkOrderPhoto:
    url: str
    caption: str


@dataclass(frozen=True)
class TechnicianFollowUp:
    technician: str
    note: str
    due: str


@dataclass(frozen=True)
class PriceWatchRequest:
    catalog_item: str
    competitor_domain: str
    dispatch_status: str
    photos: tuple[WorkOrderPhoto, ...] = ()
    follow_up: TechnicianFollowUp | None = None


@dataclass(frozen=True)
class PriceWatchResult:
    catalog_item: str
    competitor_urls: tuple[str, ...]
    dispatch_status: str
    follow_up_due: str | None
    scheduled_job_id: str


class InfraiClient:
    """Minimal envelope-aware client for this example's two capability groups."""

    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def _request(self, path: str, body: Mapping[str, Any]) -> Mapping[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        for attempt in range(3):
            request = urllib.request.Request(
                self.base_url + path,
                data=payload,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "X-Idempotency-Key": f"field-service-{path.replace('/', '-')}-{hash(payload)}",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    raw = response.read().decode("utf-8")
                    status = response.status
                    retry_after = response.headers.get("Retry-After")
            except urllib.error.HTTPError as error:
                raw = error.read().decode("utf-8")
                status = error.code
                retry_after = error.headers.get("Retry-After")
            except urllib.error.URLError as error:
                raise InfraiError("transport_error", {"message": str(error)}, 0) from error

            envelope = json.loads(raw)
            if not envelope.get("ok"):
                detail = envelope.get("error", {"message": "Infrai request rejected"})
                if status == 429 and attempt < 2:
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                raise InfraiError(str(detail.get("code", "request_rejected")), detail, status)
            return envelope
        raise InfraiError("request_rejected", {"message": "retry limit reached"}, 429)

    def search_competitor(self, item: str, domain: str) -> list[str]:
        envelope = self._request(
            "/v1/web/search",
            {"query": item, "max_results": 5, "include_domains": [domain], "exclude_domains": []},
        )
        results = envelope.get("data", {}).get("results", [])
        return [str(entry["url"]) for entry in results if "url" in entry]

    def schedule_check(self, callback_url: str) -> str:
        envelope = self._request(
            "/v1/cron/create",
            {"cron_expr": "0 7 * * 1-5", "task": callback_url},
        )
        return str(envelope["data"]["job_id"])


def monitor_competitor(request: PriceWatchRequest, client: InfraiClient) -> PriceWatchResult:
    """Make the business decision: schedule only a found, dispatchable watch."""
    if request.dispatch_status not in {"ready", "dispatched"}:
        raise ValueError("a price watch needs a dispatchable work order")
    urls = client.search_competitor(request.catalog_item, request.competitor_domain)
    if not urls:
        raise ValueError("no competitor catalog result found")
    callback = "https://field-service.example/check-price"
    job_id = client.schedule_check(callback)
    return PriceWatchResult(
        catalog_item=request.catalog_item,
        competitor_urls=tuple(urls),
        dispatch_status=request.dispatch_status,
        follow_up_due=request.follow_up.due if request.follow_up else None,
        scheduled_job_id=job_id,
    )


def example_request() -> PriceWatchRequest:
    return PriceWatchRequest(
        catalog_item="mobile HVAC diagnostic visit",
        competitor_domain="competitor.example",
        dispatch_status="ready",
        photos=(WorkOrderPhoto("https://photos.example/work-orders/42.jpg", "unit label"),),
        follow_up=TechnicianFollowUp("Mina", "Confirm replacement part", "2026-10-28"),
    )


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    result = monitor_competitor(example_request(), InfraiClient(key))
    print(json.dumps(asdict(result), indent=2))


if __name__ == "__main__":
    main()
