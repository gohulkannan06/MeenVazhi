# Deploying MeenVazhi on PythonAnywhere

**Why PythonAnywhere:** the free account gives a MySQL database and HTTPS on `<username>.pythonanywhere.com`. A PWA needs HTTPS for install and offline use. Check the current free-tier terms when you sign up: the web app has to be renewed from the dashboard every few months, and the server can only reach allow-listed websites.

**Where the data work happens:** the data pipeline runs on a laptop. The server only needs the files that are already in the repo:
- `data/manual` and `data/processed`
- the species photos in `app/static/img/species`

## 1. Account and database
1. Sign up, then open the **Databases** tab.
2. Set a MySQL password and create a database called `meenvazhi`. Its full name will be `<username>$meenvazhi`.
3. Note the host it shows, usually `<username>.mysql.pythonanywhere-services.com`.

## 2. Code and packages (Bash console)
```bash
git clone https://github.com/gohulkannan06/MeenVazhi.git
cd MeenVazhi
mkvirtualenv meenvazhi --python=python3.12     # use the newest 3.1x the console offers
pip install -r requirements.txt                 # web packages only; the pipeline extras stay on the laptop
```

## 3. Settings (`~/MeenVazhi/.env`, never committed)
```bash
cat > .env <<'EOF'
SECRET_KEY=<paste the output of: python -c "import secrets; print(secrets.token_urlsafe(48))">
DATABASE_URL=mysql+pymysql://<username>:<db password>@<username>.mysql.pythonanywhere-services.com/<username>$meenvazhi?charset=utf8mb4
SESSION_COOKIE_SECURE=1
EOF
```

## 4. Tables, data and the admin account
```bash
python -m pipeline.load_db          # creates the tables from the models, then loads everything in one transaction
python -m pipeline.qa               # must print "hard-check failures: 0"
flask --app wsgi create-admin team  # asks for a password (at least 10 characters)
```
The tables are created from the models (`app/models.py`). `db/schema.sql` is kept only as documentation of the design.

## 5. Web app (Web tab)
1. **Add a new web app**, choose **Manual configuration**, and pick the same Python version as above.
2. Set **Virtualenv** to `/home/<username>/.virtualenvs/meenvazhi`.
3. Replace the **WSGI configuration file** with:
   ```python
   import sys
   path = "/home/<username>/MeenVazhi"
   if path not in sys.path:
       sys.path.insert(0, path)
   from wsgi import app as application  # .env is read by app/config.py
   ```
4. Under **Static files**, add URL `/static/` with directory `/home/<username>/MeenVazhi/app/static`.
   - Do **not** map `/sw.js` or `/manifest.webmanifest`. Flask serves them, because the service worker is versioned with the data.
5. Turn on **Force HTTPS**, then click **Reload**.

## 6. Check it
- `https://<username>.pythonanywhere.com/health` should return `{"db": "ok", "status": "ok"}`.
- Open the site on a phone and confirm:
  - it offers **Install**
  - a location can be saved for offline use
  - in airplane mode, the saved months and species pages still open
- Run a Lighthouse audit (Chrome DevTools > Lighthouse > Mobile) and keep the report for the internship write-up.

## Photo identification model (optional)
The model file is about 80 MB and is not in git.
1. On the laptop that trained it: `python -m ml.publish` creates `models/fishid.onnx` and `models/fishid_labels.json`.
2. Upload both files to `~/MeenVazhi/models/` on the server (Files tab). Keep each model version's `docs/MODEL_CARD.md` with them.
3. Reload the web app. The **Photo ID** page now works. Without the files it says the feature is not switched on.
4. The server runs it on the CPU, so expect a few seconds per photo. Photos are analysed in memory and never saved.

## Updating
```bash
cd ~/MeenVazhi && git pull
pip install -r requirements.txt
python -m pipeline.load_db && python -m pipeline.qa
```
Then click **Reload** on the Web tab.
- `load_db` keeps community sightings and rebuilds the approved ones. Everything else is replaced from the CSVs in the repo.
- Each load sets a new data version. Installed apps then show that their offline packs can be updated.

## Backups
To take a backup, run:
```bash
mysqldump -u <username> -h <username>.mysql.pythonanywhere-services.com '<username>$meenvazhi' > ~/backup-$(date +%F).sql
```
Only the sightings and the uploaded photos in `instance/uploads` are not already in git. Back up those two.
