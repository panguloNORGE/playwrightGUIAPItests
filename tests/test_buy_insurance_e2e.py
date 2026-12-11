"""End-to-end tests: the customer buys car insurance in the web app.

The main test mixes GUI steps (the customer) with an API call (the bank paying
the invoice), and follows one business process across three systems:
customer web -> policy system -> payments -> policy system -> customer web.
"""

from playwright.sync_api import Page, expect


def fill_quote_form(page: Page, urls, name="Kari Nordmann", age="30", coverage="partial"):
    page.goto(urls["web"])
    page.get_by_test_id("customer-name").fill(name)
    page.get_by_test_id("driver-age").fill(age)
    page.get_by_test_id("car-model").fill("Volvo XC40")
    page.get_by_test_id("coverage").select_option(coverage)
    page.get_by_test_id("get-price").click()


def test_customer_buys_policy_and_pays(page: Page, api, urls):
    # 1. Customer gets a price in the web app
    fill_quote_form(page, urls, coverage="partial")
    expect(page.get_by_test_id("quote-premium")).to_have_text("5000")

    # 2. Customer buys; the policy system creates the policy and bills it
    page.get_by_test_id("buy").click()
    expect(page.get_by_test_id("policy-status")).to_have_text("Awaiting payment")
    policy_id = page.get_by_test_id("policy-id").inner_text()

    # 3. The bank pays the invoice (simulated with an API call to payments)
    invoices = api.get(f"{urls['payments']}/invoices", params={"policy_id": policy_id}).json()
    assert len(invoices) == 1, "exactly one invoice should be created per new policy"
    api.post(f"{urls['payments']}/invoices/{invoices[0]['invoice_id']}/pay")

    # 4. The payment status came back, and the customer sees an active policy
    page.reload()
    expect(page.get_by_test_id("policy-status")).to_have_text("Active")


def test_young_driver_sees_higher_price(page: Page, urls):
    fill_quote_form(page, urls, age="22", coverage="full")
    expect(page.get_by_test_id("quote-premium")).to_have_text("12000")


def test_driver_under_18_gets_error_message(page: Page, urls):
    fill_quote_form(page, urls, age="17")
    expect(page.get_by_test_id("error")).to_contain_text("at least 18")
