const form = document.querySelector("#chat-form");
const input = document.querySelector("#message");
const button = form.querySelector("button");
const messages = document.querySelector("#messages");
const statusMessage = document.querySelector("#status");
const history = [];
const actions = document.querySelector("#actions");
const main = document.querySelector("main");
const panelButtons = [...document.querySelectorAll("[data-panel]")];
const casePicker = document.querySelector("#case-picker");
let visitEnded = false;
let visitReady = false;
let patientName = "Pacjent";
const doctorGender = document.querySelector("#doctor-gender");
try {
  doctorGender.value =
    localStorage.getItem("doctor-gender") === "female" ? "female" : "male";
} catch {
  doctorGender.value = "male";
}
function doctorLabel() {
  return doctorGender.value === "female" ? "Lekarka" : "Lekarz";
}
function showDoctorRole() {
  document.querySelector("#doctor-role").textContent =
    doctorGender.value === "female"
      ? "Ty jesteś lekarką"
      : "Ty jesteś lekarzem";
}
showDoctorRole();
doctorGender.addEventListener("change", () => {
  showDoctorRole();
  try {
    localStorage.setItem("doctor-gender", doctorGender.value);
  } catch {}
});

panelButtons.forEach((opener) => {
  opener.addEventListener("click", () => {
    document.querySelectorAll(".tool-pane").forEach((pane) => {
      pane.hidden = pane.id !== opener.dataset.panel;
    });
    panelButtons.forEach((tab) =>
      tab.setAttribute("aria-pressed", tab === opener),
    );
  });
});

document.querySelectorAll("button[data-view]").forEach((tab) => {
  tab.addEventListener("click", () => {
    main.dataset.view = tab.dataset.view;
    document.querySelectorAll("button[data-view]").forEach((item) => {
      item.setAttribute("aria-pressed", item === tab);
    });
  });
});

let diagnosisSession;
let diagnosisClosed = false;
const diagnosisForm = document.querySelector("#diagnosis-form");

diagnosisForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const field = document.querySelector("#disease-answer");
  const submit = diagnosisForm.querySelector("button");
  const feedback = document.querySelector("#diagnosis-feedback");
  if (!visitReady || visitEnded || !field.value.trim() || submit.disabled)
    return;
  submit.disabled = true;
  try {
    const response = await fetch("/api/diagnosis" + caseQuery, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        disease: field.value,
        session_id: diagnosisSession,
      }),
    });
    const data = await response.json();
    if (!response.ok)
      throw new Error(data.detail || "Błąd zapisu rozpoznania.");
    diagnosisClosed = data.closed;
    field.readOnly = data.closed;
    document.querySelector("#diagnosis-score").value = data.score;
    document.querySelector("#diagnosis-score-value").textContent =
      data.score + "/100";
    document.querySelector("#diagnosis-attempts").textContent =
      "Pozostałe próby: " + data.remaining;
    feedback.textContent = data.feedback;
    if (data.reference)
      feedback.textContent +=
        " Rozpoznanie w karcie: " + data.reference + ". " + data.explanation;
  } catch (error) {
    feedback.textContent = error.message;
  } finally {
    submit.disabled = diagnosisClosed || visitEnded || !visitReady;
  }
});

const testForm = document.querySelector("#test-form");
const testName = document.querySelector("#test-name");
const orderedTests = new Set();
const testFeedback = document.querySelector("#test-feedback");

testForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const name = testName.value.trim();
  if (!visitReady || !name || testName.readOnly || visitEnded) return;
  const submit = testForm.querySelector("button");
  submit.disabled = true;
  testName.readOnly = true;
  try {
    const response = await fetch("/api/tests" + caseQuery, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    const data = await response.json();
    if (!response.ok)
      throw new Error(data.detail || "Nie udało się zlecić badania.");
    if (visitEnded) return;
    if (orderedTests.has(data.test)) {
      testFeedback.textContent =
        "Wynik tego badania jest już w panelu pacjenta.";
      return;
    }
    orderedTests.add(data.test);
    showLabs(data);
    addMessage("Symulacja", data.result);
    testFeedback.textContent = "";
    testForm.reset();
  } catch (error) {
    testFeedback.textContent = error.message;
  } finally {
    submit.disabled = visitEnded || !visitReady;
    testName.readOnly = visitEnded;
  }
});
const facts = new Map();
const legacyCaseIds = ["headache", "thirst", "checkup", "home-reading"];
const currentUrl = new URL(location.href);
const selectedCase = currentUrl.searchParams.get("case_id");
const caseNumber =
  Number(selectedCase) ||
  [2, 4, 1, 3][legacyCaseIds.indexOf(selectedCase)] ||
  1;
const difficulty = document.querySelector("#difficulty");
difficulty.value =
  currentUrl.searchParams.get("difficulty") === "hard" ? "hard" : "normal";
const caseQuery = "?case_id=" + caseNumber + "&difficulty=" + difficulty.value;
const personalityPicker = document.querySelector("#personality");
const personalities = [
  "balanced",
  "talkative",
  "reserved",
  "anxious",
  "skeptical",
];
const requestedPersonality = currentUrl.searchParams.get("personality");
personalityPicker.value = [...personalities, "random"].includes(
  requestedPersonality,
)
  ? requestedPersonality
  : "balanced";
let personality =
  personalityPicker.value === "random"
    ? personalities[Math.floor(Math.random() * personalities.length)]
    : personalityPicker.value;
let emotionMemory = {};

function newVisitURL(number) {
  const url = new URL(location.href);
  url.searchParams.set("case_id", number);
  url.searchParams.set("difficulty", difficulty.value);
  url.searchParams.set("personality", personalityPicker.value);
  return url.href;
}

personalityPicker.addEventListener("change", () => {
  personality =
    personalityPicker.value === "random"
      ? personalities[Math.floor(Math.random() * personalities.length)]
      : personalityPicker.value;
  window.history.replaceState(null, "", newVisitURL(caseNumber));
});

let trust = 50;
let factCount = 0;
let visitStage = "Wywiad w toku";

difficulty.addEventListener("change", () => {
  location.href = newVisitURL(caseNumber);
});

function showStats() {
  document.querySelector("#visit-stats").hidden = false;
  document.querySelector("#trust-meter").value = trust;
  document.querySelector("#trust-value").textContent = trust + "/100";
  document.querySelector("#interview-progress").textContent =
    "Zebrane informacje: " + facts.size + "/" + factCount;
  document.querySelector("#visit-stage").textContent = visitStage;
}

function showCaseLinks(cases) {
  casePicker.replaceChildren();
  for (const number of cases) {
    const option = document.createElement("option");
    option.value = number;
    option.textContent = "Przypadek " + number;
    casePicker.append(option);
  }
  casePicker.value = caseNumber;
  casePicker.disabled = false;
  const randomButton = document.querySelector("#random-case");
  const otherCases = cases.filter((number) => number !== caseNumber);
  randomButton.disabled = !otherCases.length;
  randomButton.addEventListener("click", () => {
    const choice = otherCases[Math.floor(Math.random() * otherCases.length)];
    location.href = newVisitURL(choice);
  });
}

casePicker.addEventListener("change", () => {
  location.href = newVisitURL(casePicker.value);
});

function showFacts(details) {
  for (const [key, fact] of Object.entries(details)) facts.set(key, fact);
  document.querySelector("#empty-facts").hidden = facts.size > 0;
  const list = document.querySelector("#facts");
  list.replaceChildren();
  for (const { label, value } of facts.values()) {
    const title = document.createElement("dt");
    const detail = document.createElement("dd");
    title.textContent = label;
    detail.textContent = value;
    list.append(title, detail);
  }
}

function showLabs({ labs, lab_note, normal_count, source, test, finding }) {
  if (!labs.length && !normal_count && !finding) return;

  document.querySelector("#lab-panel").hidden = false;
  const group = document.createElement("section");
  group.className = "lab-card";
  const title = document.createElement("h4");
  title.textContent = test;
  const summary = document.createElement("p");
  summary.className = "lab-summary";
  summary.textContent = finding
    ? source
    : (labs.length ? "Poza zakresem: " + labs.length : "Bez odchyleń") +
      " · W zakresie: " +
      normal_count +
      " · " +
      source;
  group.append(title, summary);
  if (finding) {
    const findingText = document.createElement("p");
    findingText.textContent = finding;
    group.append(findingText);
  }

  for (const lab of labs) {
    const row = document.createElement("p");
    row.className = "lab-row";
    const value = document.createElement("strong");
    value.textContent = lab.name + " · " + lab.value;
    const detail = document.createElement("span");
    detail.textContent = lab.status + " · Punkt odniesienia: " + lab.range;
    row.append(value, detail);
    group.append(row);
  }

  if (lab_note) {
    const note = document.createElement("p");
    note.className = "lab-summary";
    note.textContent = lab_note;
    group.append(note);
  }
  document.querySelector("#labs").append(group);
}

function addMessage(role, text) {
  const message = document.createElement("p");
  message.className =
    role === "Lekarz"
      ? "message doctor"
      : role === "Pacjent"
        ? "message"
        : "message system";
  const author = document.createElement("span");
  author.className = "message-author";
  author.textContent =
    (role === "Pacjent"
      ? patientName
      : role === "Lekarz"
        ? doctorLabel()
        : role) + ": ";
  message.append(author, document.createTextNode(text));
  if (role === "Pacjent") {
    const listen = document.createElement("button");
    listen.type = "button";
    listen.className = "listen";
    listen.textContent = "Odsłuchaj";
    listen.addEventListener("click", () => playPatient(text));
    message.append(" ", listen);
  }
  messages.append(message);
  messages.scrollTop +=
    message.getBoundingClientRect().top -
    messages.getBoundingClientRect().top -
    16;
  return message;
}

function showTyping() {
  const bubble = document.createElement("div");
  bubble.className = "message typing";
  bubble.setAttribute("role", "status");
  bubble.setAttribute("aria-label", patientName + " odpowiada");
  const label = document.createElement("span");
  label.textContent = patientName + " odpowiada";
  const dots = document.createElement("span");
  dots.className = "typing-dots";
  dots.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 3; i++) dots.append(document.createElement("span"));
  bubble.append(label, dots);
  messages.append(bubble);
  messages.scrollTop = messages.scrollHeight;
  return bubble;
}

function showActions(options) {
  if (!options.length) return;

  actions.hidden = false;

  for (const { id, label } of options) {
    if (actions.querySelector('[data-action="' + id + '"]')) continue;

    const choice = document.createElement("button");
    choice.type = "button";
    choice.dataset.action = id;
    choice.textContent = label;
    choice.addEventListener("click", async () => {
      if (!visitReady || visitEnded || button.disabled) return;
      choice.disabled = true;

      try {
        const response = await fetch(
          "/api/actions/" + encodeURIComponent(id) + caseQuery,
          { method: "POST" },
        );
        if (!response.ok) throw new Error();
        const data = await response.json();
        const { result, finished } = data;
        addMessage("Symulacja", result);
        showLabs(data);
        statusMessage.textContent = "";

        if (finished) {
          visitEnded = true;
          diagnosisForm.querySelector("button").disabled = true;
          document.querySelector("#disease-answer").readOnly = true;
          testForm.querySelector("button").disabled = true;
          testName.readOnly = true;
          visitStage = "Wizyta zakończona";
          showStats();
          actions.hidden = true;
          form.hidden = true;
          finishRecording();
          stopVoice();
        }
      } catch {
        choice.disabled = false;
        statusMessage.textContent =
          "Nie udało się wykonać czynności. Spróbuj ponownie.";
      }
    });
    actions.append(choice);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!visitReady || visitEnded || !text || button.disabled) return;

  button.disabled = true;
  doctorGender.disabled = true;
  personalityPicker.disabled = true;
  input.readOnly = true;
  statusMessage.textContent = "";
  button.textContent = "Czekaj…";
  document.querySelector("#mic").disabled = true;
  messages.setAttribute("aria-busy", "true");
  const doctorMessage = addMessage("Lekarz", text);
  const typingBubble = showTyping();

  try {
    const response = await fetch("/api/chat" + caseQuery, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        history: history.slice(-40),
        trust,
        doctor_gender: doctorGender.value,
        personality,
        emotion_memory: emotionMemory,
      }),
    });
    const data = await response.json();
    if (!response.ok)
      throw new Error(
        typeof data.detail === "string"
          ? data.detail
          : "Nie udało się wysłać wiadomości.",
      );
    const { reply } = data;
    emotionMemory = data.emotion_memory ?? emotionMemory;
    history.push(
      { role: "user", content: text },
      { role: "assistant", content: reply },
    );
    typingBubble.remove();
    addMessage("Pacjent", reply);
    showFacts(data.facts);
    if (!form.hidden) {
      trust = data.trust;
      document.querySelector("#trust-feedback").textContent =
        "Ocena wypowiedzi: " +
        data.communication_score +
        "% · Zmiana zaufania: " +
        (data.trust_change > 0 ? "+" : "") +
        data.trust_change;
      if (data.plan_ready)
        visitStage =
          doctorLabel() +
          " przedstawi" +
          (doctorGender.value === "female" ? "ła" : "ł") +
          " ocenę lub plan";
      showStats();
    }
    if (!form.hidden) showActions(data.actions);
    input.value = "";
    statusMessage.textContent = "";
    if (autoVoice.checked && !form.hidden) playPatient(reply);
  } catch (error) {
    doctorMessage.remove();
    statusMessage.textContent =
      error instanceof TypeError
        ? "Brak połączenia z serwerem."
        : error.message;
  } finally {
    typingBubble.remove();
    doctorGender.disabled = false;
    personalityPicker.disabled = history.length > 0 || visitEnded;
    button.disabled = !visitReady || visitEnded;
    button.textContent = "Wyślij";
    document.querySelector("#mic").disabled = !visitReady || visitEnded;
    messages.setAttribute("aria-busy", "false");
    input.readOnly = visitEnded;
    if (
      !visitEnded &&
      (main.dataset.view === "chat" ||
        matchMedia("(min-width: 1051px)").matches)
    )
      input.focus();
  }
});

if (location.protocol === "file:") {
  form.hidden = true;
  statusMessage.textContent =
    "Uruchom plik „scripts/windows/Uruchom czat.cmd” z folderu projektu i otwórz http://127.0.0.1:8000/.";
} else {
  button.disabled = true;
  if (legacyCaseIds.includes(selectedCase)) {
    currentUrl.searchParams.set("case_id", String(caseNumber));
    window.history.replaceState(null, "", currentUrl);
  }
  fetch("/api/cases")
    .then((response) => response.json())
    .then(({ cases }) => showCaseLinks(cases))
    .catch(() => {
      statusMessage.textContent = "Nie udało się wczytać listy przypadków.";
    });
  fetch("/api/case" + caseQuery + "&doctor_gender=" + doctorGender.value)
    .then((response) => {
      if (!response.ok) throw new Error();
      return response.json();
    })
    .then(
      ({ opening, profile, trust: initialTrust, fact_count, session_id }) => {
        patientName = profile.name || "Pacjent";
        diagnosisSession = session_id;
        trust = initialTrust;
        factCount = fact_count;
        showStats();
        document.querySelector("#profile-demographics").textContent =
          patientName + " · " + profile.sex + ", lat " + profile.age;
        document.querySelector("#profile-background").textContent =
          profile.background;
        const patientHistory = [
          ...(profile.history || []),
          ...(profile.context || []).map((detail) => ({
            when: "Kontekst wizyty",
            detail,
          })),
        ];
        if (patientHistory.length) {
          const entries = document.querySelector("#history-entries");
          for (const { when, detail } of patientHistory) {
            const entry = document.createElement("li");
            const title = document.createElement("strong");
            title.textContent = when;
            entry.append(title, document.createTextNode(detail));
            entries.append(entry);
          }
          document.querySelector("#patient-history").hidden = false;
        }
        addMessage("Pacjent", opening);
        document.querySelector("#case-summary").textContent = opening;
        panelButtons.forEach((opener) => {
          opener.disabled = false;
        });
        visitReady = true;
        input.disabled = false;
        document.querySelector("#mic").disabled = false;
      },
    )
    .catch(() => {
      statusMessage.textContent =
        "Nie udało się wczytać przypadku. Odśwież stronę.";
    })
    .finally(() => {
      button.disabled = !visitReady;
    });
}
