const refreshButton = document.querySelector("#refresh-button");
const feedStatus = document.querySelector("#feed-status");
const statusText = document.querySelector("#status-text");
const emptyMessage = document.querySelector("#empty-message");
const rowsContainer = document.querySelector("#opportunity-rows");
const marketCount = document.querySelector("#market-count");
const sportFilter = document.querySelector("#sport-filter");
const sportLabel = document.querySelector("#sport-label");
const bookmakerFilter = document.querySelector("#bookmaker-filter");
const snrFilterOperator = document.querySelector("#snr-filter-operator");
const snrFilterThreshold = document.querySelector("#snr-filter-threshold");
const backOddsFilterOperator = document.querySelector("#back-odds-filter-operator");
const backOddsFilterThreshold = document.querySelector("#back-odds-filter-threshold");
const liabilityFilterOperator = document.querySelector("#liability-filter-operator");
const liabilityFilterThreshold = document.querySelector("#liability-filter-threshold");
const mobileSort = document.querySelector("#mobile-sort");
const sortDirectionButton = document.querySelector("#sort-direction");
const sortButtons = [...document.querySelectorAll(".sort-button")];
const pagination = document.querySelector("#opportunity-pagination");
const previousPageButton = document.querySelector("#previous-page");
const nextPageButton = document.querySelector("#next-page");
const pageStatus = document.querySelector("#page-status");
const updatedAt = document.querySelector("#updated-at");
const apiUsage = document.querySelector("#api-usage");
const sportErrors = document.querySelector("#sport-errors");
const rankingNote = document.querySelector("#ranking-note");
const modeInputs = [...document.querySelectorAll('input[name="bet-type"]')];
const backOddsInput = document.querySelector("#back-odds-input");
const layOddsInput = document.querySelector("#lay-odds-input");
const stakeInput = document.querySelector("#stake-input");
const stakeLabel = document.querySelector("#stake-label");
const commissionInput = document.querySelector("#commission-input");
const selectionCard = document.querySelector("#selection-card");
const calculationResults = document.querySelector("#calculation-results");

const bookmakerIcons = {
  betfred_uk: "https://www.betfred.com/assets/favicons/favicon-32x32.png?ca819f2",
  williamhill: "https://apps.static-cs.williamhill.com/inter-splash/static/images/32x32.png",
  skybet: "https://skybet.com/tbd/assets/favicon-apple.png",
  virginbet: "https://www.virginbet.com/images/favicon/favicon-32x32.png",
  ladbrokes_uk: "https://scmedia.ladbrokes.com/$-$/ae98af5df6794c1ebea87a0db4a0e8f0.svg",
  boylesports: "https://www.boylesports.com/favicon.ico",
  paddypower: "https://www.paddypower.com/favicon.ico",
  betvictor: "https://www.betvictor.com/favicon.ico",
  livescorebet: "https://www.livescorebet.com/favicon.ico",
  sport888: "https://www.888sport.com/favicon.ico",
  betfair_ex_uk: "https://www.betfair.com/favicon.ico",
  betfair_sb_uk: "https://www.betfair.com/favicon.ico",
  betway: "https://betway.com/favicon.ico",
  casumo: "https://www.casumo.com/favicon.ico",
  coral: "https://sports.coral.co.uk/favicon.ico",
  grosvenor: "https://www.grosvenorcasinos.com/favicon.ico",
  leovegas: "https://www.leovegas.com/favicon.ico",
  matchbook: "https://www.matchbook.com/favicon.ico",
  unibet_uk: "https://www.unibet.co.uk/favicon.ico",
  smarkets: "https://smarkets.com/favicon.ico",
};

let opportunities = [];
let sports = [];
let selectedOpportunity = null;
let calculationRequest = 0;
let currentPage = 1;
let currentPageSize = window.matchMedia("(max-width: 760px)").matches ? 5 : 10;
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

function matchesThreshold(value, operator, threshold) {
  if (threshold === "") return true;
  const boundary = Number(threshold);
  if (!Number.isFinite(value) || !Number.isFinite(boundary)) return false;
  return operator === "over" ? value > boundary : value < boundary;
}

function visibleOpportunities() {
  const filtered = opportunities.filter((item) => (
    (bookmakerFilter.value === "all" || item.bookmaker === bookmakerFilter.value)
    && matchesThreshold(
      Number(item.free_bet_retention_percent),
      snrFilterOperator.value,
      snrFilterThreshold.value,
    )
    && matchesThreshold(
      Number(item.bookmaker_odds),
      backOddsFilterOperator.value,
      backOddsFilterThreshold.value,
    )
    && matchesThreshold(
      Number(estimateForMode(item).lay_liability),
      liabilityFilterOperator.value,
      liabilityFilterThreshold.value,
    )
  ));
  const accessors = {
    fixture: (item) => item.home_team && item.away_team
      ? `${item.home_team} v ${item.away_team}`
      : item.event_title,
    bookmaker: (item) => item.bookmaker,
    back: (item) => Number(item.bookmaker_odds),
    lay: (item) => Number(item.lay_odds),
    liability: (item) => Number(estimateForMode(item).lay_liability),
    net: (item) => Number(estimateForMode(item).guaranteed_profit),
    snr: (item) => Number(item.free_bet_retention_percent),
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
    pagination.hidden = true;
    const message = opportunities.length
      ? "No positions match the selected filters."
      : emptyMessage.textContent;
    rowsContainer.innerHTML = `<tr class="empty-row"><td colspan="7"><span class="empty-mark">&#8594;</span><span>${escapeHtml(message)}</span></td></tr>`;
    return;
  }

  const pageCount = Math.ceil(visible.length / currentPageSize);
  currentPage = Math.min(currentPage, pageCount);
  const firstItem = (currentPage - 1) * currentPageSize;
  const lastItem = Math.min(firstItem + currentPageSize, visible.length);
  pagination.hidden = pageCount <= 1;
  previousPageButton.disabled = currentPage === 1;
  nextPageButton.disabled = currentPage === pageCount;
  pageStatus.textContent = `Page ${currentPage} of ${pageCount} · Showing ${firstItem + 1}–${lastItem} of ${visible.length}`;

  rowsContainer.innerHTML = visible.slice(firstItem, lastItem).map((item) => {
    const isSelected = selectedOpportunity?.id === item.id;
    const estimate = estimateForMode(item);
    const isPositive = estimate.guaranteed_profit >= 0;
    const bookmakerIcon = bookmakerIcons[item.bookmaker_key];
    const hasParticipants = Boolean(item.home_team && item.away_team);
    const homeIsSelection = hasParticipants && item.outcome === item.home_team;
    const awayIsSelection = hasParticipants && item.outcome === item.away_team;
    const isDrawSelection = item.outcome.toLowerCase() === "draw";
    const selectionChip = isDrawSelection
      ? "Bet on Draw"
      : !hasParticipants
        ? `Bet on ${item.outcome}`
        : "";
    const eventName = hasParticipants
      ? `<span class="event-name"><span class="team-name ${homeIsSelection ? "selected-team" : ""}">${escapeHtml(item.home_team)}</span><span class="versus"> v </span><span class="team-name ${awayIsSelection ? "selected-team" : ""}">${escapeHtml(item.away_team)}</span></span>`
      : `<span class="event-name">${escapeHtml(item.event_title)}</span>`;
    const eventSub = sportFilter.value === "all" && item.sport_title
      ? `${escapeHtml(item.sport_title)} · ${escapeHtml(displayTime(item.commence_time))}`
      : escapeHtml(displayTime(item.commence_time));
    return `<tr class="opportunity-row" data-id="${escapeHtml(item.id)}" aria-selected="${isSelected}">
      <td>${eventName}<span class="event-sub">${eventSub}</span>${selectionChip ? `<span class="selection-chip">${escapeHtml(selectionChip)}</span>` : ""}</td>
      <td><span class="bookmaker-cell">${bookmakerIcon ? `<img class="bookmaker-icon" src="${escapeHtml(bookmakerIcon)}" alt="" aria-hidden="true">` : ""}<span class="bookmaker-name">${escapeHtml(item.bookmaker)}</span></span></td>
      <td><span class="odds-value">${Number(item.bookmaker_odds).toFixed(2)}</span></td>
      <td><span class="odds-value">${Number(item.lay_odds).toFixed(2)}</span></td>
      <td class="lay-values">${money(estimate.lay_stake)} / ${money(estimate.lay_liability)}</td>
      <td><span class="net-value ${isPositive ? "" : "negative"}">${isPositive ? "+" : ""}${money(estimate.guaranteed_profit)}</span></td>
      <td><span class="retention-value">${Number(item.free_bet_retention_percent).toFixed(1)}%</span></td>
    </tr>`;
  }).join("");

  rowsContainer.querySelectorAll(".bookmaker-icon").forEach((icon) => {
    icon.addEventListener("error", () => {
      icon.hidden = true;
    }, { once: true });
  });

  rowsContainer.querySelectorAll(".opportunity-row").forEach((row) => {
    row.addEventListener("click", () => {
      selectedOpportunity = opportunities.find((item) => item.id === row.dataset.id) ?? null;
      backOddsInput.value = Number(selectedOpportunity.bookmaker_odds).toFixed(2);
      layOddsInput.value = Number(selectedOpportunity.lay_odds).toFixed(2);
      renderRows();
      updateCalculation();
    });
  });
}

function handleOpportunityFilters() {
  currentPage = 1;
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
  currentPage = 1;
  renderRows();
  updateCalculation();
}

function renderCalculation(result) {
  const profitClass = result.guaranteed_profit >= 0 ? "" : "negative";

  selectionCard.hidden = true;
  calculationResults.hidden = false;
  calculationResults.innerHTML = `<div class="calc-heading"><span>Estimated guaranteed net</span><strong class="${profitClass}">${result.guaranteed_profit >= 0 ? "+" : ""}${money(result.guaranteed_profit)}</strong></div>
    <div class="calc-grid">
      <div class="calc-item"><span>Required Smarkets lay</span><strong>${money(result.lay_stake)}</strong></div>
      <div class="calc-item"><span>Lay liability</span><strong>${money(result.lay_liability)}</strong></div>
      <div class="calc-item"><span>If selection wins</span><strong>${money(result.profit_if_back_wins)}</strong></div>
      <div class="calc-item"><span>If selection loses</span><strong>${money(result.profit_if_back_loses)}</strong></div>
    </div>`;
}

async function updateCalculation() {
  const requestId = ++calculationRequest;
  const bookmakerOdds = Number(backOddsInput.value);
  const layOdds = Number(layOddsInput.value);
  const stake = Number(stakeInput.value);
  if (
    !backOddsInput.value
    || !layOddsInput.value
    || !stakeInput.value
    || !Number.isFinite(bookmakerOdds)
    || !Number.isFinite(layOdds)
    || !Number.isFinite(stake)
    || bookmakerOdds <= 1
    || layOdds <= 1
    || stake <= 0
  ) {
    calculationResults.hidden = true;
    selectionCard.hidden = false;
    if (backOddsInput.value || layOddsInput.value) {
      selectionCard.querySelector("p").textContent = "Enter odds above 1.00 and a stake greater than zero.";
    } else {
      selectionCard.querySelector("p").textContent = "Select a position or enter odds above to calculate the hedge.";
    }
    return;
  }

  const payload = {
    bookmaker_odds: bookmakerOdds,
    lay_odds: layOdds,
    stake,
    commission_percent: Number(commissionInput.value || 0),
    mode: selectedBetMode(),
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

function displaySportName(sport) {
  return sport.key === "soccer_epl" ? "Premier League (EPL)" : sport.title;
}

function displaySportGroup(group) {
  return group.toLowerCase() === "soccer" ? "Football" : group;
}

async function refreshOdds() {
  const allSportsSelected = sportFilter.value === "all";
  const selectedSport = sports.find((sport) => sport.key === sportFilter.value);
  if (!allSportsSelected && !selectedSport) {
    setStatus("Select a sport first", "error");
    return;
  }
  const sportTitle = allSportsSelected ? "all active sports" : selectedSport.title;
  const marketKey = selectedSport?.has_outrights ? "outrights" : "h2h";
  refreshButton.disabled = true;
  setStatus(`Refreshing ${sportTitle} odds`, "loading");
  emptyMessage.textContent = `Fetching current ${sportTitle} prices...`;
  if (!opportunities.length) renderRows();

  const query = new URLSearchParams({
    sport_key: allSportsSelected ? "all" : selectedSport.key,
    stake: stakeInput.value,
    commission_percent: commissionInput.value || "0",
  });
  if (!allSportsSelected) query.set("market_key", marketKey);

  try {
    const response = await fetch(`/api/events?${query}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load odds.");
    opportunities = data.opportunities;
    currentPage = 1;
    selectedOpportunity = opportunities.find((item) => item.id === selectedOpportunity?.id) ?? null;
    if (selectedOpportunity) {
      backOddsInput.value = Number(selectedOpportunity.bookmaker_odds).toFixed(2);
      layOddsInput.value = Number(selectedOpportunity.lay_odds).toFixed(2);
    }
    const errors = Array.isArray(data.errors) ? data.errors : [];
    const skippedSports = Array.isArray(data.skipped_sports) ? data.skipped_sports : [];
    const hasBatchIssues = errors.length > 0 || skippedSports.length > 0 || Boolean(data.stop_reason);
    emptyMessage.textContent = data.event_count
      ? "No matching positions yet. The feed may not list odds from every bookmaker or matching Smarkets lay prices for these events."
      : hasBatchIssues
        ? "No event data could be loaded. See the sport request errors above."
        : allSportsSelected
          ? "No active sports currently have event odds available."
          : `No ${selectedSport.title} events with odds are available right now.`;
    const errorSummary = errors.length
      ? `${errors.length} sport request${errors.length === 1 ? "" : "s"} failed: ${errors
        .slice(0, 3)
        .map((error) => error.detail === data.stop_reason
          ? error.sport_title
          : `${error.sport_title}: ${error.detail}`)
        .join(" | ")}${errors.length > 3 ? ` | and ${errors.length - 3} more` : ""}`
      : "";
    const stopSummary = data.stop_reason
      ? `${data.stop_reason}${skippedSports.length ? ` ${skippedSports.length} remaining sports were not requested.` : ""}`
      : skippedSports.length
        ? `${skippedSports.length} sports were not requested.`
        : "";
    sportErrors.hidden = !hasBatchIssues;
    sportErrors.textContent = [errorSummary, stopSummary].filter(Boolean).join(" ");
    sportErrors.title = [
      ...errors.map((error) => `${error.sport_title}: ${error.detail}`),
      ...skippedSports.map((sport) => `${sport.sport_title}: not requested`),
    ].join("\n");
    const updateTimestamps = data.opportunities
      .map((item) => Date.parse(item.bookmaker_updated_at))
      .filter(Number.isFinite);
    const latestUpdate = updateTimestamps.length
      ? new Date(Math.max(...updateTimestamps)).toISOString()
      : null;
    updatedAt.textContent = `${latestUpdate ? "Odds updated" : "Odds checked"} ${displayUpdateTime(latestUpdate || data.fetched_at)}`;
    const usage = [];
    if (data.requests_remaining !== null) usage.push(`${data.requests_remaining} credits remaining`);
    if (data.requests_used !== null) usage.push(`${data.requests_used} used`);
    if (data.requests_last !== null) {
      usage.push(allSportsSelected
        ? `batch ${data.requests_last} credits`
        : `last call ${data.requests_last}`);
    }
    apiUsage.textContent = usage.length ? `API quota: ${usage.join(" · ")}` : "API quota unavailable";
    const status = allSportsSelected
      ? `${data.successful_sports}/${data.sports_count} sports · ${data.event_count} events checked`
      : `${data.event_count} events checked`;
    const issueCounts = [
      errors.length ? `${errors.length} failed` : "",
      skippedSports.length ? `${skippedSports.length} skipped` : "",
    ].filter(Boolean);
    setStatus(
      [status, ...issueCounts.map((count) => `· ${count}`)].join(" "),
      hasBatchIssues ? "error" : "ready",
    );
    renderRows();
    if (selectedOpportunity) updateCalculation();
    else {
      calculationResults.hidden = true;
      selectionCard.hidden = false;
    }
  } catch (error) {
    opportunities = [];
    selectedOpportunity = null;
    currentPage = 1;
    emptyMessage.textContent = error.message;
    updatedAt.textContent = "Not refreshed";
    apiUsage.textContent = "API quota unavailable";
    sportErrors.hidden = true;
    sportErrors.textContent = "";
    setStatus("Feed unavailable", "error");
    renderRows();
    calculationResults.hidden = true;
    selectionCard.hidden = false;
  } finally {
    refreshButton.disabled = false;
  }
}

async function loadSports() {
  try {
    const response = await fetch("/api/sports");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load the provider's sports list.");
    if (!Array.isArray(data.sports)) throw new Error("The provider returned an invalid sports list.");
    sports = data.sports;
    if (!sports.length) throw new Error("The provider returned no sports.");

    sportFilter.replaceChildren();
    const activeSports = sports.filter((sport) => sport.active);
    const allOption = new Option(`All active sports (${activeSports.length})`, "all");
    sportFilter.append(allOption);
    const sportsByType = new Map();
    sports.forEach((sport) => {
      const type = displaySportGroup(sport.group || "Other sports");
      if (!sportsByType.has(type)) sportsByType.set(type, []);
      sportsByType.get(type).push(sport);
    });
    const sportTypes = [...sportsByType.keys()].sort((first, second) => {
      if (first.toLowerCase() === "soccer") return -1;
      if (second.toLowerCase() === "soccer") return 1;
      return first.localeCompare(second);
    });
    sportTypes.forEach((type) => {
      const items = sportsByType.get(type);
      items.sort((first, second) => {
        if (first.key === second.key) return 0;
        if (first.key === "soccer_epl") return -1;
        if (second.key === "soccer_epl") return 1;
        return Number(second.active) - Number(first.active)
          || first.title.localeCompare(second.title);
      });
      const group = document.createElement("optgroup");
      group.label = type;
      items.forEach((sport) => {
        const option = document.createElement("option");
        option.value = sport.key;
        option.textContent = `${displaySportName(sport)}${sport.active ? "" : " (off season)"}`;
        group.append(option);
      });
      sportFilter.append(group);
    });

    const defaultSport = sports.find((sport) => sport.key === "soccer_epl")
      ?? sports.find((sport) => sport.active)
      ?? sports[0];
    sportFilter.value = defaultSport.key;
    sportFilter.disabled = false;
    sportLabel.textContent = `${defaultSport.group ? `${displaySportGroup(defaultSport.group)} · ` : ""}${displaySportName(defaultSport)}`.toUpperCase();
    emptyMessage.textContent = `Select Refresh odds to load ${displaySportName(defaultSport)} prices.`;
    renderRows();
  } catch (error) {
    sportFilter.replaceChildren(new Option("Sports unavailable", ""));
    sportFilter.disabled = true;
    emptyMessage.textContent = error.message;
    setStatus("Sports unavailable", "error");
    renderRows();
  }
}

async function checkSetup() {
  try {
    const response = await fetch("/api/status");
    const data = await response.json();
    if (!data.api_key_configured) {
      setStatus("API key needed", "error");
      sportFilter.replaceChildren(new Option("API key required", ""));
      sportFilter.disabled = true;
      emptyMessage.textContent = "Add THE_ODDS_API_KEY or THE_ODDS_API_KEY_2 to your local .env file, then restart the app.";
      renderRows();
      return;
    }
    setStatus("Feed ready to refresh", "ready");
    await loadSports();
  } catch {
    setStatus("Could not check feed", "error");
  }
}

refreshButton.addEventListener("click", refreshOdds);
sportFilter.addEventListener("change", () => {
  const allSportsSelected = sportFilter.value === "all";
  const selectedSport = sports.find((sport) => sport.key === sportFilter.value);
  if (!allSportsSelected && !selectedSport) return;
  opportunities = [];
  selectedOpportunity = null;
  currentPage = 1;
  calculationRequest += 1;
  calculationResults.hidden = true;
  selectionCard.hidden = false;
  updatedAt.textContent = "Not refreshed";
  apiUsage.textContent = "API quota updates on refresh";
  sportErrors.hidden = true;
  sportErrors.textContent = "";
  const label = allSportsSelected
    ? `All active sports (${sports.filter((sport) => sport.active).length})`
    : `${selectedSport.group ? `${displaySportGroup(selectedSport.group)} · ` : ""}${displaySportName(selectedSport)}`;
  sportLabel.textContent = label.toUpperCase();
  emptyMessage.textContent = `Select Refresh odds to load ${
    allSportsSelected ? "active sports" : `${displaySportName(selectedSport)} prices`
  }.`;
  setStatus("Feed ready to refresh", "ready");
  renderRows();
});
bookmakerFilter.addEventListener("change", handleOpportunityFilters);
[snrFilterOperator, backOddsFilterOperator, liabilityFilterOperator].forEach((filter) => {
  filter.addEventListener("change", handleOpportunityFilters);
});
[snrFilterThreshold, backOddsFilterThreshold, liabilityFilterThreshold].forEach((filter) => {
  filter.addEventListener("input", handleOpportunityFilters);
});
previousPageButton.addEventListener("click", () => {
  if (currentPage > 1) {
    currentPage -= 1;
    renderRows();
  }
});
nextPageButton.addEventListener("click", () => {
  currentPage += 1;
  renderRows();
});
window.addEventListener("resize", () => {
  const pageSize = window.matchMedia("(max-width: 760px)").matches ? 5 : 10;
  if (pageSize !== currentPageSize) {
    currentPageSize = pageSize;
    currentPage = 1;
    renderRows();
  }
});
mobileSort.addEventListener("change", () => {
  if (sortState.key !== mobileSort.value) {
    sortState = { key: mobileSort.value, direction: mobileSort.value === "net" ? "desc" : "asc" };
    currentPage = 1;
    renderRows();
  }
});
sortDirectionButton.addEventListener("click", () => {
  sortState.direction = sortState.direction === "asc" ? "desc" : "asc";
  currentPage = 1;
  renderRows();
});
sortButtons.forEach((button) => {
  button.addEventListener("click", () => {
    if (sortState.key === button.dataset.sort) {
      sortState.direction = sortState.direction === "asc" ? "desc" : "asc";
    } else {
      sortState = { key: button.dataset.sort, direction: "asc" };
    }
    currentPage = 1;
    renderRows();
  });
});
modeInputs.forEach((input) => input.addEventListener("change", updateModeFields));
[backOddsInput, layOddsInput, stakeInput, commissionInput].forEach((input) => {
  input.addEventListener("input", updateCalculation);
  input.addEventListener("change", updateCalculation);
});

updateModeFields();
checkSetup();