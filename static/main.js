document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("track-form");
  if (!form) return;

  const codeInput = document.getElementById("track-code");
  const result = document.getElementById("track-result");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const code = (codeInput.value || "").trim().toUpperCase();

    if (!code) {
      result.textContent = "Veuillez saisir un code.";
      return;
    }

    result.textContent = "Recherche en cours...";

    try {
      const response = await fetch("/api/track", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code })
      });

      const data = await response.json();

      if (!response.ok || !data.ok) {
        result.textContent = data.message || "Code introuvable.";
        return;
      }

      result.innerHTML = `
        <strong>Statut:</strong> ${data.status}<br>
        <strong>Date:</strong> ${data.created_at}<br>
        <strong>Nature:</strong> ${data.nature}
      `;
    } catch (_err) {
      result.textContent = "Erreur reseau. Reessayez.";
    }
  });
});
