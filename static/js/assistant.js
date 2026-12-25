"use strict";

const form = document.querySelector("#chat");
const question = document.querySelector("#question");
const guidePlaceholder = question.placeholder;
const ai = document.querySelector("#ai");
const thread = document.querySelector("#thread");
const notice = form.querySelector("[role=status]");
const labels = {
  ai: "TripBuddy AI",
  guide: "Cairo guide",
  unavailable: "AI unavailable · Cairo guide",
  limited: "AI limit reached · Try again in 15 minutes · Cairo guide",
};
let exchanges = [];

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
  thread.append(box);
  thread.scrollTop = thread.scrollHeight;
}

function showReply(prompt, answer) {
  bubble("You", prompt);
  bubble(labels[answer.mode], answer.reply, answer.places);
  if (answer.mode === "ai") exchanges = [...exchanges.slice(-2), prompt, answer.reply];
  question.value = "";
  notice.textContent = "";
}

async function send(prompt) {
  for (const control of form.elements) control.disabled = true;
  notice.textContent = "Looking into it…";
  const consent = ai?.checked ?? false;
  const payload = {question: prompt, ai: consent, history: consent ? exchanges : []};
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
  else notice.textContent = "Enter a question first.";
});

for (const idea of document.querySelectorAll("#ideas button")) {
  idea.addEventListener("click", () => {
    question.value = idea.textContent;
    question.focus();
  });
}

ai?.addEventListener("change", () => {
  exchanges = [];
  question.placeholder = ai.checked ? "Ask anything or draft a message…" : guidePlaceholder;
});

document.querySelector("#clear").addEventListener("click", () => {
  exchanges = [];
  thread.replaceChildren();
  question.value = "";
  notice.textContent = "Chat cleared.";
  question.focus();
});
