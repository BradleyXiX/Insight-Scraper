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


def test_audit_website_signal_crawls_contact_page_before_closing_context():
    class FakePage:
        def __init__(self, context):
            self.context = context
            self.url = ""

        async def goto(self, url, **kwargs):
            if self.context.closed:
                raise RuntimeError("TargetClosedError: context already closed")
            self.url = url
            return SimpleNamespace(status=200)

        async def wait_for_load_state(self, state, **kwargs):
            return None

        async def evaluate(self, script):
            if "performance" in script:
                return 850
            return False

        async def content(self):
            if self.url.endswith("/contact"):
                return "<html><body><a href='mailto:hello@solar.co.ke'>Email</a></body></html>"
            return "<html><head><title>Solar Co</title></head><body><a href='/contact'>Contact</a></body></html>"

        async def close(self):
            return None

    class FakeContext:
        def __init__(self):
            self.closed = False
            self.pages_opened = 0

        async def add_init_script(self, script):
            return None

        async def route(self, pattern, handler):
            return None

        async def new_page(self):
            if self.closed:
                raise RuntimeError("TargetClosedError: context already closed")
            self.pages_opened += 1
            return FakePage(self)

        async def close(self):
            self.closed = True

    class FakeBrowser:
        def __init__(self):
            self.ctx = FakeContext()

        async def new_context(self, **kwargs):
            return self.ctx

    browser = FakeBrowser()
    result = asyncio.run(scraper_worker._audit_website_signal(browser, "https://solar.co.ke"))
    assert browser.ctx.closed is True
    assert browser.ctx.pages_opened == 2
    assert result["email"] == "hello@solar.co.ke"
    assert result["mobile_load_ms"] == 850
    assert result["audit_failed"] is False


def test_audit_website_signal_does_not_fabricate_load_time_on_failure():
    class FailingPage:
        async def goto(self, url, **kwargs):
            raise TimeoutError("Navigation timeout")

        async def content(self):
            return ""

        async def close(self):
            return None

    class FakeContext:
        def __init__(self):
            self.closed = False

        async def add_init_script(self, script):
            return None

        async def route(self, pattern, handler):
            return None

        async def new_page(self):
            return FailingPage()

        async def close(self):
            self.closed = True

    class FakeBrowser:
        def __init__(self):
            self.ctx = FakeContext()

        async def new_context(self, **kwargs):
            return self.ctx

    result = asyncio.run(scraper_worker._audit_website_signal(FakeBrowser(), "https://broken.example"))
    assert result["mobile_load_ms"] == 0
    assert result["audit_failed"] is True


def test_names_match_guards_against_stale_detail_pane():
    assert scraper_worker._names_match("Nairobi Street Kitchen", "Nairobi Street Kitchen") is True
    assert scraper_worker._names_match("About Thyme Restaurant", "About Thyme") is True
    assert scraper_worker._names_match("Inca Restaurant", "CRAVE KENYA - KILIMANI") is False
    assert scraper_worker._names_match("CJ's", "The Carnivore Restaurant") is False
    assert scraper_worker._names_match("", "Anything") is False


def test_audit_website_signal_captures_redirected_https_final_url():
    class RedirectPage:
        def __init__(self):
            self.url = ""

        async def goto(self, url, **kwargs):
            self.url = "https://upgraded.example/"
            return SimpleNamespace(status=200)

        async def wait_for_load_state(self, state, **kwargs):
            return None

        async def evaluate(self, script):
            if "performance" in script:
                return 900
            return True

        async def content(self):
            return "<html><head><title>Upgraded</title></head><body>Hello</body></html>"

        async def close(self):
            return None

    class FakeContext:
        async def add_init_script(self, script):
            return None

        async def route(self, pattern, handler):
            return None

        async def new_page(self):
            return RedirectPage()

        async def close(self):
            return None

    class FakeBrowser:
        async def new_context(self, **kwargs):
            return FakeContext()

    res = asyncio.run(scraper_worker._audit_website_signal(FakeBrowser(), "http://upgraded.example"))
    assert res["final_url"] == "https://upgraded.example/"
    assert res["audit_failed"] is False


def test_compute_pitch_avoids_false_claims_on_failed_audits_and_respects_https_upgrade():
    rank_fail, hook_fail = scraper_worker.compute_pitch(
        "https://unreachable.example", 0, False, audit_failed=True
    )
    assert rank_fail == 5
    assert "verify manually" in hook_fail.lower()

    rank_https, _ = scraper_worker.compute_pitch(
        "https://upgraded.example/", 1200, True, audit_failed=False
    )
    assert rank_https == 5

    rank_http, _ = scraper_worker.compute_pitch(
        "http://still-http.example/", 1200, True, audit_failed=False
    )
    assert rank_http == 2


def test_audit_website_signal_marks_failed_even_with_partial_html_or_http_error():
    class PartialTimeoutPage:
        def __init__(self):
            self.url = "http://partial.example/"

        async def goto(self, url, **kwargs):
            raise TimeoutError("Navigation timeout")

        async def content(self):
            return "<html><body>partial error shell</body></html>"

        async def close(self):
            return None

    class HttpErrorPage:
        def __init__(self):
            self.url = "http://blocked.example/"

        async def goto(self, url, **kwargs):
            return SimpleNamespace(status=406)

        async def wait_for_load_state(self, state, **kwargs):
            return None

        async def evaluate(self, script):
            if "performance" in script:
                return 300
            return False

        async def content(self):
            return "<html><body>406 Not Acceptable</body></html>"

        async def close(self):
            return None

    class FakeContext:
        def __init__(self, page):
            self._page = page

        async def add_init_script(self, script):
            return None

        async def route(self, pattern, handler):
            return None

        async def new_page(self):
            return self._page

        async def close(self):
            return None

    class FakeBrowser:
        def __init__(self, page):
            self._page = page

        async def new_context(self, **kwargs):
            return FakeContext(self._page)

    timeout_res = asyncio.run(
        scraper_worker._audit_website_signal(FakeBrowser(PartialTimeoutPage()), "http://partial.example/")
    )
    assert timeout_res["audit_failed"] is True
    assert timeout_res["mobile_load_ms"] == 0

    err_res = asyncio.run(
        scraper_worker._audit_website_signal(FakeBrowser(HttpErrorPage()), "http://blocked.example/")
    )
    assert err_res["audit_failed"] is True
    rank_err, _ = scraper_worker.compute_pitch(
        "http://blocked.example/", err_res["mobile_load_ms"], err_res["has_chatbot"], audit_failed=err_res["audit_failed"]
    )
    assert rank_err == 5


def test_is_low_memory_mode_defaults_off_in_dev_and_on_in_production(monkeypatch):
    monkeypatch.delenv("LOW_MEMORY_MODE", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "development")
    assert scraper_worker.is_low_memory_mode() is False

    monkeypatch.setenv("ENVIRONMENT", "production")
    assert scraper_worker.is_low_memory_mode() is True

    monkeypatch.setenv("LOW_MEMORY_MODE", "true")
    monkeypatch.setenv("ENVIRONMENT", "development")
    assert scraper_worker.is_low_memory_mode() is True

    monkeypatch.setenv("LOW_MEMORY_MODE", "false")
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert scraper_worker.is_low_memory_mode() is False


def test_chatbot_detection_script_includes_whatsapp_and_messenger_widgets():
    script = scraper_worker.CHATBOT_DETECTION_SCRIPT
    assert "wa.me/" in script
    assert "joinchat" in script
    assert "fb-customerchat" in script
