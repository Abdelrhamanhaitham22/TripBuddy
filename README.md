# TripBuddy

ByteVoyagers' Cairo day planner. Phase 1 provides a preview at `/` and a JSON status check at `/health`. Planning features will follow in later phases.

## Local development on Windows

Use Python 3.12. Skip the first two commands if the project environment is already installed.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000/ and check http://127.0.0.1:5000/health for a 200 response with `{"status":"ok"}`. Stop with Ctrl+C before switching servers. For a local production check use `.\.venv\Scripts\python.exe -m waitress --listen=127.0.0.1:5000 app:app`.

## PythonAnywhere preview

[Public homepage](https://abdelrahman22.pythonanywhere.com/) · [Health check](https://abdelrahman22.pythonanywhere.com/health)

Renew the free app monthly from the Web dashboard. The following steps describe the initial deployment.

Upload `dist/tripbuddy.zip` into a new empty `tripbuddy` directory in the account home folder. To regenerate the archive locally, run `Compress-Archive -Path app.py,config.py,templates,static,requirements.txt -DestinationPath dist/tripbuddy.zip -Force` after creating the dist directory.

In the hosting Bash console run

```bash
cd ~/tripbuddy
unzip tripbuddy.zip
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Create a manually configured web app with the matching Python version. Set the virtualenv to /home/USERNAME/tripbuddy/.venv and replace the WSGI file contents with the following, substituting the account username.

```python
import sys
sys.path.insert(0, "/home/USERNAME/tripbuddy")
from app import app as application
```

Reload the web app. Verify the homepage, /static/css/style.css and /health at the assigned HTTPS address while signed out. Check the renewal date in the hosting dashboard.
