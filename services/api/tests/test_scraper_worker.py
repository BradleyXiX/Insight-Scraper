"""Unit tests for scraper_worker routing, HTTP status checks, and audit lifecycle."""

import asyncio
from types import SimpleNamespace

import pytest

import scraper_worker


def test_select_scraper_route_respects_explicit_source_for_kenya():
    assert scraper_worker.select_scraper_route("gmaps", "KE") == "gmaps"
    assert scraper_worker.select_scraper_route("yellowpages-intl", "KE") == "yellowpages-intl"
    assert scraper_worker.select_scraper_route("yellowpageskenya", "KE") == "kenya-directory"
    assert scraper_worker.select_scraper_route("duckduckgo-places", "US") == "duckduckgo-places"


def test_scrape_kenya_directory_surfaces_http_503():
    class FakePage:
        async def goto(self, url, **kwargs):
            return SimpleNamespace(status=503)

        async def content(self):
            return "<html>503 Service Unavailable</html>"

    with pytest.raises(RuntimeError, match="HTTP 503") as exc_info:
        asyncio.run(scraper_worker._scrape_kenya_directory(FakePage(), "solar", 10))

    assert "Google Maps" in str(exc_info.value)


def test_scrape_yellowpages_intl_surfaces_gb_403_and_unsupported_regions():
    class FakePage:
        async def goto(self, url, **kwargs):
            return SimpleNamespace(status=403)

        async def content(self):
            return "<html>Just a moment...</html>"

    with pytest.raises(RuntimeError, match="HTTP 403") as exc_info:
        asyncio.run(scraper_worker._scrape_yellowpages_intl(FakePage(), "dentists", "GB", 10))
    assert "Google Maps" in str(exc_info.value)

    for reg in ("CA", "AU", "AE"):
        with pytest.raises(RuntimeError, match="Google Maps"):
            asyncio.run(scraper_worker._scrape_yellowpages_intl(FakePage(), "dentists", reg, 10))
