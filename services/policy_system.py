"""Mock policy system: quotes, policies and payment events.

Plays the role of the core insurance platform (the old policy system, or Axon).

Endpoints
  GET  /health
  POST /quotes            {"coverage": "liability|partial|full", "driver_age": 30, "car_model": "..."}
  POST /policies          {"quote_id": "Q-1", "customer_name": "Kari Nordmann"}
  GET  /policies/<id>
  POST /payment-events    {"policy_id": "...", "invoice_id": "...", "status": "paid"}  (called by payments)
  POST /reset             clears all data (test helper)

Premium rules (per year, NOK)
  liability 3000, partial 5000, full 8000
  drivers under 25 pay 50 % more
  drivers under 18 cannot get a quote
"""

import os
import threading

from services.common import Counter, Handler, call_service, run

PAYMENTS_URL = os.environ.get("PAYMENTS_URL", "http://localhost:8002")

BASE_PRICES = {"liability": 3000, "partial": 5000, "full": 8000}
YOUNG_DRIVER_AGE = 25
YOUNG_DRIVER_FACTOR = 1.5
MIN_AGE = 18

lock = threading.Lock()
quotes, policies = {}, {}
quote_ids, policy_ids = Counter("Q", 0), Counter("POL", 1000)


def calculate_premium(coverage, driver_age):
    premium = BASE_PRICES[coverage]
    if driver_age < YOUNG_DRIVER_AGE:
        premium = premium * YOUNG_DRIVER_FACTOR
    return int(premium)


class PolicyHandler(Handler):
    service_name = "policy-system"

    def do_GET(self):
        parts = self.path_parts()
        if parts == ["health"]:
            return self.send_json(200, {"status": "ok"})
        if len(parts) == 2 and parts[0] == "policies":
            policy = policies.get(parts[1])
            if not policy:
                return self.send_json(404, {"error": "policy not found"})
            return self.send_json(200, policy)
        self.send_json(404, {"error": "not found"})

    def do_POST(self):
        parts = self.path_parts()
        if parts == ["reset"]:
            with lock:
                quotes.clear()
                policies.clear()
                quote_ids.reset()
                policy_ids.reset()
            return self.send_json(200, {"status": "reset"})

        data = self.read_json()
        if data is None:
            return self.send_json(400, {"error": "body must be JSON"})

        if parts == ["quotes"]:
            return self.create_quote(data)
        if parts == ["policies"]:
            return self.create_policy(data)
        if parts == ["payment-events"]:
            return self.payment_event(data)
        self.send_json(404, {"error": "not found"})

    def create_quote(self, data):
        coverage = data.get("coverage")
        if coverage not in BASE_PRICES:
            return self.send_json(400, {"error": f"coverage must be one of {sorted(BASE_PRICES)}"})
        try:
            age = int(data.get("driver_age"))
        except (TypeError, ValueError):
            return self.send_json(400, {"error": "driver_age must be a number"})
        if age < MIN_AGE:
            return self.send_json(400, {"error": f"driver must be at least {MIN_AGE} years old"})

        quote = {
            "quote_id": quote_ids.next(),
            "coverage": coverage,
            "driver_age": age,
            "car_model": data.get("car_model", ""),
            "premium": calculate_premium(coverage, age),
        }
        with lock:
            quotes[quote["quote_id"]] = quote
        self.send_json(201, quote)

    def create_policy(self, data):
        quote = quotes.get(data.get("quote_id"))
        if not quote:
            return self.send_json(404, {"error": "quote not found"})
        name = (data.get("customer_name") or "").strip()
        if not name:
            return self.send_json(400, {"error": "customer_name is required"})

        policy = {
            "policy_id": policy_ids.next(),
            "customer_name": name,
            "coverage": quote["coverage"],
            "car_model": quote["car_model"],
            "premium": quote["premium"],
            "status": "awaiting_payment",
            "invoice_id": None,
        }
        with lock:
            policies[policy["policy_id"]] = policy

        # Integration: ask the payments system to bill the first premium.
        status, invoice = call_service(f"{PAYMENTS_URL}/invoices", "POST",
                                       {"policy_id": policy["policy_id"], "amount": policy["premium"]})
        if status != 201:
            policy["status"] = "billing_failed"
            return self.send_json(502, {**policy, "error": "could not create invoice"})

        policy["invoice_id"] = invoice["invoice_id"]
        self.send_json(201, policy)

    def payment_event(self, data):
        policy = policies.get(data.get("policy_id"))
        if not policy:
            return self.send_json(404, {"error": "policy not found"})
        if data.get("status") == "paid":
            policy["status"] = "active"
        self.send_json(200, policy)


if __name__ == "__main__":
    run(PolicyHandler, 8001)
