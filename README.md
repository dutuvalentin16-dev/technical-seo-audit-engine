# Technical SEO Audit Engine

A reproducible, explainable technical SEO audit system for a fictional e-commerce storefront. It combines a bounded Python crawler, rule-based remediation, a read-only FastAPI interface and an enterprise-style interactive reporting workspace.

**Demo:** open `docs/index.html` or serve the `docs/` folder. GitHub Pages deployment is included; enable GitHub Actions as the Pages source after creating the repository.

[Public dashboard (once GitHub Pages is enabled)](https://dutuvalentin16-dev.github.io/technical-seo-audit-engine/)

## What the project demonstrates

- Same-origin discovery, normalized URLs, crawl depth and URL count limits, robots.txt, sitemap XML/index discovery, observed redirects and HTTP errors.
- Indexability candidates, meta/X-Robots-Tag noindex, canonical targets, duplicate titles/descriptions, H1, alt attributes, language and JSON-LD syntax checks.
- Observed internal link graph, broken internal links and sitemap orphan candidates; prioritized findings with evidence and remediation guidance.
- Deterministic JSON and CSV reports, audit-to-audit finding comparison, spreadsheet formula protection, a read-only REST API, and an offline raw/rendered HTML comparison.
- Responsive light/dark dashboard with seven views, filters, URL inspection, pagination, CSV exports and nine integrity checks.

The synthetic demo contains **28 URLs, 32 findings and 44 observed links**, including intentionally broken pages and redirects. These are simulated audit results, not business outcomes or search ranking improvements.

## Quick start

Python 3.11+; the core crawler, demo and report generator use the standard library.

```bash
python -m seo_audit demo
python -m http.server 8000 --directory docs
```

Open `http://localhost:8000`. The demo never requests a real website. For an authorized public website, run locally:

```bash
python -m seo_audit crawl https://example.com/ --authorized --max-pages 50 --max-depth 4 --delay 1 --output reports/run-1
python -m seo_audit compare reports/run-1/audit.json reports/run-2/audit.json
```

Use a site you own or have permission to crawl; stop if rate limits or access restrictions appear. The comparison reports findings no longer observed, not necessarily fixed. Use the same scope and review crawl coverage. Real-site reports may contain confidential or personal material and must not be committed. The default `reports/` directory is ignored, and the CLI restricts real-site output inside the repository to the ignored `reports/` directory.

## API and JavaScript SEO

```bash
pip install -r requirements-dev.txt
uvicorn seo_audit.api:app --host 127.0.0.1 --port 8000
```

Open `/docs` for the FastAPI OpenAPI UI. Endpoints: `/health`, `/v1/summary`, `/v1/pages?state=...&q=...&offset=0&limit=25`, `/v1/issues?severity=High&code=...`. Only synthetic data is served. There is deliberately no public crawl endpoint. A Dockerfile packages this read-only API.

```bash
python -m playwright install chromium
python -m seo_audit.render_probe
```

The offline JavaScript probe executes a controlled fixture and compares original and rendered titles, H1s, canonical tags and links. It does not execute arbitrary remote pages, emulate Googlebot, or measure Core Web Vitals.

## Architecture

```mermaid
flowchart LR
    A[Authorized local HTTP or offline fixture] --> B[Bounded crawl and robots policy]
    B --> C[HTML parser and link graph]
    C --> D[Explainable audit rules]
    D --> E[Local JSON and CSV reports]
    F[Canonical synthetic fixture] --> B
    F --> G[Read-only FastAPI]
    F --> H[Verified public snapshot]
    H --> I[Enterprise dashboard]
    J[Unit/API/browser tests] --> K[GitHub Actions Pages release]
    I --> K
```

See [methodology and limitations](ARCHITECTURE.md) for precise rules and publication boundaries.

## Test and release

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m seo_audit demo
python -m playwright install chromium
python -m seo_audit.render_probe
python tests/browser_smoke.py
```

CI checks deterministic generated outputs and tests desktop/mobile navigation, light/dark themes, filtering, URL inspection, export and integrity checks before publishing. The public dataset is regenerated from the synthetic fixture, not from local reports.

Screenshots are uploaded as artifacts by the browser acceptance workflow. Screenshots from offline Chromium use system font fallbacks when Google Fonts is unavailable. The UI requests Inter and JetBrains Mono; fonts are optional and no analytics tracking is installed.
