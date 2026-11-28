"use strict";

const form = document.querySelector("#plan-form");
const results = document.querySelector("#results");
const resultsHeading = document.querySelector("#results-heading");
const formError = document.querySelector("#form-error");
const submitButton = document.querySelector("#submit-button");
const bandLabels = {
  good: "Good",
  satisfactory: "Satisfactory",
  moderate: "Moderate",
  poor: "Poor",
  very_poor: "Very Poor",
  severe: "Severe",
};
const scopeLabels = {
  personal_exposure: "Personal exposure",
  community_emissions: "Community emissions",
  both: "Personal exposure and community emissions",
};
const sectionLabels = {
  daily_routine: "Daily routine",
  indoor: "Indoor air",
  alternatives: "Sustainable alternatives",
};
const errorMessages = {
  validation_error: "Please check your answers and try again.",
  city_not_found: "We couldn't find that city. Check the spelling and try again.",
  rate_limited: "Too many plans were requested just now. Please wait a moment and try again.",
  air_data_unavailable:
    "We couldn't retrieve air-quality data right now. Please try again shortly.",
  internal_error: "Something went wrong while building your plan. Please try again.",
};

function createElement(tagName, className, text) {
  const element = document.createElement(tagName);
  if (className) {
    element.className = className;
  }
  if (text !== undefined) {
    element.textContent = text;
  }
  return element;
}

function appendTextElement(parent, tagName, className, text) {
  const element = createElement(tagName, className, text);
  parent.append(element);
  return element;
}

function getRequestPayload() {
  const data = new FormData(form);
  const household = {
    has_children: data.has("has_children"),
    has_elderly: data.has("has_elderly"),
    has_pregnant: data.has("has_pregnant"),
    has_respiratory_or_heart_condition: data.has(
      "has_respiratory_or_heart_condition",
    ),
  };
  return {
    city: data.get("city").trim(),
    household,
    commute_mode: data.get("commute_mode"),
    cooking_fuel: data.get("cooking_fuel"),
    winter_heating: data.get("winter_heating"),
    budget: data.get("budget"),
    has_purifier: data.has("has_purifier"),
    outdoor_exercise: data.has("outdoor_exercise"),
  };
}

function formatBand(band) {
  return bandLabels[band] || "Unknown";
}

function formatDateTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function formatHour(hour) {
  const normalized = Number(hour);
  if (!Number.isFinite(normalized) || normalized < 0 || normalized > 24) {
    return "Unknown time";
  }
  const minutes = Math.round(normalized * 60);
  const date = new Date(2000, 0, 1, 0, minutes);
  return new Intl.DateTimeFormat(undefined, {
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function renderAirCard(plan) {
  const card = document.querySelector("#air-card");
  card.replaceChildren();

  const air = plan.air;
  const band = air.band;
  const reading = createElement("div", "aqi-value");
  const icon = appendTextElement(reading, "span", `band-icon band-${band}`, "●");
  icon.setAttribute("aria-hidden", "true");
  appendTextElement(reading, "span", "", String(air.aqi));
  appendTextElement(reading, "small", "", "AQI");
  const bandName = appendTextElement(
    card,
    "p",
    `band-name band-${band}`,
    `Air-quality band: ${formatBand(band)}`,
  );
  card.prepend(reading);

  const facts = createElement("dl", "air-facts");
  appendFact(facts, "Risk for your household", plan.risk.label);
  appendFact(facts, "Data time", formatDateTime(air.as_of));
  appendFact(facts, "Data source", air.source || plan.meta.data_source);
  facts.setAttribute("aria-label", "Air quality and household risk details");
  card.append(facts);
  bandName.setAttribute("aria-label", `Air-quality band: ${formatBand(band)}`);
}

function appendFact(parent, label, value) {
  const fact = createElement("div");
  appendTextElement(fact, "dt", "", label);
  appendTextElement(fact, "dd", "", String(value));
  parent.append(fact);
}

function renderAlerts(alerts) {
  const container = document.querySelector("#alerts");
  container.replaceChildren();
  container.hidden = alerts.length === 0;
  if (alerts.length === 0) {
    return;
  }
  appendTextElement(container, "h3", "", "Important alerts");
  const list = createElement("ul");
  alerts.forEach((alert) => appendTextElement(list, "li", "", alert));
  container.append(list);
}

function renderWindowCard(title, window) {
  const card = createElement("article", "window-card");
  appendTextElement(card, "h4", "", title);
  if (!window) {
    appendTextElement(card, "p", "", "No clear window identified today.");
    return card;
  }
  const timeRange = `${formatHour(window.start_hour)}–${formatHour(window.end_hour)}`;
  appendTextElement(card, "p", "", timeRange);
  appendTextElement(
    card,
    "p",
    "",
    `Average PM2.5: ${window.mean_pm25} µg/m³`,
  );
  return card;
}

function renderWindows(windows) {
  const container = document.querySelector("#windows");
  container.replaceChildren();
  const best = windows.best;
  const worst = windows.worst;
  if (!best && !worst) {
    appendTextElement(
      container,
      "p",
      "field-help",
      "Air quality is steady today, so no distinct cleaner or more polluted time window was found.",
    );
    return;
  }
  container.append(
    renderWindowCard("Best time for outdoor activity or ventilation", best),
    renderWindowCard("Time to limit outdoor activity or ventilation", worst),
  );
}

function renderItem(item) {
  const article = createElement("article", "plan-item");
  appendTextElement(article, "h4", "", item.title);
  appendTextElement(article, "p", "", item.text);
  appendTextElement(article, "p", "slot-label", `Suggested timing: ${item.slot}`);

  const impact = createElement("p");
  appendTextElement(
    impact,
    "span",
    "impact-chip",
    `Impact: ${item.impact.level[0].toUpperCase()}${item.impact.level.slice(1)}`,
  );
  appendTextElement(
    impact,
    "span",
    "scope-label",
    scopeLabels[item.impact.scope] || "Impact scope not specified",
  );
  article.append(impact);
  appendTextElement(article, "p", "", item.impact.why);

  const details = createElement("details");
  appendTextElement(details, "summary", "", "Why this advice?");
  appendTextElement(details, "p", "", item.why_this_advice);
  article.append(details);
  return article;
}

function renderSections(sections) {
  const container = document.querySelector("#plan-sections");
  container.replaceChildren();
  Object.entries(sectionLabels).forEach(([key, title]) => {
    const section = createElement("section", "plan-section");
    appendTextElement(section, "h3", "", title);
    const items = sections[key] || [];
    if (items.length === 0) {
      appendTextElement(section, "p", "field-help", "No suggestions for this section today.");
    } else {
      items.forEach((item) => section.append(renderItem(item)));
    }
    container.append(section);
  });
}

function renderPlan(plan) {
  document.querySelector("#plan-summary").textContent = plan.summary;
  renderAirCard(plan);
  renderAlerts(plan.alerts);
  renderWindows(plan.windows);
  renderSections(plan.sections);
  document.querySelector("#plan-disclaimer").textContent = plan.disclaimer;
  results.hidden = false;
  resultsHeading.focus();
}

async function getApiError(response) {
  let payload;
  try {
    payload = await response.json();
  } catch (error) {
    return "We couldn't read the response from the service. Please try again.";
  }
  const code = payload && payload.error && payload.error.code;
  return (
    errorMessages[code] ||
    "We couldn't build your plan right now. Please check your answers and try again."
  );
}

async function submitPlan(event) {
  event.preventDefault();
  formError.hidden = true;
  formError.textContent = "";
  results.setAttribute("aria-busy", "true");
  submitButton.disabled = true;
  submitButton.textContent = "Building your plan…";

  try {
    const response = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(getRequestPayload()),
    });
    if (!response.ok) {
      throw new Error(await getApiError(response));
    }
    renderPlan(await response.json());
  } catch (error) {
    formError.textContent =
      error instanceof TypeError
        ? "We couldn't connect to AirWise. Check your connection and try again."
        : error.message;
    formError.hidden = false;
  } finally {
    results.setAttribute("aria-busy", "false");
    submitButton.disabled = false;
    submitButton.textContent = "Build my air-quality plan";
  }
}

form.addEventListener("submit", submitPlan);
