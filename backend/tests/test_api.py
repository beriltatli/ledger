"""HTTP-level behaviour: status codes, error format, pagination, filters and permissions."""

import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

Register = Callable[[str], dict[str, str]]
API = "/api/v1"


class Api:
    """The starter accounts of one registered user, plus shortcuts."""

    def __init__(self, client: TestClient, headers: dict[str, str]) -> None:
        self.client = client
        self.headers = headers
        self.accounts = {a["name"]: a["id"] for a in self.get("/accounts")["items"]}
        self.categories = {c["name"]: c["id"] for c in self.get("/categories")["items"]}

    def request(self, method: str, path: str, **kwargs: Any) -> Any:  # noqa: ANN401
        return self.client.request(method, API + path, headers=self.headers, **kwargs)

    def get(self, path: str, **params: object) -> Any:  # noqa: ANN401
        response = self.request("GET", path, params=params)
        assert response.status_code == 200, response.text
        return response.json()

    def expense(
        self, day: str, amount: int, category: str = "Groceries", text: str = "Shop"
    ) -> Any:  # noqa: ANN401
        return {
            "date": day,
            "description": text,
            "entries": [
                {
                    "account_id": self.accounts["Expenses"],
                    "category_id": self.categories[category],
                    "debit_minor": amount,
                },
                {"account_id": self.accounts["Cash"], "credit_minor": amount},
            ],
        }

    def post_expense(self, *args: Any, **kwargs: Any) -> int:  # noqa: ANN401
        response = self.request("POST", "/transactions", json=self.expense(*args, **kwargs))
        assert response.status_code == 201, response.text
        return int(response.json()["id"])


@pytest.fixture
def api(client: TestClient, register: Register) -> Api:
    return Api(client, register("ada@example.com"))


class TestErrors:
    def test_unbalanced_transaction_is_a_clear_422(self, api: Api) -> None:
        body = api.expense("2026-01-01", 1000)
        body["entries"][1]["credit_minor"] = 900
        response = api.request("POST", "/transactions", json=body)
        assert response.status_code == 422
        assert response.json() == {
            "code": "unbalanced_transaction",
            "detail": "Transaction is not balanced: debits are ₺10,00 but credits are ₺9,00",
        }

    @pytest.mark.parametrize("amount", [10.5, 10.0, "10", -1, 10**14])
    def test_amounts_must_be_integer_minor_units(self, api: Api, amount: object) -> None:
        body = api.expense("2026-01-01", 1000)
        body["entries"][0]["debit_minor"] = amount
        response = api.request("POST", "/transactions", json=body)
        assert (response.status_code, response.json()["code"]) == (422, "validation_error")
        assert "entries.0.debit_minor" in response.json()["detail"]

    def test_not_found(self, api: Api) -> None:
        response = api.request("GET", "/accounts/999")
        assert (response.status_code, response.json()) == (
            404,
            {"code": "not_found", "detail": "Account 999 was not found"},
        )


class TestTransactions:
    def test_crud(self, api: Api) -> None:
        item_id = api.post_expense("2026-01-01", 1000)
        path = f"/transactions/{item_id}"
        assert api.get(path)["amount_minor"] == 1000
        updated = api.request("PUT", path, json=api.expense("2026-01-02", 500, "Rent"))
        assert (updated.status_code, updated.json()["date"]) == (200, "2026-01-02")
        assert api.request("DELETE", path).status_code == 204
        assert api.request("GET", path).status_code == 404

    def test_pagination_is_stable_and_complete(self, api: Api) -> None:
        ids = {api.post_expense("2026-01-01", n) for n in range(1, 6)}
        pages = [api.get("/transactions", page=n, page_size=2) for n in (1, 2, 3, 4)]
        assert [len(page["items"]) for page in pages] == [2, 2, 1, 0]
        assert {item["id"] for page in pages for item in page["items"]} == ids
        assert (pages[0]["total"], pages[0]["pages"]) == (5, 3)
        for bad in ({"page": 0}, {"page_size": 201}):
            assert api.request("GET", "/transactions", params=bad).status_code == 422

    def test_sorting(self, api: Api) -> None:
        api.post_expense("2026-01-02", 300, text="b")
        api.post_expense("2026-01-01", 100, text="c")
        api.post_expense("2026-01-03", 200, text="a")

        def amounts(sort: str) -> list[int]:
            return [t["amount_minor"] for t in api.get("/transactions", sort=sort)["items"]]

        assert amounts("date") == [100, 300, 200]
        assert amounts("-date") == [200, 300, 100]
        assert amounts("amount") == [100, 200, 300]
        assert amounts("-description") == [100, 300, 200]
        assert api.request("GET", "/transactions?sort=password").status_code == 422

    def test_filters(self, api: Api) -> None:
        api.post_expense("2026-01-01", 1, "Groceries", "Migros")
        api.post_expense("2026-01-31", 2, "Rent", "January rent")
        api.post_expense("2026-02-01", 3, "Groceries", "100% juice")

        def amounts(**filters: object) -> list[int]:
            page = api.get("/transactions", sort="date", **filters)
            assert page["total"] == len(page["items"])
            return [t["amount_minor"] for t in page["items"]]

        assert amounts(date_from="2026-01-01", date_to="2026-01-31") == [1, 2]
        assert amounts(category_id=api.categories["Groceries"]) == [1, 3]
        assert amounts(account_id=api.accounts["Cash"]) == [1, 2, 3]
        assert amounts(account_id=api.accounts["Bank Account"]) == []
        assert amounts(search="mig") == [1]
        assert amounts(search="%") == [3]  # wildcards are literal
        assert amounts(search="r", category_id=api.categories["Rent"]) == [2]

    @pytest.mark.parametrize("search", ["migros", "MIGROS", "şişli", "sisli", "MİGROS Ş"])
    def test_search_ignores_turkish_case_and_diacritics(self, api: Api, search: str) -> None:
        item_id = api.post_expense("2026-01-01", 1, text="Kahve")
        assert api.get("/transactions", search=search)["total"] == 0
        body = api.expense("2026-01-01", 1, text="MİGROS ŞİŞLİ")
        api.request("PUT", f"/transactions/{item_id}", json=body)
        assert api.get("/transactions", search=search)["total"] == 1


class TestAccountsAndCategories:
    def test_account_lifecycle(self, api: Api) -> None:
        body = {"name": "Savings", "type": "asset", "opening_balance_minor": 5000}
        created = api.request("POST", "/accounts", json=body)
        assert (created.status_code, created.json()["balance_minor"]) == (201, 5000)
        assert created.json()["currency"] == "TRY"
        path = f"/accounts/{created.json()['id']}"
        assert api.request("DELETE", path).status_code == 409
        assert api.request("PATCH", path, json={"is_archived": True}).status_code == 200
        names = [a["name"] for a in api.get("/accounts", type="asset")["items"]]
        assert "Savings" not in names
        assert api.get("/accounts", type="asset", include_archived=True)["total"] == 3
        assert api.get("/accounts", currency="USD")["total"] == 0

    def test_category_lifecycle(self, api: Api) -> None:
        created = api.request("POST", "/categories", json={"name": " Pets ", "kind": "expense"})
        assert (created.status_code, created.json()["name"]) == (201, "Pets")
        path = f"/categories/{created.json()['id']}"
        assert api.request("PATCH", path, json={"name": "Rent"}).status_code == 409
        assert api.request("PATCH", path, json={"name": "Cats"}).json()["name"] == "Cats"
        assert api.get(path)["name"] == "Cats"
        assert api.request("DELETE", path).status_code == 204
        assert api.get("/categories", kind="income")["total"] == 2

    def test_used_category_cannot_be_deleted(self, api: Api) -> None:
        api.post_expense("2026-01-01", 1)
        path = f"/categories/{api.categories['Groceries']}"
        assert api.request("DELETE", path).status_code == 409


def test_budget_flow(api: Api) -> None:
    body = {"category_id": api.categories["Groceries"], "month": "2026-01-15", "limit_minor": 100}
    created = api.request("POST", "/budgets", json=body)
    assert (created.status_code, created.json()["month"]) == (201, "2026-01-01")
    api.post_expense("2026-01-31", 150)
    path = f"/budgets/{created.json()['id']}"
    assert api.get(path)["is_over_budget"] is True
    assert api.request("PATCH", path, json={"limit_minor": 150}).json()["is_over_budget"] is False
    copied = api.request(
        "POST", "/budgets/copy", json={"from_month": "2026-01-01", "to_month": "2026-02-01"}
    )
    assert copied.json() == {"created": 1}
    february = api.get("/budgets", month="2026-02-10")["items"]
    assert [item["spent_minor"] for item in february] == [0]
    assert api.request("DELETE", path).status_code == 204


def test_recurring_flow(api: Api) -> None:
    body = {
        "description": "Rent",
        "frequency": "monthly",
        "amount_minor": 1000,
        "debit_account_id": api.accounts["Expenses"],
        "credit_account_id": api.accounts["Cash"],
        "category_id": api.categories["Rent"],
        "start_date": "2026-01-01",
    }
    created = api.request("POST", "/recurring", json=body)
    assert created.status_code == 201
    path = f"/recurring/{created.json()['id']}"
    run = "/recurring/run?as_of=2026-03-01"
    assert len(api.request("POST", run).json()["created_transaction_ids"]) == 3
    assert api.request("POST", run).json()["created_transaction_ids"] == []
    assert api.get("/transactions")["total"] == 3
    assert api.get(path)["next_date"] == "2026-04-01"
    assert api.request("PATCH", path, json={"is_active": False}).json()["next_date"] is None
    assert api.get("/recurring")["total"] == 1
    assert api.request("DELETE", path).status_code == 204


def test_csv_import_flow(api: Api) -> None:
    content = "Tarih;Açıklama;Tutar\n05.01.2026;Migros;-1.234,56\n".encode("cp1254")
    files = {"file": ("statement.csv", content, "text/csv")}
    inspected = api.request("POST", "/imports/csv/inspect", files=files).json()
    options = {
        "account_id": api.accounts["Bank Account"],
        "income_account_id": api.accounts["Income"],
        "expense_account_id": api.accounts["Expenses"],
        "delimiter": inspected["delimiter"],
        "columns": inspected["suggested_columns"],
        "row_categories": {"2": api.categories["Groceries"]},
    }
    form = {"files": files, "data": {"options": json.dumps(options)}}
    preview = api.request("POST", "/imports/csv/preview", **form).json()
    assert preview["rows"][0]["amount_minor"] == -123456
    assert api.get("/transactions")["total"] == 0
    assert api.request("POST", "/imports/csv/commit", **form).json()["imported"] == 1
    assert api.request("POST", "/imports/csv/commit", **form).json()["skipped_duplicates"] == 1
    assert api.get(f"/accounts/{options['account_id']}")["balance_minor"] == -123456

    broken = {"files": files, "data": {"options": json.dumps(options | {"columns": {}})}}
    response = api.request("POST", "/imports/csv/preview", **broken)
    assert (response.status_code, response.json()["code"]) == (422, "validation_error")


def test_reports_and_exports(api: Api) -> None:
    api.post_expense("2026-01-10", 12345, text="Çay")
    period = {"date_from": "2026-01-01", "date_to": "2026-01-31"}
    assert api.get("/reports/income-expense", **period)["months"][0]["expense_minor"] == 12345
    assert api.get("/reports/spending-by-category", **period)["total_minor"] == 12345
    assert api.get("/reports/net-worth", **period)["points"][0]["net_worth_minor"] == -12345
    for name in ("income-expense", "spending-by-category", "net-worth", "transactions"):
        response = api.request("GET", f"/reports/{name}/export", params=period)
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        assert f'filename="{name}.csv"' in response.headers["content-disposition"]
        assert "123.45" in response.content.decode("utf-8-sig")
    assert "Çay" in response.content.decode("utf-8-sig")


class TestPermissions:
    def test_every_endpoint_requires_a_token(self, client: TestClient) -> None:
        public = {"/api/v1/auth/register", "/api/v1/auth/login", "/health"}
        checked = 0
        for path, operations in client.get("/openapi.json").json()["paths"].items():
            if path in public:
                continue
            for method in operations:
                response = client.request(method, path.replace("{", "").replace("}", ""))
                assert response.status_code == 401, f"{method} {path}"
                assert response.headers["www-authenticate"] == "Bearer"
                checked += 1
        assert checked > 30

    def test_users_cannot_reach_each_others_data(self, api: Api, register: Register) -> None:
        transaction = api.post_expense("2026-01-01", 100)
        groceries, cash = api.categories["Groceries"], api.accounts["Cash"]
        budget = api.request(
            "POST",
            "/budgets",
            json={"category_id": groceries, "month": "2026-01-01", "limit_minor": 5},
        ).json()["id"]
        rule_body = {
            "description": "x",
            "frequency": "weekly",
            "amount_minor": 1,
            "debit_account_id": api.accounts["Expenses"],
            "credit_account_id": cash,
            "start_date": "2026-01-01",
        }
        rule = api.request("POST", "/recurring", json=rule_body).json()["id"]

        eve = Api(api.client, register("eve@example.com"))
        attempts = [
            ("GET", f"/accounts/{cash}", None),
            ("PATCH", f"/accounts/{cash}", {"name": "stolen"}),
            ("DELETE", f"/accounts/{cash}", None),
            ("GET", f"/categories/{groceries}", None),
            ("PATCH", f"/categories/{groceries}", {"name": "stolen"}),
            ("DELETE", f"/categories/{groceries}", None),
            ("GET", f"/transactions/{transaction}", None),
            ("PUT", f"/transactions/{transaction}", eve.expense("2026-01-01", 1)),
            ("DELETE", f"/transactions/{transaction}", None),
            ("GET", f"/budgets/{budget}", None),
            ("PATCH", f"/budgets/{budget}", {"limit_minor": 1}),
            ("DELETE", f"/budgets/{budget}", None),
            ("GET", f"/recurring/{rule}", None),
            ("PATCH", f"/recurring/{rule}", {"amount_minor": 1}),
            ("DELETE", f"/recurring/{rule}", None),
            # Referring to someone else's ids in a body
            ("POST", "/transactions", api.expense("2026-01-01", 1)),
            ("POST", "/recurring", rule_body),
            (
                "POST",
                "/budgets",
                {"category_id": groceries, "month": "2026-01-01", "limit_minor": 1},
            ),
        ]
        for method, path, body in attempts:
            response = eve.request(method, path, json=body)
            assert response.status_code == 404, f"{method} {path}: {response.text}"

        assert eve.get("/transactions")["total"] == 0
        assert eve.get("/transactions", account_id=cash)["total"] == 0
        assert eve.request("POST", "/recurring/run").json()["created_transaction_ids"] == []
        assert api.get(f"/transactions/{transaction}")["amount_minor"] == 100
        assert api.get(f"/accounts/{cash}")["name"] == "Cash"


def test_health_and_docs(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
