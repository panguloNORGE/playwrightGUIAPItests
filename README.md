# insurance-test-lab

A small practice lab for testing an insurance landscape with Playwright and pytest.
Three mock systems talk to each other over HTTP, like a simplified version of an
insurer's application landscape:

```
  Customer web (:8000)  ──►  Policy system (:8001)  ──►  Payments (:8002)
   buy car insurance          quotes, policies,           invoices,
   see policy status          premium rules               payment status
                                     ▲                          │
                                     └──── payment status ──────┘
```

The services use only the Python standard library. Data is kept in memory and
is cleared before every test.

## Start in GitHub Codespaces

1. Push this folder to a new GitHub repository.
2. On the repository page: **Code → Codespaces → Create codespace on main**.
   The first start installs pytest, Playwright and Chromium (a few minutes).
3. In the terminal, start the three systems:

   ```bash
   docker compose up -d
   ```

4. Run all tests:

   ```bash
   pytest
   ```

5. Open the **Ports** tab and click the globe icon next to port 8000 to use the
   customer web app yourself.

Stop the systems with `docker compose down`.

## Run without Docker

Start each service in its own terminal from the project folder:

```bash
python -m services.policy_system
python -m services.payments
python -m services.customer_web
```

## What the tests cover

| File | Type | What it checks |
| --- | --- | --- |
| `tests/test_policy_api.py` | API | Premium rules, young-driver boundary (24 vs 25), validation, policy → invoice, payment → active policy |
| `tests/test_buy_insurance_e2e.py` | GUI + API | Customer buys a policy in the browser, the bank pays (API), the customer sees "Active" |

## Business rules in the policy system

| Coverage | Price per year |
| --- | --- |
| Liability | 3000 kr |
| Partial cover | 5000 kr |
| Full cover | 8000 kr |

Drivers under 25 pay 50 % more. Drivers under 18 cannot get a quote.

## Useful commands

```bash
pytest -k e2e                          # only the end-to-end tests
pytest --tracing retain-on-failure     # save a trace when a test fails
playwright show-trace test-results/<folder>/trace.zip
docker compose logs -f                 # see the requests flowing between systems
docker compose stop payments           # take one system down
```

GitHub Actions runs every test on each push (`.github/workflows/tests.yml`).

## Exercises

1. **Payments is down.** Run `docker compose stop payments`, buy a policy in the
   web app, and check what the customer sees. Write a test for it (status
   "Billing failed"). Start it again with `docker compose start payments`.
2. **Find the missing rule.** Buy two policies from the same quote. Should that be
   allowed? Write a test that shows the behaviour, then decide if it is a bug.
3. **Add a claims system.** Create `services/claims.py`: a customer reports a
   claim, claims asks the policy system whether the policy is active, and pays
   out through payments. Then test the whole flow.
4. **Renewal.** Add `POST /policies/<id>/renew` that creates a new invoice. Test
   that a renewal is billed once, at the right premium.
5. **Test data with AI.** Ask Claude Code to generate 50 realistic customers and
   cars, and use them in a parametrized test.
6. **Page objects.** Move the web steps into a `CarInsurancePage` class so the
   tests read like the business process.
