"""API tests: the policy system's rules and its integration with payments."""

import pytest


def get_quote(api, urls, coverage="full", driver_age=30):
    return api.post(f"{urls['policy']}/quotes",
                    data={"coverage": coverage, "driver_age": driver_age, "car_model": "Tesla Model 3"})


@pytest.mark.parametrize("coverage, expected", [("liability", 3000), ("partial", 5000), ("full", 8000)])
def test_premium_for_each_coverage(api, urls, coverage, expected):
    response = get_quote(api, urls, coverage=coverage)
    assert response.status == 201
    assert response.json()["premium"] == expected


@pytest.mark.parametrize("driver_age, expected", [
    (18, 12000),   # youngest allowed driver pays 50 % more
    (24, 12000),   # last age with the surcharge
    (25, 8000),    # first age without it
])
def test_young_driver_surcharge_boundary(api, urls, driver_age, expected):
    response = get_quote(api, urls, coverage="full", driver_age=driver_age)
    assert response.json()["premium"] == expected


def test_driver_under_18_is_rejected(api, urls):
    response = get_quote(api, urls, driver_age=17)
    assert response.status == 400
    assert "at least 18" in response.json()["error"]


def test_unknown_coverage_is_rejected(api, urls):
    response = get_quote(api, urls, coverage="platinum")
    assert response.status == 400


def test_new_policy_creates_matching_invoice(api, urls):
    """Integration: policy system -> payments."""
    quote = get_quote(api, urls, coverage="partial").json()

    response = api.post(f"{urls['policy']}/policies",
                        data={"quote_id": quote["quote_id"], "customer_name": "Kari Nordmann"})
    assert response.status == 201
    policy = response.json()
    assert policy["status"] == "awaiting_payment"

    invoices = api.get(f"{urls['payments']}/invoices", params={"policy_id": policy["policy_id"]}).json()
    assert len(invoices) == 1
    assert invoices[0]["amount"] == policy["premium"]
    assert invoices[0]["status"] == "unpaid"


def test_payment_activates_policy(api, urls):
    """Integration: payments -> policy system (payment status comes back)."""
    quote = get_quote(api, urls).json()
    policy = api.post(f"{urls['policy']}/policies",
                      data={"quote_id": quote["quote_id"], "customer_name": "Ola Nordmann"}).json()

    paid = api.post(f"{urls['payments']}/invoices/{policy['invoice_id']}/pay").json()
    assert paid["policy_system_notified"] is True

    policy_after = api.get(f"{urls['policy']}/policies/{policy['policy_id']}").json()
    assert policy_after["status"] == "active"
