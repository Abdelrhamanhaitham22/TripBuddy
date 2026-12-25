"use strict";

const form = document.querySelector("#chat");
const question = document.querySelector("#question");
const guidePlaceholder = question.placeholder;
const ai = document.querySelector("#ai");
const tool = document.querySelector("#tool");
const example = document.querySelector("#example");
const thread = document.querySelector("#thread");
const notice = form.querySelector("[role=status]");
const labels = {
  ai: "TripBuddy AI",
  guide: "Cairo guide",
  unavailable: "AI unavailable · Cairo guide",
  limited: "AI limit reached · Try again in 15 minutes · Cairo guide",
};
let exchanges = [];

function translationTarget() {
  return tool?.selectedOptions[0].dataset.target || "";
}

function bubble(label, text, places = []) {
  const box = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = label;
  const line = document.createElement("p");
  line.dir = "auto";
  line.textContent = text;
  box.append(title, line);
  for (const place of places) {
    const link = document.createElement("a");
    link.href = place.url;
    link.textContent = place.name + " · " + place.area;
    box.append(link);
  }
  return box;
}

function checklist(box, text) {
  box.querySelector("p").remove();
  for (const task of text.split(/\r?\n/).map(line => line.trim()).filter(Boolean)) {
    const row = document.createElement("label");
    row.dir = "auto";
    const check = document.createElement("input");
    check.type = "checkbox";
    row.append(check, task);
    box.append(row);
  }
}

function addCopyButton(box, text) {
  const copy = document.createElement("button");
  copy.type = "button";
  copy.textContent = "Copy reply";
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text);
      notice.textContent = "Reply copied.";
    } catch (error) {
      if (!(error instanceof DOMException || error instanceof TypeError)) throw error;
      notice.textContent = "Select the reply text to copy it manually.";
    }
  });
  box.append(copy);
}

function replyLabel(mode, selected) {
  if (selected === "ask") return labels[mode];
  if (mode === "ai") return labels.ai + " · " + tool.selectedOptions[0].text;
  return mode === "limited" ? "AI limit reached · Try again in 15 minutes" : "AI unavailable";
}

function showReply(prompt, answer) {
  thread.append(bubble("You", prompt));
  const selected = tool?.value ?? "ask";
  const label = replyLabel(answer.mode, selected);
  const box = bubble(label, answer.reply, answer.places);
  if (answer.mode === "ai") {
    const target = translationTarget();
    if (target) box.querySelector("p").lang = target;
    else exchanges = [...exchanges.slice(-2), prompt, answer.reply];
    if (["tasks", "schedule"].includes(selected)) checklist(box, answer.reply);
    addCopyButton(box, answer.reply);
  }
  thread.append(box);
  thread.scrollTop = box.offsetTop - thread.offsetTop;
  if (!translationTarget() || answer.mode === "ai") question.value = "";
  notice.textContent = "";
}

async function send(prompt) {
  for (const control of form.elements) control.disabled = true;
  notice.textContent = "Looking into it…";
  const consent = ai?.checked ?? false;
  const payload = {question: prompt, ai: consent, history: consent ? exchanges : [],
                   tool: consent ? tool.value : "ask"};
  try {
    const response = await fetch(form.action, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-CSRFToken": form.dataset.token},
      body: JSON.stringify(payload),
    });
    if (response.ok) showReply(prompt, await response.json());
    else notice.textContent = response.status === 400
      ? "Refresh this page and try again." : "Chat is unavailable. Try again shortly.";
  } catch (error) {
    if (!(error instanceof TypeError || error instanceof SyntaxError)) throw error;
    notice.textContent = "Could not load a reply. Check your connection and try again.";
  } finally {
    for (const control of form.elements) control.disabled = false;
    question.focus({preventScroll: true});
  }
}

form.addEventListener("submit", event => {
  event.preventDefault();
  if (question.value.trim()) send(question.value.trim());
  else notice.textContent = "Enter some text first.";
});

for (const idea of document.querySelectorAll("#ideas button, #example")) {
  idea.addEventListener("click", () => {
    question.value = idea.textContent;
    question.focus();
  });
}

function chooseTool() {
  exchanges = [];
  if (!ai.checked) tool.value = "ask";
  document.querySelector("#tool-picker").hidden = !ai.checked;
  const ask = tool.value === "ask";
  document.querySelector("#ideas").hidden = !ask;
  example.hidden = ask;
  document.querySelector('label[for="question"]').textContent =
    translationTarget() ? "Text to translate" : "Ask a question";
  example.textContent = tool.selectedOptions[0].dataset.example;
  question.placeholder = ai.checked ? example.textContent : guidePlaceholder;
}

if (ai) {
  ai.addEventListener("change", chooseTool);
  tool.addEventListener("change", chooseTool);
  chooseTool();
}

document.querySelector("#clear").addEventListener("click", () => {
  exchanges = [];
  thread.replaceChildren();
  question.value = "";
  notice.textContent = "Chat cleared.";
  question.focus();
});
