# schema-coverage-check

A small CLI that fetches a URL with a named AI-crawler user-agent and reports JSON-LD schema coverage against a canonical set ranked for AI citation lift. Python stdlib only — no installs, no dependencies, runs anywhere Python 3.9+ runs.

Built and maintained by [Doxia Axis](https://doxiaaxis.com) as part of our AI visibility audit toolkit. The same logic underpins the schema-coverage scorecard on every audit dossier.

## Why this exists

Most schema validators check whether your JSON-LD parses. That's the floor. The harder question — *which schema types should you deploy if you want ChatGPT and Claude to cite your brand?* — is what this tool answers.

The canonical set is calibrated from across the audits we've shipped through Q1 2026. Three buckets:

- **REQUIRED** — Organization, WebSite, BreadcrumbList. The floor every commercial site needs.
- **RECOMMENDED** — FAQPage, Article, Person, Service, Offer, Review, AggregateRating. The types that produce measurable AI-citation lift.
- **OPTIONAL** — vertical-specific (Attorney, LodgingBusiness, EventVenue, Product, etc.). Only meaningful when the vertical applies.

The full scoring rubric lives at [Doxia Axis · what schema matters for AI visibility](https://doxiaaxis.com/answers/what-schema-matters-for-ai-visibility).

## Install

No install required. Clone or download `schema_coverage.py` and run.

```bash
git clone https://github.com/Doxia-Axis/schema-coverage-check.git
cd schema-coverage-check
python3 schema_coverage.py --help
```

## Usage

```bash
# Default — fetch as GPTBot, text output
python3 schema_coverage.py https://example.com/

# Spoof a different AI crawler
python3 schema_coverage.py https://example.com/ --user-agent ClaudeBot

# Machine-readable output for CI integration
python3 schema_coverage.py https://example.com/ --format json
```

Available user-agents — `GPTBot`, `ClaudeBot`, `PerplexityBot`, `Google-Extended`, `Applebot-Extended`, `Bytespider`, `Default`.

Exit codes:
- `0` — all REQUIRED canonical types present (RECOMMENDED gaps still flagged)
- `1` — at least one REQUIRED type missing
- `2` — fetch failed

## Sample output

```
$ python3 schema_coverage.py https://doxiaaxis.com/ --user-agent GPTBot
schema coverage check
URL:           https://doxiaaxis.com/
User-agent:    GPTBot
JSON-LD blocks: 6 parsed, 0 parse error(s)

Coverage: 80% of canonical (required + recommended) set

DEPLOYED (canonical):
  + AggregateRating       [RECOMMENDED]
  + BreadcrumbList        [REQUIRED]
  + FAQPage               [RECOMMENDED]
  + Organization          [REQUIRED]
  + Person                [RECOMMENDED]
  + ProfessionalService   [OPTIONAL]
  + Service               [RECOMMENDED]
  + WebSite               [REQUIRED]

MISSING (RECOMMENDED):
  - Article               RECOMMENDED — long-form content with citation array
  - Offer                 RECOMMENDED — pricing exposed as machine-readable

All required canonical schema types deployed.
```

## What it checks

The tool fetches the URL with a named AI-crawler user-agent (so server-side cloaking, if any, becomes visible), parses every `<script type="application/ld+json">` block in the response, extracts `@type` values (handling string / list / `@graph` wrappers), and compares against the canonical set.

It does **not**:
- Validate against the full schema.org vocabulary (use [validator.schema.org](https://validator.schema.org/) for that)
- Check schema field-level correctness (required properties per type)
- Render JavaScript — if your schema is injected client-side, this tool won't see it (which is the same problem GPTBot has, so the tool is showing you reality)

These omissions are deliberate. The tool's job is to answer one question crisply: *which canonical types are deployed, and which are missing?*

## Use cases

**Pre-launch audit.** Before shipping a new site, run the tool against staging with each AI-crawler user-agent. Catch missing schema before crawlers see it.

**Competitive benchmarking.** Run the tool against three to five competitors. Compare the deployed-canonical lists. The competitors with stronger coverage are the ones the engines are more likely citing.

**CI gating.** Wire into a deploy pipeline so every production push validates schema coverage. Block deploys where REQUIRED types regress.

**Quarterly review.** Add to your sprint-cadence checklist. Schema coverage drifts as CMS templates evolve — periodic re-runs catch regressions early.

## CI integration

GitHub Actions example — fail the build if REQUIRED types regress:

```yaml
# .github/workflows/schema-coverage.yml
name: Schema Coverage
on:
  push:
    branches: [main]
  pull_request:
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: |
          curl -sL https://raw.githubusercontent.com/Doxia-Axis/schema-coverage-check/main/schema_coverage.py > /tmp/schema_coverage.py
          python3 /tmp/schema_coverage.py https://yourdomain.com/ --format json | tee coverage.json
          # Fail if any REQUIRED type is missing — exit code 1 is automatic
```

## The canonical schema set, in detail

| Type | Tier | What it does for AI citation |
|---|---|---|
| Organization | REQUIRED | Root entity anchor — `name`, `url`, `sameAs` for off-site graph |
| WebSite | REQUIRED | Site-level metadata, optional SearchAction `potentialAction` |
| BreadcrumbList | REQUIRED | Page hierarchy on every nested page |
| FAQPage | RECOMMENDED | Most-cited type in answer engines for category queries |
| Article | RECOMMENDED | Long-form content with `citation` array signals authority |
| Person | RECOMMENDED | Named principals or operators with `sameAs` to LinkedIn etc. |
| Service | RECOMMENDED | Service businesses describing what they offer |
| Offer | RECOMMENDED | Pricing exposed as machine-readable |
| Review | RECOMMENDED | Review attribution boosts citation density |
| AggregateRating | RECOMMENDED | Star rating exposure for category answers |
| ProfessionalService | OPTIONAL | Agency / consultancy refinement |
| LocalBusiness | OPTIONAL | Physical-location businesses |
| LodgingBusiness | OPTIONAL | Hotels, inns, B&Bs |
| Hotel | OPTIONAL | Hospitality refinement |
| Room | OPTIONAL | Per-room data on hospitality sites |
| Attorney | OPTIONAL | Legal vertical |
| LegalService | OPTIONAL | Legal vertical |
| EventVenue | OPTIONAL | Venue businesses |
| Event | OPTIONAL | Event listings |
| Product | OPTIONAL | E-commerce or SaaS product pages |
| HowTo | OPTIONAL | Process-oriented content |
| QAPage | OPTIONAL | Single-question pages |
| DefinedTerm | OPTIONAL | Definitional / glossary content |
| ItemList | OPTIONAL | Comparison or directory pages |
| OfferCatalog | OPTIONAL | Service businesses with multiple offerings |

The OPTIONAL tier reflects vertical applicability — a site does not need every OPTIONAL type, only the ones that apply to its category.

## Limitations

- **No JS rendering.** GPTBot does not run JavaScript, so neither does this tool. If your schema is client-injected, both are blind to it. The fix is server-side schema deployment (which is what the engines need anyway).
- **Top-level types only.** The tool extracts `@type` from top-level objects and `@graph` arrays. Deeply-nested types (e.g. an `Offer` nested inside a `Service`) are also extracted but the tool doesn't validate the nesting structure.
- **Static set.** The canonical set is calibrated from current Q1 2026 audit experience. As the answer engines evolve, the weighting of types will shift — periodically check for tool updates.

## Contributing

PRs welcome. Specifically useful additions:

- Per-type field-level validation (required properties per Schema.org spec)
- Multi-page crawl mode (audit a sitemap, not just one URL)
- Comparison mode (`--vs https://competitor.com/` for head-to-head)

## License

MIT. See [LICENSE](LICENSE).

## See also

- [Doxia Axis — what is an AI visibility audit?](https://doxiaaxis.com/answers/what-is-an-ai-visibility-audit)
- [Doxia Axis — what schema matters for AI visibility?](https://doxiaaxis.com/answers/what-schema-matters-for-ai-visibility)
- [Doxia Axis — sample GEO audit deliverable](https://doxiaaxis.com/case-studies/sample-audit/sample-geo-audit)
- [Schema.org — full vocabulary](https://schema.org/)
- [validator.schema.org — Google's structured-data validator](https://validator.schema.org/)
