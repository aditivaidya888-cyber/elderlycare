# Meet Margaret — Aged-Care Communication Simulator

Meet Margaret is a Flask web app for practising respectful, person-centred
communication with a fictional residential-care resident. The conversation is
AI-generated using the Google Gemini API.

## Scenario and boundaries

Students practise preparing Margaret for a shower by discussing her
preferences, comfort, privacy, consent and readiness, and by preparing water,
a clean towel and her chosen clean clothes.

**The simulation covers preparation only.** It does not involve or guide
undressing, washing, touching, dressing, or performing the shower. Respect
Margaret's choices, including hesitation, refusal or a request to wait.

## Features

- AI-generated conversation with Margaret
- Student registration and login
- Student and trainer dashboards
- Feedback reports for completed practice sessions
- Optional browser speech recognition and speech synthesis
- SQLite storage for accounts, session metadata and feedback

Voice features depend on browser support and microphone permission. Voice
transcription is handled by the browser; the app sends conversation text to
Gemini for AI responses.

## Requirements

- Python 3.10 or later
- A Google Gemini API key for AI conversation and feedback
- A modern browser; microphone access and speech recognition support vary

## Run locally on Windows

Open PowerShell in the project folder and create a virtual environment:

```powershell
py -m venv .venv
```

Activate it and install the app's Python dependencies:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install Flask google-genai python-dotenv
```

If PowerShell prevents environment activation, run the interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install Flask google-genai python-dotenv
```

Create a `.env` file in the project folder:

```dotenv
GEMINI_API_KEY=replace_with_your_gemini_api_key
FLASK_SECRET_KEY=replace_with_a_long_random_secret
GEMINI_MODEL=gemini-3.5-flash-lite
```

`GEMINI_API_KEY` is needed for AI chat and feedback. `GEMINI_MODEL` is
optional; the app uses `gemini-3.5-flash-lite` by default. Generate a random
secret for `FLASK_SECRET_KEY` with:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Start the app:

```powershell
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser. The app
creates its SQLite database (`margaret.db`) when it starts.

Keep `.env` private; do not commit API keys or other credentials. The app can
serve its pages without a Gemini key, but AI chat and feedback will not work.

## Optional trainer account

To create a trainer account on app startup, add both of these settings to
`.env` before starting the app:

```dotenv
TRAINER_USERNAME=your_trainer_username
TRAINER_PASSWORD=use_a_strong_unique_password
```

If that username does not already exist, the app creates the trainer account.

## Project structure

```text
elderlycare/
├── app.py
├── app_backup.py
├── requirements.txt
├── README.md
├── README_UPDATED.md
├── templates/
│   ├── index.html
│   ├── student_dashboard.html
│   ├── trainer_dashboard.html
│   ├── trainer_login.html
│   └── trainer_student_detail.html
└── static/
    ├── css/
    │   └── style.css
    └── js/
        └── script.js
```

## Technology

- **Backend:** Python and Flask
- **AI:** Google Gemini API (`google-genai`)
- **Database:** SQLite
- **Frontend:** HTML, CSS and JavaScript
- **Voice:** Browser speech recognition and speech synthesis APIs

## Privacy and limitations

This is a training prototype, not a clinical tool or a substitute for
supervision, care policies or professional judgement. AI responses and
automated feedback can be incorrect or inconsistent; review the interaction
and feedback rather than treating them as authoritative assessments.

The conversation transcript is sent to Gemini to generate replies and feedback.
Use fictional or synthetic information only; do not enter real resident,
student, medical or other sensitive personal information. Review Google's
current Gemini API terms and your organisation's policies before using the app
with any real-world information.

The built-in Flask server is for local development and is not intended for
production deployment.
