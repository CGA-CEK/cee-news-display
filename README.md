# Coast Guard mission-related CEE news display

## Installation
1. Obtain workplace approval for external hosting and public display. No internal data or official logo is included.
2. Create a public GitHub repository named `cee-news-display`, initialized with a README, using an authorized account. Default branch must be `main`.
3. Extract this ZIP locally. In the repository choose Add file > Upload files. Upload index.html, style.css, display.js, news.json, sources.json, update_news.py and README.md (replace the initial README). Commit to main.
4. Choose Add file > Create new file. Enter `.github/workflows/update.yml` as the filename. Open the supplied file locally in a text editor, copy its entire contents into GitHub, and commit to main. This explicit step avoids hidden-folder upload problems.
5. Settings > Pages > Build and deployment > Source: GitHub Actions. If required, Settings > Actions > General: allow GitHub actions and read/write workflow permissions (subject to organization policy).
6. Actions > Collect and publish engineering news > Run workflow > main > Run workflow. Open the run and verify collection and deployment logs. If the collection step fails, the site may still publish the previous dataset or an empty initial display.
7. Settings > Pages shows the actual website URL, normally https://USERNAME.github.io/cee-news-display/. Open it on a computer first, then on the TV. Bookmark and use fullscreen if available. No TV login needed.

## Operation
- 15 seconds per article; TV checks published data every 5 minutes; scheduled collection twice hourly (17 and 47 minutes past the hour, UTC). GitHub schedules can be delayed or disabled after prolonged repository inactivity; inspect Actions periodically.
- Up to 20 articles, up to 60 days old, direct Coast Guard mentions prioritized. Rules are headline-based, not AI-generated analysis. Mission connections are generic educational context, not verified article-specific conclusions.
- The supplied feeds are Google News RSS search URLs, not official agency feeds. They are candidate sources, not verified live in this environment. Search results may include third-party publishers; review sources before public use. Replace entries in sources.json with approved RSS 2.0 feeds as desired. No API keys required. Google News URLs may change or stop working.
- Headlines, publisher, date and link are displayed; article text and photos are not republished. The left panel is a typographic placeholder unless a separately approved image URL is supplied in news.json. Automated collection deliberately leaves image empty to avoid assuming reuse rights. Links may redirect via Google News. No QR codes in this version.
- Partial feed failures retain recent prior items; complete failure preserves the previous dataset. Browser keeps loaded articles during temporary connection loss. Check dates and logs regularly. No official endorsement implied.
- To preview locally: `python -m http.server 8000` in the extracted folder, then visit http://localhost:8000. To collect locally: `python update_news.py` (Python 3.9+ and internet required). The initial JSON intentionally contains no fabricated news.
- To change rotation edit 15000 in display.js and the progress divisor (150 = milliseconds per percent). To change topics edit RULES and MARITIME in update_news.py.
