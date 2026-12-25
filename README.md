# TripBuddy

TripBuddy helps tourists plan one to seven days in Cairo around their budget, available time and interests. It generates suggested itineraries, displays attractions on an interactive map, estimates expenses and highlights hidden gems. Built by ByteVoyagers with Flask, SQLite, JavaScript and Leaflet.

[Home](https://abdelrahman22.pythonanywhere.com/) | [Plan a trip](https://abdelrahman22.pythonanywhere.com/plan) · [Open the eight-slide pitch](https://abdelrahman22.pythonanywhere.com/demo) · [Watch the 35-second walkthrough](static/demo/walkthrough.mp4) · [Presenter notes](PITCH.md) · [Download the QR code](static/demo/qr.png)

![TripBuddy's three-stop Cairo itinerary with a numbered map, time and budget](static/demo/route.jpg)

Home introduces the project, explains how to plan and links to the guide, nearby search, assistant and community. Choose **Try this itinerary** for a six-hour sample at `/plan?example=cairo`. The example leaves your saved preferences unchanged. Scroll effects are optional and respect reduced motion.

Set a budget and available hours, reserve extra expenses, choose interests and generate a trip. Edit trip keeps the previous choices. The planner requires JavaScript.

## Currency conversion

Open **Currency converter** on the planner to convert between EGP, USD, EUR, GBP, SAR and AED. For EGP results within the planner limit, apply the displayed estimate rounded down to whole pounds. **Compare costs in** shows estimates alongside the original EGP amounts on generated and saved trips. Shared pages omit personal spending.

TripBuddy sends only an EGP feed request to [ExchangeRate-API](https://www.exchangerate-api.com/docs/free). Each running worker caches rates in memory until the next daily update and waits at least an hour between attempts. After a missed update, the interface labels cached estimates and stops showing them 72 hours after publication. EGP planning remains available. Rates exclude bank and exchange fees.

## Phase 27 hackathon rehearsal

Run `python rehearse.py` with Python 3.12 and internet access before presenting.
It checks the public PythonAnywhere deployment, both example trips, discovery,
community, the guide assistant and the demo. It uses no login or AI credits.
If the route totals change, review the data before updating the pitch.

Build the offline kit from the committed version with
`git archive --format=zip -o TripBuddy-offline.zip HEAD PITCH.md static/demo static/vendor/inter.woff2 static/vendor/inter-license.txt static/images/skyline.jpg`.
Extract the ZIP, open `static/demo/index.html` and read `PITCH.md` for the script.
The slides work without the server. Links to the live product need internet.

## Hackathon demo

Open `static/demo/index.html` from the extracted project for an offline presentation. Keep the folder structure intact. Use the arrow keys or on-screen controls. Each screenshot opens at full size. The captioned MP4 works offline too. Generating new routes requires the Flask app. The street map requires internet access.

The screenshots and walkthrough show the December 2026 demo guide. Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). If the guide changes, verify the example routes and update the screenshots and video together.

Phase 4 includes an AI-generated illustrative Cairo skyline. Inter and Lucide icons are served locally with their licenses in `static/vendor`.

## Phase 6 · Compare routes

Try another route cycles through eligible starting attractions with your original settings. Gems come first when prioritized. Later routes can start at regular attractions and may revisit places in a different order. The button appears only when multiple starts fit. Edit trip resets the route selection on the next submission.

The time bar includes visits and transfers. The budget bar includes admission plus all reserved costs. A zero budget shows free visits without a percentage. If a request fails, the current route stays visible.

For the API, send an optional nonnegative integer `variation` (default 0). The response gives the number of eligible starts in `starting_options`. The index wraps around when it reaches that count.

## Trip map

Phase 5 uses locally bundled Leaflet 1.9.4. OpenStreetMap tiles load directly in the visitor's browser after a trip is generated. Keep the attribution visible and follow the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/). The itinerary remains available if tiles fail.

Numbers match the itinerary. Orange pins mark hidden gems. Select a pin for time and admission details, or use Show on map from a stop. Show all stops resets the view. Dashed lines indicate order only and do not provide street directions.

For a browser check, generate the default trip, verify three numbered pins and open the Citadel from its card. Reset the view, edit the trip to one hour and verify one pin without a connecting line. Repeat on a phone and check the attribution and popup remain readable.

## Planning API

GET [attractions](https://abdelrahman22.pythonanywhere.com/api/attractions) or [hidden gems](https://abdelrahman22.pythonanywhere.com/api/hidden-gems) for JSON arrays. Use the category names from the guide. Try a plan in PowerShell.

```powershell
$trip = '{"budget":1500,"available_hours":6,"interests":["history","culture"],"extra_expenses":200,"include_hidden_gems":true}'
Invoke-RestMethod https://abdelrahman22.pythonanywhere.com/api/plan -Method Post -ContentType application/json -Body $trip
```

Budget and optional extra expenses (default 0) are nonnegative whole EGP. Amounts are capped at 999999999 EGP. Enter optional food_daily, lodging_nightly and per_transfer estimates. Food counts every requested day, lodging counts days minus one and transfers count only between visits within a day. These fields default to zero. Use extra_expenses for other costs once per trip. Choose at least one interest and a positive duration up to 24 hours. Fractional hours count in whole minutes. Invalid inputs return HTTP 400 with an error message.

The first feasible stop follows guide order. The optional hidden gem preference moves gems to the front and breaks distance ties. With it off, gems remain eligible. Each next stop is the nearest remaining match that fits. Transfers use straight-line distance. With no preference, use 15 km/h rounded up plus 10 minutes. Optional transport values are Walking (4 km/h plus 2 minutes), Public transit (18 plus 15), Taxi (20 plus 5) and Car (20 plus 12). Expand a transfer to compare estimates. Suggestions favor walking up to 1.5 km and public transit beyond that. Check actual routes and availability locally. The per-transfer allowance is user supplied and applies regardless of mode. Estimates exclude travel to the first stop and from the last. Check opening hours separately. The response includes the itinerary, minutes for visits and transfers, expense breakdown and remaining time and money. An empty itinerary includes a suggestion.

## Cairo guide

### Phase 17 multi-day itineraries

Set 1 to 7 days and hours per day. Budget and extras apply to the whole trip. The planner reserves starting visits, then fills each day with nearby attractions. It skips transfers between days. Unfilled days are free. Times do not enforce venue opening hours.

Sign in before planning to save a route. Under **Saved**, expand a trip and select **Edit itinerary**. Choose each attraction once, assign days, and use row order within each day. Saving uses current guide prices and removes existing share links. Older trips start as one day with the original total minutes as their initial limit.

**Create read-only link** lets anyone with the URL view stops, admission fees and timing. Keep the link private. **Stop sharing**, editing, removing the trip or deleting the account disables future access. Previously copied content cannot be recalled.

Back up SQLite before deployment and run `python -m database.migrate` to add revision and sharing columns (schema 8). No new dependencies are required.

### Phase 16 nearby places

From **Cairo guide**, open [Find nearby places](https://abdelrahman22.pythonanywhere.com/nearby). Pick a landmark or choose **Use my location** on HTTPS or localhost. TripBuddy uses a single browser reading in memory. Choose another starting point or clear the location to discard it. TripBuddy sends no device coordinates to its server. Results use straight-line distances across the Cairo directory, independent of previous search filters. Check the location accuracy before relying on small radii.

Run `node --test tests/nearby.test.js` with Node 24 for distance checks. No Node installation is needed on the host.

### Phase 15 search and favorites

Search by name, area or keyword. Combine category, approximate area, hidden gems and maximum admission. A zero limit shows free visits. Any price limit excludes places without admission estimates. Open a planner stop by name or choose **View details** on a listing. **Back to results** keeps your filters. Map links open OpenStreetMap.

Sign in from a place page, then choose **Add favorite**. Both kinds of places appear under **Saved**. Removing a planner favorite also updates the day planner on its next load. Favorites are private to the account.

Back up the database and application, then apply `python -m database.migrate` before reloading. Schema version 6 adds per-user OpenStreetMap object references alongside existing planner favorites. No new packages or paid services are required.

### Phase 14 directory

Phase 14 expands [/guide](https://abdelrahman22.pythonanywhere.com/guide) to 152 places and 15 editorial hidden gems. Use the category links for sights, restaurants, cafés, hotels, shopping centers, hospitals and pharmacies. Select a listing name to see it on OpenStreetMap. Verify opening hours and services directly.

[/api/places](https://abdelrahman22.pythonanywhere.com/api/places) returns the active planner attractions and 137 additional directory listings. The listings use OpenStreetMap object paths as IDs and have no assumed price or visit duration. Only the original 15 have planning estimates and appear in the planner endpoints. See [sources and refresh instructions](data/README.md). Deploy the data directory alongside the application. No new packages, migrations or API keys are required.

Run `python -m database.seed` from the project root using the project environment on Python 3.12 with SQLite 3.37 or newer. Edit `data/attractions.json` and assign permanent IDs. Never reuse an ID for another place. Refreshing updates rows in one transaction and hides omitted places from the public guide and planner while keeping references intact. Restore a place with its original ID to reactivate it. Flask exposes the absolute file path through its DATABASE setting.

The 15 entries include four editorial hidden gems and four free visits. Prices estimate one international adult admission in whole EGP. Transport and shopping are extra. The park estimate uses the weekend rate. Al-Muizz covers the monument pass. The Citadel includes the mosque. Qasr El Nil Bridge is assumed free for pedestrians. Opening notes distinguish last admission from closing time. Check prices, prayer times, Ramadan schedules and closures again before the demo.

Each row records a reference URL, a separate map reference, and the review date. Coordinates approximate landmarks, not accessible entrances. Mapcarta coordinates for NMEC and the Nilometer are based on [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Durations are editorial estimates. Access notes do not certify step-free access. The SVG illustrations are original project assets.

## Local development on Windows

Use Python 3.12. Skip the first two commands if the project environment is already installed.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m database.seed
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000/ and check http://127.0.0.1:5000/health for a 200 response with `{"status":"ok"}`. Stop with Ctrl+C before switching servers. For a local production check use `.\.venv\Scripts\python.exe -m waitress --listen=127.0.0.1:5000 app:app`.

## Phase 7 regression checks

Run the pytest command above. Tests use temporary SQLite files for guide failures. The live app opens the guide read-only. A missing, empty, corrupt or incompatible guide returns HTTP 503 from the health and guide-backed API endpoints. Check the hosting error log and database path before reseeding. A working homepage alone does not confirm the guide is ready.

Repeat these browser checks after changes.

1. At 1024 × 720, verify the navigation stays above the planner and the map sits beside the route. At 360 px wide, check that the totals and map fit.
2. Clear all interests and submit with Enter. The alert should receive focus. Choose Nature only, keep the 1,500 EGP budget and enter 1,501 EGP in extras. Expect a budget warning.
3. Set time to 1.5 hours and extras to 1,301 EGP. Expect no matches. Reduce extras to 1,300 EGP. Al-Azhar Park should fill both limits exactly with one pin and no route switcher.
4. Reload with the defaults, add 200 EGP in extras and generate. Expect three pins, 310 EGP and 57 minutes left. Switch routes. Expect four pins, 350 EGP and 53 minutes left. Open the first stop on the map and confirm the popup matches its card.

## Phase 8 · PythonAnywhere production

[Public homepage](https://abdelrahman22.pythonanywhere.com/) · [Health check](https://abdelrahman22.pythonanywhere.com/health)

Renew the free app monthly from the Web dashboard. Check the displayed date before the February demo. Enable Force HTTPS and reload after changing web settings.

Production generates versioned URLs for scripts, styles and the icon sprite from file contents on startup. Reload after updating any of these assets. Keep Flask serving the static route so its caching rules apply. The browser can reuse matching versions for a year. HTML revalidates, and the planning API and health check use `no-store`. The map requires access to `https://tile.openstreetmap.org`.

### Phase 10 database maintenance

Run these commands from the project root with the virtual environment active. Keep snapshots outside the web root in a private directory. Use a fresh filename each time.

```bash
python -m database.snapshot backup ../before-upgrade.db
python -m database.migrate
```

Migration is repeatable. Run it before reloading a new release. Seeding also upgrades the schema. Never edit an applied migration or the original schema. Append the next upgrade to the migration sequence.

To roll back, stop database access, retain the current database and any SQLite sidecar files together in a separate directory, and restore the matching application release. Run `python -m database.snapshot restore ../before-upgrade.db` with the Phase 10 tools before switching back to older code. The command refuses to overwrite an existing database. Reload and check health, guide contents and planning before reopening access.

### Phase 10 provider checks

The current planner runs independently of these services. On December 25, 2026, the free PythonAnywhere console reached both hosts over HTTPS.

- [ExchangeRate-API](https://www.exchangerate-api.com/docs/free) returned a successful EGP feed from `https://open.er-api.com/v6/latest/EGP` without a key. Attribute the provider, cache daily updates and respect rate limits.
- [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/) shares a free allocation of 10,000 neurons per day. Cloudflare's accounts endpoint returned a missing-credentials response. This checks network access only. Model execution still needs an account ID and server-side token. Verify the free allocation before enabling inference.

### Phase 26 community moderation

Back up the database and run `python -m database.migrate` for version 11.
Signed-in travelers can report other people's posts and answers. Each account
gets six attempts per 15 minutes, shared addresses get 30. Reports stay private.
A post stays public while reports are pending. Deleting a post or reporter
also deletes its associated reports.

Admins open Community > Review reports (/community/reports). Check the current
text and thread before deciding. Keeping the post clears its reports. Removing
it permanently deletes it and any answers. Edited reviews stay in the queue
with a warning. Refresh before deciding if new reports or edits arrived.
Only the hosting operator can assign roles using the account command below.
This workflow uses the existing SQLite database with no paid services.

### Phase 25 reviews and questions

Back up SQLite and run `python -m database.migrate` to upgrade to version 10.
Open a place to see its average rating and review count. Follow the review link
to read or write a review. Each account has one editable review per place, with
a 1–5 star rating and text. Updates replace the previous rating in the average.

In Community select Question to ask about a place or start a general discussion.
Open a question to read and publish answers. Reviews, questions and answers are
public with usernames and share the posting limits below. Authors and admins can
remove entries. Removing a question also removes its answers, including when
the question author's account is deleted.

### Phase 24 community

Run `python -m database.migrate` after backing up the database. Version 9 adds public posts.
Open /community or follow the community link from a Cairo place. Anyone can read posts,
filter by place and topic, and page through older entries. Registered users can publish
experiences, travel tips and recommendations. Recommendations require a current guide
place or service. Posts display the username and UTC time even for private profiles.

Posts are plain text up to 1,200 characters. Each account can post six times per 15 minutes,
with a shared limit of 30 per address. Authors and administrators can permanently remove
posts. Deleting an account also removes its posts. To verify access, publish a tip in a
test database, view it signed out and remove it as the author. No AI or external storage is used.

### Phase 23 Arabic and English translation

On /assistant, enable Cloudflare AI and choose Translate English to Arabic or
Translate Arabic to English. Enter up to 800 characters, press Send and use Copy reply.
Check important translations with a fluent speaker. If the service is unavailable,
the original text stays in the input for retry. The expandable Egyptian Arabic phrasebook
works once the page loads, even without AI or JavaScript.

POST /api/assistant with the CSRF header, `ai: true`, source text in `question` and
`tool` set to `translate_ar` or `translate_en` for the target language. Each request
shares the free assistant quota and excludes prior exchanges and place matches.

### Phase 22 personalized Cairo trips

Open **Personalize your route** in the planner. Pick a starting landmark to sort
affordable first stops by straight-line distance, with hidden gems breaking ties when enabled.
Travel to the first stop is excluded. Choose an optional service category for the nearest
listed match after each day's final visit. These suggestions are outside time and spending
estimates and aren't saved. Check availability, prices and opening hours locally.

With Workers Free configured, opt in and enter a short goal in Arabic or English.
TripBuddy computes the routes locally and sends the note plus candidate visit sequences
and public stop details to Cloudflare. Candidates reflect your preferences. The request
omits account details, exact budget, starting landmark field and device coordinates.
AI compares up to three closest starts if you picked a landmark, otherwise all eligible
starts. Check the explanation before relying on it. Only a valid route index can determine
the itinerary. One possible route needs no AI. Invalid replies, quota limits and provider
failures keep the local plan. **Try another route** and **Save trip** reuse local calculations
without the note or a second inference.

POST /api/plan accepts optional `origin` (active attraction ID) and `service` (directory category).
POST /api/recommendations requires the same trip fields plus the CSRF header, `ai: true`
and `goal` (1–300 characters). It shares the assistant quota and returns `selection` and
`variation` alongside the plan. Replay the returned variation with the original plan fields
when saving. To verify, try a two-day history trip with a café suggestion, generate a second
route and confirm the previous AI explanation disappears.

### Phase 21 assistant tools

On /assistant, use Ask for general questions or local guide searches. Find nearby services opens
the distance search without sending coordinates to AI. Enable AI to select a tool, tap its example
or enter your own request, then press Send. Use Copy reply for the original text. Check off tasks
and schedule entries on this page. The assistant cannot send messages, set reminders or edit calendars.
Switching tools resets the context for future replies. Clear chat removes visible replies and checkmarks.

The optional JSON field `tool` defaults to `ask`. The other choices (`solve`, `decide`, `email`,
`message`, `tasks`, `schedule`) require explicit `ai: true` and use the same free quota as Ask.
They omit guide matches. If AI fails, switch to Ask for local search.

### Phase 20 assistant

Open /assistant for Cairo guide matching in English or Arabic. AI is opt-in and needs a dedicated Workers Free account. Never connect a paid account, enable billing or buy credits. Use the [Workers AI REST setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/) with only Workers AI Read and Edit on that account. Store the account ID and token on separate lines in ~/.tripbuddy-workers-free (mode 600, outside the project). Never commit or paste credentials into chat. Remove the file to disconnect and revoke the token in Cloudflare.

When selected, Gemma 4 receives the question, up to two recent AI exchanges and up to three public guide matches. No profile, saved trip or device location is attached. TripBuddy stores no transcripts. Clear chat or turn AI off to reset context. POST /api/assistant requires a CSRF header and JSON containing question (up to 800 characters), optional history (alternating question and answer strings) and ai (true for inference). The service limits AI requests to eight per address and forty overall per 15 minutes. Provider failure, including quota exhaustion, falls back to labeled guide results. To verify activation, enable AI and ask a question in each language. Check for the TripBuddy AI label.

### Phase 11 accounts

Planning still works as a guest. Choose **Sign in → Create account** and save the single-use recovery code in a password manager. There is no email or SMS recovery. A password change or recovery replaces the code and signs out all devices. Losing both the password and code prevents self-service recovery. Remember me sets a 14-day browser cookie. Sign out on shared devices.

Users can change passwords and delete accounts under **Account**. Only the hosting operator can assign roles. Run `python -m database.accounts USERNAME admin` or substitute `user` to revoke the role. Both invalidate existing logins. No administrator is created automatically.

For an upgrade, take a private backup before replacing files. Install the updated requirements, generate a private signing key once and run `python -m database.migrate` before reloading. Never publish the database, snapshots or key. Without a key file, the app generates a temporary key for that process and restarting invalidates logins. Use HTTPS in production. The development server allows local HTTP cookies.

### Phase 12 profiles and private trips

Sign in and open **Account → Profile & preferences**. Budget, interests and transport prefill the planner. Currency selects a comparison for generated and saved trips. Language is stored for later. Profiles start private. Publishing exposes only the username, display name, avatar and bio at `/travelers/USERNAME`. Clear the publishing checkbox and save to unpublish.

Use **Save trip** on a generated route or **Add favorite** on a stop. Open **Account → Saved trips & places** to review or remove them. Each account can keep 50 distinct day trip snapshots with their original estimates. Favorites follow the current guide. Account deletion removes the profile and both collections.

Back up the database and application before upgrading. Keep the existing session key. Run `python -m database.migrate` to apply versions 4 and 5 before reloading. No new packages, keys or external services are required.

### Phase 13 navigation and responsive layout

**Plan a trip** opens the day planner. **Cairo guide** at `/guide` lists the active attractions, entry estimates, durations and visiting tips. Signed-in travelers can jump directly to **Saved**, **Profile** and **Account**. Use Tab to reveal the skip link. Choosing Plan a trip opens a fresh planner. Use Edit trip to keep your current choices.

On wider screens, the map stays beside the route as you scroll. On phones it appears between the summary and the first stop. The offline pitch retains the Phase 9 screenshots and video. This release requires no database migration or additional dependency.

### Initial deployment

Upload `dist/tripbuddy.zip` into a new empty `tripbuddy` directory in the account home folder. To regenerate the archive locally, run `git archive --format=zip -o dist/tripbuddy.zip HEAD app.py api.py assistant.py auth.py community.py profiles.py library.py catalog.py services config.py templates static requirements.txt data database` after creating the dist directory and committing changes.

In the hosting Bash console run

```bash
cd ~/tripbuddy
unzip tripbuddy.zip
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
umask 077
test -f database/session.key || openssl rand -out database/session.key 32
.venv/bin/python -m database.seed
```

Create a manually configured web app with the matching Python version. Set the virtualenv to /home/USERNAME/tripbuddy/.venv and replace the WSGI file contents with the following, substituting the account username.

```python
import sys
sys.path.insert(0, "/home/USERNAME/tripbuddy")
from app import app as application
```

Reload the web app. Verify the homepage, /static/css/style.css and /health at the assigned HTTPS address while signed out. Check the renewal date in the hosting dashboard.

### Release and rollback

Keep the previous working runtime archive before updating. Upload the new release to the project directory and extract it there with `unzip -o RELEASE.zip`, substituting its filename. These archives exclude the virtual environment and SQLite file. Phase 8 needs no dependency or guide changes. Reload from Web, check that HTTP redirects to HTTPS, then run the health and browser checks above.

For a Phase 8 rollback, extract the saved Phase 7 archive in the same directory, reload, and repeat those checks. The HTTPS redirect can stay enabled.
