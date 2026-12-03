from field_service_watch import InfraiClient, PriceWatchRequest, monitor_competitor


class DemoClient(InfraiClient):
    def __init__(self) -> None:
        super().__init__("test-key")

    def search_competitor(self, item: str, domain: str) -> list[str]:
        assert item == "generator inspection"
        assert domain == "rival.example"
        return ["https://rival.example/generator-inspection"]

    def schedule_check(self, callback_url: str) -> str:
        assert callback_url.endswith("/check-price")
        return "job-42"


def test_ready_work_order_produces_a_scheduled_watch() -> None:
    result = monitor_competitor(
        PriceWatchRequest("generator inspection", "rival.example", "ready"),
        DemoClient(),
    )
    assert result.competitor_urls == ("https://rival.example/generator-inspection",)
    assert result.scheduled_job_id == "job-42"
