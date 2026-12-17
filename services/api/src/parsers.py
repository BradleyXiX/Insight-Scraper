"""HTML parsers for multi-source business lead extraction.

Extracts structured candidate business leads from raw HTML without requiring a live browser.
"""

import re
import urllib.parse
from bs4 import BeautifulSoup


def _clean_business_name(raw_name: str, domain: str = "") -> str:
    """Cleans up raw title or site name into a concise business name."""
    if not raw_name or raw_name == "N/A":
        if domain:
            cleaned_domain = (
                re.sub(r"^(https?://)?(www\.)?", "", domain)
                .split("/")[0]
                .split(".")[0]
            )
            return cleaned_domain.capitalize()
        return "Unknown Business"

    parts = re.split(r"[\-\|\–\—\:]", raw_name)
    best_part = parts[0].strip()
    if len(best_part) < 3 and len(parts) > 1:
        best_part = parts[1].strip()
    return best_part[:70] if best_part else "Unknown Business"


def _extract_phone_from_soup(soup: BeautifulSoup, text: str) -> str:
    """Extracts phone number from tel: links or regex patterns."""
    tel_link = soup.select_one('a[href^="tel:"]')
    if tel_link and tel_link.get("href"):
        raw_phone = tel_link["href"].replace("tel:", "").strip()
        return urllib.parse.unquote(raw_phone)

    phone_pattern = r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3}[-.\s]?\d{3,4}"
    match = re.search(phone_pattern, text)
    if match:
        found = match.group(0).strip()
        if len(re.sub(r"\D", "", found)) >= 7:
            return found
    return "Hidden"


_PLACEHOLDER_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "myname.com",
    "yourdomain.com",
    "domain.com",
    "email.com",
    "yoursite.com",
    "website.com",
    "company.com",
    "test.com",
    "sentry.io",
    "wixpress.com",
    "sentry-next.wixpress.com",
}

_PLACEHOLDER_EMAIL_EXACT = {
    "name@myname.com",
    "user@domain.com",
    "email@example.com",
    "your@email.com",
    "you@example.com",
    "info@example.com",
}


def _is_valid_business_email(email: str) -> bool:
    clean = (email or "").strip().lower()
    if not clean or "@" not in clean:
        return False
    if re.search(r"\.(png|jpg|jpeg|gif|webp|svg|css|js|woff|woff2)$", clean):
        return False
    if clean in _PLACEHOLDER_EMAIL_EXACT:
        return False
    domain = clean.rsplit("@", 1)[1]
    return not any(domain == d or domain.endswith(f".{d}") for d in _PLACEHOLDER_EMAIL_DOMAINS)


def _extract_emails_and_socials(
    soup: BeautifulSoup, text: str
) -> tuple[str, list[str]]:
    """Extracts email addresses and social media profile URLs."""
    emails = set()

    for a in soup.select('a[href^="mailto:"]'):
        href = a["href"].replace("mailto:", "").split("?")[0].strip().lower()
        if _is_valid_business_email(href):
            emails.add(href)

    email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b"
    for match in re.findall(email_pattern, text):
        clean_email = match.lower()
        if _is_valid_business_email(clean_email):
            emails.add(clean_email)

    social_domains = [
        "facebook.com",
        "instagram.com",
        "linkedin.com",
        "twitter.com",
        "x.com",
        "youtube.com",
        "tiktok.com",
    ]
    socials = set()
    for a in soup.select("a[href]"):
        href = a["href"].strip()
        for domain in social_domains:
            if domain in href:
                if not any(
                    skip in href
                    for skip in [
                        "sharer",
                        "share",
                        "intent/tweet",
                        "shareArticle",
                        "policy",
                        "terms",
                    ]
                ):
                    socials.add(href)

    primary_email = sorted(list(emails))[0] if emails else ""
    return primary_email, sorted(list(socials))


SOCIAL_ONLY_DOMAINS = (
    "instagram.com",
    "facebook.com",
    "fb.com",
    "fb.me",
    "tiktok.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "youtube.com",
    "youtu.be",
    "linktr.ee",
    "linktree.com",
    "wa.me",
    "whatsapp.com",
)


def is_social_only_url(url: str) -> bool:
    """Return True when a URL points to a social/messaging profile rather than an owned website."""
    cleaned = (url or "").strip()
    if not cleaned:
        return False
    parsed = urllib.parse.urlparse(cleaned if "://" in cleaned else f"https://{cleaned}")
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if host.startswith("m."):
        host = host[2:]
    return bool(host and any(host == d or host.endswith(f".{d}") for d in SOCIAL_ONLY_DOMAINS))


def _sanitize_website_url(href: str) -> str:
    """Clean directory/Maps website links, resolving or dropping ad redirects."""
    cleaned = (href or "").strip()
    if not cleaned:
        return ""

    lowered = cleaned.lower()
    if lowered.startswith("/aclk") or "googleadservices.com" in lowered or "google.com/aclk" in lowered:
        parsed = urllib.parse.urlparse(cleaned)
        adurl = urllib.parse.parse_qs(parsed.query).get("adurl", [])
        if adurl:
            candidate = adurl[0].strip()
            if candidate.lower().startswith(("http://", "https://")):
                return candidate
        return ""

    if not lowered.startswith(("http://", "https://")):
        return ""

    return cleaned


def _extract_gmaps_rating_and_reviews(card: BeautifulSoup) -> tuple[float | None, int]:
    """Extract star rating and review count from a Google Maps result card."""
    rating: float | None = None
    review_count = 0

    for img in card.select('[role="img"][aria-label]'):
        label = (img.get("aria-label") or "").strip()
        if "star" not in label.lower():
            continue
        match = re.search(
            r"(\d+(?:\.\d+)?)\s*stars?(?:\s+([\d,]+)\s*reviews?)?",
            label,
            re.IGNORECASE,
        )
        if match:
            try:
                parsed_rating = round(float(match.group(1)), 1)
                if 0.0 < parsed_rating <= 5.0:
                    rating = parsed_rating
            except ValueError:
                pass
            if match.group(2):
                try:
                    parsed_reviews = int(match.group(2).replace(",", ""))
                    if parsed_reviews >= 0:
                        review_count = parsed_reviews
                except ValueError:
                    pass
            break

    if rating is None:
        rating_el = card.select_one("span.MW4etd")
        if rating_el:
            try:
                parsed_rating = round(float(rating_el.get_text(strip=True)), 1)
                if 0.0 < parsed_rating <= 5.0:
                    rating = parsed_rating
            except ValueError:
                pass

    if review_count == 0:
        reviews_el = card.select_one("span.UY7F9")
        if reviews_el:
            digits = re.sub(r"[^\d]", "", reviews_el.get_text(strip=True))
            if digits:
                try:
                    review_count = max(0, int(digits))
                except ValueError:
                    pass

    return rating, review_count


def parse_gmaps(
    html: str, region: str = "US", limit: int | None = None
) -> list[dict]:
    """Parse Google Maps search results page HTML into lead candidate dicts."""
    if not html or not isinstance(html, str):
        return []
    leads = []
    try:
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select('div[role="feed"] > div > div[role="article"]')
        if not cards:
            cards = soup.select('div[role="article"]')

        for card in cards:
            if limit is not None and len(leads) >= limit:
                break

            name_el = card.select_one("div.fontHeadlineSmall") or card.select_one(
                'div[class*="qBF1Pd"]'
            )
            name = (
                name_el.text.strip()
                if name_el
                else (card.get("aria-label") or "Unknown Business")
            )
            if not name or name == "Unknown Business":
                continue

            website = ""
            website_el = (
                card.select_one('a[data-value="Website"]')
                or card.select_one('a[aria-label*="website" i]')
                or card.select_one('a[data-item-id="authority"]')
            )
            if website_el and website_el.get("href"):
                website = _sanitize_website_url(website_el["href"])

            place_el = card.select_one('a[href*="/maps/place/"]')
            place_url = (
                place_el["href"].strip()
                if (place_el and place_el.get("href"))
                else ""
            )

            card_text = card.get_text(separator=" ")
            phone = _extract_phone_from_soup(card, card_text)
            rating, review_count = _extract_gmaps_rating_and_reviews(card)

            leads.append(
                {
                    "Business Name": name,
                    "Phone": phone,
                    "Website": website,
                    "Place_URL": place_url,
                    "Rating": rating,
                    "Review_Count": review_count,
                    "Email": "",
                    "Socials": [],
                    "Has_Chatbot_Widget": False,
                    "Mobile_Load_Ms": 0,
                    "Pitch_Hook": "",
                    "Region": region,
                }
            )
    except Exception:
        return []
    return leads


def parse_gmaps_detail(html: str) -> tuple[str, str]:
    """Extract (website, phone) from a Google Maps place detail pane HTML."""
    if not html or not isinstance(html, str):
        return ("", "Hidden")
    try:
        soup = BeautifulSoup(html, "html.parser")
        website = ""
        website_el = (
            soup.select_one('a[data-item-id="authority"]')
            or soup.select_one('a[aria-label^="Website:"]')
        )
        if website_el and website_el.get("href"):
            website = _sanitize_website_url(website_el["href"])

        phone = "Hidden"
        phone_btn = soup.select_one('button[data-item-id^="phone:tel:"]')
        if phone_btn and phone_btn.get("data-item-id"):
            raw = phone_btn["data-item-id"].replace("phone:tel:", "", 1).strip()
            candidate = urllib.parse.unquote(raw)
            if candidate:
                phone = candidate

        if phone == "Hidden":
            tel_link = soup.select_one('a[href^="tel:"]')
            if tel_link and tel_link.get("href"):
                raw = tel_link["href"].replace("tel:", "", 1).strip()
                candidate = urllib.parse.unquote(raw)
                if candidate:
                    phone = candidate

        if phone == "Hidden":
            phone_aria = soup.select_one('button[aria-label^="Phone:"]')
            if phone_aria and phone_aria.get("aria-label"):
                candidate = phone_aria["aria-label"].split(":", 1)[-1].strip()
                if candidate:
                    phone = candidate

        return (website, phone)
    except Exception:
        return ("", "Hidden")


def parse_duckduckgo(
    html: str, region: str = "US", limit: int | None = None
) -> list[dict]:
    """Parse DuckDuckGo Places search results page HTML into lead candidate dicts."""
    if not html or not isinstance(html, str):
        return []
    leads = []
    try:
        soup = BeautifulSoup(html, "html.parser")
        place_items = soup.select(
            '.module--places .place-list__item, [data-testid="place-item"], .result--places'
        )
        for item in place_items[:limit] if limit is not None else place_items:
            name_el = item.select_one(
                '.place-list__item__title, [data-testid="place-title"], h2'
            )
            name = name_el.text.strip() if name_el else "Unknown Business"

            website = ""
            web_el = item.select_one('a[href^="http"]:not([href*="duckduckgo"])')
            if web_el and web_el.get("href"):
                website = web_el["href"]

            item_text = item.get_text(separator=" ")
            phone = _extract_phone_from_soup(item, item_text)

            leads.append(
                {
                    "Business Name": name,
                    "Phone": phone,
                    "Website": website,
                    "Email": "",
                    "Socials": [],
                    "Has_Chatbot_Widget": False,
                    "Mobile_Load_Ms": 0,
                    "Pitch_Hook": "",
                    "Region": region,
                }
            )

        if not leads:
            web_results = soup.select("article.result, .result__body")
            for res in web_results[:limit] if limit is not None else web_results:
                title_el = res.select_one("h2, .result__title")
                name = title_el.text.strip() if title_el else "Business"
                link_el = res.select_one('a[href^="http"]')
                website = link_el["href"] if link_el else ""
                if website and "duckduckgo.com" not in website:
                    leads.append(
                        {
                            "Business Name": _clean_business_name(
                                name, domain=website
                            ),
                            "Phone": "Hidden",
                            "Website": website,
                            "Email": "",
                            "Socials": [],
                            "Has_Chatbot_Widget": False,
                            "Mobile_Load_Ms": 0,
                            "Pitch_Hook": "",
                            "Region": region,
                        }
                    )
    except Exception:
        return []
    return leads


def parse_kenya(html: str, limit: int | None = None) -> list[dict]:
    """Parse yellowpageskenya.com search results page HTML into lead candidate dicts."""
    if not html or not isinstance(html, str):
        return []
    leads = []
    try:
        soup = BeautifulSoup(html, "html.parser")
        cards = []
        for h2 in soup.find_all("h2"):
            card = h2.find_parent("div", class_="bg-white")
            if card and card not in cards and card.select_one('a[href^="tel:"]'):
                cards.append(card)

        for business in cards[:limit] if limit is not None else cards:
            name_el = business.select_one("h2")
            name = name_el.text.strip() if name_el else "Unknown Business"

            phone_el = business.select_one('a[href^="tel:"]')
            phone = (
                phone_el["href"].replace("tel:", "").strip()
                if (phone_el and phone_el.has_attr("href"))
                else "Hidden"
            )

            website = ""
            for a_tag in business.select("a[href]"):
                href = a_tag["href"]
                if href.startswith("http") and "yellowpageskenya" not in href:
                    website = href
                    break

            card_text = business.get_text(separator=" ")
            email, socials = _extract_emails_and_socials(business, card_text)

            leads.append(
                {
                    "Business Name": name,
                    "Phone": phone,
                    "Website": website,
                    "Email": email,
                    "Socials": socials,
                    "Has_Chatbot_Widget": False,
                    "Mobile_Load_Ms": 0,
                    "Pitch_Hook": "",
                    "Region": "KE",
                }
            )
    except Exception:
        return []
    return leads


def parse_yellowpages(
    html: str, region: str = "US", limit: int | None = None
) -> list[dict]:
    """Parse country-specific yellowpages directory search results page HTML."""
    if not html or not isinstance(html, str):
        return []
    region = region.upper()
    if region == "KE":
        return parse_kenya(html, limit=limit)

    leads = []
    try:
        soup = BeautifulSoup(html, "html.parser")
        if region == "US":
            cards = soup.select(".result, .srp-listing")
            for card in cards[:limit] if limit is not None else cards:
                name_el = card.select_one("a.business-name")
                name = name_el.text.strip() if name_el else "Unknown"
                phone_el = card.select_one(
                    '.phones.phone.primary, [itemprop="telephone"]'
                )
                phone = phone_el.text.strip() if phone_el else "Hidden"
                web_el = card.select_one(
                    'a.track-visit-website, a[href^="http"]:not([href*="yellowpages.com"])'
                )
                website = web_el["href"] if web_el else ""
                leads.append(
                    {
                        "Business Name": name,
                        "Phone": phone,
                        "Website": website,
                        "Email": "",
                        "Socials": [],
                        "Has_Chatbot_Widget": False,
                        "Mobile_Load_Ms": 0,
                        "Pitch_Hook": "",
                        "Region": region,
                    }
                )
        elif region == "GB":
            cards = soup.select(
                '.businessCapsule, div[itemtype*="LocalBusiness"]'
            )
            for card in cards[:limit] if limit is not None else cards:
                name_el = card.select_one(".businessCapsule--title, h2")
                name = name_el.text.strip() if name_el else "Unknown"
                phone_el = card.select_one(
                    'a[href^="tel:"], .business--telephone'
                )
                phone = phone_el.text.strip() if phone_el else "Hidden"
                web_el = card.select_one(
                    'a[data-tracking*="website"], a[href^="http"]:not([href*="yell.com"])'
                )
                website = web_el["href"] if web_el else ""
                leads.append(
                    {
                        "Business Name": name,
                        "Phone": phone,
                        "Website": website,
                        "Email": "",
                        "Socials": [],
                        "Has_Chatbot_Widget": False,
                        "Mobile_Load_Ms": 0,
                        "Pitch_Hook": "",
                        "Region": region,
                    }
                )
        elif region in ["CA", "AU", "AE"]:
            leads = parse_duckduckgo(html, region=region, limit=limit)
    except Exception:
        return []
    return leads


def pitch_rank_for(
    website: str | None, mobile_load_ms: int = 0, has_chatbot: bool = False
) -> tuple[int, str]:
    """Calculate the pitch rank (1-5) and pitch hook for a prospect business lead.

    Precedence (first match wins):
      1. mobile_load_ms > 3000
      2. website is http:// only (no TLS)
      3. has a website and no chat widget
      4. no website at all
      5. otherwise
    """
    url = (website or "").strip()
    if not url:
        return (4, "There is no site to find — just a directory listing.")

    if mobile_load_ms > 3000:
        sec = mobile_load_ms / 1000.0
        return (
            1,
            f"Your site takes {sec:.1f}s to load on a phone. Most visitors leave before three.",
        )

    if url.lower().startswith("http://"):
        return (
            2,
            "Your site has no HTTPS. Chrome marks it 'Not secure' before anyone reads it.",
        )

    if not has_chatbot:
        return (
            3,
            "Nobody answers the site after hours. A small bot would.",
        )

    return (
        5,
        "The site is in decent shape — lead with SEO or content.",
    )


