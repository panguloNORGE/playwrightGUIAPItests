"""Mock customer web app: buy car insurance online and see your policy.

Pages
  GET  /                  quote form
  POST /quote             shows the price (calls the policy system)
  POST /buy               creates the policy (calls the policy system)
  GET  /policy/<id>       shows the policy and its status

Every element a test needs has a data-testid attribute.
"""

import os
from html import escape

from services.common import Handler, call_service, run

POLICY_URL = os.environ.get("POLICY_URL", "http://localhost:8001")

STATUS_TEXT = {
    "awaiting_payment": "Awaiting payment",
    "active": "Active",
    "billing_failed": "Billing failed",
}

COVERAGE_TEXT = {"liability": "Liability", "partial": "Partial cover", "full": "Full cover"}


def page(title, body):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{escape(title)} – Demo Forsikring</title>
<style>
 body {{ font-family: system-ui, sans-serif; max-width: 520px; margin: 40px auto; padding: 0 16px; }}
 label {{ display: block; margin-top: 12px; }}
 input, select {{ width: 100%; padding: 6px; margin-top: 4px; }}
 button {{ margin-top: 16px; padding: 8px 16px; }}
 .error {{ color: #b00020; }}
</style></head>
<body><h1>Demo Forsikring</h1><h2>{escape(title)}</h2>{body}</body></html>"""


def quote_form(error=""):
    error_html = f'<p class="error" data-testid="error">{escape(error)}</p>' if error else ""
    options = "".join(f'<option value="{k}">{v}</option>' for k, v in COVERAGE_TEXT.items())
    return page("Car insurance", f"""{error_html}
<form method="post" action="/quote">
  <label>Your name <input name="customer_name" data-testid="customer-name" required></label>
  <label>Driver age <input name="driver_age" type="number" data-testid="driver-age" required></label>
  <label>Car model <input name="car_model" data-testid="car-model"></label>
  <label>Coverage <select name="coverage" data-testid="coverage">{options}</select></label>
  <button type="submit" data-testid="get-price">Get price</button>
</form>""")


class WebHandler(Handler):
    service_name = "customer-web"

    def do_GET(self):
        parts = self.path_parts()
        if parts == ["health"]:
            return self.send_json(200, {"status": "ok"})
        if parts == []:
            return self.send_html(200, quote_form())
        if len(parts) == 2 and parts[0] == "policy":
            return self.show_policy(parts[1])
        self.send_html(404, page("Not found", "<p>Page not found.</p>"))

    def do_POST(self):
        parts = self.path_parts()
        form = self.read_form()
        if parts == ["quote"]:
            return self.quote(form)
        if parts == ["buy"]:
            return self.buy(form)
        self.send_html(404, page("Not found", "<p>Page not found.</p>"))

    def quote(self, form):
        status, quote = call_service(f"{POLICY_URL}/quotes", "POST", {
            "coverage": form.get("coverage"),
            "driver_age": form.get("driver_age"),
            "car_model": form.get("car_model", ""),
        })
        if status != 201:
            return self.send_html(400, quote_form(quote.get("error", "Could not get a price")))

        name = escape(form.get("customer_name", ""))
        self.send_html(200, page("Your price", f"""
<p>Coverage: <span data-testid="quote-coverage">{COVERAGE_TEXT[quote['coverage']]}</span></p>
<p>Price per year: <strong data-testid="quote-premium">{quote['premium']}</strong> kr</p>
<form method="post" action="/buy">
  <input type="hidden" name="quote_id" value="{escape(quote['quote_id'])}">
  <input type="hidden" name="customer_name" value="{name}">
  <button type="submit" data-testid="buy">Buy insurance</button>
</form>"""))

    def buy(self, form):
        status, policy = call_service(f"{POLICY_URL}/policies", "POST", {
            "quote_id": form.get("quote_id"),
            "customer_name": form.get("customer_name"),
        })
        if status == 201 or (status == 502 and policy.get("policy_id")):
            return self.redirect(f"/policy/{policy['policy_id']}")
        self.send_html(400, quote_form(policy.get("error", "Could not create the policy")))

    def show_policy(self, policy_id):
        status, policy = call_service(f"{POLICY_URL}/policies/{policy_id}")
        if status != 200:
            return self.send_html(404, page("Not found", '<p data-testid="error">Policy not found.</p>'))
        self.send_html(200, page("Your policy", f"""
<p>Policy number: <span data-testid="policy-id">{escape(policy['policy_id'])}</span></p>
<p>Name: <span data-testid="policy-name">{escape(policy['customer_name'])}</span></p>
<p>Coverage: <span data-testid="policy-coverage">{COVERAGE_TEXT[policy['coverage']]}</span></p>
<p>Price per year: <span data-testid="policy-premium">{policy['premium']}</span> kr</p>
<p>Status: <strong data-testid="policy-status">{STATUS_TEXT.get(policy['status'], policy['status'])}</strong></p>"""))


if __name__ == "__main__":
    run(WebHandler, 8000)
