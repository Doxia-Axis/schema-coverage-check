#!/usr/bin/env python3
"""
schema-coverage-check — fetch a URL with a named AI-crawler user-agent and
report JSON-LD schema coverage against the canonical AI-citation schema set.

Usage:
    python3 schema_coverage.py https://example.com/
    python3 schema_coverage.py https://example.com/ --user-agent ClaudeBot
    python3 schema_coverage.py https://example.com/ --format json

Exits 0 if all required schema types are present, 1 if any are missing.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from typing import Any


# Canonical schema set for AI citation, ranked by extraction value across
# the major answer engines (ChatGPT, Claude, Perplexity, Gemini, Copilot).
# REQUIRED types are the floor every site should emit; RECOMMENDED add citation
# density; OPTIONAL types are vertical-specific and only meaningful when the
# vertical applies.
CANONICAL_SCHEMA: dict[str, str] = {
    # REQUIRED — every commercial site
    "Organization": "REQUIRED — root entity anchor with `sameAs` for off-site graph",
    "WebSite": "REQUIRED — site-level metadata with optional SearchAction",
    "BreadcrumbList": "REQUIRED — page hierarchy on every nested page",
    # RECOMMENDED — strong AI-citation lift
    "FAQPage": "RECOMMENDED — most-cited type in answer engines for category queries",
    "Article": "RECOMMENDED — long-form content with citation array",
    "Person": "RECOMMENDED — for named principals or operators",
    "Service": "RECOMMENDED — service businesses",
    "Offer": "RECOMMENDED — pricing exposed as machine-readable",
    "Review": "RECOMMENDED — review attribution for citation lift",
    "AggregateRating": "RECOMMENDED — star rating exposure",
    # OPTIONAL — vertical-specific
    "ProfessionalService": "OPTIONAL — agency/consultancy refinement of Service",
    "LocalBusiness": "OPTIONAL — physical-location businesses",
    "LodgingBusiness": "OPTIONAL — hotels, inns, B&Bs",
    "Hotel": "OPTIONAL — hospitality refinement",
    "Room": "OPTIONAL — per-room data on hospitality sites",
    "Attorney": "OPTIONAL — legal vertical",
    "LegalService": "OPTIONAL — legal vertical",
    "EventVenue": "OPTIONAL — venue businesses",
    "Event": "OPTIONAL — event listings",
    "Product": "OPTIONAL — e-commerce or SaaS product pages",
    "HowTo": "OPTIONAL — process-oriented content",
    "QAPage": "OPTIONAL — single-question pages",
    "DefinedTerm": "OPTIONAL — definitional/glossary content",
    "ItemList": "OPTIONAL — comparison or directory pages",
    "OfferCatalog": "OPTIONAL — service businesses with multiple offerings",
}

REQUIRED_TYPES = {k for k, v in CANONICAL_SCHEMA.items() if v.startswith("REQUIRED")}
RECOMMENDED_TYPES = {k for k, v in CANONICAL_SCHEMA.items() if v.startswith("RECOMMENDED")}

# Common AI-crawler user-agents. Default to GPTBot.
USER_AGENTS: dict[str, str] = {
    "GPTBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.2; +https://openai.com/gptbot)",
    "ClaudeBot": "Mozilla/5.0 (compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
    "PerplexityBot": "Mozilla/5.0 (compatible; PerplexityBot/1.0; +https://www.perplexity.ai/perplexitybot)",
    "Google-Extended": "Mozilla/5.0 (compatible; Google-Extended)",
    "Applebot-Extended": "Mozilla/5.0 (compatible; Applebot-Extended)",
    "Bytespider": "Mozilla/5.0 (compatible; Bytespider; +https://www.bytedance.com/spider/)",
    "Default": "schema-coverage-check/1.0 (+https://github.com/Doxia-Axis/schema-coverage-check)",
}


JSON_LD_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.+?)</script>',
    re.DOTALL | re.IGNORECASE,
)


@dataclass
class CoverageReport:
    url: str
    user_agent: str
    deployed: list[str] = field(default_factory=list)
    parsed_blocks: int = 0
    parse_errors: int = 0
    raw_types_found: set[str] = field(default_factory=set)

    @property
    def missing_required(self) -> set[str]:
        return REQUIRED_TYPES - self.raw_types_found

    @property
    def missing_recommended(self) -> set[str]:
        return RECOMMENDED_TYPES - self.raw_types_found

    @property
    def coverage_pct(self) -> float:
        canonical_total = len(REQUIRED_TYPES) + len(RECOMMENDED_TYPES)
        deployed_canonical = sum(
            1 for t in (REQUIRED_TYPES | RECOMMENDED_TYPES) if t in self.raw_types_found
        )
        return (deployed_canonical / canonical_total) * 100 if canonical_total else 0


def fetch(url: str, user_agent: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def extract_jsonld(html: str) -> tuple[list[dict[str, Any]], int]:
    """Return (parsed_blocks, parse_error_count)."""
    blocks: list[dict[str, Any]] = []
    errors = 0
    for match in JSON_LD_RE.findall(html):
        # Strip CDATA wrappers and whitespace
        raw = match.strip()
        if raw.startswith("<![CDATA["):
            raw = raw[len("<![CDATA[") :].rstrip("]]>")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            errors += 1
            continue

        # JSON-LD allows arrays at the top level
        if isinstance(parsed, list):
            for item in parsed:
                if isinstance(item, dict):
                    blocks.append(item)
        elif isinstance(parsed, dict):
            # @graph wrapper is common
            if "@graph" in parsed and isinstance(parsed["@graph"], list):
                for item in parsed["@graph"]:
                    if isinstance(item, dict):
                        blocks.append(item)
            blocks.append(parsed)
    return blocks, errors


def types_in_block(block: dict[str, Any]) -> set[str]:
    """Extract @type values, handling string and list forms."""
    raw = block.get("@type")
    if isinstance(raw, str):
        return {raw}
    if isinstance(raw, list):
        return {t for t in raw if isinstance(t, str)}
    return set()


def analyze(url: str, user_agent: str) -> CoverageReport:
    html = fetch(url, user_agent)
    blocks, errors = extract_jsonld(html)

    types_found: set[str] = set()
    for b in blocks:
        types_found.update(types_in_block(b))

    deployed_canonical = sorted(t for t in types_found if t in CANONICAL_SCHEMA)

    return CoverageReport(
        url=url,
        user_agent=user_agent,
        deployed=deployed_canonical,
        parsed_blocks=len(blocks),
        parse_errors=errors,
        raw_types_found=types_found,
    )


def render_text(report: CoverageReport) -> str:
    out: list[str] = []
    out.append(f"schema coverage check")
    out.append(f"URL:           {report.url}")
    out.append(f"User-agent:    {report.user_agent}")
    out.append(f"JSON-LD blocks: {report.parsed_blocks} parsed, {report.parse_errors} parse error(s)")
    out.append("")
    out.append(f"Coverage: {report.coverage_pct:.0f}% of canonical (required + recommended) set")
    out.append("")

    out.append("DEPLOYED (canonical):")
    if report.deployed:
        for t in report.deployed:
            label = CANONICAL_SCHEMA[t].split(" — ", 1)[0]
            out.append(f"  + {t:<22} [{label}]")
    else:
        out.append("  (none)")
    out.append("")

    extras = sorted(report.raw_types_found - set(CANONICAL_SCHEMA.keys()))
    if extras:
        out.append("DEPLOYED (non-canonical, may still help):")
        for t in extras:
            out.append(f"  ? {t}")
        out.append("")

    if report.missing_required:
        out.append("MISSING (REQUIRED):")
        for t in sorted(report.missing_required):
            out.append(f"  - {t:<22} {CANONICAL_SCHEMA[t]}")
        out.append("")

    if report.missing_recommended:
        out.append("MISSING (RECOMMENDED):")
        for t in sorted(report.missing_recommended):
            out.append(f"  - {t:<22} {CANONICAL_SCHEMA[t]}")
        out.append("")

    if not report.missing_required and not report.missing_recommended:
        out.append("All required and recommended canonical schema types deployed.")

    return "\n".join(out)


def render_json(report: CoverageReport) -> str:
    return json.dumps(
        {
            "url": report.url,
            "user_agent": report.user_agent,
            "blocks_parsed": report.parsed_blocks,
            "parse_errors": report.parse_errors,
            "coverage_percent": round(report.coverage_pct, 1),
            "deployed": sorted(report.raw_types_found),
            "deployed_canonical": report.deployed,
            "missing_required": sorted(report.missing_required),
            "missing_recommended": sorted(report.missing_recommended),
        },
        indent=2,
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="schema-coverage-check",
        description="Audit JSON-LD schema coverage against the canonical AI-citation set.",
    )
    parser.add_argument("url", help="URL to audit (must include scheme)")
    parser.add_argument(
        "--user-agent",
        default="GPTBot",
        choices=list(USER_AGENTS.keys()),
        help="Named AI crawler user-agent to send (default: GPTBot)",
    )
    parser.add_argument(
        "--format",
        default="text",
        choices=["text", "json"],
        help="Output format (default: text)",
    )
    args = parser.parse_args(argv[1:])

    ua_string = USER_AGENTS[args.user_agent]

    try:
        report = analyze(args.url, ua_string)
    except Exception as e:
        print(f"failed to fetch {args.url}: {e}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(render_json(report))
    else:
        print(render_text(report))

    return 1 if report.missing_required else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
