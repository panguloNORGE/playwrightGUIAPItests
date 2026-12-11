"""Mock payments and billing system.

Creates invoices for the policy system, and tells it when an invoice is paid.

Endpoints
  GET  /health
  POST /invoices               {"policy_id": "POL-1001", "amount": 5000}
  GET  /invoices?policy_id=..  list invoices, optionally for one policy
  GET  /invoices/<id>
  POST /invoices/<id>/pay      simulates the bank confirming payment
  POST /reset                  clears all data (test helper)
"""

import os
import threading

from services.common import Counter, Handler, call_service, run

POLICY_URL = os.environ.get("POLICY_URL", "http://localhost:8001")

lock = threading.Lock()
invoices = {}
invoice_ids = Counter("INV", 5000)


class PaymentsHandler(Handler):
    service_name = "payments"

    def do_GET(self):
        parts = self.path_parts()
        if parts == ["health"]:
            return self.send_json(200, {"status": "ok"})
        if parts == ["invoices"]:
            policy_id = self.query().get("policy_id")
            found = [i for i in invoices.values() if not policy_id or i["policy_id"] == policy_id]
            return self.send_json(200, found)
        if len(parts) == 2 and parts[0] == "invoices":
            invoice = invoices.get(parts[1])
            if not invoice:
                return self.send_json(404, {"error": "invoice not found"})
            return self.send_json(200, invoice)
        self.send_json(404, {"error": "not found"})

    def do_POST(self):
        parts = self.path_parts()
        if parts == ["reset"]:
            with lock:
                invoices.clear()
                invoice_ids.reset()
            return self.send_json(200, {"status": "reset"})

        if parts == ["invoices"]:
            data = self.read_json() or {}
            if not data.get("policy_id") or not isinstance(data.get("amount"), (int, float)):
                return self.send_json(400, {"error": "policy_id and numeric amount are required"})
            invoice = {
                "invoice_id": invoice_ids.next(),
                "policy_id": data["policy_id"],
                "amount": data["amount"],
                "status": "unpaid",
            }
            with lock:
                invoices[invoice["invoice_id"]] = invoice
            return self.send_json(201, invoice)

        if len(parts) == 3 and parts[0] == "invoices" and parts[2] == "pay":
            invoice = invoices.get(parts[1])
            if not invoice:
                return self.send_json(404, {"error": "invoice not found"})
            invoice["status"] = "paid"
            # Integration: send the payment status back to the policy system.
            status, _ = call_service(f"{POLICY_URL}/payment-events", "POST",
                                     {"policy_id": invoice["policy_id"],
                                      "invoice_id": invoice["invoice_id"],
                                      "status": "paid"})
            invoice["policy_system_notified"] = status == 200
            return self.send_json(200, invoice)

        self.send_json(404, {"error": "not found"})


if __name__ == "__main__":
    run(PaymentsHandler, 8002)
