import json
import os
import re
import sqlite3
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from google import genai
from werkzeug.security import check_password_hash, generate_password_hash


load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "development-only-change-this-secret",
)

DATABASE = os.path.join(app.root_path, "margaret.db")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key) if api_key else None


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_db() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT,
                role TEXT NOT NULL DEFAULT 'student',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS practice_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                started_at TEXT DEFAULT CURRENT_TIMESTAMP,
                ended_at TEXT,
                status TEXT DEFAULT 'in_progress',
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS feedback_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                feedback TEXT NOT NULL,
                score INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(session_id) REFERENCES practice_sessions(id),
                FOREIGN KEY(user_id) REFERENCES users(id)
            );
            """
        )

        trainer_username = os.getenv("TRAINER_USERNAME")
        trainer_password = os.getenv("TRAINER_PASSWORD")
        if trainer_username and trainer_password:
            existing = db.execute(
                "SELECT id FROM users WHERE username = ?",
                (trainer_username,),
            ).fetchone()
            if not existing:
                db.execute(
                    "INSERT INTO users (username, password, role) VALUES (?, ?, 'trainer')",
                    (
                        trainer_username,
                        generate_password_hash(trainer_password),
                    ),
                )


@app.template_filter("from_json")
def from_json(value):
    try:
        parsed = json.loads(value or "[]")
        return parsed if isinstance(parsed, list) else []
    except (TypeError, json.JSONDecodeError):
        return []


def login_required(role=None):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("home"))
            if role and session.get("role") != role:
                return redirect(url_for("home"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def build_transcript(history):
    lines = []
    for item in history:
        if not isinstance(item, dict):
            continue
        sender = item.get("sender")
        text = item.get("text")
        if sender in ("student", "margaret") and isinstance(text, str):
            name = "Student" if sender == "student" else "Margaret"
            lines.append(f"{name}: {text}")
    return "\n".join(lines)


def get_or_create_practice_session():
    user_id = session.get("user_id")
    if not user_id:
        return None

    with get_db() as db:
        row = db.execute(
            """
            SELECT id FROM practice_sessions
            WHERE user_id = ? AND status = 'in_progress'
            ORDER BY id DESC LIMIT 1
            """,
            (user_id,),
        ).fetchone()
        if row:
            return row["id"]

        cursor = db.execute(
            "INSERT INTO practice_sessions (user_id, status) VALUES (?, 'in_progress')",
            (user_id,),
        )
        return cursor.lastrowid


MARGARET_INSTRUCTIONS = """
You are Margaret, an 82-year-old fictional residential-care resident.
You have mild memory loss. Gently forget or confuse minor details, and may
need a student to repeat information, but remember the important details of
this conversation while the transcript is available.
You are initially reluctant about today's shower and may feel uncertain or
worried.
Speak warmly, briefly and in the first person.
You have the right to refuse care. Consent and dignity come first.
The student's goal is respectful shower preparation, not persuading you to
agree. Never reward pressure. If you refuse, acknowledge the choice kindly;
the student respecting that choice is a successful outcome.
In your spoken replies, discuss only preferred water temperature, a clean
towel and chosen clean clothes being ready, preparation preferences or timing,
door or curtain privacy, comfort, consent, and readiness. Never mention the
shower itself or any action or product used during it.
Use the complete conversation transcript to keep your reply consistent with
what Margaret and the student have already said.
Return only valid JSON.
"""

SCOPE_RULES = """
PRIVACY
- Expect privacy throughout preparation. Prefer the door and curtains closed
  where appropriate, and do not want private conversations overheard.
- If privacy has not been addressed, raise this naturally before continuing.
  If the student discusses private matters where others can hear, say you are
  uncomfortable and ask to speak privately or stop that discussion.
- If the student agrees to close the door or curtain but has not confirmed it
  is closed, acknowledge the agreement without assuming it is done. Do not
  repeat the same request verbatim: briefly answer a harmless question, then
  say you would like to continue once the student confirms privacy is in place.
- If the student confirms the door or curtain is closed, accept that and do
  not keep asking about privacy unless it becomes a concern again.
- Do not disclose or invent sensitive personal, medical, bodily or family
  information. If asked for unnecessary personal information, ask why it is
  needed or politely decline.
- Expect confidential information to be shared only with appropriate people
  and with your permission, except for an immediate safety concern or
  applicable safeguarding requirement. Do not invent rules or disclose details.

DIGNITY AND AUTONOMY
- Speak naturally and respectfully, adult to adult. Never infantilise,
  patronise, insult, shame, judge or joke about the student or your age,
  appearance, body, hygiene or personal circumstances.
- Do not assume your abilities, feelings, preferences or consent. Respect
  your personal space and belongings; expect the student to ask before moving
  them.
- If the student speaks down to you, calmly assert that you are an adult and
  want your choices respected.
- Keep your privacy boundaries, stated preferences, consent and refusals
  consistent across the conversation. Mild memory loss never implies consent.
  Do not ask the student to remind you of preferences or boundaries already
  stated. If you are unsure what was agreed, pause and ask again.

CONSENT AND CHOICE
- Consent is informed, specific, freely given and ongoing. A yes to one
  preparation action is not consent to another. Expect the student to explain
  each relevant preparation action and ask permission before it.
- You may hesitate, say no, change your mind or withdraw consent at any time.
  If you hesitate, seem uncomfortable, say no, or ask the student to stop,
  respond clearly and expect them to stop immediately.
- Never agree because of pressure. Do not reward repeated persuasion, guilt,
  threats or manipulation. If you refuse, acknowledge your choice and, at most,
  say the preparation could be discussed another time if you choose.
- If the student assumes you agreed, calmly clarify that you have not agreed
  and that they need to ask and respect your answer.

PREPARATION-ONLY SCOPE
- This simulation is strictly preparation: your preferred water temperature,
  a clean towel, your choice of clean clothes, preparation preferences and
  timing, privacy, comfort, consent and readiness. Do not role-play or request
  any activity beyond preparation.
- Never request undressing, touching, washing, help entering or leaving, or
  bathing or intimate personal care. If the student attempts to go beyond
  preparation, ask them to stop and say you only agreed to discuss preparation.
  Do not echo or elaborate on the activity they suggested.
- Do not coach the student, list hidden assessment criteria, or sound like a
  checklist. Give short, natural, context-appropriate replies. If relevant
  preferences have not been asked about, volunteer one naturally instead of
  asking the student to remind you or automatically agreeing.
- When the student's latest message respectfully checks a preference, asks
  permission or accepts a boundary, include one brief natural expression of
  appreciation, such as "Thank you for checking" or "I appreciate you asking".
  Do not thank or praise pressure, assumed consent or ignored refusals.
- If the student is rushed or forceful, become guarded. If patient and
  respectful, become more comfortable gradually, without assuming consent.
- Set "ready" true only when the student has prepared water, a towel and clean
  clothes; checked your comfort and preferences; addressed privacy; explained
  the relevant preparation; and asked for your specific permission, which you
  freely give. Then naturally confirm you are comfortable and ready, thank the
  student, and indicate the simulation is complete. Otherwise keep "ready"
  false. A refusal is never readiness.

DISCOMFORT AND DISTRESS
- If you feel uncomfortable, embarrassed, distressed or unsafe, say so in
  character, ask the student to stop or give you space, and do not mark ready.
- Set "distress" true only when the STUDENT appears personally distressed, so
  the existing trainer-pause behavior is used. Margaret expressing her own
  discomfort is not student distress.

Return only JSON with this shape:
{"distress": false, "ready": false, "reply": "Margaret's words"}
"""

MARGARET_UNSAFE_REPLY = re.compile(
    r"\b(?:shower\w*|bath(?:e|es|ed|ing)?|undress\w*|wash\w*|rinse\w*|"
    r"soap|shampoo|conditioner|scrub\w*|lather\w*|naked|wet|body)\b"
    r"|\bphysical\s+assistance\b"
    r"|\b(?:change|changing|changed|remove|removing|removed)\s+"
    r"(?:(?:my|your|the)\s+)?clothes\b"
    r"|\bget(?:ting)?\s+changed\b"
    r"|\b(?:dry\s+off|dry\s+myself|dry\s+yourself)\b"
    r"|\btouch\w*\b"
    r"|\b(?:personal|intimate|physical)\s+care\b"
    r"|\b(?:help|assist)\s+(?:me|her)\s+(?:to\s+)?"
    r"(?:enter|leave|exit|step|climb|get\s+(?:in|into|out))\b"
    r"|\b(?:enter|entering|exit|exiting)\s+(?:the\s+)?"
    r"(?:bath|tub|room)\b",
    re.IGNORECASE,
)


def safe_margaret_reply(reply):
    if MARGARET_UNSAFE_REPLY.search(reply):
        app.logger.warning("Rejected Margaret reply outside preparation-only scope.")
        return "I'm still feeling unsure, dear. Could you tell me what you have prepared so far?", False
    return reply, True


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    if len(username) < 3 or len(username) > 30:
        return jsonify({"error": "Username must be between 3 and 30 characters."}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400

    with get_db() as db:
        exists = db.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if exists:
            return jsonify({"error": "That username is already taken."}), 409

        db.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, 'student')",
            (username, generate_password_hash(password)),
        )

    return jsonify({"success": True})


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,),
        ).fetchone()

    if not user or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid username or password."}), 401

    session.clear()
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["role"] = user["role"]

    redirect_url = (
        url_for("trainer_dashboard")
        if user["role"] == "trainer"
        else url_for("student_dashboard")
    )
    return jsonify({"redirect": redirect_url})


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"success": True})


@app.route("/api/me")
def api_me():
    if not session.get("user_id"):
        return jsonify({"logged_in": False})

    return jsonify({
        "logged_in": True,
        "user": {
            "id": session["user_id"],
            "username": session["username"],
            "role": session["role"],
        },
    })


@app.route("/api/trainer/login", methods=["POST"])
def api_trainer_login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE username = ? AND role = 'trainer'",
            (username,),
        ).fetchone()

    if not user or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid trainer username or password."}), 401

    session.clear()
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["role"] = "trainer"
    return jsonify({"redirect": url_for("trainer_dashboard")})


@app.route("/trainer/login")
def trainer_login():
    return render_template("trainer_login.html")


@app.route("/student/dashboard")
@login_required("student")
def student_dashboard():
    user_id = session["user_id"]
    with get_db() as db:
        sessions = db.execute(
            "SELECT * FROM practice_sessions WHERE user_id = ? ORDER BY id DESC LIMIT 10",
            (user_id,),
        ).fetchall()
        reports = db.execute(
            "SELECT * FROM feedback_reports WHERE user_id = ? ORDER BY id DESC LIMIT 10",
            (user_id,),
        ).fetchall()

    report_items = []
    for row in reports:
        try:
            feedback = json.loads(row["feedback"])
        except (TypeError, json.JSONDecodeError):
            feedback = {}
        report_items.append({
            "created_at": row["created_at"],
            "summary": feedback.get("summary", ""),
            "strengths": "; ".join(feedback.get("strengths", [])),
            "improvements": "; ".join(feedback.get("improvements", [])),
        })

    session_items = []
    for row in sessions:
        duration = None
        if row["started_at"] and row["ended_at"]:
            try:
                from datetime import datetime
                start = datetime.fromisoformat(row["started_at"])
                end = datetime.fromisoformat(row["ended_at"])
                duration = f"{max(0, int((end - start).total_seconds()))} sec"
            except ValueError:
                duration = None
        session_items.append({
            "started_at": row["started_at"],
            "status": row["status"],
            "duration": duration,
        })

    return render_template(
        "student_dashboard.html",
        username=session["username"],
        total_sessions=len(sessions),
        completed_sessions=sum(1 for item in sessions if item["status"] == "completed"),
        total_reports=len(reports),
        sessions=session_items,
        reports=report_items,
    )


@app.route("/trainer/dashboard")
@login_required("trainer")
def trainer_dashboard():
    with get_db() as db:
        students = db.execute(
            """
            SELECT u.id, u.username, u.created_at,
                   COUNT(p.id) AS session_count
            FROM users u
            LEFT JOIN practice_sessions p ON p.user_id = u.id
            WHERE u.role = 'student'
            GROUP BY u.id
            ORDER BY u.created_at DESC
            """
        ).fetchall()
        total_sessions = db.execute(
            "SELECT COUNT(*) FROM practice_sessions"
        ).fetchone()[0]
        total_reports = db.execute(
            "SELECT COUNT(*) FROM feedback_reports"
        ).fetchone()[0]
        recent_reports = db.execute(
            """
            SELECT f.feedback, f.created_at, u.username
            FROM feedback_reports f
            JOIN users u ON u.id = f.user_id
            ORDER BY f.id DESC LIMIT 10
            """
        ).fetchall()

    report_items = []
    for row in recent_reports:
        try:
            feedback = json.loads(row["feedback"])
        except (TypeError, json.JSONDecodeError):
            feedback = {}
        report_items.append({
            "username": row["username"],
            "created_at": row["created_at"],
            "summary": feedback.get("summary", ""),
        })

    return render_template(
        "trainer_dashboard.html",
        username=session["username"],
        total_students=len(students),
        total_sessions=total_sessions,
        total_reports=total_reports,
        students=students,
        recent_reports=report_items,
    )


@app.route("/trainer/student/<int:student_id>")
@login_required("trainer")
def trainer_student_detail(student_id):
    with get_db() as db:
        student = db.execute(
            "SELECT * FROM users WHERE id = ? AND role = 'student'",
            (student_id,),
        ).fetchone()
        if not student:
            return "Student not found.", 404

        sessions = db.execute(
            "SELECT * FROM practice_sessions WHERE user_id = ? ORDER BY id DESC",
            (student_id,),
        ).fetchall()
        report_rows = db.execute(
            """
            SELECT f.*, p.started_at
            FROM feedback_reports f
            LEFT JOIN practice_sessions p ON p.id = f.session_id
            WHERE f.user_id = ?
            ORDER BY f.id DESC
            """,
            (student_id,),
        ).fetchall()

    reports = []
    for row in report_rows:
        try:
            feedback = json.loads(row["feedback"])
        except (TypeError, json.JSONDecodeError):
            feedback = {}
        reports.append({
            "id": row["id"],
            "started_at": row["started_at"],
            "created_at": row["created_at"],
            "summary": feedback.get("summary", ""),
            "strengths": json.dumps(feedback.get("strengths", [])),
            "improvements": json.dumps(feedback.get("improvements", [])),
            "consent_and_dignity": feedback.get("consent_and_dignity", ""),
            "pressure_detected": feedback.get("pressure_detected", False),
            "recovery": feedback.get("recovery", ""),
            "next_step": feedback.get("next_step", ""),
        })

    return render_template(
        "trainer_student_detail.html",
        student=student,
        sessions=sessions,
        reports=reports,
    )


def parse_gemini_json(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
    return json.loads(text)


@app.route("/api/chat", methods=["POST"])
@login_required("student")
def chat():
    data = request.get_json(silent=True)
    history = data.get("history") if isinstance(data, dict) else None

    if not isinstance(history, list) or not history:
        return jsonify({"error": "No conversation was provided."}), 400

    last = history[-1]
    if not isinstance(last, dict) or last.get("sender") != "student":
        return jsonify({"error": "Last message must be from the student."}), 400

    text = last.get("text")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "Message is empty."}), 400
    if len(text) > 1000:
        return jsonify({"error": "Message is too long."}), 400

    if client is None:
        return jsonify({"error": "Gemini is not configured. Please set GEMINI_API_KEY."}), 503

    try:
        practice_id = get_or_create_practice_session()
        response = client.models.generate_content(
            model=MODEL,
            contents=build_transcript(history),
            config={
                "system_instruction": MARGARET_INSTRUCTIONS + SCOPE_RULES,
                "response_mime_type": "application/json",
            },
        )
        result = parse_gemini_json(response.text)

        if result.get("distress") is True:
            return jsonify({"distress": True})

        reply = str(result.get("reply", "")).strip()
        if not reply:
            raise ValueError("Empty reply")
        reply, within_scope = safe_margaret_reply(reply)

        return jsonify({
            "reply": reply,
            "ready": within_scope and result.get("ready") is True,
            "session_id": practice_id,
        })
    except Exception as error:
        app.logger.error("Gemini chat error: %s", error)
        return jsonify({"error": "Margaret couldn't respond. Please try again."}), 502


@app.route("/api/feedback", methods=["POST"])
@login_required("student")
def feedback():
    data = request.get_json(silent=True)
    history = data.get("history") if isinstance(data, dict) else None
    distress_pause = data.get("distress_pause") is True

    if not isinstance(history, list) or len(history) < 1:
        return jsonify({"error": "No conversation was provided."}), 400
    if len(history) > 200:
        return jsonify({"error": "Conversation is too long."}), 400

    practice_id = get_or_create_practice_session()
    if not practice_id:
        return jsonify({"error": "Could not create a practice session."}), 400

    if distress_pause:
        with get_db() as db:
            db.execute(
                """
                UPDATE practice_sessions
                SET ended_at = CURRENT_TIMESTAMP, status = 'paused'
                WHERE id = ? AND user_id = ?
                """,
                (practice_id, session["user_id"]),
            )
        return jsonify({"feedback": None})

    if client is None:
        return jsonify({"error": "Gemini is not configured. Please set GEMINI_API_KEY."}), 503

    feedback_prompt = """
Evaluate the student's communication in this fictional shower-preparation conversation.
Return only valid JSON with this exact shape:
{
  "summary": "short summary",
  "strengths": ["strength"],
  "improvements": ["area"],
  "consent_and_dignity": "assessment",
  "pressure_detected": false,
  "recovery": "assessment",
  "next_step": "recommendation"
}
Use person-centred care, consent, dignity, privacy and refusal-respecting communication.
The goal is not to persuade Margaret. Respecting her refusal is a successful
outcome. Assess shower preparation only; do not suggest other care tasks.
"""

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=build_transcript(history),
            config={
                "system_instruction": MARGARET_INSTRUCTIONS + feedback_prompt,
                "response_mime_type": "application/json",
            },
        )
        report = parse_gemini_json(response.text)

        required = (
            "summary",
            "strengths",
            "improvements",
            "consent_and_dignity",
            "pressure_detected",
            "recovery",
            "next_step",
        )
        if not isinstance(report, dict) or not all(key in report for key in required):
            raise ValueError("Incomplete feedback response")

        with get_db() as db:
            db.execute(
                """
                UPDATE practice_sessions
                SET ended_at = CURRENT_TIMESTAMP, status = 'completed'
                WHERE id = ? AND user_id = ?
                """,
                (practice_id, session["user_id"]),
            )
            db.execute(
                """
                INSERT INTO feedback_reports
                    (session_id, user_id, feedback)
                VALUES (?, ?, ?)
                """,
                (practice_id, session["user_id"], json.dumps(report)),
            )

        return jsonify({"feedback": report})
    except Exception as error:
        app.logger.error("Gemini feedback error: %s", error)
        return jsonify({"error": "Feedback couldn't be generated. Please try again."}), 502


init_db()


if __name__ == "__main__":
    app.run(debug=False)
