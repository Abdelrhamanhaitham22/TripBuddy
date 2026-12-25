"use strict";

const form = document.querySelector("#planner");
const results = document.querySelector("#results");
const alertBox = form.querySelector("[role=alert]");
const submitButton = form.querySelector(":scope > button.primary");
const another = document.querySelector("#another");
const routeError = document.querySelector("#route-error");
const compareAI = document.querySelector("#compare-ai");
const goal = document.querySelector("#goal");

const saveActions = document.querySelector(".save-actions");
const favorites = new Set(JSON.parse(saveActions?.dataset.favorites ?? "[]"));
const saveError = document.querySelector("#save-error");

async function updateLibrary(url, method, payload) {
  saveError.hidden = true;
  results.inert = true;
  try {
    const response = await fetch(url, {
      method, body: JSON.stringify(payload), signal: AbortSignal.timeout(15000),
      headers: {"Content-Type": "application/json", "X-CSRFToken": saveActions.dataset.token},
    });
    if (response.status === 204) return true;
    saveError.textContent = response.headers.get("Content-Type")?.includes("application/json")
      ? (await response.json()).error : "Refresh and sign in again to save changes.";
  } catch (error) {
    if (!["TypeError", "TimeoutError", "SyntaxError"].includes(error.name)) throw error;
    saveError.textContent = "Could not confirm your change. Check Saved trips & places.";
  } finally {
    results.inert = false;
  }
  saveError.hidden = false;
  saveError.scrollIntoView({block: "nearest"});
  return false;
}

function favoriteControl(button, id) {
  const active = favorites.has(id);
  button.textContent = active ? "Remove favorite" : "Add favorite";
  button.setAttribute("aria-pressed", String(active));
  button.onclick = async () => {
    if (!await updateLibrary("/api/favorites/" + id, active ? "DELETE" : "POST")) return;
    if (active) favorites.delete(id);
    else favorites.add(id);
    favoriteControl(button, id);
  };
}

function tripControl(plan, trip) {
  const button = document.querySelector("#save-trip");
  saveError.hidden = true;
  button.disabled = false;
  button.textContent = "Save trip";
  button.onclick = async () => {
    const payload = {...trip, stop_ids: plan.itinerary.map(stop => stop.id)};
    if (!await updateLibrary(button.dataset.url, "POST", payload)) return;
    button.textContent = "Trip saved";
    button.disabled = true;
  };
}

function tripRequest() {
  const fields = new FormData(form);
  return {
    ...(fields.get("origin") ? {origin: Number(fields.get("origin"))} : {}),
    service: fields.get("service"),
    transport: fields.get("transport"),
    food_daily: Number(fields.get("food_daily")),
    lodging_nightly: Number(fields.get("lodging_nightly")),
    per_transfer: Number(fields.get("per_transfer")),
    days: Number(fields.get("days")),
    budget: Number(fields.get("budget")),
    available_hours: Number(fields.get("available_hours")),
    extra_expenses: Number(fields.get("extra_expenses")),
    interests: fields.getAll("interests"),
    include_hidden_gems: fields.has("include_hidden_gems"),
  };
}

function duration(minutes) {
  const hours = Math.floor(minutes / 60);
  const remainder = minutes % 60;
  if (!hours) return remainder + " min";
  return hours + " h" + (remainder ? " " + remainder + " min" : "");
}

function money(amount) {
  return amount.toLocaleString("en-US") + " EGP";
}

function visitSummary(stop) {
  const admission = stop.entry_fee ? money(stop.entry_fee) : "Free";
  return duration(stop.duration_minutes) + " · " + admission;
}

function showTransfer(element, stop, mode) {
  element.hidden = !stop.transfer;
  if (!stop.transfer) return;
  const {km, options, suggestion} = stop.transfer;
  const label = mode === "No preference" ? "General estimate" : mode;
  element.querySelector("summary").textContent =
    label + " / " + duration(stop.travel_minutes) + " / " + km + " km straight-line";
  const alternatives = Object.entries(options).map(([name, minutes]) => name + " " + duration(minutes));
  element.querySelector("p").textContent =
    "Consider " + suggestion.toLowerCase() + ". Compare estimated times: " + alternatives.join(" / ");
}

function stopCard(stop, index, stops, mode) {
  const card = document.querySelector("#stop").content.cloneNode(true);
  const label = card.querySelector(".day-label");
  label.hidden = index > 0 && stops[index - 1].day === stop.day;
  label.textContent = "Day " + stop.day;
  showTransfer(card.querySelector(".transfer"), stop, mode);
  card.querySelector("img").src = stop.image_url;
  card.querySelector("strong").hidden = !stop.is_hidden_gem;
  card.querySelector("h3").textContent = stop.name;
  card.querySelector(".meta").textContent = visitSummary(stop);
  card.querySelector(".description").textContent = stop.description;
  card.querySelector(".hours").textContent = stop.opening_hours;
  card.querySelector(".notes").textContent = stop.visit_notes;
  if (saveActions) favoriteControl(card.querySelector(".favorite"), stop.id);
  return card;
}

function showPanel(panel) {
  form.hidden = panel !== form;
  results.hidden = panel !== results;
  panel.querySelector("h2").focus({preventScroll: true});
  panel.scrollIntoView({block: "start"});
}

function displayUsage(plan) {
  const time = results.querySelector("#time-used");
  time.max = plan.total_minutes + plan.remaining_minutes;
  time.value = plan.total_minutes;
  results.querySelector("#time-left").textContent = duration(plan.remaining_minutes) + " left";
  results.querySelector("#timing").textContent =
    duration(plan.visit_minutes) + " visiting · " + duration(plan.travel_minutes) + " in transit";
  const budget = results.querySelector("#budget-used");
  const {total, remaining} = plan.expenses;
  budget.hidden = total + remaining === 0;
  budget.max = total + remaining || 1;
  budget.value = total;
  results.querySelector("#spending").textContent = budget.hidden
    ? "Free visits only" : money(total) + " of " + money(budget.max);
  results.querySelector("#left").textContent = money(remaining) + " left";
}

function displayRouteOptions(plan, trip) {
  routeError.hidden = true;
  another.hidden = plan.starting_options < 2;
  const variation = trip.variation ?? 0;
  another.onclick = () => tryAnother({...trip, variation: (variation + 1) % plan.starting_options});
  const count = plan.itinerary.length;
  const stops = count === 1 ? "1 stop" : count + " stops";
  const route = plan.starting_options > 1 ? "Route " + (variation + 1) + " of " + plan.starting_options + " · " : "";
  results.querySelector("#summary").textContent =
    route + stops + " · " + duration(plan.total_minutes);
}

function displayDays(plan) {
  const summary = results.querySelector("#daily-summary");
  summary.replaceChildren();
  if (plan.days === 1) return;
  for (let day = 1; day <= plan.days; day++) {
    const visits = plan.itinerary.filter(stop => stop.day === day);
    const minutes = visits.reduce((sum, stop) => sum + stop.duration_minutes + stop.travel_minutes, 0);
    const fees = visits.reduce((sum, stop) => sum + stop.entry_fee, 0);
    const row = document.createElement("p");
    row.textContent = "Day " + day + " - " + (visits.length
      ? duration(minutes) + " / " + money(fees) + " admission" : "Free day (no more matching stops fit)");
    summary.append(row);
  }
}

function displayExpenses(expenses) {
  for (const key of ["food", "lodging", "transport"]) {
    const field = results.querySelector("#" + key + "-cost");
    field.parentElement.hidden = !(key in expenses);
    field.textContent = money(expenses[key] ?? 0);
  }
  results.querySelector("#fees").textContent = money(expenses.entry_fees);
  results.querySelector("#extras").textContent = money(expenses.extra_expenses);
  results.querySelector("#total").textContent = money(expenses.total);
}

function showRecommendation(plan) {
  const panel = document.querySelector("#recommendation");
  const labels = {
    ai: "AI route pick · Check the suggestion before travelling",
    single: "Only one route fits · No AI needed",
    limited: "AI limit reached · Local route",
    offline: "AI offline · Local route",
    unavailable: "AI unavailable · Local route",
  };
  panel.hidden = !plan.selection && !plan.origin;
  panel.querySelector("b").textContent = labels[plan.selection] ?? "Starting point";
  panel.querySelector("p").textContent = plan.reason ?? "";
  panel.querySelector("small").textContent = plan.origin
    ? plan.origin.km + " km straight-line from " + plan.origin.name + " to your first stop." : "";
}

function showServices(services = []) {
  const panel = document.querySelector("#daily-services");
  panel.hidden = !services.length;
  const list = panel.querySelector("div");
  list.replaceChildren();
  for (const service of services) {
    const row = document.createElement("p");
    const link = document.createElement("a");
    link.href = service.url;
    link.textContent = service.name + " · " + service.area;
    row.append("Day " + service.day + " · ", link, " · " + service.km + " km from " + service.after);
    list.append(row);
  }
}

function displayPlan(plan, trip) {
  showRecommendation(plan);
  showServices(plan.services);
  displayDays(plan);
  window.clearTripMap?.();
  displayRouteOptions(plan, trip);
  displayUsage(plan);
  if (saveActions) tripControl(plan, trip);
  displayExpenses(plan.expenses);
  compareExpenses(results.querySelector('.comparison'), plan.expenses);
  results.querySelector("ol").replaceChildren(...plan.itinerary.map((stop, i, stops) => stopCard(stop, i, stops, plan.transport)));
  showPanel(results);
  if (window.showTripMap && window.L) return showTripMap(plan.itinerary);
  const warning = results.querySelector("#map-status");
  warning.hidden = false;
  warning.textContent = "The map is unavailable. Your itinerary is ready below.";
}

function showMessage(message) {
  alertBox.textContent = message;
  alertBox.hidden = false;
  alertBox.focus({preventScroll: true});
  alertBox.scrollIntoView({block: "nearest"});
}

async function fetchPlan(trip, preference) {
  const headers = {"Content-Type": "application/json"};
  if (preference) headers["X-CSRFToken"] = form.dataset.token;
  const response = await fetch(preference ? form.dataset.recommend : form.action, {
    method: "POST",
    headers,
    body: JSON.stringify(preference ? {...trip, goal: preference, ai: true} : trip),
    signal: AbortSignal.timeout(preference ? 40000 : 15000),
  });
  if (response.status === 400 && !response.headers.get("Content-Type")?.includes("application/json")) {
    return {error: "Refresh the page or turn off AI to plan locally."};
  }
  if (!response.ok && response.status !== 400) {
    return {error: "The planner is unavailable. Please try again shortly."};
  }
  return response.json();
}

async function loadPlan(trip, preference) {
  form.inert = true;
  results.inert = true;
  another.textContent = "Finding a route…";
  submitButton.querySelector("span").textContent = "Planning your trip…";
  try {
    const plan = await fetchPlan(trip, preference);
    if (plan?.error) return plan;
    if (!Array.isArray(plan?.itinerary)) return {error: "Invalid itinerary. Please try again."};
    if (!plan.itinerary.length) return {error: "No stops fit. " + plan.message};
    return plan;
  } catch (error) {
    if (!["TypeError", "SyntaxError", "TimeoutError"].includes(error.name)) throw error;
    return {error: "We couldn't load your trip. Check your connection and try again."};
  } finally {
    form.inert = false;
    results.inert = false;
    another.textContent = "Try another route";
    submitButton.querySelector("span").textContent = "Generate My Trip";
  }
}

async function tryAnother(trip) {
  routeError.hidden = true;
  const plan = await loadPlan(trip);
  if (!plan.error) return displayPlan(plan, trip);
  routeError.textContent = plan.error + " Your previous route is still shown.";
  routeError.hidden = false;
  another.focus();
}

async function generateTrip(event) {
  event.preventDefault();
  const trip = tripRequest();
  if (!trip.interests.length) return showMessage("Choose at least one interest.");
  if (trip.extra_expenses > trip.budget) return showMessage("Extras cannot exceed your budget.");
  const preference = compareAI?.checked ? goal.value.trim() : "";
  if (compareAI?.checked && !preference) return showMessage("Enter a travel preference or turn off AI.");
  const plan = await loadPlan(trip, preference);
  if (plan.error) return showMessage(plan.error);
  displayPlan(plan, {...trip, variation: plan.variation ?? 0});
}

compareAI?.addEventListener("change", () => {
  document.querySelector("#travel-goal").hidden = !compareAI.checked;
  goal.required = compareAI.checked;
  if (compareAI.checked) goal.focus();
});

form.addEventListener("submit", generateTrip);
if (form.hasAttribute("data-example")) form.requestSubmit();
form.addEventListener("input", () => { alertBox.hidden = true; });
document.querySelector("#edit").addEventListener("click", () => {
  window.clearTripMap?.();
  showPanel(form);
});
