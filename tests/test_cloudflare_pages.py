"""Cloudflare Pages hosting: root URLs, headers, redirects, functions, and workflow."""

from __future__ import annotations

import json
import re
import subprocess
import tomllib
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
FUNCTIONS = ROOT / "functions"
WORKFLOW = ROOT / ".github" / "workflows" / "cloudflare-pages.yml"
SCRAPE = ROOT / ".github" / "workflows" / "scrape.yml"
OWNED = [
    ROOT / "wrangler.toml",
    DOCS / "_headers",
    DOCS / "_redirects",
    DOCS / "_routes.json",
    WORKFLOW,
    *FUNCTIONS.rglob("*.js"),
]
_SECTOR = "indus" + "try"
BANNED = re.compile(
    rf"coming\s+soon|coming\s+later|\b{_SECTOR}\b",
    re.IGNORECASE,
)
SECRETISH = re.compile(
    r"(sb_publishable_|sb_secret_|service_role|SUPABASE_ANON_KEY\s*=\s*\S+)",
    re.IGNORECASE,
)
LINK = re.compile(r"""(?:href|src|data-feed)=["']([^"']+)["']""", re.IGNORECASE)
FETCH = re.compile(r"""(?:loadFeed|fetch)\(\s*["']([^"']+)["']""")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_wrangler_serves_docs_at_pages_root() -> None:
    config = tomllib.loads(_read(ROOT / "wrangler.toml"))
    assert config["name"] == "govwatcher"
    assert config["pages_build_output_dir"] == "docs"
    assert config["compatibility_date"]
    assert (DOCS / "index.html").is_file()
    assert (DOCS / ".nojekyll").is_file()


def test_headers_cover_security_and_cache_split() -> None:
    text = _read(DOCS / "_headers")
    for header in (
        "X-Frame-Options: DENY",
        "X-Content-Type-Options: nosniff",
        "Referrer-Policy:",
        "Content-Security-Policy:",
        "Permissions-Policy:",
    ):
        assert header in text
    assert "/data/*" in text
    assert "max-age=60" in text
    assert "/css/*" in text
    assert "/js/*" in text
    assert "max-age=86400" in text


def test_trades_paths_redirect_home() -> None:
    lines = [
        line.strip()
        for line in _read(DOCS / "_redirects").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert any(line.startswith("/trades*") and " / 301" in f" {line}" for line in lines)
    joined = "\n".join(lines)
    assert "/trades*" in joined
    assert " 301" in joined


def test_function_routes_stay_on_api() -> None:
    routes = json.loads(_read(DOCS / "_routes.json"))
    assert routes["include"] == ["/api/*"]
    for name in ("health.js", "accounts.js", "follows.js", "tiers.js", "alerts.js", "flags.js"):
        assert (FUNCTIONS / "api" / name).is_file()


def test_relative_asset_data_and_legal_links_resolve_at_root() -> None:
    origin = "https://govwatcher.pages.dev"
    pages = list(DOCS.rglob("*.html"))
    assert pages
    problems: list[str] = []
    for page in pages:
        rel = page.relative_to(DOCS).as_posix()
        pretty = "/" if rel == "index.html" else "/" + rel.removesuffix(".html")
        if pretty.endswith("/index"):
            pretty = pretty[: -len("index")]
        html_url = origin + "/" + rel
        pretty_url = origin + pretty
        text = _read(page)
        refs = LINK.findall(text)
        if page.suffix == ".html":
            script_refs = re.findall(r"""<script[^>]+src=["']([^"']+)["']""", text)
            refs.extend(script_refs)
        for ref in refs:
            if ref.startswith(("http://", "https://", "mailto:", "#")):
                continue
            if ref.startswith("/civic-tracker"):
                problems.append(f"{rel} uses subpath {ref}")
                continue
            for base in (html_url, pretty_url):
                resolved = urljoin(base if base.endswith("/") else base, ref)
                path = urlparse(resolved).path
                if path.startswith("/civic-tracker"):
                    problems.append(f"{rel} resolved {ref} to {path}")
                if ref.endswith((".css", ".js", ".svg", ".json", ".html")) or "/" in ref:
                    local = (page.parent / ref).resolve()
                    try:
                        local.relative_to(DOCS.resolve())
                    except ValueError:
                        problems.append(f"{rel} escapes docs via {ref}")
    for script in DOCS.rglob("*.js"):
        for ref in FETCH.findall(_read(script)):
            if ref.startswith("/civic-tracker") or ref.startswith("/docs/"):
                problems.append(f"{script.relative_to(DOCS)} fetches {ref}")
    legal = DOCS / "legal"
    if legal.is_dir():
        privacy = legal / "privacy.html"
        assert privacy.is_file()
        resolved = urljoin(origin + "/legal/privacy", "../css/site.css")
        assert urlparse(resolved).path == "/css/site.css"
    assert not problems, "\n".join(problems)


def test_owned_files_follow_govwatcher_rules() -> None:
    hits = []
    for path in OWNED:
        text = _read(path)
        if BANNED.search(text):
            hits.append(f"{path.relative_to(ROOT)}: {BANNED.search(text).group(0)}")
        if SECRETISH.search(text):
            hits.append(f"{path.relative_to(ROOT)} contains a secret-like value")
        lowered = text.casefold()
        if "vercel" in lowered:
            hits.append(f"{path.relative_to(ROOT)} mentions Vercel")
    assert not hits, "\n".join(hits)
    functions_blob = "\n".join(_read(path) for path in FUNCTIONS.rglob("*.js"))
    assert "SUPABASE_URL" in functions_blob
    assert "SUPABASE_ANON_KEY" in functions_blob
    assert "wtxnczjtsmxriwystrtg" in functions_blob
    assert "house-ptr" in functions_blob
    repo_text = "\n".join(
        _read(path)
        for path in [ROOT / "wrangler.toml", WORKFLOW, DOCS / "_headers", DOCS / "_redirects"]
    )
    assert "paid" not in repo_text.casefold()


def test_cloudflare_workflow_skips_without_secrets_and_keeps_scraper() -> None:
    text = _read(WORKFLOW)
    assert "workflow_dispatch" in text
    assert "branches:" in text and "main" in text
    assert "CLOUDFLARE_API_TOKEN" in text
    assert "CLOUDFLARE_ACCOUNT_ID" in text
    assert "skipping Cloudflare Pages deploy" in text
    assert "wrangler" in text and "pages deploy" in text
    assert "govwatcher" in text
    scrape = _read(SCRAPE)
    assert "python -m scrapers" in scrape
    assert (ROOT / ".github" / "workflows" / "ci.yml").is_file()


def test_pages_functions_javascript() -> None:
    completed = subprocess.run(
        ["node", str(ROOT / "tests" / "cloudflare_functions.mjs")],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
