export interface LeadItem {
  id?: number | string;
  business_name?: string;
  name?: string;
  "Business Name"?: string;
  contact?: string;
  "Contact"?: string;
  phone?: string;
  "Phone"?: string;
  email?: string;
  "Email"?: string;
  socials?: string;
  "Socials"?: string;
  website?: string;
  "Website"?: string;
  region?: string;
  "Region"?: string;
  has_chatbot_widget?: boolean;
  "Has_Chatbot_Widget"?: boolean;
  mobile_load_ms?: number;
  "Mobile_Load_Ms"?: number;
  mobile_load_time?: string;
  "Mobile Load Time"?: string;
  pagespeed_score?: string;
  "PageSpeed Score"?: string;
  pitch?: string;
  "Pitch"?: string;
  pitch_hook?: string;
  "Pitch_Hook"?: string;
  pitch_rank?: number | null;
  "Pitch_Rank"?: number | null;
  pitchRank?: number | null;
  rating?: number | null;
  "Rating"?: number | null;
  review_count?: number;
  "Review_Count"?: number;
  email_subject?: string;
  "Email_Subject"?: string;
  emailSubject?: string;
  email_body?: string;
  "Email_Body"?: string;
  emailBody?: string;
  whatsapp_pitch?: string;
  whatsappPitch?: string;
  whatsapp_url?: string | null;
  whatsappUrl?: string | null;
  evidence?: string;
  query?: string;
  search_query?: string;
  "Search Query"?: string;
  created_at?: string;
}

export const SLOW_LOAD_MS = 3000;
export const SPEED_PITCH = "Pitch $750 Speed Overhaul (#2)";
export const RAG_PITCH = "Pitch $1,000 RAG Bot (#4)";
export const QUALIFIED_PITCH = "Qualified Enterprise AI Lead";

export type PitchTone = "attention" | "accent" | "neutral";

export function getMobileLoadMs(lead: LeadItem): number {
  if (lead.mobile_load_ms !== undefined) return Number(lead.mobile_load_ms);
  if (lead["Mobile_Load_Ms"] !== undefined) return Number(lead["Mobile_Load_Ms"]);
  return 0;
}

export function getHasChatbot(lead: LeadItem): boolean {
  if (lead.has_chatbot_widget !== undefined) return Boolean(lead.has_chatbot_widget);
  if (lead["Has_Chatbot_Widget"] !== undefined) return Boolean(lead["Has_Chatbot_Widget"]);
  return false;
}

export function getPitchHook(lead: LeadItem): string {
  if (lead.pitch_hook || lead["Pitch_Hook"]) {
    return lead.pitch_hook || lead["Pitch_Hook"] || "";
  }
  const loadMs = getMobileLoadMs(lead);
  const hasChatbot = getHasChatbot(lead);

  if (loadMs > SLOW_LOAD_MS) {
    return SPEED_PITCH;
  }
  if (!hasChatbot) {
    return RAG_PITCH;
  }
  return QUALIFIED_PITCH;
}

export function getPitchRank(lead: LeadItem): number | null {
  if (lead.pitch_rank !== undefined && lead.pitch_rank !== null) {
    const val = Number(lead.pitch_rank);
    return Number.isFinite(val) ? val : null;
  }
  if (lead["Pitch_Rank"] !== undefined && lead["Pitch_Rank"] !== null) {
    const val = Number(lead["Pitch_Rank"]);
    return Number.isFinite(val) ? val : null;
  }
  if (lead.pitchRank !== undefined && lead.pitchRank !== null) {
    const val = Number(lead.pitchRank);
    return Number.isFinite(val) ? val : null;
  }
  return null;
}

export const pitchRank = getPitchRank;

export function getRating(lead: LeadItem): number | null {
  const raw = lead.rating ?? lead["Rating"];
  if (raw === undefined || raw === null) return null;
  const val = Number(raw);
  return Number.isFinite(val) && val > 0 ? Number(val.toFixed(1)) : null;
}

export function getReviewCount(lead: LeadItem): number {
  const raw = lead.review_count ?? lead["Review_Count"];
  if (raw === undefined || raw === null) return 0;
  const val = Number(raw);
  return Number.isFinite(val) && val >= 0 ? Math.trunc(val) : 0;
}

export function getPrimarySocialUrl(lead: LeadItem): string | null {
  const raw = (lead.socials || lead["Socials"] || "").trim();
  if (!raw || raw.toUpperCase() === "N/A") return null;
  for (const part of raw.split(/[\s,]+/)) {
    const cleaned = part.trim();
    if (/^https?:\/\//i.test(cleaned)) {
      return cleaned;
    }
  }
  return null;
}

export interface LeadFilterOptions {
  minReviews?: number;
  requireContact?: boolean;
  verifiedOnly?: boolean;
}

const EMPTY_CONTACT_VALUES = new Set(["", "n/a", "na", "hidden", "none", "null", "unknown"]);

export function filterLeads(leads: LeadItem[], options: LeadFilterOptions): LeadItem[] {
  const minReviews = options.minReviews ?? 0;
  return leads.filter((lead) => {
    if (minReviews > 0 && getReviewCount(lead) < minReviews) {
      return false;
    }
    if (options.requireContact) {
      const phone = (lead.phone || lead["Phone"] || lead.contact || lead["Contact"] || "")
        .trim()
        .toLowerCase();
      const email = (lead.email || lead["Email"] || "").trim().toLowerCase();
      if (EMPTY_CONTACT_VALUES.has(phone) && EMPTY_CONTACT_VALUES.has(email)) {
        return false;
      }
    }
    if (options.verifiedOnly) {
      const pitch = getPitchHook(lead).toLowerCase();
      const rank = getPitchRank(lead);
      const website = (lead.website || lead["Website"] || "").trim();
      const loadMs = getMobileLoadMs(lead);
      if (pitch.includes("could not be reached") || (rank === 5 && Boolean(website) && loadMs <= 0)) {
        return false;
      }
    }
    return true;
  });
}

export function sortByPitch(leads: LeadItem[]): LeadItem[] {
  return [...leads].sort((a, b) => {
    const rankA = getPitchRank(a);
    const rankB = getPitchRank(b);

    if (rankA === null && rankB === null) return getReviewCount(b) - getReviewCount(a);
    if (rankA === null) return 1;
    if (rankB === null) return -1;

    if (rankA !== rankB) {
      return rankA - rankB;
    }

    const loadA = getMobileLoadMs(a);
    const loadB = getMobileLoadMs(b);
    if (loadB !== loadA) {
      return loadB - loadA;
    }

    return getReviewCount(b) - getReviewCount(a);
  });
}

export function pitchTone(pitch: string, rank?: number | null): PitchTone {
  if (rank === 1 || rank === 2) return "attention";
  if (rank === 3) return "accent";
  if (rank === 4 || rank === 5) return "neutral";

  if (pitch === SPEED_PITCH || /speed|load/i.test(pitch) || /https|not secure/i.test(pitch)) {
    return "attention";
  }
  if (pitch === RAG_PITCH || /rag|bot/i.test(pitch)) {
    return "accent";
  }
  return "neutral";
}

export interface Kpis {
  total: number;
  meanLoadMs: number | null;
  withoutChatbot: number;
  withoutChatbotPct: number;
  markets: number;
}

export function computeKpis(leads: LeadItem[]): Kpis {
  const total = leads.length;
  const measuredLeads = leads.map(getMobileLoadMs).filter((ms) => ms > 0);
  const meanLoadMs = measuredLeads.length > 0
    ? Math.round(measuredLeads.reduce((sum, ms) => sum + ms, 0) / measuredLeads.length)
    : null;

  const withoutChatbot = leads.filter((lead) => !getHasChatbot(lead)).length;
  const withoutChatbotPct = total > 0 ? Math.round((withoutChatbot / total) * 100) : 0;

  const regions = new Set<string>();
  for (const lead of leads) {
    const r = lead.region || lead["Region"];
    if (r && r.trim() !== "") {
      regions.add(r.trim());
    }
  }
  const markets = regions.size;

  return {
    total,
    meanLoadMs,
    withoutChatbot,
    withoutChatbotPct,
    markets,
  };
}

export function getEmailSubject(lead: LeadItem): string {
  return lead.email_subject || lead["Email_Subject"] || lead.emailSubject || "";
}

export function getEmailBody(lead: LeadItem): string {
  return lead.email_body || lead["Email_Body"] || lead.emailBody || "";
}

const PLACEHOLDER_NAMES = new Set(["", "n/a", "na", "none", "unknown", "unknown business"]);
const PLACEHOLDER_PHONES = new Set(["", "n/a", "na", "hidden", "none", "null", "unknown"]);

function extractDomain(website: string): string {
  let cleaned = (website || "").trim();
  if (cleaned.toLowerCase().startsWith("https://")) {
    cleaned = cleaned.slice(8);
  } else if (cleaned.toLowerCase().startsWith("http://")) {
    cleaned = cleaned.slice(7);
  }
  return cleaned.split("/")[0].trim();
}

export function normalizeWhatsappPhone(phone: string, region: string = "KE"): string | null {
  if (!phone || typeof phone !== "string") {
    return null;
  }

  const raw = phone.trim();
  if (PLACEHOLDER_PHONES.has(raw.toLowerCase())) {
    return null;
  }

  if (raw.includes("*") || raw.toLowerCase().includes("x")) {
    return null;
  }

  const digits = raw.replace(/\D/g, "");
  if (digits.length < 9) {
    return null;
  }

  if (raw.startsWith("+")) {
    return digits.length >= 9 && digits.length <= 15 ? digits : null;
  }

  const regionCode = (region || "").trim().toUpperCase();
  if (
    regionCode === "KE" &&
    digits.length === 10 &&
    (digits.startsWith("07") || digits.startsWith("01"))
  ) {
    return `254${digits.slice(1)}`;
  }

  if ((regionCode === "US" || regionCode === "CA") && digits.length === 10) {
    return `1${digits}`;
  }

  if (regionCode === "GB" && digits.length === 11 && digits.startsWith("07")) {
    return `44${digits.slice(1)}`;
  }

  if (regionCode === "AU" && digits.length === 10 && digits.startsWith("04")) {
    return `61${digits.slice(1)}`;
  }

  if (regionCode === "AE" && digits.length === 10 && digits.startsWith("05")) {
    return `971${digits.slice(1)}`;
  }

  return digits.length >= 10 && digits.length <= 15 ? digits : null;
}

export function getWhatsappPitch(lead: LeadItem): string {
  const existing = (lead.whatsapp_pitch || lead.whatsappPitch || "").trim();
  if (existing) {
    return existing;
  }

  const rawRank = getPitchRank(lead);
  let rank = rawRank !== null && [1, 2, 3, 4, 5].includes(rawRank) ? rawRank : 5;

  const rawName = (lead.business_name || lead["Business Name"] || lead.name || "").trim();
  const businessName = PLACEHOLDER_NAMES.has(rawName.toLowerCase()) ? "" : rawName;

  const website = (lead.website || lead["Website"] || "").trim();
  const domain = extractDomain(website);
  const mobileLoadMs = getMobileLoadMs(lead);
  const pitchHook = getPitchHook(lead);

  if (rank === 1 && mobileLoadMs <= 0) {
    rank = 5;
  }

  const greeting = businessName ? `Hi ${businessName},` : "Hi,";

  if (rank === 1) {
    const sec = (mobileLoadMs / 1000).toFixed(1);
    return `${greeting} I tested ${domain || "your website"} on mobile and it took ${sec}s to load. Most mobile visitors leave after 3s. Would faster mobile loading help you convert more inquiries?`;
  }
  if (rank === 2) {
    return `${greeting} I noticed ${domain || "your website"} loads over HTTP without SSL, so browsers flag it as Not Secure. Would you like help enabling HTTPS?`;
  }
  if (rank === 3) {
    return `${greeting} I checked ${domain || "your website"} and noticed there is no chat widget for visitors reaching out after hours. Would an automated assistant help you capture those inquiries?`;
  }
  if (rank === 4) {
    return `${greeting} I found ${businessName || "your business"} in a local directory, but didn't see a dedicated website. Are you looking to launch a site to capture more local search leads?`;
  }
  const unreachable =
    pitchHook.toLowerCase().includes("could not be reached") ||
    (Boolean(website) && mobileLoadMs <= 0);
  if (unreachable) {
    return `${greeting} I tried checking ${domain || "your website"} on mobile recently and couldn't complete a full check. Are you currently looking at site speed or automated inquiry capture?`;
  }
  return `${greeting} I reviewed ${domain || "your website"} and the technical setup looks solid. Are you currently working on local search visibility to bring in more inbound inquiries?`;
}

export function getWhatsappUrl(lead: LeadItem): string | null {
  const provided = lead.whatsapp_url ?? lead.whatsappUrl;
  if (typeof provided === "string" && provided.startsWith("https://wa.me/")) {
    return provided;
  }

  const phone = lead.phone || lead["Phone"] || lead.contact || lead["Contact"] || "";
  const region = lead.region || lead["Region"] || "KE";
  const digits = normalizeWhatsappPhone(phone, region);
  if (!digits) {
    return null;
  }

  const message = getWhatsappPitch(lead);
  return `https://wa.me/${digits}?text=${encodeURIComponent(message)}`;
}

export function evidence(lead: LeadItem): string {
  const parts: string[] = [];
  const loadMs = getMobileLoadMs(lead);
  if (loadMs > 0) {
    parts.push(`${(loadMs / 1000).toFixed(1)}s mobile load`);
  }

  const hasChatbot = getHasChatbot(lead);
  const website = (lead.website || lead["Website"] || "").trim();
  if (!hasChatbot && website) {
    parts.push("no chat widget");
  }

  if (!website) {
    parts.push("no website");
  } else if (website.toLowerCase().startsWith("http://")) {
    parts.push("no HTTPS");
  }

  return parts.join(" · ");
}

export function toCsv(leads: LeadItem[], fallback: { region: string; query: string }): string {
  const headers = [
    "business_name",
    "phone",
    "email",
    "website",
    "pitch",
    "evidence",
    "email_subject",
    "email_body",
    "region",
    "query",
    "found_at",
    "whatsapp_pitch",
    "whatsapp_url",
    "rating",
    "review_count",
  ];

  const sorted = sortByPitch(leads);
  const rows = sorted.map((lead) => {
    const name = lead.business_name || lead["Business Name"] || lead.name || "Unknown Business";
    const phone = lead.phone || lead["Phone"] || lead.contact || lead["Contact"] || "Hidden";
    const email = lead.email || lead["Email"] || "";
    const website = lead.website || lead["Website"] || "";
    const pitch = getPitchHook(lead);
    const ev = lead.evidence || evidence(lead);
    const subject = getEmailSubject(lead);
    const body = getEmailBody(lead);
    const reg = lead.region || lead["Region"] || fallback.region;
    const searchQuery = lead.query || lead.search_query || lead["Search Query"] || fallback.query;
    const createdAt = lead.created_at || new Date().toISOString();
    const whatsappPitch = getWhatsappPitch(lead);
    const whatsappUrl = getWhatsappUrl(lead) ?? "";
    const rating = getRating(lead) ?? "";
    const reviewCount = getReviewCount(lead);

    return [
      name,
      phone,
      email,
      website,
      pitch,
      ev,
      subject,
      body,
      reg,
      searchQuery,
      createdAt,
      whatsappPitch,
      whatsappUrl,
      rating,
      reviewCount,
    ]
      .map((field) => `"${String(field ?? "").replace(/"/g, '""')}"`)
      .join(",");
  });

  const headerLine = headers.map((h) => `"${h}"`).join(",");
  return [headerLine, ...rows].join("\r\n");
}

/**
 * Stable JSON shape for the same fields as the CSV, so an export can be re-imported
 * without guessing which key a value came from.
 */
export function toJson(leads: LeadItem[], fallback: { region: string; query: string }): string {
  const sorted = sortByPitch(leads);
  const records = sorted.map((lead) => ({
    business_name:
      lead.business_name || lead["Business Name"] || lead.name || "Unknown Business",
    phone: lead.phone || lead["Phone"] || lead.contact || lead["Contact"] || "Hidden",
    email: lead.email || lead["Email"] || "",
    website: lead.website || lead["Website"] || "",
    pitch: getPitchHook(lead),
    pitch_rank: getPitchRank(lead),
    evidence: lead.evidence || evidence(lead),
    email_subject: getEmailSubject(lead),
    email_body: getEmailBody(lead),
    region: lead.region || lead["Region"] || fallback.region,
    query:
      lead.query || lead.search_query || lead["Search Query"] || fallback.query,
    search_query:
      lead.query || lead.search_query || lead["Search Query"] || fallback.query,
    found_at: lead.created_at || new Date().toISOString(),
    has_chatbot_widget: getHasChatbot(lead),
    mobile_load_ms: getMobileLoadMs(lead),
    whatsapp_pitch: getWhatsappPitch(lead),
    whatsapp_url: getWhatsappUrl(lead),
    rating: getRating(lead),
    review_count: getReviewCount(lead),
  }));

  return JSON.stringify(records, null, 2);
}
