"use strict";

const form = document.querySelector("#planner");
const results = document.querySelector("#results");
const alertBox = form.querySelector("[role=alert]");
const submitButton = form.querySelector("button");
const another = document.querySelector("#another");
const routeError = document.querySelector("#route-error");

function tripRequest() {
  const fields = new FormData(form);
  return {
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

function stopCard(stop) {
  const card = document.querySelector("#stop").content.cloneNode(true);
  const transfer = card.querySelector(".transfer");
  transfer.hidden = !stop.travel_minutes;
  transfer.textContent = duration(stop.travel_minutes) + " transfer";
  card.querySelector("img").src = stop.image_url;
  card.querySelector("strong").hidden = !stop.is_hidden_gem;
  card.querySelector("h3").textContent = stop.name;
  card.querySelector(".meta").textContent = visitSummary(stop);
  card.querySelector(".description").textContent = stop.description;
  card.querySelector(".hours").textContent = stop.opening_hours;
  card.querySelector(".notes").textContent = stop.visit_notes;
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

function displayPlan(plan, trip) {
  window.clearTripMap?.();
  displayRouteOptions(plan, trip);
  displayUsage(plan);
  results.querySelector("#fees").textContent = money(plan.expenses.entry_fees);
  results.querySelector("#extras").textContent = money(plan.expenses.extra_expenses);
  results.querySelector("#total").textContent = money(plan.expenses.total);
  results.querySelector("ol").replaceChildren(...plan.itinerary.map(stopCard));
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

async function fetchPlan(trip) {
  const response = await fetch(form.action, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(trip),
    signal: AbortSignal.timeout(15000),
  });
  if (!response.ok && response.status !== 400) {
    return {error: "The planner is unavailable. Please try again shortly."};
  }
  return response.json();
}

async function loadPlan(trip) {
  form.inert = true;
  results.inert = true;
  another.textContent = "Finding a route…";
  submitButton.querySelector("span").textContent = "Planning your trip…";
  try {
    const plan = await fetchPlan(trip);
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
  const plan = await loadPlan(trip);
  if (plan.error) return showMessage(plan.error);
  displayPlan(plan, trip);
}

form.addEventListener("submit", generateTrip);
form.addEventListener("input", () => { alertBox.hidden = true; });
document.querySelector("#edit").addEventListener("click", () => {
  window.clearTripMap?.();
  showPanel(form);
});
