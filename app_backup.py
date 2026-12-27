"""Put this next to app.py and run:  python update_app.py
It saves a backup (app_backup.py), then updates app.py."""

NEW = r'''# SIMULATOR PAGE
# =====================================================

@app.route("/simulator")
@login_required("student")
def simulator():
    content = """
    <div class="account">
        <span>Student: {{ username }}</span>
        <a href="/student/dashboard">Dashboard</a>
        <a href="/logout">Log out</a>
    </div>
    <section class="resident">
        <div class="avatar">M</div>
        <div>
            <h2>Margaret</h2>
            <p>82 years old, fictional resident</p>
            <span id="status">Ready to begin</span>
        </div>
    </section>
    <section class="card">
        <h3>Your task: shower preparation only</h3>
        <p>Prepare the water, towel and clean clothes. Check Margaret's
        comfort, preferences, privacy and consent. Respect a refusal.</p>
    </section>
    <section class="conversation"><div id="chat"></div></section>
    <input id="message" placeholder="Speak or type, then press Send" disabled>
    <div class="controls">
        <button id="send" disabled>Send</button>
        <button id="start">Start Conversation</button>
        <button id="mic" disabled>Pause Voice</button>
        <button id="end" disabled>End &amp; Get Feedback</button>
    </div>
    <p id="notice" style="margin-top:12px;font-size:13px"></p>
    """

    scripts = """
    <script>
    const byId = id => document.getElementById(id);
    const chat = byId("chat"), input = byId("message"),
          sendButton = byId("send"), startButton = byId("start"),
          micButton = byId("mic"), endButton = byId("end"),
          statusBox = byId("status"), notice = byId("notice");

    let history = [];
    let started = false, sending = false, speaking = false;
    let voiceEnabled = true, finalTranscript = "", current = null;

    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = SR ? new SR() : null;

    if (recognition) {
        recognition.lang = "en-IN";
        recognition.continuous = true;
        recognition.interimResults = true;

        recognition.onresult = event => {
            if (speaking || sending || !started) return;
            let interim = "";
            for (let i = event.resultIndex; i < event.results.length; i++) {
                const words = event.results[i][0].transcript;
                if (event.results[i].isFinal) finalTranscript += words + " ";
                else interim += words;
            }
            input.value = finalTranscript + interim;
        };
        recognition.onerror = event => {
            if (event.error === "aborted") return;
            if (event.error === "not-allowed") voiceEnabled = false;
            notice.textContent = "Microphone issue: " + event.error;
        };
        recognition.onend = () => setTimeout(startMic, 500);
    } else {
        notice.textContent = "Voice input needs Chrome. You can still type.";
    }

    function startMic() {
        if (!recognition || !started || !voiceEnabled || sending || speaking) return;
        try { recognition.start(); } catch (e) {}
    }

    function stopMic() {
        if (recognition) recognition.abort();
    }

    function speak(text) {
        if (!("speechSynthesis" in window)) { startMic(); return; }
        window.speechSynthesis.cancel();
        speaking = true;
        stopMic();
        const u = new SpeechSynthesisUtterance(text);
        u.lang = "en-IN";
        u.rate = 0.9;
        current = u;
        u.onend = u.onerror = () => {
            if (current !== u) return;
            speaking = false;
            finalTranscript = input.value ? input.value + " " : "";
            startMic();
        };
        window.speechSynthesis.speak(u);
    }

    function updateControls() {
        input.disabled = sendButton.disabled = endButton.disabled = !started || sending;
        micButton.disabled = !started || sending || !recognition;
        startButton.disabled = started || sending;
    }

    function addMessage(text, sender) {
        const div = document.createElement("div");
        div.className = "message " + sender;
        div.textContent = text;
        chat.appendChild(div);
        chat.parentElement.scrollTop = chat.parentElement.scrollHeight;
        history.push({sender, text});
        return div;
    }

    function detectDistress(message) {
        const text = message.toLowerCase().replace(/’/g, "'");
        return [/panicking/, /panic attack/, /i can't cope/, /i cannot cope/,
                /i can't continue/, /i cannot continue/, /i feel unsafe/,
                /i don't feel safe/, /break down/, /need my trainer/,
                /need my supervisor/].some(p => p.test(text));
    }

    async function postJSON(url, body) {
        const response = await fetch(url, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(body)
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Request failed.");
        return data;
    }

    function addBlock(section, tag, text) {
        const el = document.createElement(tag);
        el.textContent = text;
        section.appendChild(el);
    }

    function showFeedback(report) {
        const section = document.createElement("section");
        section.className = "report";
        if (!report) {
            addBlock(section, "h2", "Session Paused");
            addBlock(section, "p", "Please speak with your trainer before continuing. No performance feedback was generated.");
        } else {
            const list = items => (items || []).join("; ") || "None recorded";
            addBlock(section, "h2", "Communication Feedback");
            addBlock(section, "p", "Summary: " + report.summary);
            addBlock(section, "p", "Strengths: " + list(report.strengths));
            addBlock(section, "p", "Areas to improve: " + list(report.improvements));
            addBlock(section, "p", "Consent and dignity: " + report.consent_and_dignity);
            addBlock(section, "p", "Pressure detected: " + (report.pressure_detected ? "Yes" : "No"));
            addBlock(section, "p", "Recovery: " + report.recovery);
            addBlock(section, "p", "Next step: " + report.next_step);
        }
        chat.appendChild(section);
        chat.parentElement.scrollTop = chat.parentElement.scrollHeight;
    }

    // Ends the chat and fetches feedback. A failure allows retry with End.
    async function finish(distress) {
        started = false;
        sending = true;
        stopMic();
        updateControls();
        statusBox.textContent = distress ? "Please speak with your trainer" : "Generating feedback...";
        try {
            const data = await postJSON("/api/feedback", {history, distress_pause: distress});
            showFeedback(distress ? null : data.feedback);
            if (!distress) statusBox.textContent = "Session completed";
        } catch (error) {
            notice.textContent = error.message;
            if (distress) {
                showFeedback(null);
            } else {
                started = true;
                voiceEnabled = false;
                micButton.textContent = "Resume Voice";
                statusBox.textContent = "Feedback failed. Press End to retry.";
            }
        }
        sending = false;
        updateControls();
    }

    async function pauseForDistress() {
        const msg = "Let's pause the simulation here. Please speak with your trainer or supervisor. You deserve support too.";
        addMessage(msg, "margaret");
        speak(msg);
        await finish(true);
    }

    async function sendMessage() {
        const text = input.value.trim();
        if (!text || !started || sending) return;
        sending = true;
        stopMic();
        updateControls();
        finalTranscript = "";
        input.value = "";
        const bubble = addMessage(text, "student");

        if (detectDistress(text)) { await pauseForDistress(); return; }

        statusBox.textContent = "Margaret is thinking...";
        try {
            const data = await postJSON("/api/chat", {history});
            if (data.distress) { await pauseForDistress(); return; }
            addMessage(data.reply, "margaret");
            statusBox.textContent = "Conversation in progress";
            speak(data.reply);
            if (data.ready) { await finish(false); return; }
        } catch (error) {
            history.pop();
            bubble.remove();
            input.value = text;
            notice.textContent = error.message;
            statusBox.textContent = "Please press Send again";
        }
        sending = false;
        updateControls();
        startMic();
    }

    startButton.addEventListener("click", () => {
        history = [];
        chat.innerHTML = "";
        input.value = notice.textContent = finalTranscript = "";
        started = voiceEnabled = true;
        sending = false;
        micButton.textContent = "Pause Voice";
        updateControls();
        const greeting = "Hello dear. I'm Margaret. What brings you to see me today?";
        addMessage(greeting, "margaret");
        statusBox.textContent = "Conversation in progress";
        speak(greeting);
    });

    sendButton.addEventListener("click", sendMessage);
    input.addEventListener("keydown", event => {
        if (event.key === "Enter") { event.preventDefault(); sendMessage(); }
    });
    micButton.addEventListener("click", () => {
        voiceEnabled = !voiceEnabled;
        micButton.textContent = voiceEnabled ? "Pause Voice" : "Resume Voice";
        if (voiceEnabled) startMic(); else stopMic();
    });
    endButton.addEventListener("click", () => {
        if (!started || sending) return;
        if (!history.some(m => m.sender === "student")) {
            notice.textContent = "Talk to Margaret first.";
            return;
        }
        window.speechSynthesis.cancel();
        speaking = false;
        finish(false);
    });
    </script>
    """

    return page(
        "Margaret Simulator",
        render_template_string(content, username=session["username"]),
        scripts
    )


# =====================================================
# GEMINI CHAT API
# =====================================================

SCOPE_RULES = """
If the student is rushed or forceful, become guarded and reluctant.
If patient and respectful, slowly become more open.

SCOPE (overrides anything above):
- You expect help ONLY with shower preparation: water, towel, clean clothes.
- Never ask for help with undressing, washing, entering the shower or any
  other physical assistance.
- Set "ready" true only when the conversation shows the student has prepared
  water, towel and clean clothes, asked about your comfort and preferences,
  addressed privacy, asked your consent, and you have given it.
- When ready, say you are ready and will manage by yourself, and thank them.
- If you refuse, "ready" is false. Pressure never earns readiness.

Set "distress" true only if the STUDENT shows real personal distress.
Asking Margaret about her feelings is not distress.

Return only JSON:
{"distress": false, "ready": false, "reply": "Margaret's words"}
"""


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

    try:
        practice_id = get_or_create_practice_session()
        response = client.models.generate_content(
            model=MODEL,
            contents=build_transcript(history),
            config={
                "system_instruction": MARGARET_INSTRUCTIONS + SCOPE_RULES,
                "response_mime_type": "application/json"
            }
        )
        result = json.loads(response.text)

        if result.get("distress") is True:
            return jsonify({"distress": True})

        reply = str(result.get("reply", "")).strip()
        if not reply:
            raise ValueError("Empty reply")

        return jsonify({
            "reply": reply,
            "ready": result.get("ready") is True,
            "session_id": practice_id
        })

    except Exception as error:
        print("Gemini Chat Error:", error)
        return jsonify({"error": "Margaret couldn't respond. Please try again."}), 502


# =====================================================
'''

with open("app.py", encoding="utf-8") as f:
    code = f.read()

start = code.find("# SIMULATOR PAGE")
end = code.find("# FEEDBACK API")
if start == -1 or end == -1 or end < start:
    raise SystemExit("Section headings not found. app.py was NOT changed.")

with open("app_backup.py", "x", encoding="utf-8") as f:
    f.write(code)

code = code[:start] + NEW + code[end:]

rule = ("The task is shower preparation only. Do not criticise the student for not\n"
        "helping with undressing or washing. Accepting a refusal is a success.\n\n")
if rule not in code:
    code = code.replace("Return ONLY valid JSON:", rule + "Return ONLY valid JSON:", 1)
code = code.replace("app.run(debug=True)", "app.run(debug=False)")

compile(code, "app.py", "exec")

with open("app.py", "w", encoding="utf-8") as f:
    f.write(code)

print("app.py updated. Backup saved as app_backup.py")