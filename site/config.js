// Where the dashboard reads jobs from.
// Locally (python -m http.server from the repo root) it reads ../data/jobs.json.
// On Render it reads the file straight from GitHub, so new jobs show up
// without redeploying the site.
(function () {
  var local = ["localhost", "127.0.0.1", ""].indexOf(location.hostname) !== -1;
  window.JT_CONFIG = {
    dataUrl: local
      ? "../data/jobs.json"
      : "https://raw.githubusercontent.com/Anshuman122/Job-Tracker/main/data/jobs.json",
  };
})();
