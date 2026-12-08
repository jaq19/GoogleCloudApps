# Cloud Computing – Google App Engine Lab

Two interactive Python/Flask web games deployed on **Google App Engine Standard (python314)**, plus the step-by-step tutorial, lab report and a narrated walkthrough video.

| App | Folder | What it does |
|---|---|---|
| **Cloud Catcher** | `cloud-catcher/` | Click rising clouds before time runs out: white +10, gold +50, storm −20, combo multiplier, 30-second timer, leaderboard |
| **Kitty Dash** | `kitty-dash/` | A kitty dodges cars, motorcycles, bicycles, people, trees, dogs, horses, squirrels, other cats, birds and rocks – jump, move in four directions, 9 lives, and a synthesized meow on every crash. Works on phones (touch controls). |

> The Google Cloud projects used for the lab have been deleted, so the original `appspot.com` URLs no longer work. Redeploy with the steps below.

## Screenshots

| Cloud Catcher | Kitty Dash |
|---|---|
| ![Cloud Catcher](screenshots/cloud-catcher_start.png) | ![Kitty Dash](screenshots/kitty-dash_gameplay.png) |
| ![Cloud Catcher gameplay](screenshots/cloud-catcher_gameplay.png) | ![Kitty Dash obstacles](screenshots/kitty-dash_obstacles.png) |

## Repository layout

```
cloud-catcher/   main.py, requirements.txt, app.yaml
kitty-dash/      main.py (includes the mobile layout fix), requirements.txt, app.yaml,
                 mobile_fix.py (patch script for older copies), kitty_sounds_preview.mp3
docs/            step-by-step tutorial, code listing, video script, lab report (Word + PDF),
                 report template, caption changes
video/           narrated walkthrough (AI voice-over, burned-in captions) + .srt/.vtt captions
screenshots/     screenshots of both games
```

## How each app is built

Flask serves everything; Gunicorn runs it on App Engine.

| Route | Purpose |
|---|---|
| `/` | The game (HTML, CSS animations, JavaScript) |
| `/api/info` | App Engine project, service, version, runtime and instance (shown as badges) |
| `/api/scores` | GET top 5 / POST a score (in-memory leaderboard) |
| `/api/health` | Health check |

`app.yaml`:
```yaml
runtime: python314
entrypoint: gunicorn -b :$PORT main:app
```

## Run locally

```bash
cd kitty-dash            # or cloud-catcher
pip3 install -r requirements.txt
python3 main.py          # open http://localhost:8080
```

## Deploy to Google App Engine (Cloud Shell)

```bash
gcloud config set project YOUR-PROJECT-ID
gcloud services enable appengine.googleapis.com cloudbuild.googleapis.com
gcloud app create --region=us-west2
gcloud projects add-iam-policy-binding YOUR-PROJECT-ID \
  --member="serviceAccount:YOUR-PROJECT-ID@appspot.gserviceaccount.com" \
  --role="roles/storage.admin" --condition=None
cd kitty-dash && gcloud app deploy --project=YOUR-PROJECT-ID --quiet
gcloud app browse --project=YOUR-PROJECT-ID
```

Common errors (bucket permissions, `[13] internal error`, missing `app.yaml`) and their fixes are in `docs/GAE_Lab_Tutorial.docx`.

## Customizing Kitty Dash

Edit the `CONFIG` block near the top of the game script in `kitty-dash/main.py`:

| Setting | Default | Effect |
|---|---|---|
| `lives` | 9 | Number of lives |
| `startSpeed` / `maxSpeed` | 4 / 12 | Obstacle speed |
| `spawnEvery` | 70 | Frames between obstacles (lower = harder) |
| `jumpPower` / `gravity` | 11 / 0.6 | Jump feel |
| `kittyColor` | `#f4a261` | Fur color |
| `meowPitch` | 1.0 | 0.8 deeper, 1.3 squeakier |

Obstacles live in the `TYPES` object (`h` = jump height needed, `fast` = speed, `from` = second it starts appearing).

## Acknowledgements

The tutorial, application code, video script, captions, voice-over narration and lab report were drafted with assistance from Anthropic's Claude (https://claude.ai). Voice-over: Kokoro TTS (`am_fenrir`).
