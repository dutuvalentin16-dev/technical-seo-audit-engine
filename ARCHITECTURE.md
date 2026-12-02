# Architecture, checks and limitations

## Scope and crawl policy

The crawler normalizes HTTP(S) URLs, drops fragments, preserves query strings, and remains inside the exact starting origin (scheme, hostname and port). It uses a single worker, bounded URL count (1–500), discovery depth (0–10), a minimum 0.5-second delay, 2 MB response cap, timeout, and no automatic redirect handling. Sitemap discovery is bounded to five XML documents and 2,000 entries per document. No external links or assets are fetched unless they are same-origin discovered URLs. robots.txt is read first; missing files (404/410) permit crawl, other errors cause a conservative block. Crawl-delay/request-rate are honored when parsed. `urllib.robotparser` is a simplified implementation, not a fully compliant search-engine robots parser. Redirects on robots.txt are conservatively blocked; site-wide nofollow and noindex parsing is heuristic and does not model every bot-specific directive.

The network client is a **local-only** tool, not a hardened public URL-fetching service. It rejects nonpublic DNS answers and nonstandard ports, disables proxies, does not follow cross-origin redirects, and does not execute JavaScript. DNS prechecks are not an SSRF security boundary against DNS rebinding. Run only on authorized public origins, not untrusted input or privileged networks. No live network crawl was performed during the offline build validation.

## Rule contracts

| Area | Definition |
|---|---|
| HTTP errors | Non-2xx, nonredirect responses observed by the crawler. |
| Redirects | Observed 301/302/303/307/308 locations; loops or chains longer than five observed hops flagged. |
| Indexability | Candidate classification only; no proof of inclusion in a search-engine index. Blocked, non-HTML, error, redirect, canonicalized and noindex states are separate. |
| Canonical | One normalized canonical; non-self target noted, known invalid targets flagged; unvisited/external targets are not verified. |
| Metadata | Missing and duplicate titles/descriptions, title-length heuristic. Duplicate comparison is among candidate pages only. |
| Headings / images | Missing or multiple H1 review, missing alt attribute (empty alt may be appropriate), missing language. |
| Structured data | JSON-LD syntax check, not schema semantics or rich result eligibility. |
| Internal links | Distinct observed source–target pairs; broken only if target has known HTTP error. Nofollow edges are recorded but not followed. |
| Sitemap | Sitemap-only URLs are orphan candidates within observed link scope, not confirmed global orphans. Sitemap-seeded depth zero does not mean home-page reachability. |
| Content | Word count is a simplistic HTML-text heuristic, not content quality or a ranking score. |

Severity is an engineering prioritization policy. The 15–65 title-character and 50-word prompts are illustrative and configurable in code, not search-engine requirements. Findings include informational observations that may be intentional. The engine is not a replacement for Google Search Console, Lighthouse, full accessibility validation, commercial crawlers, or a full JavaScript renderer. Hreflang is parsed but reciprocal hreflang validation is not implemented. No live Search Console, PageSpeed Insights, or paid SEO APIs are connected. The probe only runs a controlled local fixture.

## Privacy and reproducibility

The `store.example.test` host and all product/URL data are fictional. `public_demo()` cannot accept a user-supplied snapshot; it regenerates the canonical fixture. The public dashboard uses escaped data and no arbitrary URL execution. The API exposes only synthetic records and bounded pagination. Local audit reports are ignored by Git; do not commit them, credentials, employer data or client information. A public GitHub account name and normal Git metadata may still be visible after upload.

## Portfolio case study

The demo simulates an e-commerce crawl with one 404 URL, redirect loops, duplicate titles, a sitemap-only page, intentionally blocked/noindex URLs, missing metadata, and malformed JSON-LD. The investigation workflow is: inspect critical/high issues, identify affected source/target URLs, review indexability and sitemap coverage, export the remediation queue, fix in a controlled environment and rerun with the same scope. The audit comparison highlights observed changes without claiming causality, indexing, traffic or revenue lift.
