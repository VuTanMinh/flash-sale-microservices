# Flash-Sale Microservices Capstone

Thiết kế và đánh giá hệ thống microservices xử lý giao dịch song song trong kịch bản flash-sale — TDTU.

**Students:** Vũ Đình Kiệt (523V0011) and Vũ Tấn Minh (523V0012) — Class 23K50201 — TDTU  
**Roadmap:** 08/08–21/11 (15 weeks)  
**Repository:** https://github.com/VuTanMinh/flash-sale-microservices — the main working branch is
**`main-test-bug-fix`** (`git clone -b main-test-bug-fix https://github.com/VuTanMinh/flash-sale-microservices.git`);
the submitted code is the tag `code-lock-2026-11-27` on that branch.

## Project scope and design

The report is in `report/`: the LaTeX source, its figures, and the built
`report/report.pdf` and `report/progress/progress-report.pdf`. The design
documents are in `docs/`.

- [Reproduce the results on a fresh machine](docs/reproduction.md)
- [Requirement-to-evidence index](docs/evidence-index.md)
- [Midterm review: what was found and how each finding was resolved](docs/midterm-review-disposition.md)
- [Test plan (every test case, its inputs, expected result and log)](docs/test-plan.md)

- [Scope and research questions](docs/00-scope-lock.md)
- [Service boundaries and event flow](docs/service-boundaries.md)
- [Order state machine](docs/order-state-machine.md)
- [Inventory invariants](docs/inventory-invariants.md)
- [Experiment protocol](docs/experiment-protocol.md)
- [Local infrastructure and AWS target](docs/infrastructure.md)
- [EC2 deployment runbook](docs/deployment.md)
- [OpenAPI export](docs/api-contract-v1.json)
- [Capstone report (PDF)](report/report.pdf) and [progress report (PDF)](report/progress/progress-report.pdf)

## Repository layout

| Path | Purpose |
|---|---|
| `src/` | Order Service, Inventory Service, Process Worker, and event contracts |
| `infra/` | Docker Compose (local and `docker-compose.ec2.yml`), Nginx, and `terraform/` for the AWS EC2 deployment |
| `scripts/` | Database reset/seed, warm-up, validation, verifiers, metric collection/extraction, and Redis Lua |
| `tests/` | .NET tests, JMeter plans, and `evidence/` (saved verifier logs and run data) |
| `docs/` | Scope, architecture, correctness, experiment, API, reproduction and evidence documents |
| `report/` | LaTeX report, figures and the built PDFs (report and progress report) |
| `demo-results/ui/` | Demo shop page: `node demo-results/ui/serve.mjs` serves it and forwards `/api` to Nginx (stack must be up); without the API it falls back to an in-browser simulation. See [its README](demo-results/ui/README.md) |

## Results and how to reproduce them

The official experiment is 66 validated runs on AWS EC2: C1 to C4 at 50 to
400 requests a second, C4 with 1, 2 and 4 Inventory consumers, 3 repeats of
every cell, all with the values frozen in [docs/week14-freeze.md](docs/week14-freeze.md).
The raw data of every run (manifests, JMeter JTLs, collector samples, validator
logs) is in `tests/evidence/20261105T104832Z-official/`, and the report's
Results, Discussion and Conclusion chapters are built from it.

The code those runs used is the annotated tag **`w14-official`** (`9d00bea`). The
branch has moved on since the freeze was closed, with a post-freeze Process
Worker fix, so check out the tag to run the official experiment's code:
`git checkout w14-official`. The saved data and the analysis below live on the
branch and work from its head.

1. **Rebuild every Results table and figure from the saved data** (no Docker,
   no cloud): `python report/figures/analyze_official.py`, then
   `python report/figures/results_charts.py` (the charts of the Deployment and
   Evaluation chapter, its headline table and the backlog recovery figure, read
   from the same saved data), then `latexmk -pdf report.tex` in `report/`. On an
   unchanged checkout nothing in `report/figures/official/` changes.
2. **Run a validated experiment yourself** with the official runs' code
   (`git checkout w14-official`) on a local copy of the EC2 stack (Docker and
   JMeter):
   `powershell -ExecutionPolicy Bypass -Command "& .\scripts\verify-ec2-stack.ps1 -Cases A,G"`.
   It runs the same matrix runner as the official runs, with reset, seed,
   warm-up, open-loop load, drain and the correctness validator.
   Then switch back to the branch (`git checkout main-test-bug-fix`; the analysis script is not in the tag)
   and run `python report/figures/analyze_official.py --runs "$env:TEMP\ec2v-matrix" reproduction`,
   which draws those runs' own table and figures.
3. **Repeat the official matrix on EC2** (needs an AWS account), from the tag
   `w14-official`: the plan is
   [docs/week14-official-runs.md](docs/week14-official-runs.md) and the account
   steps are [docs/week14-manual-steps.md](docs/week14-manual-steps.md).

The full fresh-machine guide, prerequisites included, is
[docs/reproduction.md](docs/reproduction.md) (sections 7 to 9 for the
experiments).

## Final submitted code

- The source code as submitted is the annotated tag **`code-lock-2026-11-27`**.
  Its service code (`src/`) is identical to commit `d9eec66`, the last commit
  that changed service code or tests, and `src/`, `infra/` and `tests/jmeter/`
  are identical in `d9eec66`, in the tag and in the latest commit. Later
  commits change only:
  - the report (`report/`), including the report's figure and diagram scripts
    in `report/figures/` and the new `report/figures/results_charts.py`;
  - the documentation (`docs/`) and this README;
  - evidence files (`tests/evidence/`);
  - the ignore files (`.gitignore`, `.dockerignore`);
  - the demonstration page (`demo-results/ui/`);
  - comments in two verification scripts (`scripts/verify-deployment.ps1`,
    `scripts/verify-load-shedding.ps1`);
  - nine report checks, each in how it reads the report: six
    (`scripts/verify-{baseline,order,inventory,delivery,publication,failure}-report.ps1`)
    require the report to describe its evidence in words, with no evidence
    path (`tests/evidence/20261126T182340Z-report-check-paths/`); five
    (`scripts/verify-{order,delivery,failure,observability}-report.ps1` and
    `scripts/verify-design-chapter.ps1`) read the test-case IDs from the
    report's Appendix A; three (`scripts/verify-design-chapter.ps1`,
    `scripts/verify-requirements-trace.ps1` and
    `scripts/verify-observability-report.ps1`) find the renamed chapters and
    sections of the report's seven-chapter structure; and the order check
    follows the report's new wording of the delayed-requeue fix.
- The official results come from the tag **`w14-official`** (`9d00bea`). The
  report's section "Changes After the Freeze" lists every service change
  between the two tags and whether it touches the measured path.
- GitHub Actions CI ([.github/workflows/ci.yml](.github/workflows/ci.yml))
  builds the solution and runs the three unit-test projects on every push:
  119 tests (Order Service 104, Inventory Service 8, Process Worker 7). The
  PostgreSQL race tests and the Inventory tests that use a real Redis run
  against service containers there. Locally they need `FLASHSALE_TEST_PG` and
  `FLASHSALE_TEST_REDIS`, and are skipped, not passed, without them; see
  [docs/reproduction.md](docs/reproduction.md).

## Quickstart

For a full reproduction from a clean machine, follow [docs/reproduction.md](docs/reproduction.md). To run the local stack and the three services by hand, follow [Local infrastructure — Running the application on the local stack](docs/infrastructure.md#running-the-application-on-the-local-stack). In short: Compose up, apply the role script on an existing volume, migrate with each service's own account, create the certificate, warm up, then `dotnet run` each service. The own-account runtime is verified by `scripts/verify-runtime-accounts.ps1`. The AWS EC2 deployment required by the brief (one backend host, JMeter on a separate host) is in `infra/terraform/` with `infra/docker-compose.ec2.yml`; its runbook is [docs/deployment.md](docs/deployment.md).

## How to run the project

### Prerequisites

- Windows 10/11 with Windows PowerShell 5.1 (built in)
- .NET SDK 10.0.300, or a later 10.0.3xx patch
- For the experiment and the website: Docker Desktop 4.x (Linux containers),
  Node.js 18 or later, and Apache JMeter 5.6.3 with Java 17 or later, unpacked
  to `D:\tools\apache-jmeter-5.6.3` (the location the load-test scripts use)

Open Windows PowerShell in the repository folder. If scripts are blocked, allow
them for this window only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

### Build and unit tests (no Docker needed)

```powershell
dotnet build src\FlashSale.OrderService.slnx -c Release
dotnet test tests\FlashSale.OrderService.Tests -c Release
dotnet test tests\FlashSale.InventoryService.Tests -c Release
dotnet test tests\FlashSale.ProcessWorker.Tests -c Release
```

The build ends with "0 Error(s)". Expected: 108 tests pass and 11 are skipped;
the skipped tests need a real PostgreSQL or Redis.

### A validated experiment on a local copy of the EC2 stack

```powershell
powershell -ExecutionPolicy Bypass -Command "& .\scripts\verify-ec2-stack.ps1 -Cases A,G"
```

It builds the images, starts the stack, runs two short load runs with the
correctness validator, removes the stack again and ends with "All checks
passed". The runs are saved in `%TEMP%\ec2v-matrix\`, one folder per run with
`manifest.json`, `raw.jtl`, `samples.csv` and `validator.log`.

### The demonstration page

```powershell
node demo-results\ui\serve.mjs
```

The window shows "Demo shop on http://localhost:5180". Open that address in a
browser. Without the running services the page uses an in-browser simulation;
to use it with the real services, follow the next section. Press Ctrl+C in the
window to stop the server.

![The demonstration shop](demo-results/ui/screenshots/01-desktop-hero.png)

### Run the website with the real services

The shop page then sends real orders through Nginx, the three services,
PostgreSQL, Redis and RabbitMQ, all on this computer. Docker Desktop must be
started. Every command is run in a PowerShell window opened in the repository
folder.

1. Start the containers (PostgreSQL, Redis, RabbitMQ, Nginx, Prometheus,
   Grafana). The first start downloads the images and takes a few minutes.

   ```powershell
   docker compose -f infra/docker-compose.yml up -d
   ```

2. Only the first time on a computer: create the development certificate and
   the database tables. Each migrate command ends by itself.

   ```powershell
   dotnet dev-certs https
   dotnet run --project src\FlashSale.OrderService -- --migrate-database
   dotnet run --project src\FlashSale.InventoryService -- --migrate-database
   ```

3. Load the stock. It must end with "Warm-up complete and confirmed."

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\warm-up.ps1 -Force
   ```

4. Start the three services, each in its own PowerShell window, and leave the
   windows open. Each service is ready when its window shows "Now listening on".

   ```powershell
   dotnet run --project src\FlashSale.OrderService
   dotnet run --project src\FlashSale.InventoryService
   dotnet run --project src\FlashSale.ProcessWorker
   ```

5. Start the page in one more window and open http://localhost:5180:

   ```powershell
   node demo-results\ui\serve.mjs
   ```

   Click "Flash sale". The panel "Behind the Buy button" shows "Live API".
   Press "Buy now": the order is accepted and goes from PendingStock to
   Completed within a few seconds. The page opens on the product with 1,000
   units; http://localhost:5180/?product=c0-demo-product has only one unit, so
   its second order is Rejected (sold out).

   ![A real order through the Live API](demo-results/ui/screenshots/02-desktop-flash-sale-live.png)

   ![A second order on the one-unit product is Rejected](demo-results/ui/screenshots/11-desktop-rejected-live.png)

6. To sell again from full stock, run the command of step 3 again.

7. To stop: press Ctrl+C in the four windows, then

   ```powershell
   docker compose -f infra/docker-compose.yml down
   ```

   The data stays in Docker volumes for the next start, so step 2 is not
   needed again.

![The results section of the page](demo-results/ui/screenshots/05-desktop-results.png)
