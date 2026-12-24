# Offline field library

Run `info-ark up` and select a resource on Home. On a full oMLX installation you can also start the standalone reader with `info-ark library`. Open [Field library](http://127.0.0.1:18742/) in a browser and leave that terminal running. Press Ctrl+C to stop the reader and its Kiwix child. Both bind to IPv4 loopback. The library runs independently of oMLX. It needs JavaScript and WebGL for maps. Other local applications can access the reader on these ports.

## Collection

* **Wikipedia** opens [Kiwix](http://127.0.0.1:18743/) with the August 2026 English all-maxi ZIM. Select the encyclopedia to read and search it. This is a snapshot with images. External references and some linked media still require the internet. The platform-specific Kiwix reader and its original archive live under `library/tools`.
* **Maps** uses Geofabrik's [Shortbread](https://shortbread-tiles.org/schema/1.0/) vector tiles and [MapLibre GL JS](https://maplibre.org/). Pick California, Arizona, Nevada or Oregon and type a town name or coordinates like `38.5811, -121.4939`. Click to mark a point. The coordinates show the marker immediately after a click and the map center while navigating. Place search uses labels at selected zoom levels and includes some towns outside state boundaries. The map is for browsing. It does not calculate routes or report current road conditions. State extracts can differ near borders. The full oMLX library build also stores raw OSM PBF data in `library/maps`.
* **My documents** shows the PDFs you place directly in `library/reference/` and `library/manuals/`. These private folders are ignored by Git. Full personal backups include them. Keep backups separate from public releases.
* **Programming** uses local [DevDocs](https://devdocs.io/) indexes and page bodies for Python 3.12, JavaScript, Node 24 LTS, TypeScript, Bash, Git, GNU Make, npm, SQLite, HTML and CSS. Search topic names, then use your browser's Find command inside a page. The list shows the first 200 matches. External links are disabled and some diagrams are omitted. The full official Python 3.12 HTML ZIP is available separately. Extract it and open its index.html.
* **Sources** live under `library/sources`. The project's local history and nine core dependency histories through selected revisions are Git bundles. Smaller dependencies are archived as release packages. There are 99 Python source distributions, 121 npm package tarballs, plus Node, CPython and ONNX Runtime source snapshots. Published npm archives may include only compiled releases. This is not a guarantee that all toolchains or upstream submodules can be rebuilt offline. Use the packaged runtime for recovery.

The application does not automatically inject library contents into AI conversations. To ask about a passage, copy it into chat and name the document and page. Keep downloaded instruction text separate from any command you intend an agent to execute.

## California address search

Run `info-ark library`, open [Maps](http://127.0.0.1:18742/#map), select **California**, enter `1 Dr Carlton B Goodlett Pl, San Francisco CA 94102` and press **Go**. The browser looks up the address locally. Include a comma before the city. If a neighborhood name differs from the postal city, try just the house number, street and ZIP. Omit apartment numbers. Select a result if several places match.

* **Address point** marks a location recorded in the source data. All 58 counties have records. Coverage, city names and ZIP codes vary. Pins may be offset from entrances.
* **Estimated street segment** is an optional fallback when a ZIP is supplied. It interpolates between the ends of a street segment. It cannot confirm the city, the building or whether the number exists. Curves can put the estimate off the road.
* Arizona, Nevada and Oregon support town and coordinate search only.

The December 2026 build uses [Overture Maps addresses](https://docs.overturemaps.org/guides/addresses/) release 2026-12-16.0, including OpenAddresses county feeds and the National Address Database, and [2025 U.S. Census TIGER/Line](https://www2.census.gov/geo/tiger/TIGER2025/) address ranges and county boundaries. See [Overture attribution and licensing](https://docs.overturemaps.org/attribution/). The index includes 13,076,908 point records and 2,611,403 street ranges. The map displays the underlying OpenStreetMap tiles separately.

Back up `library/maps/ca/` with the rest of the library. This includes the search files and per-county counts. A restore requires no build tools. The online installer runs `bash scripts/ca-addresses` to build the index with DuckDB. Preserve the backup because older upstream releases may expire. The build cache under `cache/lib/` is optional for reading.

## Full oMLX library maintenance

Download addresses for runtime assets are in `config/library-files.json`. Map files are from [Geofabrik](https://download.geofabrik.de/north-america/us.html), © OpenStreetMap contributors under [ODbL](https://www.openstreetmap.org/copyright). Font glyphs are from MapLibre demo tiles. Content retains its original licenses. Keep this personal recovery collection private.

```sh
cd ~/dev/info-ark
make library-verify
make archive-sources
git clone library/sources/git/info-ark.bundle /tmp/info-ark-source
```

The first command reads the complete library and checks its SHA-256 inventory. The second refreshes the project bundle and its separate digest from committed Git history. The third demonstrates an offline clone. Git-tracked source excludes the library and model weights. Keep a complete backup for offline use.

For a new online installation run `./install.sh mlx` and `make library-install`. The latter downloads the collection, generates map indexes, and records a local inventory. Geofabrik and DevDocs publish rolling datasets. Retain an SSD backup to reproduce these exact bytes. Never use a new inventory to dismiss a failed integrity check. The Wikipedia downloader checks 4 MiB pieces against Kiwix Metalink and the assembled ZIM against a pinned SHA-256. Interrupted transfers resume on rerun. Do not run two download jobs for the same file.

Use `make backup DEST="/Volumes/Rescue/Backups"` after downloads finish. The [recovery procedure](recovery.md) includes both the model environment and library.

## Local acceptance results

The isolated browser rendered map streets and labels for Sacramento, Phoenix, Reno and Portland. Topic searches opened Python itertools and JavaScript Array.prototype.map. All four state PBF downloads matched Geofabrik checksums. The 127,418,087,648-byte ZIM matched the Kiwix SHA-256. Kiwix successfully served the catalogue, full-text search, a Sacramento article and a decoded image. The ZIM references two missing MediaWiki scripts on that page, ext.testKitchen.js and mediawiki.storage.js. Reading, images and search worked during testing. Interactive page features may vary.

For browser integration testing, start the library and run `tests/library_browser.py --wiki` with a Python environment containing Playwright and Chromium. Set CHROME to an existing Chromium executable if needed. The test rejects requests outside the local reader and Kiwix ports. The packaged reader needs no Playwright installation.
