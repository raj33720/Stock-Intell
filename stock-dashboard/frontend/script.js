const DEFAULT_API_BASE = "http://127.0.0.1:8000";
const apiBase =
    window.location.protocol === "file:"
        ? DEFAULT_API_BASE
        : window.location.origin;

const state = {
    chart: null,
    companies: [],
    selectedSymbol: null,
    compareSymbol: "",
    rangeDays: 30,
};

const dom = {
    companyList: document.getElementById("company-list"),
    companyCount: document.getElementById("company-count"),
    selectedSymbol: document.getElementById("selected-symbol"),
    statusText: document.getElementById("status-text"),
    rangeSelect: document.getElementById("range-select"),
    compareSelect: document.getElementById("compare-select"),
    summaryGrid: document.getElementById("summary-grid"),
    compareGrid: document.getElementById("compare-grid"),
    predictionGrid: document.getElementById("prediction-grid"),
    gainersList: document.getElementById("gainers-list"),
    losersList: document.getElementById("losers-list"),
    chartFallback: document.getElementById("chart-fallback"),
};


document.addEventListener("DOMContentLoaded", async () => {
    attachEvents();
    await bootstrapDashboard();
});


function attachEvents() {
    dom.rangeSelect.addEventListener("change", async (event) => {
        state.rangeDays = Number(event.target.value);
        if (state.selectedSymbol) {
            await loadDashboard(state.selectedSymbol);
        }
    });

    dom.compareSelect.addEventListener("change", async (event) => {
        state.compareSymbol = event.target.value;
        if (state.selectedSymbol) {
            await loadDashboard(state.selectedSymbol);
        }
    });
}


async function bootstrapDashboard() {
    try {
        const companiesResponse = await fetchJson("/companies");
        state.companies = companiesResponse.companies;
        renderCompanyList();
        renderCompareOptions();
        await loadTopMovers();

        if (state.companies.length > 0) {
            await loadDashboard(state.companies[0]);
        } else {
            setStatus("No companies are available.");
        }
    } catch (error) {
        setStatus(error.message, true);
    }
}


async function loadDashboard(symbol) {
    state.selectedSymbol = symbol;
    dom.selectedSymbol.textContent = symbol;
    setStatus(`Loading ${symbol} analytics...`);
    highlightSelectedCompany();

    try {
        const requests = [
            fetchJson(`/data/${symbol}?days=${state.rangeDays}`),
            fetchJson(`/summary/${symbol}`),
            fetchJson(`/predict/${symbol}?days=5`),
        ];

        if (state.compareSymbol) {
            requests.push(fetchJson(`/compare?symbol1=${symbol}&symbol2=${state.compareSymbol}`));
            requests.push(fetchJson(`/data/${state.compareSymbol}?days=${state.rangeDays}`));
        }

        const [history, summary, prediction, compare, compareHistory] = await Promise.all(requests);

        renderChart(history.data, compareHistory ? compareHistory.data : [], symbol, state.compareSymbol);
        renderSummary(summary);
        renderPrediction(prediction);
        renderComparison(compare || null);

        setStatus(`Showing ${state.rangeDays} trading sessions for ${symbol}.`);
    } catch (error) {
        setStatus(error.message, true);
    }
}


function renderCompanyList() {
    dom.companyCount.textContent = String(state.companies.length);
    dom.companyList.innerHTML = "";

    state.companies.forEach((symbol) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "company-item";
        button.textContent = symbol;
        button.addEventListener("click", async () => {
            await loadDashboard(symbol);
        });
        dom.companyList.appendChild(button);
    });
}


function renderCompareOptions() {
    dom.compareSelect.innerHTML = '<option value="">None</option>';

    state.companies.forEach((symbol) => {
        const option = document.createElement("option");
        option.value = symbol;
        option.textContent = symbol;
        dom.compareSelect.appendChild(option);
    });
}


function highlightSelectedCompany() {
    Array.from(dom.companyList.children).forEach((element) => {
        element.classList.toggle("active", element.textContent === state.selectedSymbol);
    });

    Array.from(dom.compareSelect.options).forEach((option) => {
        option.disabled = option.value !== "" && option.value === state.selectedSymbol;
    });

    if (state.compareSymbol === state.selectedSymbol) {
        state.compareSymbol = "";
        dom.compareSelect.value = "";
    }
}


function renderChart(primaryData, secondaryData, primaryLabel, secondaryLabel) {
    if (typeof Chart === "undefined") {
        dom.chartFallback.classList.remove("hidden");
        return;
    }

    dom.chartFallback.classList.add("hidden");
    const labels = primaryData.map((point) => point.date);
    const secondaryMap = new Map(secondaryData.map((point) => [point.date, point.close]));

    const datasets = [
        {
            label: `${primaryLabel} Close`,
            data: primaryData.map((point) => point.close),
            borderColor: "#f97316",
            backgroundColor: "rgba(249, 115, 22, 0.16)",
            borderWidth: 3,
            tension: 0.32,
            fill: true,
        },
    ];

    if (secondaryLabel && secondaryData.length > 0) {
        datasets.push({
            label: `${secondaryLabel} Close`,
            data: labels.map((label) => secondaryMap.get(label) ?? null),
            borderColor: "#0f766e",
            backgroundColor: "rgba(15, 118, 110, 0.08)",
            borderWidth: 2,
            tension: 0.28,
            fill: false,
        });
    }

    const chartConfig = {
        type: "line",
        data: { labels, datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: {
                        color: "#e5e7eb",
                    },
                },
                tooltip: {
                    callbacks: {
                        label(context) {
                            return `${context.dataset.label}: ${formatInr(context.parsed.y)}`;
                        },
                    },
                },
            },
            scales: {
                x: {
                    ticks: { color: "#cbd5e1" },
                    grid: { color: "rgba(148, 163, 184, 0.15)" },
                },
                y: {
                    ticks: {
                        color: "#cbd5e1",
                        callback(value) {
                            return formatInr(value, 0);
                        },
                    },
                    grid: { color: "rgba(148, 163, 184, 0.15)" },
                },
            },
        },
    };

    if (state.chart) {
        state.chart.destroy();
    }

    const context = document.getElementById("price-chart").getContext("2d");
    state.chart = new Chart(context, chartConfig);
}


function renderSummary(summary) {
    const metrics = [
        ["52 Week High", currency(summary["52_week_high"])],
        ["52 Week Low", currency(summary["52_week_low"])],
        ["Average Close", currency(summary.average_close)],
        ["Latest Close", currency(summary.latest_close)],
        ["Latest Return", percentage(summary.latest_return)],
    ];

    dom.summaryGrid.innerHTML = metrics
        .map(
            ([label, value]) => `
                <div class="metric">
                    <span>${label}</span>
                    <strong>${value}</strong>
                </div>
            `,
        )
        .join("");
}


function renderComparison(compare) {
    if (!compare) {
        dom.compareGrid.className = "metric-grid empty-state";
        dom.compareGrid.textContent = "Choose a second company to compare.";
        return;
    }

    const metrics = [compare.primary, compare.secondary];
    dom.compareGrid.className = "metric-grid";
    dom.compareGrid.innerHTML = metrics
        .map(
            (item) => `
                <div class="metric comparison">
                    <span>${item.symbol}</span>
                    <strong>${currency(item.latest_close)}</strong>
                    <small>Avg Return: ${percentage(item.average_return)}</small>
                    <small>Volatility: ${percentage(item.volatility)}</small>
                </div>
            `,
        )
        .join("");
}


function renderPrediction(prediction) {
    dom.predictionGrid.innerHTML = prediction.predictions
        .map(
            (item) => `
                <div class="prediction-item">
                    <span>${item.date}</span>
                    <strong>${currency(item.predicted_close)}</strong>
                </div>
            `,
        )
        .join("");
}


async function loadTopMovers() {
    const movers = await fetchJson("/top-movers?limit=5");
    renderMoversList(dom.gainersList, movers.gainers);
    renderMoversList(dom.losersList, movers.losers);
}


function renderMoversList(container, items) {
    container.innerHTML = items
        .map(
            (item) => `
                <li>
                    <span>${item.symbol}</span>
                    <strong>${percentage(item.latest_return)}</strong>
                </li>
            `,
        )
        .join("");
}


async function fetchJson(path) {
    const response = await fetch(`${apiBase}${path}`);
    if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || `Request failed for ${path}`);
    }
    return response.json();
}


function setStatus(message, isError = false) {
    dom.statusText.textContent = message;
    dom.statusText.classList.toggle("error-text", isError);
}


function formatInr(value, maximumFractionDigits = 2) {
    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits,
    }).format(value);
}


function currency(value) {
    return formatInr(value, 2);
}


function percentage(value) {
    return `${(value * 100).toFixed(2)}%`;
}
