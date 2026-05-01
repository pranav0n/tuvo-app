const state = {
  prompts: [],
  lastTranslation: null,
  dashboard: null,
};

const samples = {
  "cal_01": {
    spokenText: "Please bwing tree fresh spwing rolls to the twain station.",
    correctedText: "Please bring three fresh spring rolls to the train station.",
  },
  "cal_02": {
    spokenText: "The quick bwown fox jumps over the lazy dog.",
    correctedText: "The quick brown fox jumps over the lazy dog.",
  },
  "cal_03": {
    spokenText: "My foughts are clear even when my voice needs a second voice.",
    correctedText: "My thoughts are clear even when my voice needs a second voice.",
  },
};

const $ = (selector) => document.querySelector(selector);

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(body.error || "Tuvo request failed");
  }
  return body;
}

function toast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.add("show");
  setTimeout(() => element.classList.remove("show"), 2600);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderDashboard(dashboard) {
  state.dashboard = dashboard;
  $("#deviceId").textContent = dashboard.device.id;
  $("#deviceConnection").textContent = dashboard.device.connection;
  $("#deviceBattery").textContent = `${dashboard.device.battery}%`;
  $("#recordState").textContent = dashboard.device.recordButton;
  $("#playState").textContent = dashboard.device.playButton;
  $("#profileId").textContent = dashboard.speakerProfile.id;
  $("#sampleCount").textContent = dashboard.speakerProfile.calibrationSamples;
  $("#ruleCount").textContent = dashboard.speakerProfile.learnedRules;
  $("#feedbackCount").textContent = dashboard.feedbackCount;
  $("#activeState").textContent = dashboard.activeModelState.label;

  $("#modelStates").innerHTML = dashboard.modelStates
    .slice()
    .reverse()
    .map((model) => `
      <article class="timeline-item">
        <strong>${escapeHtml(model.label)}</strong>
        <span>${escapeHtml(model.createdAt)} · ${model.rules.length} rules</span>
        <small>${escapeHtml(model.source)}</small>
      </article>
    `)
    .join("");

  $("#recentTranslations").innerHTML = dashboard.translations.length
    ? dashboard.translations.map((item) => `
      <article class="translation-card">
        <span>${escapeHtml(item.health)} · score ${item.healthScore}</span>
        <p>${escapeHtml(item.correctedText)}</p>
      </article>
    `).join("")
    : "<p class='muted'>No translations yet. Record or type a phrase to begin.</p>";
}

function renderPrompts(prompts) {
  state.prompts = prompts;
  $("#promptList").innerHTML = prompts.map((prompt, index) => {
    const sample = samples[prompt.id] || { spokenText: prompt.text, correctedText: prompt.text };
    return `
      <article class="prompt-card" data-prompt="${escapeHtml(prompt.id)}">
        <div>
          <span class="eyebrow">Sentence ${index + 1}</span>
          <h3>${escapeHtml(prompt.text)}</h3>
          <p>${prompt.targetPatterns.map(escapeHtml).join(" · ")}</p>
        </div>
        <label>
          Spoken back
          <textarea data-field="spokenText">${escapeHtml(sample.spokenText)}</textarea>
        </label>
        <label>
          Corrected translation
          <textarea data-field="correctedText">${escapeHtml(sample.correctedText)}</textarea>
        </label>
      </article>
    `;
  }).join("");
}

function collectAttempts() {
  return [...document.querySelectorAll(".prompt-card")].map((card) => ({
    sentenceId: card.dataset.prompt,
    spokenText: card.querySelector("[data-field='spokenText']").value,
    correctedText: card.querySelector("[data-field='correctedText']").value,
  }));
}

function renderTranslation(result) {
  state.lastTranslation = result;
  $("#translationEmpty").hidden = true;
  $("#translationResult").hidden = false;
  $("#receivedText").textContent = result.receivedText;
  $("#correctedText").textContent = result.correctedText;
  $("#healthScore").textContent = result.healthScore;
  $("#healthMode").textContent = result.health === "clear" ? "Clear speaker" : "Correction active";
  $("#translationExplanation").textContent = result.explanation;
  $("#feedbackText").value = result.correctedText;
  $("#appliedRules").innerHTML = result.appliedRules.length
    ? result.appliedRules.map((rule) => `<li>${escapeHtml(rule.phrase)} -> ${escapeHtml(rule.replacement)} (${rule.confidence})</li>`).join("")
    : "<li>No correction rules needed.</li>";
}

async function refresh() {
  const [status, promptResponse] = await Promise.all([
    api("/api/status"),
    api("/api/onboarding/prompts"),
  ]);
  renderDashboard(status);
  renderPrompts(promptResponse.prompts);
}

async function submitOnboarding(event) {
  event.preventDefault();
  const body = { attempts: collectAttempts() };
  const dashboard = await api("/api/onboarding/submit", {
    method: "POST",
    body: JSON.stringify(body),
  });
  renderDashboard(dashboard);
  toast("Personalized Gemma state created from onboarding.");
}

async function translateCurrentText() {
  const input = $("#liveInput");
  const text = input.value.trim();
  if (!text) {
    toast("Enter or record a phrase first.");
    return;
  }
  const response = await api("/api/translate", {
    method: "POST",
    body: JSON.stringify({ text }),
  });
  renderTranslation(response.translation);
  renderDashboard(response.status);
}

async function submitFeedback(accepted) {
  if (!state.lastTranslation) {
    toast("Run a translation before sending feedback.");
    return;
  }
  const response = await api("/api/feedback", {
    method: "POST",
    body: JSON.stringify({
      translationId: state.lastTranslation.id,
      accepted,
      correctedText: $("#feedbackText").value,
      note: $("#feedbackNote").value,
    }),
  });
  renderDashboard(response.status);
  toast(accepted ? "Feedback saved as accepted." : "Feedback saved and daily state refreshed.");
}

function simulateRecord() {
  const examples = [
    "I sink dis is the wight way to reach the twain station.",
    "Please bwing tree fresh spwing rolls to the meeting.",
    "What time should we meet after breakfast?",
  ];
  const input = $("#liveInput");
  input.value = examples[Math.floor(Math.random() * examples.length)];
  toast("Wearable record button captured a simulated audio chunk.");
}

function playCorrected() {
  const text = state.lastTranslation?.correctedText;
  if (!text) {
    toast("Nothing to play yet.");
    return;
  }
  if (!("speechSynthesis" in window)) {
    toast("Speech synthesis is not available in this browser.");
    return;
  }
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 0.95;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utterance);
}

function bindEvents() {
  $("#onboardingForm").addEventListener("submit", submitOnboarding);
  $("#translateButton").addEventListener("click", translateCurrentText);
  $("#recordButton").addEventListener("click", simulateRecord);
  $("#playButton").addEventListener("click", playCorrected);
  $("#acceptFeedback").addEventListener("click", () => submitFeedback(true));
  $("#correctFeedback").addEventListener("click", () => submitFeedback(false));
}

bindEvents();
refresh().catch((error) => toast(error.message));
