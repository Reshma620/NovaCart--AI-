from fastapi.testclient import TestClient
from python.api.main import app
import python.api.main as api

client = TestClient(app)


def test_home_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["project"] == "NovaCart AI"
    assert data["status"] == "online"


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "NovaCart AI API"


def test_openapi_documentation():
    response = client.get("/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert data["info"]["title"] == "NovaCart AI API"

    expected_routes = {
        "/api/analytics/overview",
        "/api/analytics/segments",
        "/api/analytics/sales",
        "/api/analytics/revenue-trends",
    }
    assert expected_routes.issubset(data["paths"].keys())


def test_overview_handles_database_failure(monkeypatch):
    def fail_query(*args, **kwargs):
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(api, "execute_query", fail_query)
    response = client.get("/api/analytics/overview")
    assert response.status_code == 500


def test_sales_handles_database_failure(monkeypatch):
    def fail_query(*args, **kwargs):
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(api, "execute_query", fail_query)
    response = client.get("/api/analytics/sales")
    assert response.status_code == 500


def test_revenue_trends_handles_database_failure(monkeypatch):
    def fail_query(*args, **kwargs):
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(api, "execute_query", fail_query)
    response = client.get("/api/analytics/revenue-trends")
    assert response.status_code == 500

from datetime import date


def test_overview_success_response(monkeypatch):
    query_results = iter([
        [{
            "total_orders": 12,
            "ordering_customers": 5,
            "recorded_order_revenue": 1234.567,
            "average_order_value": 102.8805,
        }],
        [{
            "total_customers": 8,
            "active_customers": 6,
            "inactive_customers": 2,
        }],
        [
            {"order_status": "Delivered", "total": 10},
            {"order_status": "Returned", "total": 2},
        ],
    ])

    monkeypatch.setattr(
        api, "execute_query", lambda *args, **kwargs: next(query_results)
    )

    response = client.get("/api/analytics/overview")

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "success"
    assert data["source"] == "novacart_db"
    assert data["orders"]["total_orders"] == 12
    assert data["orders"]["ordering_customers"] == 5
    assert data["orders"]["recorded_order_revenue"] == 1234.57
    assert data["customers"]["total_customers"] == 8
    assert data["customers"]["active_customers"] == 6
    assert data["orders"]["status_breakdown"][0]["order_status"] == "Delivered"
    assert "not verified net profit" in data["notes"][1].lower()


def test_sales_success_response(monkeypatch):
    query_results = iter([
        [{
            "total_orders": 12,
            "total_revenue": 1234.567,
            "average_order_value": 102.8805,
            "first_order_date": date(2026, 1, 1),
            "last_order_date": date(2026, 1, 3),
        }],
        [
            {
                "sales_date": date(2026, 1, 1),
                "total_orders": 5,
                "revenue": 500.50,
            },
            {
                "sales_date": date(2026, 1, 2),
                "total_orders": 7,
                "revenue": 734.067,
            },
        ],
        [{
            "order_status": "Delivered",
            "total_orders": 10,
            "revenue": 1100.00,
        }],
    ])

    monkeypatch.setattr(
        api, "execute_query", lambda *args, **kwargs: next(query_results)
    )

    response = client.get("/api/analytics/sales")

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "success"
    assert data["summary"]["total_orders"] == 12
    assert data["summary"]["total_revenue"] == 1234.57
    assert data["summary"]["first_order_date"] == "2026-01-01"
    assert len(data["daily_sales"]) == 2
    assert data["daily_sales"][0]["total_orders"] == 5
    assert data["order_status_breakdown"][0]["order_status"] == "Delivered"
    assert "not equivalent to net profit" in data["notes"][2].lower()


def test_revenue_trends_success_response(monkeypatch):
    def fake_query(*args, **kwargs):
        return [
            {
                "month": "2026-01",
                "total_orders": 12,
                "revenue": 1234.57,
            },
            {
                "month": "2026-02",
                "total_orders": 15,
                "revenue": 1800.25,
            },
        ]

    monkeypatch.setattr(api, "execute_query", fake_query)

    response = client.get("/api/analytics/revenue-trends")

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "success"
    assert data["source"] == "novacart_db"
    assert len(data["data"]) == 2
    assert data["data"][0]["month"] == "2026-01"
    assert data["data"][0]["total_orders"] == 12
    assert data["data"][1]["revenue"] == 1800.25

def configure_segments_csv(monkeypatch, tmp_path, content=None):
    fake_main = tmp_path / "python" / "api" / "main.py"
    csv_path = (
        fake_main.parent.parent
        / "data"
        / "processed"
        / "customer_rfm_segments.csv"
    )

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(api, "__file__", str(fake_main))

    if content is not None:
        csv_path.write_text(content, encoding="utf-8")

    return csv_path


def test_segments_file_missing(monkeypatch, tmp_path):
    configure_segments_csv(monkeypatch, tmp_path)

    response = client.get("/api/analytics/segments")

    assert response.status_code == 404
    assert response.json()["detail"] == "Customer segmentation CSV not found."


def test_segments_empty_csv(monkeypatch, tmp_path):
    configure_segments_csv(
        monkeypatch,
        tmp_path,
        "customer_id,segment\n",
    )

    response = client.get("/api/analytics/segments")

    assert response.status_code == 200
    assert response.json()["total_customers"] == 0
    assert response.json()["segment_column"] is None
    assert response.json()["segments"] == []


def test_segments_counts_and_percentages(monkeypatch, tmp_path):
    configure_segments_csv(
        monkeypatch,
        tmp_path,
        "customer_id, Segment \n"
        "1,Champions\n"
        "2,At Risk\n"
        "3,Champions\n"
        "4,\n",
    )

    response = client.get("/api/analytics/segments")

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "success"
    assert data["total_customers"] == 4
    assert data["segment_column"] == " Segment "

    segments = {item["name"]: item for item in data["segments"]}

    assert segments["Champions"]["customers"] == 2
    assert segments["Champions"]["percentage"] == 50.0
    assert segments["At Risk"]["customers"] == 1
    assert segments["At Risk"]["percentage"] == 25.0
    assert segments["Unknown"]["customers"] == 1
    assert segments["Unknown"]["percentage"] == 25.0


def test_segments_missing_segment_column(monkeypatch, tmp_path):
    configure_segments_csv(
        monkeypatch,
        tmp_path,
        "customer_id,name\n1,Customer A\n",
    )

    response = client.get("/api/analytics/segments")

    assert response.status_code == 500
    assert "No recognized segment column" in response.json()["detail"]


def test_segments_unreadable_csv(monkeypatch, tmp_path):
    csv_path = configure_segments_csv(
        monkeypatch,
        tmp_path,
        "customer_id,segment\n1,Champions\n",
    )

    original_open = api.Path.open

    def fail_open(path_obj, *args, **kwargs):
        if path_obj == csv_path:
            raise OSError("Simulated file read failure")
        return original_open(path_obj, *args, **kwargs)

    monkeypatch.setattr(api.Path, "open", fail_open)

    response = client.get("/api/analytics/segments")

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Could not read segmentation CSV: OSError"
    )


def test_db_connection_requires_password(monkeypatch):
    monkeypatch.delenv("NOVACART_DB_PASSWORD", raising=False)

    try:
        api.get_db_connection()
        assert False, "Expected missing database password to raise RuntimeError"
    except RuntimeError as exc:
        assert "NOVACART_DB_PASSWORD" in str(exc)


def test_execute_query_returns_rows_and_closes_resources(monkeypatch):
    class FakeCursor:
        def __init__(self):
            self.closed = False
            self.executed_query = None
            self.executed_params = None

        def execute(self, query, params):
            self.executed_query = query
            self.executed_params = params

        def fetchall(self):
            return [{"total_orders": 42}]

        def close(self):
            self.closed = True

    class FakeConnection:
        def __init__(self):
            self.cursor_instance = FakeCursor()
            self.closed = False

        def cursor(self, dictionary=False):
            assert dictionary is True
            return self.cursor_instance

        def is_connected(self):
            return True

        def close(self):
            self.closed = True

    fake_connection = FakeConnection()
    monkeypatch.setattr(
        api,
        "get_db_connection",
        lambda: fake_connection,
    )

    rows = api.execute_query("SELECT 42", None)

    assert rows == [{"total_orders": 42}]
    assert fake_connection.cursor_instance.executed_query == "SELECT 42"
    assert fake_connection.cursor_instance.executed_params == ()
    assert fake_connection.cursor_instance.closed is True
    assert fake_connection.closed is True


def test_execute_query_closes_resources_after_query_failure(monkeypatch):
    class FakeCursor:
        closed = False

        def execute(self, query, params):
            raise ValueError("Simulated query failure")

        def close(self):
            self.closed = True

    class FakeConnection:
        def __init__(self):
            self.cursor_instance = FakeCursor()
            self.closed = False

        def cursor(self, dictionary=False):
            return self.cursor_instance

        def is_connected(self):
            return True

        def close(self):
            self.closed = True

    fake_connection = FakeConnection()
    monkeypatch.setattr(
        api,
        "get_db_connection",
        lambda: fake_connection,
    )

    import pytest

    with pytest.raises(ValueError, match="Simulated query failure"):
        api.execute_query("SELECT invalid", None)

    assert fake_connection.cursor_instance.closed is True
    assert fake_connection.closed is True
