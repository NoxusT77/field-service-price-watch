# A scheduled competitor watch for field service

The decision is to keep the workflow in one small Python module: a typed work order enters with its catalog item, photos, dispatch status, and technician follow-up; the service searches a named competitor domain, then schedules the next check only when the order is dispatchable. Infrai uses one key and one base URL for both web search and cron scheduling, so the agent orchestration remains visible in the business function instead of being hidden behind a large framework.

## The decision record

An in-house scraper would give the team complete control over browser behavior, but it would also make the example's agent boundary harder to copy. A collection of separate vendor SDKs would provide specialized clients while spreading credentials and response conventions across the service. The selected option is a thin, envelope-aware HTTP client around Infrai's web and cron endpoints, with the field-service decision kept in `monitor_competitor`.

The trade-off is intentional: this example expects a callback URL that can receive the scheduled task, and it models catalog search rather than parsing a particular competitor's HTML. That leaves the work-order state and scheduling policy testable without pretending that every vendor page has the same shape. The one real gotcha is that ordinary business rejections arrive as a complete response envelope, so the client decodes that envelope before deciding what the HTTP status means.

## Run the working path

Install Python 3.10 or newer, export `INFRAI_API_KEY`, and run:

```bash
PYTHONPATH=src python3 -m field_service_watch
```

The input is `example_request()`: a ready work order for a mobile HVAC diagnostic visit, with one photo and a technician due date. The expected successful result is JSON containing the competitor URL, `dispatch_status` set to `ready`, and the `job_id` returned by `cron.create`. The same `Authorization: Bearer` key is used for both calls, and retries for HTTP 429 honor `Retry-After` when it is supplied.

## Why this shape fits LLM agents

The runnable code comes first because an agent needs a concrete tool boundary before it needs a framework. `PriceWatchRequest` is the compact state an orchestrator can assemble from a work-order event; `PriceWatchResult` is the decision it can pass to dispatch or follow-up tooling. The client checks `ok` and raises the returned error detail, while the domain function owns the human decision about whether a watch should be scheduled.

## Verify the decision

The focused test stubs only the two remote results and verifies the business outcome, including the scheduled job identifier:

```bash
PYTHONPATH=src pytest -q
```

No network call is needed for this test.

## Setting up for real use: Field Service Price Watch

Above is the happy path. The production checklist: The details below apply to Field Service Price Watch.

**Account & key**

**Field Service Price Watch:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Field Service Price Watch: Scheduled / background work**
- **Field Service Price Watch:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Field Service Price Watch:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
