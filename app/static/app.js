const refreshButton = document.querySelector("#refresh-button");
const feedStatus = document.querySelector("#feed-status");
const statusText = document.querySelector("#status-text");
const emptyMessage = document.querySelector("#empty-message");
const rowsContainer = document.querySelector("#opportunity-rows");
const marketCount = document.querySelector("#market-count");
const bookmakerFilter = document.querySelector("#bookmaker-filter");
const mobileSort = document.querySelector("#mobile-sort");
const sortDirectionButton = document.querySelector("#sort-direction");
const sortButtons = [...document.querySelectorAll(".sort-button")];
const updatedAt = document.querySelector("#updated-at");
const apiUsage = document.querySelector("#api-usage");
const rankingNote = document.querySelector("#ranking-note");
const modeInputs = [...document.querySelectorAll('input[name="bet-type"]')];
const stakeInput = document.querySelector("#stake-input");
const stakeLabel = document.querySelector("#stake-label");
const commissionInput = document.querySelector("#commission-input");
const offerFields = document.querySelector("#offer-fields");
const rewardInput = document.querySelector("#reward-input");
const rewardTypeInput = document.querySelector("#reward-type-input");
const minimumOddsInput = document.querySelector("#minimum-odds-input");
const selectionCard = document.querySelector("#selection-card");
const calculationResults = document.querySelector("#calculation-results");

let opportunities = [];
let selectedOpportunity = null;
let calculationRequest = 0;
let sortState = { key: "net", direction: "desc" };

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function money(value) {
  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency: "GBP",
    minimumFractionDigits: 2,
  }).format(Number(value) || 0);
}

function displayTime(value) {
  if (!value) return "Start time unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Start time unavailable";
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Europe/London",
  }).format(date);
}

function displayUpdateTime(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    timeZone: "Europe/London",
  }).format(date);
}

function setStatus(message, state) {
  statusText.textContent = message;
  feedStatus.dataset.state = state;
}

function selectedBetMode() {
  return document.querySelector('input[name="bet-type"]:checked').value;
}

function estimateForMode(item) {
  if (selectedBetMode() === "free_bet") {
    return {
      guaranteed_profit: item.free_bet_guaranteed_profit,
      lay_stake: item.free_bet_lay_stake,
      lay_liability: item.free_bet_lay_liability,
    };
  }
  return item;
}

function visibleOpportunities() {
  const filtered = opportunities.filter((item) => (
    bookmakerFilter.value === "all" || item.bookmaker === bookmakerFilter.value
  ));
  const accessors = {
    fixture: (item) => `${item.home_team} v ${item.away_team}`,
    bookmaker: (item) => item.bookmaker,
    back: (item) => Number(item.bookmaker_odds),
    lay: (item) => Number(item.lay_odds),
    liability: (item) => Number(estimateForMode(item).lay_liability),
    net: (item) => Number(estimateForMode(item).guaranteed_profit),
  };
  const getValue = accessors[sortState.key];

  return filtered.sort((first, second) => {
    const firstValue = getValue(first);
    const secondValue = getValue(second);
    const comparison = typeof firstValue === "number"
      ? firstValue - secondValue
      : String(firstValue).localeCompare(String(secondValue), "en", { numeric: true });
    return sortState.direction === "asc" ? comparison : -comparison;
  });
}

function renderSortState() {
  mobileSort.value = sortState.key;
  const nextDirection = sortState.direction === "asc" ? "descending" : "ascending";
  sortDirectionButton.textContent = sortState.direction === "asc" ? "\u2191" : "\u2193";
  sortDirectionButton.title = `Change sort to ${nextDirection}`;
  sortDirectionButton.setAttribute("aria-label", `Change sort to ${nextDirection}`);

  sortButtons.forEach((button) => {
    const active = button.dataset.sort === sortState.key;
    const header = button.closest("th");
    header.setAttribute("aria-sort", active ? (sortState.direction === "asc" ? "ascending" : "descending") : "none");
    button.querySelector(".sort-indicator").textContent = active
      ? (sortState.direction === "asc" ? "\u2191" : "\u2193")
      : "\u2195";
    button.setAttribute(
      "aria-label",
      `Sort by ${button.dataset.sortLabel}${active ? `, ${sortState.direction === "asc" ? "ascending" : "descending"}` : ""}`,
    );
  });
}

function renderRows() {
  const visible = visibleOpportunities();
  marketCount.innerHTML = `${visible.length} <span>positions</span>`;
  const activeSort = sortButtons.find((button) => button.dataset.sort === sortState.key);
  const direction = sortState.direction === "asc" ? "low to high" : "high to low";
  const betModeLabel = selectedBetMode() === "qualifying" ? "Qualifying bet" : "Free bet";
  rankingNote.textContent = `${betModeLabel} · Sorted by ${activeSort.dataset.sortLabel} (${direction}) · ${money(stakeInput.value)} at ${Number(commissionInput.value || 0)}%`;
  renderSortState();

  if (!visible.length) {
    const message = opportunities.length
      ? `No positions found for ${bookmakerFilter.selectedOptions[0].textContent}.`
      : emptyMessage.textContent;
    rowsContainer.innerHTML = `<tr class="empty-row"><td colspan="7"><span class="empty-mark">&#8594;</span><span>${escapeHtml(message)}</span></td></tr>`;
    return;
  }

  rowsContainer.innerHTML = visible.map((item) => {
    const isSelected = selectedOpportunity?.id === item.id;
    const estimate = estimateForMode(item);
    const isPositive = estimate.guaranteed_profit >= 0;
    return `<tr class="opportunity-row" data-id="${escapeHtml(item.id)}" aria-selected="${isSelected}">
      <td><span class="event-name"><span>${escapeHtml(item.home_team)}</span><span class="versus"> v </span><span>${escapeHtml(item.away_team)}</span></span><span class="event-sub">${escapeHtml(displayTime(item.commence_time))}</span></td>
      <td><span class="bookmaker-name">${escapeHtml(item.bookmaker)}</span>${displayUpdateTime(item.bookmaker_updated_at) ? `<span class="event-sub">Odds updated ${escapeHtml(displayUpdateTime(item.bookmaker_updated_at))}</span>` : ""}</td>
      <td><span class="bet-side">${escapeHtml(item.outcome)}</span></td>
      <td><span class="odds-value">${Number(item.bookmaker_odds).toFixed(2)}</span></td>
      <td><span class="odds-value">${Number(item.lay_odds).toFixed(2)}</span></td>
      <td>${money(estimate.lay_stake)} / ${money(estimate.lay_liability)}</td>
      <td><span class="net-value ${isPositive ? "" : "negative"}">${isPositive ? "+" : ""}${money(estimate.guaranteed_profit)}</span></td>
    </tr>`;
  }).join("");

  rowsContainer.querySelectorAll(".opportunity-row").forEach((row) => {
    row.addEventListener("click", () => {
      selectedOpportunity = opportunities.find((item) => item.id === row.dataset.id) ?? null;
      renderRows();
      updateCalculation();
    });
  });
}

function handleBookmakerFilter() {
  if (selectedOpportunity && !visibleOpportunities().some((item) => item.id === selectedOpportunity.id)) {
    selectedOpportunity = null;
    calculationRequest += 1;
    calculationResults.hidden = true;
    selectionCard.hidden = false;
  }
  renderRows();
}

function updateModeFields() {
  const isQualifying = selectedBetMode() === "qualifying";
  stakeLabel.textContent = isQualifying ? "Qualifying stake" : "Free bet amount";
  offerFields.hidden = !isQualifying;
  renderRows();
  updateCalculation();
}

function renderCalculation(result) {
  const isQualifying = result.mode === "qualifying";
  const profitClass = result.guaranteed_profit >= 0 ? "" : "negative";
  const breakdown = isQualifying
    ? `Qualifying bet alone: ${money(result.qualifying_profit)}. ${result.reward_conversion > 0 ? `Reward conversion estimate: ${money(result.reward_conversion)}.` : "Reward conversion not included."}`
    : "Free-bet stake is treated as non-cash and is not included in the return.";

  selectionCard.hidden = true;
  calculationResults.hidden = false;
  calculationResults.innerHTML = `<div class="calc-heading"><span>Estimated guaranteed net</span><strong class="${profitClass}">${result.guaranteed_profit >= 0 ? "+" : ""}${money(result.guaranteed_profit)}</strong></div>
    <div class="calc-grid">
      <div class="calc-item"><span>Required Smarkets lay</span><strong>${money(result.lay_stake)}</strong></div>
      <div class="calc-item"><span>Lay liability</span><strong>${money(result.lay_liability)}</strong></div>
      <div class="calc-item"><span>If selection wins</span><strong>${money(result.profit_if_back_wins)}</strong></div>
      <div class="calc-item"><span>If selection loses</span><strong>${money(result.profit_if_back_loses)}</strong></div>
    </div>
    <p class="calc-breakdown">${escapeHtml(breakdown)}</p>
    ${isQualifying ? `<p class="eligibility" data-eligible="${result.reward_eligible}">${result.reward_eligible ? "Current back odds meet the entered minimum." : "Current back odds are below the entered promotion minimum; reward excluded."}</p>` : ""}`;
}

async function updateCalculation() {
  if (!selectedOpportunity) return;
  const requestId = ++calculationRequest;
  const payload = {
    bookmaker_odds: selectedOpportunity.bookmaker_odds,
    lay_odds: selectedOpportunity.lay_odds,
    stake: Number(stakeInput.value),
    commission_percent: Number(commissionInput.value || 0),
    mode: selectedBetMode(),
    reward_amount: Number(rewardInput.value || 0),
    reward_type: rewardTypeInput.value,
    minimum_odds: Number(minimumOddsInput.value || 1),
  };

  try {
    const response = await fetch("/api/calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Could not calculate this position.");
    if (requestId === calculationRequest) renderCalculation(result);
  } catch (error) {
    if (requestId !== calculationRequest) return;
    calculationResults.hidden = false;
    selectionCard.hidden = true;
    calculationResults.textContent = error.message;
  }
}

async function refreshOdds() {
  refreshButton.disabled = true;
  setStatus("Refreshing odds", "loading");
  emptyMessage.textContent = "Fetching current Premier League prices...";
  if (!opportunities.length) renderRows();

  const query = new URLSearchParams({
    stake: stakeInput.value,
    commission_percent: commissionInput.value || "0",
  });

  try {
    const response = await fetch(`/api/events?${query}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load odds.");
    opportunities = data.opportunities;
    selectedOpportunity = opportunities.find((item) => item.id === selectedOpportunity?.id) ?? null;
    emptyMessage.textContent = data.event_count
      ? "No matching positions yet. The feed may not list all four sources or Smarkets lay prices for these fixtures."
      : "No Premier League events with odds are available right now.";
    updatedAt.textContent = `Updated ${new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" }).format(new Date(data.fetched_at))}`;
    const usage = [];
    if (data.requests_remaining !== null) usage.push(`${data.requests_remaining} credits remaining`);
    if (data.requests_used !== null) usage.push(`${data.requests_used} used`);
    if (data.requests_last !== null) usage.push(`last call ${data.requests_last}`);
    apiUsage.textContent = usage.length ? `API quota: ${usage.join(" · ")}` : "API quota unavailable";
    setStatus(`${data.event_count} fixtures checked`, "ready");
    renderRows();
    if (selectedOpportunity) updateCalculation();
    else {
      calculationResults.hidden = true;
      selectionCard.hidden = false;
    }
  } catch (error) {
    opportunities = [];
    selectedOpportunity = null;
    emptyMessage.textContent = error.message;
    updatedAt.textContent = "Not refreshed";
    apiUsage.textContent = "API quota unavailable";
    setStatus("Feed unavailable", "error");
    renderRows();
    calculationResults.hidden = true;
    selectionCard.hidden = false;
  } finally {
    refreshButton.disabled = false;
  }
}

async function checkSetup() {
  try {
    const response = await fetch("/api/status");
    const data = await response.json();
    if (!data.api_key_configured) {
      setStatus("API key needed", "error");
      emptyMessage.textContent = "Add THE_ODDS_API_KEY to your local .env file, then restart the app.";
      renderRows();
      return;
    }
    setStatus("Feed ready to refresh", "ready");
    emptyMessage.textContent = "Refresh odds to load current positions.";
    renderRows();
  } catch {
    setStatus("Could not check feed", "error");
  }
}

refreshButton.addEventListener("click", refreshOdds);
bookmakerFilter.addEventListener("change", handleBookmakerFilter);
mobileSort.addEventListener("change", () => {
  if (sortState.key !== mobileSort.value) {
    sortState = { key: mobileSort.value, direction: mobileSort.value === "net" ? "desc" : "asc" };
    renderRows();
  }
});
sortDirectionButton.addEventListener("click", () => {
  sortState.direction = sortState.direction === "asc" ? "desc" : "asc";
  renderRows();
});
sortButtons.forEach((button) => {
  button.addEventListener("click", () => {
    if (sortState.key === button.dataset.sort) {
      sortState.direction = sortState.direction === "asc" ? "desc" : "asc";
    } else {
      sortState = { key: button.dataset.sort, direction: "asc" };
    }
    renderRows();
  });
});
modeInputs.forEach((input) => input.addEventListener("change", updateModeFields));
[stakeInput, commissionInput, rewardInput, rewardTypeInput, minimumOddsInput].forEach((input) => {
  input.addEventListener("input", updateCalculation);
  input.addEventListener("change", updateCalculation);
});

updateModeFields();
checkSetup();