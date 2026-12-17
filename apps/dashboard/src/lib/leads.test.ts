import test from "node:test";
import assert from "node:assert/strict";
import {
  SPEED_PITCH, RAG_PITCH, QUALIFIED_PITCH,
  getMobileLoadMs, getHasChatbot, getPitchHook, pitchTone, computeKpis, toCsv, toJson,
  evidence, normalizeWhatsappPhone, getWhatsappPitch, getWhatsappUrl,
  getRating, getReviewCount, getPrimarySocialUrl, filterLeads,
} from "./leads.ts";

test("load of exactly 3000ms is not slow", () => {
  assert.equal(getPitchHook({ mobile_load_ms: 3000, has_chatbot_widget: true }), QUALIFIED_PITCH);
  assert.equal(getPitchHook({ mobile_load_ms: 3001, has_chatbot_widget: true }), SPEED_PITCH);
});

test("speed pitch wins over the chatbot pitch", () => {
  assert.equal(getPitchHook({ mobile_load_ms: 5000, has_chatbot_widget: false }), SPEED_PITCH);
});

test("missing chatbot with a fast site is the RAG pitch", () => {
  assert.equal(getPitchHook({ mobile_load_ms: 1800, has_chatbot_widget: false }), RAG_PITCH);
});

test("an explicit pitch hook from the API is never overridden", () => {
  assert.equal(getPitchHook({ mobile_load_ms: 9000, pitch_hook: "Custom" }), "Custom");
});

test("capitalised API keys are read", () => {
  assert.equal(getMobileLoadMs({ "Mobile_Load_Ms": 2100 }), 2100);
  assert.equal(getHasChatbot({ "Has_Chatbot_Widget": true }), true);
});

test("an unmeasured load reads as 0, never NaN", () => {
  assert.equal(getMobileLoadMs({}), 0);
  assert.equal(getMobileLoadMs({ mobile_load_ms: undefined }), 0);
});

test("pitch tone maps to the three signal states", () => {
  assert.equal(pitchTone(SPEED_PITCH), "attention");
  assert.equal(pitchTone(RAG_PITCH), "accent");
  assert.equal(pitchTone(QUALIFIED_PITCH), "neutral");
});

test("mean load ignores unmeasured leads", () => {
  const k = computeKpis([{ mobile_load_ms: 2000 }, { mobile_load_ms: 4000 }, { mobile_load_ms: 0 }]);
  assert.equal(k.meanLoadMs, 3000);
  assert.equal(k.total, 3);
});

test("mean load is null when nothing was measured", () => {
  assert.equal(computeKpis([{ mobile_load_ms: 0 }]).meanLoadMs, null);
});

test("chatbot share is a rounded percentage of the loaded set", () => {
  const k = computeKpis([
    { has_chatbot_widget: true }, { has_chatbot_widget: false }, { has_chatbot_widget: false },
  ]);
  assert.equal(k.withoutChatbot, 2);
  assert.equal(k.withoutChatbotPct, 67);
});

test("markets counts distinct non-empty regions", () => {
  const k = computeKpis([{ region: "US" }, { region: "US" }, { region: "GB" }, {}]);
  assert.equal(k.markets, 2);
});

test("csv quotes, escapes and falls back", () => {
  const csv = toCsv(
    [{ business_name: 'Cedar "North" Spa', phone: undefined }],
    { region: "US", query: "medspas in Austin, TX" },
  );
  const lines = csv.split("\r\n");
  assert.ok(lines[0].startsWith('"business_name","phone"'));
  assert.ok(lines[1].includes('"Cedar ""North"" Spa"'));
  assert.ok(lines[1].includes('"Hidden"'));
  assert.ok(lines[1].includes('"medspas in Austin, TX"'));
});

test("json export keeps the same fields as csv", () => {
  const payload = JSON.parse(
    toJson(
      [
        {
          business_name: "Acme Coffee",
          mobile_load_ms: 2100,
          has_chatbot_widget: false,
          region: "GB",
        },
      ],
      { region: "US", query: "coffee shops" },
    ),
  ) as Array<Record<string, unknown>>;

  assert.equal(payload.length, 1);
  assert.equal(payload[0].business_name, "Acme Coffee");
  assert.equal(payload[0].region, "GB");
  assert.equal(payload[0].mobile_load_ms, 2100);
  assert.equal(payload[0].has_chatbot_widget, false);
  assert.equal(payload[0].search_query, "coffee shops");
});

test("csv includes the email columns in order", () => {
  const csv = toCsv(
    [
      {
        business_name: "Acme Dental",
        phone: "+1 555-1234",
        email: "info@acmedental.com",
        website: "https://acmedental.com",
        pitch_hook: "Fast site",
        email_subject: "Quick question",
        email_body: "Hi Acme,",
        region: "US",
        query: "dentists",
        created_at: "2026-11-08T00:00:00Z",
      },
    ],
    { region: "US", query: "dentists" },
  );
  const header = csv.split("\r\n")[0];
  const expectedHeader = [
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
  ]
    .map((h) => `"${h}"`)
    .join(",");
  assert.equal(header, expectedHeader);
});

test("csv quotes a body containing commas, quotes and newlines", () => {
  const bodyWithSpecialChars = 'Hi "Team",\nI noticed your site, but did not see HTTPS.\n\nThanks,\nAlex';
  const csv = toCsv(
    [
      {
        business_name: "Special Clinic",
        email_body: bodyWithSpecialChars,
      },
    ],
    { region: "US", query: "clinics" },
  );
  assert.ok(csv.includes('"Hi ""Team"",\nI noticed your site, but did not see HTTPS.\n\nThanks,\nAlex"'));
});

test("csv sorts rows by pitch rank then slowest first", () => {
  const leads = [
    { business_name: "Lead Rank 2", pitch_rank: 2, mobile_load_ms: 1200 },
    { business_name: "Lead Rank 1 Faster", pitch_rank: 1, mobile_load_ms: 3200 },
    { business_name: "Lead Rank 1 Slower", pitch_rank: 1, mobile_load_ms: 5500 },
    { business_name: "Lead Rank Null", pitch_rank: null, mobile_load_ms: 800 },
  ];
  const csv = toCsv(leads, { region: "US", query: "leads" });
  const lines = csv.split("\r\n");
  assert.ok(lines[1].includes('"Lead Rank 1 Slower"'));
  assert.ok(lines[2].includes('"Lead Rank 1 Faster"'));
  assert.ok(lines[3].includes('"Lead Rank 2"'));
  assert.ok(lines[4].includes('"Lead Rank Null"'));
});

test("evidence lists the measured facts only", () => {
  const fullLead = {
    website: "http://example.com",
    mobile_load_ms: 4200,
    has_chatbot_widget: false,
  };
  assert.equal(evidence(fullLead), "4.2s mobile load · no chat widget · no HTTPS");

  const noSiteLead = {
    website: "",
    mobile_load_ms: 0,
    has_chatbot_widget: false,
  };
  assert.equal(evidence(noSiteLead), "no website");

  const fastSecureNoChat = {
    website: "https://example.com",
    mobile_load_ms: 1800,
    has_chatbot_widget: false,
  };
  assert.equal(evidence(fastSecureNoChat), "1.8s mobile load · no chat widget");
});

test("normalizeWhatsappPhone handles KE, US/CA, international, and rejects masked/invalid", () => {
  assert.equal(normalizeWhatsappPhone("0703 966 756", "KE"), "254703966756");
  assert.equal(normalizeWhatsappPhone("0112-345-678", "KE"), "254112345678");
  assert.equal(normalizeWhatsappPhone("+254 703 966 756", "KE"), "254703966756");
  assert.equal(normalizeWhatsappPhone("(512) 555-0142", "US"), "15125550142");
  assert.equal(normalizeWhatsappPhone("416-555-0199", "CA"), "14165550199");
  assert.equal(normalizeWhatsappPhone("07700 900123", "GB"), "447700900123");
  assert.equal(normalizeWhatsappPhone("0412 345 678", "AU"), "61412345678");
  assert.equal(normalizeWhatsappPhone("050 123 4567", "AE"), "971501234567");
  assert.equal(normalizeWhatsappPhone("512-***-0142", "US"), null);
  assert.equal(normalizeWhatsappPhone("+254 7XX XXX 756", "KE"), null);
  assert.equal(normalizeWhatsappPhone("N/A", "KE"), null);
  assert.equal(normalizeWhatsappPhone("Hidden", "US"), null);
  assert.equal(normalizeWhatsappPhone("12345678", "KE"), null);
});

test("getWhatsappPitch prefers API value and builds deterministic <75-word fallbacks", () => {
  assert.equal(
    getWhatsappPitch({ whatsapp_pitch: "Custom API pitch" }),
    "Custom API pitch",
  );

  const leadsByRank = [
    { business_name: "Acme Spa", website: "https://acmespa.com", mobile_load_ms: 4200, pitch_rank: 1 },
    { business_name: "Apex Clinic", website: "http://apexclinic.com", mobile_load_ms: 1200, pitch_rank: 2 },
    { business_name: "Beacon Dental", website: "https://beacondental.com", mobile_load_ms: 1400, pitch_rank: 3 },
    { business_name: "Cedar Law", website: "", mobile_load_ms: 0, pitch_rank: 4 },
    { business_name: "Delta Auto", website: "https://deltaauto.com", mobile_load_ms: 900, pitch_rank: 5 },
  ];

  const pitches = new Set<string>();
  for (const lead of leadsByRank) {
    const pitch = getWhatsappPitch(lead);
    assert.ok(pitch.split(/\s+/).length < 75);
    pitches.add(pitch);
  }
  assert.equal(pitches.size, 5);

  // Rank 1 with 0ms falls back to rank 5 without inventing load time
  const zeroMsRank1 = getWhatsappPitch({
    business_name: "Ghost Site",
    website: "https://ghost.example",
    mobile_load_ms: 0,
    pitch_rank: 1,
  });
  const rank5 = getWhatsappPitch({
    business_name: "Ghost Site",
    website: "https://ghost.example",
    mobile_load_ms: 0,
    pitch_rank: 5,
  });
  assert.equal(zeroMsRank1, rank5);

  // Placeholder business name does not appear in greeting
  const placeholderPitch = getWhatsappPitch({
    business_name: "N/A",
    website: "https://noname.example",
    pitch_rank: 3,
  });
  assert.ok(placeholderPitch.startsWith("Hi,"));
});

test("getWhatsappUrl builds wa.me links for valid numbers and returns null for masked/missing", () => {
  const apiProvided = getWhatsappUrl({
    whatsapp_url: "https://wa.me/254703966756?text=Hello",
    phone: "Hidden",
  });
  assert.equal(apiProvided, "https://wa.me/254703966756?text=Hello");

  const keLead = {
    business_name: "Nairobi Clinic",
    website: "https://nairobiclinic.co.ke",
    mobile_load_ms: 4200,
    pitch_rank: 1,
    phone: "0703 966 756",
    region: "KE",
  };
  const keUrl = getWhatsappUrl(keLead);
  assert.ok(keUrl?.startsWith("https://wa.me/254703966756?text="));

  const usLead = {
    business_name: "Austin Spa",
    website: "https://austinspa.com",
    mobile_load_ms: 4200,
    pitch_rank: 1,
    phone: "512-555-0142",
    region: "US",
  };
  const usUrl = getWhatsappUrl(usLead);
  assert.ok(usUrl?.startsWith("https://wa.me/15125550142?text="));

  const maskedDemoLead = {
    business_name: "Masked Demo Biz",
    phone: "+254 7** *** 756",
    region: "KE",
    pitch_rank: 3,
  };
  assert.equal(getWhatsappUrl(maskedDemoLead), null);
});

test("csv appends properly escaped whatsapp_pitch and whatsapp_url columns", () => {
  const csv = toCsv(
    [
      {
        business_name: "Nairobi Dental",
        phone: "0703 966 756",
        region: "KE",
        website: "https://nairobidental.co.ke",
        mobile_load_ms: 4500,
        pitch_rank: 1,
        whatsapp_pitch: 'Hi "Nairobi Dental",\nYour site took 4.5s.',
      },
    ],
    { region: "KE", query: "dentists" },
  );
  assert.ok(csv.includes('"Hi ""Nairobi Dental"",\nYour site took 4.5s."'));
  assert.ok(csv.includes('"https://wa.me/254703966756?text='));
});

test("rating, review count, social URL, and prospect filters behave accurately", () => {
  assert.equal(getRating({ rating: 4.54 }), 4.5);
  assert.equal(getRating({ Rating: 0 }), null);
  assert.equal(getReviewCount({ review_count: 142 }), 142);
  assert.equal(getPrimarySocialUrl({ socials: "https://instagram.com/shop, https://fb.com/shop" }), "https://instagram.com/shop");
  assert.equal(getPrimarySocialUrl({ socials: "N/A" }), null);

  const leads = [
    {
      business_name: "Thriving Clinic",
      phone: "0700111222",
      website: "https://thriving.co.ke",
      mobile_load_ms: 4200,
      pitch_rank: 1,
      rating: 4.8,
      review_count: 85,
    },
    {
      business_name: "Unreachable Place",
      phone: "Hidden",
      email: "",
      website: "http://unreachable.co.ke",
      mobile_load_ms: 0,
      pitch_rank: 5,
      pitch_hook: "Site could not be reached during audit — verify manually before pitching.",
      review_count: 12,
    },
    {
      business_name: "New Shop",
      phone: "0700333444",
      website: "https://newshop.co.ke",
      mobile_load_ms: 1200,
      pitch_rank: 3,
      review_count: 3,
    },
  ];

  assert.equal(filterLeads(leads, { minReviews: 10 }).length, 2);
  assert.equal(filterLeads(leads, { requireContact: true }).length, 2);
  assert.equal(filterLeads(leads, { verifiedOnly: true }).length, 2);
  assert.equal(
    filterLeads(leads, { minReviews: 10, requireContact: true, verifiedOnly: true }).map((l) => l.business_name)[0],
    "Thriving Clinic",
  );

  const unreachableWa = getWhatsappPitch(leads[1]);
  assert.ok(!unreachableWa.toLowerCase().includes("technical setup looks solid"));
  assert.ok(unreachableWa.toLowerCase().includes("couldn't complete a full check"));
});
