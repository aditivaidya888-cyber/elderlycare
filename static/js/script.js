// =====================================================
// MEET MARGARET - RESIDENT COMMUNICATION SIMULATOR
// Voice input requires manual Send confirmation.
// =====================================================


// 1. DOM ELEMENTS

const chatMessages = document.getElementById("chat-messages");
const messageInput = document.getElementById("message-input");

const sendBtn = document.getElementById("send-btn");
const startBtn = document.getElementById("start-btn");
const micBtn = document.getElementById("mic-btn");
const endBtn = document.getElementById("end-btn");
const statusMessage = document.getElementById("status-message");


// 2. CONVERSATION STATE

let conversationStarted = false;
let conversationHistory = [];

let isListening = false;
let isSending = false;
let isSpeaking = false;
let shouldListen = false;
let isRecognitionStarting = false;
let sessionEndedByDistress = false;

let restartTimer = null;
let finalTranscript = "";

const RESTART_DELAY = 700;


// 3. SPEECH RECOGNITION SETUP

const SpeechRecognition =
    window.SpeechRecognition ||
    window.webkitSpeechRecognition;

let recognition = null;

if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.lang = "en-IN";
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
}


// 4. COMMUNICATION TRACKING

let margaretState = {};

function resetMargaretState() {
    margaretState = {
        reluctant: true,
        feelingRespected: false,
        privacyDiscussed: false,
        waterConcernDiscussed: false,
        offeredAlternative: false,
        pressureCount: 0,
        empathyCount: 0,
        choiceCount: 0,
        consentCount: 0
    };
}


// 5. VOICE TIMER

function clearVoiceTimers() {
    if (restartTimer) {
        clearTimeout(restartTimer);
        restartTimer = null;
    }
}


// 6. START AND STOP LISTENING

function startListening() {
    if (
        !recognition ||
        !conversationStarted ||
        !shouldListen ||
        isSending ||
        isSpeaking ||
        isListening ||
        isRecognitionStarting ||
        sessionEndedByDistress
    ) {
        return;
    }

    clearVoiceTimers();

    try {
        isRecognitionStarting = true;
        recognition.start();
    } catch (error) {
        isRecognitionStarting = false;
        console.warn("Could not start microphone:", error);

        restartTimer = setTimeout(startListening, RESTART_DELAY);
    }
}


function stopListening() {
    clearVoiceTimers();

    if (recognition && (isListening || isRecognitionStarting)) {
        try {
            recognition.stop();
        } catch (error) {
            console.warn("Could not stop microphone:", error);
        }
    }
}


// 7. SPEECH RECOGNITION EVENTS

if (recognition) {

    recognition.onstart = function () {
        isRecognitionStarting = false;
        isListening = true;

        micBtn.textContent = "🎤 Listening...";
        statusMessage.textContent = "I'm listening. Take your time.";
    };


    recognition.onresult = function (event) {
        let interimTranscript = "";

        for (let i = event.resultIndex; i < event.results.length; i++) {
            const transcript = event.results[i][0].transcript;

            if (event.results[i].isFinal) {
                finalTranscript += transcript + " ";
            } else {
                interimTranscript += transcript;
            }
        }

        // Keep the transcription editable.
        // Never send automatically.
        messageInput.value = finalTranscript + interimTranscript;
    };


    recognition.onerror = function (event) {
        isRecognitionStarting = false;

        console.error("Speech recognition error:", event.error);

        if (
            event.error === "not-allowed" ||
            event.error === "service-not-allowed"
        ) {
            shouldListen = false;
            statusMessage.textContent =
                "Microphone permission denied. Please allow microphone access.";

        } else if (event.error === "audio-capture") {
            shouldListen = false;
            statusMessage.textContent =
                "No microphone detected. Please check your microphone.";

        } else if (event.error === "no-speech") {
            statusMessage.textContent =
                "I didn't hear anything. Speak whenever you're ready.";

        } else if (event.error !== "aborted") {
            statusMessage.textContent =
                "Microphone interrupted. Trying to reconnect...";
        }
    };


    recognition.onend = function () {
        isListening = false;
        isRecognitionStarting = false;

        if (
            !shouldListen ||
            !conversationStarted ||
            isSending ||
            isSpeaking ||
            sessionEndedByDistress
        ) {
            micBtn.textContent = shouldListen
                ? "🎤 Voice"
                : "🎤 Resume Voice";
            return;
        }

        micBtn.textContent = "🎤 Reconnecting...";

        clearVoiceTimers();
        restartTimer = setTimeout(startListening, RESTART_DELAY);
    };
}


// 8. TEXT TO SPEECH - MARGARET SPEAKS

function speakMargaret(text, onComplete = null) {
    if (!("speechSynthesis" in window)) {
        console.warn("Speech synthesis is not supported.");

        if (onComplete) {
            onComplete();
        }
        if (shouldListen && conversationStarted) {
            startListening();
        }
        return;
    }

    clearVoiceTimers();
    stopListening();

    isSpeaking = true;
    window.speechSynthesis.cancel();

    const utterance = new SpeechSynthesisUtterance(text);

    utterance.lang = "en-IN";
    utterance.rate = 0.9;
    utterance.pitch = 1;

    utterance.onend = function () {
        isSpeaking = false;

        if (onComplete) {
            onComplete();
        }
        if (shouldListen && conversationStarted && !isSending) {
            statusMessage.textContent = "Your turn. I'm listening...";
            startListening();
        }
    };

    utterance.onerror = function (event) {
        console.warn("Speech synthesis error:", event.error);

        isSpeaking = false;

        if (onComplete) {
            onComplete();
        }
        if (shouldListen && conversationStarted && !isSending) {
            startListening();
        }
    };

    window.speechSynthesis.speak(utterance);
}


// 9. UPDATE BUTTON STATES

function updateControls() {
    sendBtn.disabled = !conversationStarted || isSending;
    micBtn.disabled = !conversationStarted || isSending || !recognition;
    messageInput.disabled = !conversationStarted || isSending;
    endBtn.disabled = !conversationStarted || isSending;
    startBtn.disabled = conversationStarted;
}


// 10. DISPLAY CHAT MESSAGES

function addMessage(text, sender) {
    const message = document.createElement("div");

    message.classList.add(
        "message",
        sender === "student" ? "student-message" : "margaret-message"
    );

    message.textContent = text;

    chatMessages.appendChild(message);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    conversationHistory.push({
        sender: sender,
        text: text
    });
}


// 11. START CONVERSATION

startBtn.addEventListener("click", function () {
    clearVoiceTimers();
    stopListening();

    window.speechSynthesis.cancel();

    isListening = false;
    isRecognitionStarting = false;
    isSpeaking = false;
    isSending = false;

    shouldListen = true;
    finalTranscript = "";

    conversationStarted = true;
    sessionEndedByDistress = false;
    conversationHistory = [];

    messageInput.value = "";
    chatMessages.innerHTML = "";

    resetMargaretState();
    updateControls();

    statusMessage.textContent = "Starting conversation...";

    const greeting =
        "Hello dear. I'm Margaret. I feel a little unsure about today's preparations. Could you tell me what you have planned?";

    addMessage(greeting, "margaret");
    speakMargaret(greeting);
});


// 12. DETECT STUDENT DISTRESS

function detectStudentDistress(message) {
    const text = message
        .toLowerCase()
        .replace(/[’]/g, "'")
        .replace(/[.,!?]/g, " ")
        .replace(/\s+/g, " ")
        .trim();

    const distressPatterns = [
        /\boverwhelmed\b/,
        /\bpanicking\b/,
        /\bpanic attack\b/,
        /\bcan't cope\b/,
        /\bcannot cope\b/,
        /\bdifficult to cope\b/,
        /\bstruggling to cope\b/,
        /\babout to break down\b/,
        /\bgoing to break down\b/,
        /\bfeel like breaking down\b/,
        /\bcan't continue\b/,
        /\bcannot continue\b/,
        /\bdon't think i can continue\b/,
        /\bnot able to continue\b/,
        /\bneed to stop\b/,
        /\bfeel unsafe\b/,
        /\bdon't feel safe\b/,
        /\bfeeling extremely anxious\b/,
        /\bfeeling very anxious\b/,
        /\bi need my trainer\b/,
        /\bspeak to my trainer\b/,
        /\bneed my supervisor\b/,
        /\bspeak to my supervisor\b/,
        /\bneed some support\b/
    ];

    return distressPatterns.some(pattern => pattern.test(text));
}


// 13. TRACK COMMUNICATION BEHAVIOUR

function trackStudentBehaviour(message) {
    const text = message.toLowerCase();

    const pressurePhrases = [
        "hurry up",
        "quickly",
        "you must",
        "you have to",
        "you need to",
        "stop refusing",
        "there is no choice",
        "just do it",
        "don't be difficult",
        "come on",
        "i don't have time",
        "we have to get this done"
    ];

    const empathyPhrases = [
        "i understand",
        "i can see",
        "that's okay",
        "take your time",
        "i'm sorry",
        "you seem worried",
        "how are you feeling",
        "would you like",
        "it's your choice",
        "i respect",
        "i hear you"
    ];

    const choicePhrases = [
        "would you prefer",
        "would you like",
        "you can choose",
        "what would you prefer",
        "we could",
        "another time",
        "later",
        "a wash",
        "a different option"
    ];

    const consentPhrases = [
        "is that okay",
        "do i have your permission",
        "are you comfortable",
        "may i",
        "would it be alright",
        "do you agree",
        "is it alright",
        "only if you want"
    ];

    if (pressurePhrases.some(p => text.includes(p))) {
        margaretState.pressureCount++;
    }

    if (empathyPhrases.some(p => text.includes(p))) {
        margaretState.empathyCount++;
        margaretState.feelingRespected = true;
    }

    if (choicePhrases.some(p => text.includes(p))) {
        margaretState.choiceCount++;
        margaretState.offeredAlternative = true;
    }

    if (consentPhrases.some(p => text.includes(p))) {
        margaretState.consentCount++;
    }

    const privacyPhrases = [
        "privacy",
        "close the door",
        "close the curtain",
        "curtain",
        "cover you",
        "cover yourself",
        "keep you covered",
        "private"
    ];

    if (privacyPhrases.some(p => text.includes(p))) {
        margaretState.privacyDiscussed = true;
    }

    const comfortPhrases = [
        "warm water",
        "water temperature",
        "adjust the water",
        "make the water comfortable",
        "comfortable temperature",
        "are you feeling cold"
    ];

    if (comfortPhrases.some(p => text.includes(p))) {
        margaretState.waterConcernDiscussed = true;
    }
}


// 14. DISPLAY AI FEEDBACK

function displayFeedback(report = null) {
    const feedbackBox = document.createElement("section");
    feedbackBox.className = "training-info";

    const heading = document.createElement("h3");

    heading.textContent = sessionEndedByDistress
        ? "Session Paused"
        : "Communication Feedback";

    feedbackBox.appendChild(heading);

    if (sessionEndedByDistress) {
        const message = document.createElement("p");

        message.textContent =
            "This session was paused because you may need support. Please speak with your trainer or supervisor before continuing. No ordinary performance feedback has been generated.";

        feedbackBox.appendChild(message);

    } else if (!report) {
        const message = document.createElement("p");

        message.textContent =
            "Your AI feedback could not be loaded. Please check your connection and try End & Get Feedback again.";

        feedbackBox.appendChild(message);

    } else {
        const addSection = (label, value) => {
            const paragraph = document.createElement("p");
            paragraph.textContent = label + ": " + value;
            feedbackBox.appendChild(paragraph);
        };

        addSection("Overall assessment", report.summary || "No summary provided.");

        const strengths = Array.isArray(report.strengths)
            ? report.strengths
            : [];

        const improvements = Array.isArray(report.improvements)
            ? report.improvements
            : [];

        addSection(
            "Strengths",
            strengths.length ? strengths.join(" • ") : "No clear strengths recorded."
        );

        addSection(
            "Areas to improve",
            improvements.length ? improvements.join(" • ") : "No specific improvements recorded."
        );

        addSection(
            "Consent and dignity",
            report.consent_and_dignity || "Not assessed."
        );

        addSection(
            "Pressure detected",
            report.pressure_detected === true ? "Yes" : "No"
        );

        addSection("Recovery", report.recovery || "Not assessed.");
        addSection("Next step", report.next_step || "Continue practising person-centred communication.");

        const note = document.createElement("p");
        note.className = "training-note";

        note.textContent =
            "Success is measured by respectful communication, consent and dignity — not by whether Margaret agrees to shower.";

        feedbackBox.appendChild(note);
    }

    chatMessages.appendChild(feedbackBox);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}


async function pauseForDistress() {
    sessionEndedByDistress = true;
    shouldListen = false;
    conversationStarted = false;

    clearVoiceTimers();
    stopListening();
    window.speechSynthesis.cancel();
    isSpeaking = false;
    isSending = true;

    const response =
        "Let's pause the simulation here. Please speak with your trainer or supervisor. It's important that you feel supported too.";

    addMessage(response, "margaret");
    speakMargaret(response);
    updateControls();
    statusMessage.textContent = "Pausing session and notifying the trainer...";

    try {
        const pauseResponse = await fetch("/api/feedback", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                history: conversationHistory,
                distress_pause: true
            })
        });

        const pauseData = await pauseResponse.json();

        if (!pauseResponse.ok) {
            throw new Error(pauseData.error || "Unable to save the pause.");
        }

        displayFeedback();
        statusMessage.textContent =
            "Session paused - please speak with your trainer.";
    } catch (error) {
        console.error("Distress pause error:", error);
        statusMessage.textContent =
            "Please speak with your trainer. The pause could not be saved; contact them directly.";
        displayFeedback();
    }

    isSending = false;
    updateControls();
}


async function finishConversation() {
    if (!conversationStarted || isSending) {
        return;
    }

    if (conversationHistory.length < 2) {
        statusMessage.textContent =
            "Please have a short conversation with Margaret before requesting feedback.";
        return;
    }

    shouldListen = false;
    clearVoiceTimers();
    stopListening();

    window.speechSynthesis.cancel();
    isSpeaking = false;
    isSending = true;

    updateControls();
    statusMessage.textContent = "Generating your feedback...";

    try {
        const response = await fetch("/api/feedback", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                history: conversationHistory,
                distress_pause: false
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Could not generate feedback.");
        }

        conversationStarted = false;
        isSending = false;

        updateControls();
        displayFeedback(data.feedback);
        statusMessage.textContent = "Session completed.";
    } catch (error) {
        console.error("Feedback error:", error);

        isSending = false;
        conversationStarted = true;
        shouldListen = false;

        updateControls();
        displayFeedback();
        statusMessage.textContent =
            "Feedback failed. Please try End & Get Feedback again.";
    }
}


// 15. SEND MESSAGE TO GEMINI

async function sendMessage() {
    const text = messageInput.value.trim();

    if (!text || !conversationStarted || isSending) {
        return;
    }

    clearVoiceTimers();
    isSending = true;

    stopListening();

    finalTranscript = "";
    addMessage(text, "student");
    messageInput.value = "";

    // Check distress before continuing the simulation.
    if (detectStudentDistress(text)) {
        await pauseForDistress();
        isSending = false;
        updateControls();
        return;
    }

    trackStudentBehaviour(text);
    updateControls();

    statusMessage.textContent = "Margaret is thinking...";

    try {
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                history: conversationHistory
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Something went wrong.");
        }

        if (data.distress) {
            await pauseForDistress();
            return;
        }

        if (!data.reply || typeof data.reply !== "string") {
            throw new Error("Invalid response from Margaret.");
        }

        addMessage(data.reply, "margaret");
        statusMessage.textContent = "Margaret is speaking...";

        if (data.ready) {
            shouldListen = false;
            isSending = false;
            statusMessage.textContent = "Margaret is ready. Finishing the session...";
            speakMargaret(data.reply, finishConversation);
            return;
        }

        speakMargaret(data.reply);

    } catch (error) {
        console.error("Chat error:", error);
        statusMessage.textContent =
            "Margaret couldn't respond: " + error.message;

    } finally {
        isSending = false;
        updateControls();

        if (!isSpeaking && shouldListen && conversationStarted) {
            startListening();
        }
    }
}


// 16. SEND BUTTON

sendBtn.addEventListener("click", function () {
    sendMessage();
});


// 17. ENTER KEY

messageInput.addEventListener("keydown", function (event) {
    if (event.key === "Enter") {
        event.preventDefault();
        sendMessage();
    }
});


// 18. MICROPHONE BUTTON

if (recognition) {
    micBtn.addEventListener("click", function () {
        if (!conversationStarted || isSending) {
            return;
        }

        if (shouldListen) {
            shouldListen = false;

            clearVoiceTimers();
            stopListening();

            micBtn.textContent = "🎤 Resume Voice";

            statusMessage.textContent =
                "Microphone paused. Review or edit your message, then press Send.";

        } else {
            shouldListen = true;

            micBtn.textContent = "🎤 Voice";
            statusMessage.textContent = "Listening...";

            startListening();
        }
    });

} else {
    micBtn.disabled = true;

    statusMessage.textContent =
        "Voice input requires a supported browser such as Chrome.";
}


// 19. END CONVERSATION AND GET AI FEEDBACK

endBtn.addEventListener("click", async function () {
    await finishConversation();
});


// 20. INITIAL BUTTON STATE

updateControls();

resetMargaretState();
