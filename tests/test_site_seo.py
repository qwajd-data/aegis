from __future__ import annotations

from pathlib import Path

from aegis.paths import find_root

LIVE = "https://qwajd-data.github.io/aegis/"
AI_CRAWLERS = (
    "GPTBot",
    "ChatGPT-User",
    "OAI-SearchBot",
    "ClaudeBot",
    "Claude-Web",
    "PerplexityBot",
    "Google-Extended",
    "Applebot-Extended",
    "CCBot",
    "Amazonbot",
)


def _site() -> Path:
    return find_root() / "site"


def test_public_index_is_prerendered_and_indexable() -> None:
    html = (_site() / "index.html").read_text(encoding="utf-8")
    assert 'name="robots" content="index, follow"' in html
    assert "noindex" not in html.lower()
    assert f'<link rel="canonical" href="{LIVE}" />' in html
    assert "<title>Aegis: Governed AI Agent Platform</title>" in html
    assert 'name="description"' in html
    assert "Ask a question" in html
    assert "Production design" in html
    assert "Approved regions" in html
    assert "54" in html and "44,089" in html
    assert "apu-emissions-ops" in html
    assert "Anomalies to review" in html
    assert 'id="ask"' in html


def test_og_card_is_not_indexed() -> None:
    html = (_site() / "assets" / "og-card.html").read_text(encoding="utf-8")
    assert 'name="robots" content="noindex, nofollow"' in html
    assert f'<link rel="canonical" href="{LIVE}assets/og-card.html" />' in html


def test_robots_allows_search_and_ai_crawlers() -> None:
    robots = (_site() / "robots.txt").read_text(encoding="utf-8")
    assert "User-agent: *" in robots
    assert "Allow: /" in robots
    assert f"Sitemap: {LIVE}sitemap.xml" in robots
    for agent in AI_CRAWLERS:
        assert f"User-agent: {agent}" in robots
        block = robots.split(f"User-agent: {agent}", 1)[1]
        assert "Allow: /" in block.split("User-agent:", 1)[0]


def test_sitemap_lists_the_live_demo() -> None:
    sitemap = (_site() / "sitemap.xml").read_text(encoding="utf-8")
    assert f"<loc>{LIVE}</loc>" in sitemap
    assert "og-card.html" not in sitemap
