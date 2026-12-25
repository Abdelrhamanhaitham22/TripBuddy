# TripBuddy

ByteVoyagers' Cairo day planner. The preview at `/` and status check at `/health` remain unchanged in Phase 2. The SQLite guide is ready for the planner.

## Cairo guide

Run `python -m database.seed` from the project root using the project environment on Python 3.12 with SQLite 3.37 or newer. This replaces only the attractions table contents from `data/attractions.json` in a single transaction. Edit the JSON instead of editing the generated database directly. Flask exposes the absolute file path through its DATABASE setting.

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

## PythonAnywhere preview

[Public homepage](https://abdelrahman22.pythonanywhere.com/) · [Health check](https://abdelrahman22.pythonanywhere.com/health)

Renew the free app monthly from the Web dashboard. The following steps describe the initial deployment.

Upload `dist/tripbuddy.zip` into a new empty `tripbuddy` directory in the account home folder. To regenerate the archive locally, run `git archive --format=zip -o dist/tripbuddy.zip HEAD app.py config.py templates static requirements.txt data database` after creating the dist directory and committing changes.

In the hosting Bash console run

```bash
cd ~/tripbuddy
unzip tripbuddy.zip
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m database.seed
```

Create a manually configured web app with the matching Python version. Set the virtualenv to /home/USERNAME/tripbuddy/.venv and replace the WSGI file contents with the following, substituting the account username.

```python
import sys
sys.path.insert(0, "/home/USERNAME/tripbuddy")
from app import app as application
```

Reload the web app. Verify the homepage, /static/css/style.css and /health at the assigned HTTPS address while signed out. Check the renewal date in the hosting dashboard.
