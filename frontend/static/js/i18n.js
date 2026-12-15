/**
 * frontend/static/js/i18n.js
 * Allows instant language switching from the top bar or settings.
 */

(function () {
  const langSelect = document.getElementById("quick-language-select");
  if (!langSelect) return;

  langSelect.addEventListener("change", async () => {
    const lang = langSelect.value;
    await fetch("/api/set-language", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language: lang }),
    });
    window.location.reload();
  });
})();
