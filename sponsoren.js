import { db } from "./firebase.js";
import { ref, onValue } from "https://www.gstatic.com/firebasejs/12.1.0/firebase-database.js";

const sponsorGrid = document.getElementById("sponsorGrid");
const spotlight = document.getElementById("sponsorOfWeek");
const eventsSection = document.getElementById("sponsorEventsSection");
const eventsGrid = document.getElementById("sponsorEventsGrid");

function escapeHtml(value = "") {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function normalizeUrl(value = "") {
  const url = String(value || "").trim();
  if (!url) return "";
  if (/^https?:\/\//i.test(url)) return url;
  if (/^www\./i.test(url)) return "https://" + url;
  if (url.includes(".") && !/\s/.test(url)) return "https://" + url;
  return "";
}

function mapSponsor([id, sponsor]) {
  return {
    id,
    name: sponsor?.name || sponsor?.sponsorName || sponsor?.sponsorNaam || "Sponsor HV Novitas",
    imageUrl: sponsor?.imageUrl || sponsor?.image || "",
    website: normalizeUrl(sponsor?.website || sponsor?.url || ""),
    description: sponsor?.description || sponsor?.omschrijving || "",
    location: sponsor?.location || sponsor?.plaats || "",
    active: sponsor?.active !== false
  };
}

function getISOWeekNumber(date) {
  const utc = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  const day = utc.getUTCDay() || 7;
  utc.setUTCDate(utc.getUTCDate() + 4 - day);
  const yearStart = new Date(Date.UTC(utc.getUTCFullYear(), 0, 1));
  return Math.ceil((((utc - yearStart) / 86400000) + 1) / 7);
}

function renderSpotlight(sponsors) {
  if (!sponsors.length) {
    spotlight.innerHTML = '<p class="empty-state">Er zijn op dit moment geen actieve sponsoren.</p>';
    return;
  }

  // Zelfde automatische weekroulatie als de sponsorweergave op de homepage.
  const week = getISOWeekNumber(new Date());
  const sponsor = sponsors[(week - 1) % sponsors.length];
  const description = sponsor.description || "Deze sponsor ondersteunt HV Novitas. We zijn blij met de betrokkenheid en steun van lokale bedrijven en ondernemers.";
  const image = '<img class="spotlight-logo" src="' + escapeHtml(sponsor.imageUrl) + '" alt="' + escapeHtml(sponsor.name) + '" loading="eager" decoding="async">';
  const website = sponsor.website
    ? '<a class="sponsor-link" href="' + escapeHtml(sponsor.website) + '" target="_blank" rel="noopener noreferrer">Bezoek de website <span aria-hidden="true">→</span></a>'
    : '<span class="sponsor-link sponsor-link--quiet">Bedankt voor je steun!</span>';

  spotlight.innerHTML =
    '<div class="spotlight-logo-wrap">' + image + '</div>' +
    '<div class="spotlight-copy">' +
      '<span class="spotlight-tag">Week ' + week + ' · Uitgelicht</span>' +
      '<h3>' + escapeHtml(sponsor.name) + '</h3>' +
      '<p>' + escapeHtml(description) + '</p>' +
      website +
    '</div>';
}

function renderSponsorGrid(sponsors) {
  if (!sponsors.length) {
    sponsorGrid.innerHTML = '<p class="empty-state">De sponsoren worden binnenkort toegevoegd.</p>';
    return;
  }

  sponsorGrid.innerHTML = sponsors.map(sponsor => {
    const description = sponsor.description
      ? '<p>' + escapeHtml(sponsor.description) + '</p>'
      : '';
    const location = sponsor.location
      ? '<span class="sponsor-location">' + escapeHtml(sponsor.location) + '</span>'
      : '';
    const image = '<img src="' + escapeHtml(sponsor.imageUrl) + '" alt="' + escapeHtml(sponsor.name) + '" loading="lazy" decoding="async">';
    const logo = sponsor.website
      ? '<a class="sponsor-logo-box" href="' + escapeHtml(sponsor.website) + '" target="_blank" rel="noopener noreferrer" aria-label="Bezoek ' + escapeHtml(sponsor.name) + '">' + image + '</a>'
      : '<div class="sponsor-logo-box">' + image + '</div>';
    const link = sponsor.website
      ? '<a class="sponsor-card-link" href="' + escapeHtml(sponsor.website) + '" target="_blank" rel="noopener noreferrer">Bekijk website →</a>'
      : '';
    return '<article class="sponsor-card">' + logo + '<h3>' + escapeHtml(sponsor.name) + '</h3>' + description + location + link + '</article>';
  }).join("");
}

onValue(ref(db, "sponsors"), snapshot => {
  const data = snapshot.val() || {};
  const sponsors = Object.entries(data)
    .map(mapSponsor)
    .filter(sponsor => sponsor.active && sponsor.imageUrl); // Houd dezelfde Firebase-volgorde aan als Sponsor van de week op de homepage.
  renderSpotlight(sponsors);
  renderSponsorGrid(sponsors);
}, error => {
  console.error("Sponsors laden mislukt:", error);
  spotlight.innerHTML = '<p class="empty-state">Sponsor van de week kon niet worden geladen.</p>';
  sponsorGrid.innerHTML = '<p class="empty-state">De sponsoren konden niet worden geladen.</p>';
});

const DEFAULT_SPONSOR_PAGE_CONTENT = {
  title: "Word sponsor van HV Novitas",
  intro: "HV Novitas is de handbalvereniging van Hulst en de enige handbalclub in Zeeuws-Vlaanderen. Sinds 2012 bouwen we met veel enthousiasme aan jeugdhandbal, dameshandbal en recreatief sporten. Om onze vereniging draaiende te houden en verder te ontwikkelen, zijn we blij met bedrijven en ondernemers die ons ondersteunen. Iedere bijdrage helpt!",
  whyTitle: "Waarom sponsor worden?",
  benefits: [
    "Laat jouw bedrijf zien aan leden, ouders, supporters en bezoekers.",
    "Verbind je naam aan sport en verenigingsleven in Zeeuws-Vlaanderen.",
    "Draag bij aan de ontwikkeling van jeugd en volwassenen.",
    "Word onderdeel van het netwerk van sponsoren van HV Novitas."
  ],
  howTitle: "Hoe kun je ons steunen?",
  howText: "Denk aan een bedrijfslogo op onze website, extra aandacht als Sponsor van de week, kledingsponsoring, social media of ondersteuning van evenementen en activiteiten. Ook andere ideeën en bijdragen zijn welkom. We denken graag met je mee.",
  contactTitle: "Interesse om sponsor te worden?",
  contactText: "Neem vrijblijvend contact op via info@hvnovitas.nl.",
  closing: "Samen maken we HV Novitas sterker!"
};

function renderSponsorPageContent(data = {}) {
  const content = { ...DEFAULT_SPONSOR_PAGE_CONTENT, ...(data || {}) };
  document.getElementById("sponsor-page-title").textContent = content.title || DEFAULT_SPONSOR_PAGE_CONTENT.title;
  document.getElementById("sponsor-page-intro").textContent = content.intro || "";
  document.getElementById("sponsor-why-title").textContent = content.whyTitle || DEFAULT_SPONSOR_PAGE_CONTENT.whyTitle;
  document.getElementById("sponsor-how-title").textContent = content.howTitle || DEFAULT_SPONSOR_PAGE_CONTENT.howTitle;
  document.getElementById("sponsor-how-text").textContent = content.howText || "";
  document.getElementById("sponsor-contact-title").textContent = content.contactTitle || DEFAULT_SPONSOR_PAGE_CONTENT.contactTitle;
  document.getElementById("sponsor-contact-text").textContent = content.contactText || "";
  document.getElementById("sponsor-closing").textContent = content.closing || "";
  const benefits = Array.isArray(content.benefits) ? content.benefits : DEFAULT_SPONSOR_PAGE_CONTENT.benefits;
  document.getElementById("sponsor-benefits").innerHTML = benefits
    .filter(item => String(item || "").trim())
    .map(item => "<li>" + escapeHtml(item) + "</li>")
    .join("");
}

onValue(ref(db, "sponsors/_pageContent"), snapshot => {
  renderSponsorPageContent(snapshot.val() || DEFAULT_SPONSOR_PAGE_CONTENT);
}, error => {
  console.error("Sponsorintro laden mislukt:", error);
  renderSponsorPageContent(DEFAULT_SPONSOR_PAGE_CONTENT);
});

function formatEventDate(value) {
  if (!value) return "";
  const date = new Date(value + "T12:00:00");
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("nl-NL", { day: "numeric", month: "long", year: "numeric" }).format(date);
}

const MUSIC_BINGO_IMAGE = "/images/bedankt-sponsors-muziek-bingo.webp";

function renderEvents(snapshot) {
  const data = snapshot.val() || {};
  const bingoRecord = Object.values(data).find(event =>
    String(event?.title || "").trim().toLowerCase() === "muziek bingo 2026"
  );
  const events = Object.entries(data)
    .map(([id, event]) => ({ id, ...event }))
    .filter(event => event.active !== false && (event.imageUrl || String(event.title || "").trim().toLowerCase() === "muziek bingo 2026"))
    .map(event => String(event.title || "").trim().toLowerCase() === "muziek bingo 2026"
      ? { ...event, imageUrl: MUSIC_BINGO_IMAGE }
      : event)
    .sort((a, b) => String(b.date || "").localeCompare(String(a.date || "")));

  // Toon de bedankfoto ook wanneer het CMS-record nog niet is teruggelezen.
  // Een bewuste verborgen status in het CMS blijft gerespecteerd.
  if (!bingoRecord) {
    events.push({
      id: "muziek-bingo-2026-fallback",
      title: "Muziek Bingo 2026",
      imageUrl: MUSIC_BINGO_IMAGE,
      description: "Met dank aan alle sponsoren die deze avond mogelijk maakten."
    });
  } else if (bingoRecord.active !== false && !events.some(event =>
    String(event.title || "").trim().toLowerCase() === "muziek bingo 2026"
  )) {
    events.push({
      id: "muziek-bingo-2026-fallback",
      title: "Muziek Bingo 2026",
      imageUrl: MUSIC_BINGO_IMAGE,
      description: "Met dank aan alle sponsoren die deze avond mogelijk maakten."
    });
  }

  if (!events.length) {
    eventsSection.hidden = true;
    eventsGrid.innerHTML = "";
    return;
  }

  eventsSection.hidden = false;
  eventsGrid.innerHTML = events.map(event => {
    const image = '<img src="' + escapeHtml(event.imageUrl) + '" alt="' + escapeHtml(event.title || "Sponsoren van een HV Novitas evenement") + '" loading="eager" decoding="async">';
    const date = formatEventDate(event.date);
    const time = date ? '<time datetime="' + escapeHtml(event.date) + '">' + escapeHtml(date) + '</time>' : "";
    const description = event.description ? '<p>' + escapeHtml(event.description) + '</p>' : "";
    return '<article class="event-card"><a href="' + escapeHtml(event.imageUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="Bekijk afbeelding: ' + escapeHtml(event.title || "Evenement") + '">' + image + '</a><div class="event-card-body">' + time + '<h3>' + escapeHtml(event.title || "Evenement") + '</h3>' + description + '</div></article>';
  }).join("");
}

onValue(ref(db, "sponsors/_events"), renderEvents, error => {
  console.error("Sponsorevenementen laden mislukt:", error);
  renderEvents({ val: () => ({}) });
});