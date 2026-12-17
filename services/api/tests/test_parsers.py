import re
from pathlib import Path
import pytest

import config
import parsers

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"

REQUIRED_LEAD_KEYS = (
    "Business Name",
    "Phone",
    "Website",
    "Email",
    "Socials",
    "Has_Chatbot_Widget",
    "Mobile_Load_Ms",
    "Pitch_Hook",
    "Region",
)


def test_gmaps_fixture_parses_expected_businesses():
    html = (FIXTURES_DIR / "gmaps" / "sample.html").read_text(encoding="utf-8")
    leads = parsers.parse_gmaps(html, region="US")
    assert len(leads) == 4
    for key in REQUIRED_LEAD_KEYS:
        assert key in leads[0]

    assert leads[0]["Business Name"] == "Cedar Ridge Dental"
    assert leads[0]["Phone"] == "+1-512-555-0101"
    assert leads[0]["Website"] == "https://cedar-ridge-dental.example"
    assert leads[0]["Region"] == "US"

    assert leads[1]["Business Name"] == "Harborview Family Dentistry"
    assert leads[1]["Phone"] == "(512) 555-0142"
    assert leads[1]["Website"] == "https://harborview-dentistry.example"

    assert leads[2]["Business Name"] == "Northside Orthodontics"
    assert leads[2]["Phone"] == "Hidden"
    assert leads[2]["Website"] == "http://northside-ortho.example"

    assert leads[3]["Business Name"] == "Oakwood Dental Studio"
    assert leads[3]["Phone"] == "Hidden"
    assert leads[3]["Website"] == ""

    assert len(parsers.parse_gmaps(html, region="US", limit=2)) == 2


def test_duckduckgo_fixture_parses_expected_businesses():
    html = (FIXTURES_DIR / "duckduckgo-places" / "sample.html").read_text(
        encoding="utf-8"
    )
    leads = parsers.parse_duckduckgo(html, region="US")
    # DuckDuckGo currently responds with an error page / anti-bot block, returning []
    assert leads == []


def test_yellowpages_fixture_parses_expected_businesses():
    html = (FIXTURES_DIR / "yellowpages-intl" / "sample.html").read_text(
        encoding="utf-8"
    )
    leads = parsers.parse_yellowpages(html, region="US")
    assert len(leads) == 3
    for key in REQUIRED_LEAD_KEYS:
        assert key in leads[0]

    assert leads[0]["Business Name"] == "Cedar Valley Dental"
    assert leads[0]["Phone"] == "(512) 555-0110"
    assert leads[0]["Website"] == "https://cedar-valley-dental.example"
    assert leads[0]["Region"] == "US"

    assert leads[1]["Business Name"] == "Riverfront Dental Group"
    assert leads[1]["Phone"] == "(512) 555-0122"
    assert leads[1]["Website"] == "https://riverfront-dental.example"

    assert leads[2]["Business Name"] == "Midtown Dental Care"
    assert leads[2]["Phone"] == "Hidden"
    assert leads[2]["Website"] == ""

    assert len(parsers.parse_yellowpages(html, region="US", limit=2)) == 2


def test_a_broken_fixture_returns_an_empty_list_not_an_exception():
    garbage = "<<<malformed html>>> <div> unclosed <><!@#$%^"
    assert parsers.parse_gmaps(garbage) == []
    assert parsers.parse_duckduckgo(garbage) == []
    assert parsers.parse_yellowpages(garbage) == []
    assert parsers.parse_gmaps("") == []
    assert parsers.parse_duckduckgo("") == []
    assert parsers.parse_yellowpages("") == []


def test_source_info_marks_a_degraded_source(authed_client, local_mode):
    assert "gmaps" in config.SOURCE_INFO
    assert config.SOURCE_INFO["gmaps"]["degraded"] is False

    assert "duckduckgo-places" in config.SOURCE_INFO
    assert config.SOURCE_INFO["duckduckgo-places"]["degraded"] is True
    assert len(config.SOURCE_INFO["duckduckgo-places"]["note"]) > 0

    assert "yellowpages-intl" in config.SOURCE_INFO

    resp = authed_client.get("/api/sources")
    assert resp.status_code == 200
    data = resp.json()
    assert "sources" in data
    assert data["sources"]["duckduckgo-places"]["degraded"] is True


def test_fixtures_are_minimal_synthetic_and_scrubbed():
    html_files = sorted(FIXTURES_DIR.rglob("*.html"))
    assert len(html_files) == 3

    for fixture_path in html_files:
        raw_bytes = fixture_path.read_bytes()
        assert len(raw_bytes) < 16_384, f"{fixture_path} exceeds 16 KiB limit"
        text = raw_bytes.decode("utf-8")
        assert "<script" not in text.lower(), f"{fixture_path} contains a <script> tag"
        assert (
            re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text) is None
        ), f"{fixture_path} contains an IPv4 address"


def test_gmaps_filters_relative_aclk_ad_links_and_unwraps_adurl():
    html = """
    <div role="feed">
      <div>
        <div role="article" aria-label="Ad No Dest">
          <div class="fontHeadlineSmall">Ad No Dest</div>
          <a data-value="Website" href="/aclk?sa=L&amp;adurl&amp;ctype=99">Website</a>
        </div>
      </div>
      <div>
        <div role="article" aria-label="Ad With Dest">
          <div class="fontHeadlineSmall">Ad With Dest</div>
          <a data-value="Website" href="/aclk?sa=L&amp;adurl=https%3A%2F%2Freal-solar.co.ke%2F">Website</a>
        </div>
      </div>
      <div>
        <div role="article" aria-label="Organic Biz">
          <div class="fontHeadlineSmall">Organic Biz</div>
          <a data-value="Website" href="https://organic-biz.co.ke/">Website</a>
        </div>
      </div>
    </div>
    """
    leads = parsers.parse_gmaps(html, region="KE")
    assert len(leads) == 3
    assert leads[0]["Website"] == ""
    assert leads[1]["Website"] == "https://real-solar.co.ke/"
    assert leads[2]["Website"] == "https://organic-biz.co.ke/"


def test_gmaps_extracts_place_url_and_parses_detail_pane():
    list_html = """
    <div role="feed">
      <div>
        <div role="article" aria-label="Nairobi Street Kitchen">
          <a class="hfpxzc" href="https://www.google.com/maps/place/Nairobi+Street+Kitchen/data=!4m7">Nairobi Street Kitchen</a>
          <div class="fontHeadlineSmall">Nairobi Street Kitchen</div>
        </div>
      </div>
    </div>
    """
    leads = parsers.parse_gmaps(list_html, region="KE")
    assert len(leads) == 1
    assert leads[0]["Website"] == ""
    assert leads[0]["Phone"] == "Hidden"
    assert leads[0]["Place_URL"] == "https://www.google.com/maps/place/Nairobi+Street+Kitchen/data=!4m7"

    detail_html = """
    <div role="main">
      <h1 class="DUwDvf">Nairobi Street Kitchen</h1>
      <a data-item-id="authority" href="http://www.nairobistreetkitchen.com/">Website</a>
      <button data-item-id="phone:tel:0707800800">0707 800800</button>
    </div>
    """
    website, phone = parsers.parse_gmaps_detail(detail_html)
    assert website == "http://www.nairobistreetkitchen.com/"
    assert phone == "0707800800"

    ad_detail_html = """
    <div role="main">
      <a data-item-id="authority" href="/aclk?sa=L&amp;adurl=">Website</a>
    </div>
    """
    assert parsers.parse_gmaps_detail(ad_detail_html) == ("", "Hidden")


def test_extract_emails_filters_placeholder_and_platform_emails():
    from bs4 import BeautifulSoup

    html = """
    <html><body>
      <a href="mailto:user@domain.com">Placeholder Mailto</a>
      <p>Contact form placeholder: name@myname.com, info@yourdomain.com, foo@sentry-next.wixpress.com</p>
      <p>Real contact: hello@about-thyme.com</p>
    </body></html>
    """
    soup = BeautifulSoup(html, "html.parser")
    email, _ = parsers._extract_emails_and_socials(soup, soup.get_text(separator=" "))
    assert email == "hello@about-thyme.com"

    only_placeholders_html = """
    <html><body>
      <a href="mailto:name@myname.com">Form</a>
      <p>user@domain.com info@example.com</p>
    </body></html>
    """
    soup2 = BeautifulSoup(only_placeholders_html, "html.parser")
    email2, _ = parsers._extract_emails_and_socials(soup2, soup2.get_text(separator=" "))
    assert email2 == ""


def test_is_social_only_url_distinguishes_social_profiles_from_owned_websites():
    assert parsers.is_social_only_url("https://www.instagram.com/cafekenya/") is True
    assert parsers.is_social_only_url("https://m.facebook.com/NairobiBakery") is True
    assert parsers.is_social_only_url("https://linktr.ee/brandname") is True
    assert parsers.is_social_only_url("https://wa.me/254712345678") is True
    assert parsers.is_social_only_url("https://www.tiktok.com/@shop") is True

    assert parsers.is_social_only_url("https://about-thyme.com/") is False
    assert parsers.is_social_only_url("https://ecodeshpower.com/") is False
    assert parsers.is_social_only_url("") is False


def test_gmaps_extracts_rating_and_review_count_from_aria_and_spans():
    html = """
    <div role="feed">
      <div>
        <div role="article" aria-label="About Thyme">
          <div class="fontHeadlineSmall">About Thyme</div>
          <span role="img" aria-label="4.5 stars 2,811 Reviews"></span>
        </div>
      </div>
      <div>
        <div role="article" aria-label="Span Cafe">
          <div class="fontHeadlineSmall">Span Cafe</div>
          <span class="MW4etd">4.8</span>
          <span class="UY7F9">(367)</span>
        </div>
      </div>
      <div>
        <div role="article" aria-label="New Biz">
          <div class="fontHeadlineSmall">New Biz</div>
        </div>
      </div>
    </div>
    """
    leads = parsers.parse_gmaps(html, region="KE")
    assert len(leads) == 3
    assert leads[0]["Rating"] == 4.5
    assert leads[0]["Review_Count"] == 2811
    assert leads[1]["Rating"] == 4.8
    assert leads[1]["Review_Count"] == 367
    assert leads[2]["Rating"] is None
    assert leads[2]["Review_Count"] == 0

