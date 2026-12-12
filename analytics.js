(function () {
  "use strict";

  // Eén centrale Google Analytics 4-installatie voor alle openbare HV Novitas-pagina's.
  var measurementId = "G-LWRPTWPBCE";

  // Voorkom dubbele initialisatie wanneer dit script per ongeluk tweemaal wordt ingeladen.
  if (window.__hvNovitasAnalyticsInitialized) return;
  window.__hvNovitasAnalyticsInitialized = true;

  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () {
    window.dataLayer.push(arguments);
  };

  window.gtag("js", new Date());
  window.gtag("config", measurementId);

  var googleTag = document.createElement("script");
  googleTag.async = true;
  googleTag.src = "https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(measurementId);
  document.head.appendChild(googleTag);
})();
