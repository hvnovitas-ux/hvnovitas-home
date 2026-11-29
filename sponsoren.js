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

function formatEventDate(value) {
  if (!value) return "";
  const date = new Date(value + "T12:00:00");
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("nl-NL", { day: "numeric", month: "long", year: "numeric" }).format(date);
}

function renderEvents(snapshot) {
  const data = snapshot.val() || {};
  const events = Object.entries(data)
    .map(([id, event]) => ({ id, ...event }))
    .filter(event => event.active !== false && event.imageUrl)
    .sort((a, b) => String(b.date || "").localeCompare(String(a.date || "")));

  if (!events.length) {
    eventsSection.hidden = true;
    eventsGrid.innerHTML = "";
    return;
  }

  eventsSection.hidden = false;
  eventsGrid.innerHTML = events.map(event => {
    const image = '<img src="' + escapeHtml(event.imageUrl) + '" alt="' + escapeHtml(event.title || "Sponsoren van een HV Novitas evenement") + '" loading="lazy" decoding="async">';
    const date = formatEventDate(event.date);
    const time = date ? '<time datetime="' + escapeHtml(event.date) + '">' + escapeHtml(date) + '</time>' : "";
    const description = event.description ? '<p>' + escapeHtml(event.description) + '</p>' : "";
    return '<article class="event-card"><a href="' + escapeHtml(event.imageUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="Bekijk afbeelding: ' + escapeHtml(event.title || "Evenement") + '">' + image + '</a><div class="event-card-body">' + time + '<h3>' + escapeHtml(event.title || "Evenement") + '</h3>' + description + '</div></article>';
  }).join("");
}

onValue(ref(db, "sponsors/_events"), renderEvents, error => {
  console.error("Sponsorevenementen laden mislukt:", error);
  eventsSection.hidden = true;
});