// Ask the Lambda counter for the visit total. The page works without it:
// if the request fails, the counter line stays hidden.
(function () {
  var line = document.getElementById("visits");
  var count = document.getElementById("visit-count");
  if (!line || !count || !window.fetch) return;

  fetch("/api/visits", { headers: { Accept: "application/json" }, cache: "no-store" })
    .then(function (res) {
      if (!res.ok) throw new Error("HTTP " + res.status);
      return res.json();
    })
    .then(function (data) {
      if (typeof data.visits !== "number") return;
      count.textContent = data.visits.toLocaleString(document.documentElement.lang);
      line.hidden = false;
    })
    .catch(function () {});
})();
