import { db } from "./firebase.js";
import { ref, onValue } from "https://www.gstatic.com/firebasejs/12.1.0/firebase-database.js";

const container = document.getElementById("newsList");

function escapeHtml(value = "") {
    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function slugify(value = "") {
    return String(value)
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "")
        .slice(0, 85) || "novitas-verhaal";
}

function articleUrl(id, title) {
    const safeId = String(id).replace(/[^A-Za-z0-9_-]/g, "");
    return "/nieuws/" + slugify(title) + "-" + safeId + ".html";
}

function formatDate(timestamp) {
    const value = Number(timestamp);
    if (!Number.isFinite(value) || value <= 0) return "Datum onbekend";
    return new Date(value).toLocaleDateString("nl-NL", {
        day: "numeric",
        month: "long",
        year: "numeric"
    });
}

if (!container) {
    console.error("Nieuwscontainer #newsList is niet gevonden.");
} else {
    onValue(
        ref(db, "news"),
        (snapshot) => {
            const data = snapshot.val() || {};
            const items = Object.entries(data)
                .filter((entry) => entry[1] && typeof entry[1] === "object" && entry[1].title)
                .map((entry) => Object.assign({ id: entry[0] }, entry[1]))
                .sort((a, b) => Number(b.created || 0) - Number(a.created || 0));

            if (items.length === 0) {
                container.innerHTML = '<p class="empty">Er zijn op dit moment geen nieuwsberichten.</p>';
                return;
            }

            container.innerHTML = items.map((item) => {
                const title = escapeHtml(item.title || "Nieuws van HV Novitas");
                const text = escapeHtml(item.text || "").replace(/\r?\n/g, "<br>");
                const imageUrl = String(item.imageUrl || "");
                const safeImage = /^https:\/\/[^\s"'<>]+$/i.test(imageUrl)
                    ? '<img class="news-image" src="' + escapeHtml(imageUrl) + '" alt="' + title + '" loading="lazy">'
                    : "";
                const url = articleUrl(item.id, item.title);

                return '<article class="news-item">' +
                    '<h2><a href="' + url + '">' + title + '</a></h2>' +
                    '<p class="news-date">Gepubliceerd op ' + escapeHtml(formatDate(item.created)) + '</p>' +
                    safeImage +
                    '<p class="news-text">' + text + '</p>' +
                    '<a class="read-more" href="' + url + '">Lees het volledige artikel</a>' +
                    '</article>';
            }).join("");
        },
        (error) => {
            console.error("Nieuws kon niet worden geladen:", error);
            container.innerHTML = '<p class="empty">De nieuwsberichten konden niet worden geladen. Probeer het later opnieuw.</p>';
        }
    );
}
