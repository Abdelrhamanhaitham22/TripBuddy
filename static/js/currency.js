"use strict";

async function convertAmounts(source, target, amounts) {
  try {
    const response = await fetch("/api/convert", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({source, target, amounts: amounts.map(String)}),
      signal: AbortSignal.timeout(7000),
    });
    const result = await response.json();
    if (!response.ok || !Array.isArray(result.amounts)) {
      return {error: result.error || "Conversion unavailable. Try again later."};
    }
    return result;
  } catch (error) {
    if (!["TypeError", "SyntaxError", "TimeoutError"].includes(error.name)) throw error;
    return {error: "Conversion unavailable. You can still plan in EGP."};
  }
}

function rateNote(result) {
  if (!result.updated) return "";
  const date = new Date(result.updated).toUTCString();
  return (result.stale ? "Older cached rates from " : "Rates updated ") + date;
}

function convertedMoney(amount, code) {
  return Number(amount).toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2}) + " " + code;
}

function costTable(items, amounts, code) {
  const table = document.createElement("dl");
  items.forEach(([label], index) => {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    const value = document.createElement("dd");
    term.textContent = label;
    value.textContent = convertedMoney(amounts[index], code);
    row.append(term, value);
    table.append(row);
  });
  return table;
}

function compareExpenses(panel, expenses) {
  const select = panel.querySelector("select");
  const status = panel.querySelector("[role=status]");
  const items = Object.entries({
    Entry: expenses.entry_fees, Food: expenses.food, Lodging: expenses.lodging,
    Transport: expenses.transport, Extras: expenses.extra_expenses,
    Total: expenses.total, Remaining: expenses.remaining,
  }).filter(([, amount]) => amount !== undefined);
  select.onchange = async () => {
    const code = select.value;
    const output = document.createElement("div");
    status.replaceChildren(output);
    if (code === "EGP") return;
    output.textContent = "Converting…";
    const result = await convertAmounts("EGP", code, items.map(([, amount]) => amount));
    output.textContent = result.error || rateNote(result);
    if (!result.error) output.prepend(costTable(items, result.amounts, code));
  };
  select.onchange();
}

function setupConverter(calculator) {
  const {source, target, amount} = calculator.elements;
  const status = document.querySelector("#conversion-result");
  const apply = document.querySelector("#apply-budget");
  const reset = () => {
    status.replaceChildren();
    apply.hidden = true;
  };
  calculator.addEventListener("submit", event => {
    event.preventDefault();
    reset();
    showConversion(calculator.elements, status, apply);
  });
  for (const control of [source, target, amount]) control.addEventListener("input", reset);
}

async function showConversion({source, target, amount}, status, apply) {
  const output = document.createElement("span");
  status.append(output);
  output.textContent = "Converting…";
  const code = target.value;
  const result = await convertAmounts(source.value, code, [amount.value]);
  // Editing the amount or starting another conversion detaches the old output.
  if (!status.contains(output)) return;
  if (result.error) {
    output.textContent = result.error;
    return;
  }
  output.textContent = convertedMoney(result.amounts[0], code) + " " + rateNote(result);
  if (code === "EGP") offerBudget(apply, result.amounts[0]);
}

function offerBudget(button, amount) {
  const whole = Math.floor(Number(amount));
  if (whole > 999999999) return;
  button.hidden = false;
  button.textContent = "Use " + whole.toLocaleString("en-US") + " EGP as budget";
  button.onclick = () => {
    const budget = document.querySelector("#planner [name=budget]");
    budget.value = whole;
    budget.dispatchEvent(new Event("input", {bubbles: true}));
    budget.focus();
  };
}

const calculator = document.querySelector("#converter");
if (calculator) setupConverter(calculator);
for (const panel of document.querySelectorAll(".comparison[data-expenses]")) {
  const trip = panel.closest("details");
  const load = () => compareExpenses(panel, JSON.parse(panel.dataset.expenses));
  if (trip.open) load();
  else trip.addEventListener("toggle", load, {once: true});
}
