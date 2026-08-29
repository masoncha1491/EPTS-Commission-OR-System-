const dataStore = window.EPTS_AGENT_DATA || { agents: [], records: {} };

const TYPE_META = {
  personal_commission: {
    label: "Personal commission",
    description: "",
    kind: "commission",
  },
  renewal_commission: {
    label: "Renewal commission",
    description: "",
    kind: "commission",
  },
  overriding: {
    label: "Overriding",
    description: "",
    kind: "overriding",
  },
  renewal_overriding: {
    label: "Renewal overriding",
    description: "",
    kind: "overriding",
  },
};

const TYPE_ORDER = ["personal_commission", "renewal_commission", "overriding", "renewal_overriding"];

const state = {
  selectedAgentCode: null,
  monthPreset: "latest_1",
  customMonths: [],
  selectedTypes: [...TYPE_ORDER],
  mode: "statement",
};

const agentSearch = document.getElementById("agentSearch");
const monthPresetSelect = document.getElementById("monthPresetSelect");
const monthChooser = document.getElementById("monthChooser");
const typeChooser = document.getElementById("typeChooser");
const selectAllTypesBtn = document.getElementById("selectAllTypesBtn");
const clearTypesBtn = document.getElementById("clearTypesBtn");
const refreshDataBtn = document.getElementById("refreshDataBtn");
const masterUploadInput = document.getElementById("masterUploadInput");
const agentUploadInput = document.getElementById("agentUploadInput");
const uploadMasterBtn = document.getElementById("uploadMasterBtn");
const uploadAgentBtn = document.getElementById("uploadAgentBtn");
const deleteAllMasterBtn = document.getElementById("deleteAllMasterBtn");
const deleteAllAgentBtn = document.getElementById("deleteAllAgentBtn");
const sourceStatus = document.getElementById("sourceStatus");
const masterFileList = document.getElementById("masterFileList");
const agentFileList = document.getElementById("agentFileList");
const searchBtn = document.getElementById("searchBtn");
const statementModeBtn = document.getElementById("statementModeBtn");
const creditModeBtn = document.getElementById("creditModeBtn");
const printBtn = document.getElementById("printBtn");
const matchList = document.getElementById("matchList");
const resultRoot = document.getElementById("resultRoot");
const datalist = document.getElementById("agentList");
const documentManagementPanel = document.getElementById("documentManagementPanel") || document.querySelector(".management-panel");
const reportPanel = document.querySelector(".report-panel");

function ensureSourceUpdateTopButton() {
  const heroActions = document.querySelector(".hero-actions");
  if (!heroActions) return null;

  let button = document.getElementById("sourceUpdateBtn");
  if (button) return button;

  button = document.createElement("button");
  button.id = "sourceUpdateBtn";
  button.type = "button";
  button.className = "secondary-btn";
  button.textContent = "Source document update";
  heroActions.insertBefore(button, heroActions.firstChild);
  return button;
}

const sourceUpdateBtn = ensureSourceUpdateTopButton();

function setWorkspaceView(view) {
  const showDocuments = view === "documents";
  if (documentManagementPanel) {
    documentManagementPanel.style.display = showDocuments ? "" : "none";
  }
  if (reportPanel) {
    reportPanel.style.display = showDocuments ? "none" : "";
  }
  if (matchList) {
    matchList.style.display = showDocuments ? "none" : "";
  }
  if (resultRoot) {
    resultRoot.style.display = showDocuments ? "none" : "";
  }

  if (sourceUpdateBtn) {
    sourceUpdateBtn.classList.toggle("active", showDocuments);
  }
  if (statementModeBtn) {
    statementModeBtn.classList.toggle("active", !showDocuments && state.mode === "statement");
  }
  if (creditModeBtn) {
    creditModeBtn.classList.toggle("active", !showDocuments && state.mode === "credit");
  }
  if (printBtn) {
    printBtn.style.display = showDocuments ? "none" : "";
  }
  document.body.setAttribute("data-workspace-view", showDocuments ? "documents" : "report");
}

function normalizeHeroActionsLayout() {
  const heroActions = document.querySelector(".hero-actions");
  if (!heroActions || !sourceUpdateBtn || !statementModeBtn || !creditModeBtn || !printBtn) return;

  let managementGroup = heroActions.querySelector(".hero-action-group.management");
  if (!managementGroup) {
    managementGroup = document.createElement("div");
    managementGroup.className = "hero-action-group management";
  }

  let reportGroup = heroActions.querySelector(".hero-action-group.report");
  if (!reportGroup) {
    reportGroup = document.createElement("div");
    reportGroup.className = "hero-action-group report";
  }

  managementGroup.appendChild(sourceUpdateBtn);
  reportGroup.appendChild(statementModeBtn);
  reportGroup.appendChild(creditModeBtn);
  reportGroup.appendChild(printBtn);

  heroActions.innerHTML = "";
  heroActions.appendChild(managementGroup);
  heroActions.appendChild(reportGroup);
}

function money(value) {
  return Number(value || 0).toLocaleString("en-MY", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function uniqueSorted(values) {
  return [...new Set(values.filter(Boolean))].sort((a, b) => b.localeCompare(a));
}

function uniqueYearHints(items) {
  return uniqueSorted(
    items.flatMap((item) =>
      String(item.premium_year_hint || "")
        .split(",")
        .map((value) => value.trim())
        .filter(Boolean)
    )
  );
}

function getAgentRecord(agentCode) {
  return dataStore.records[agentCode] || null;
}

function getAgentMatches(query) {
  const normalized = query.trim().toUpperCase();
  if (!normalized) {
    return dataStore.agents.slice(0, 12);
  }
  const exact = dataStore.agents.find(
    (agent) => agent.agent_code === normalized || agent.display_name.toUpperCase() === normalized
  );
  if (exact) {
    return [exact];
  }
  return dataStore.agents.filter((agent) => agent.search_text.includes(normalized)).slice(0, 20);
}

function getAvailableMonths(agentCode) {
  const record = getAgentRecord(agentCode);
  return record ? Object.keys(record.months).sort((a, b) => b.localeCompare(a)) : [];
}

function getMonthsFromPreset(availableMonths, preset, customMonths) {
  if (!availableMonths.length) return [];
  if (preset === "whole_year") return [...availableMonths];
  if (preset === "latest_3") return availableMonths.slice(0, 3);
  if (preset === "latest_2") return availableMonths.slice(0, 2);
  if (preset === "custom") {
    const selected = availableMonths.filter((month) => customMonths.includes(month));
    return selected.length ? selected : availableMonths.slice(0, 1);
  }
  return availableMonths.slice(0, 1);
}

function populateDatalist() {
  datalist.innerHTML = dataStore.agents
    .map((agent) => `<option value="${escapeHtml(agent.agent_code)}">${escapeHtml(agent.display_name)}</option>`)
    .join("");
}

function populateMonthChooser(agentCode) {
  const availableMonths = getAvailableMonths(agentCode);
  if (!availableMonths.length) {
    monthChooser.innerHTML = `<div class="selection-chip">No month data</div>`;
    return;
  }

  if (!state.customMonths.length) {
    state.customMonths = availableMonths.slice(0, 1);
  } else {
    state.customMonths = state.customMonths.filter((month) => availableMonths.includes(month));
    if (!state.customMonths.length) {
      state.customMonths = availableMonths.slice(0, 1);
    }
  }

  const visibleSelectedMonths = getMonthsFromPreset(availableMonths, state.monthPreset, state.customMonths);

  monthChooser.innerHTML = availableMonths
    .map((month) => {
      const checked = visibleSelectedMonths.includes(month);
      return `
        <label class="selection-chip ${checked ? "active" : ""}">
          <input type="checkbox" value="${escapeHtml(month)}" ${checked ? "checked" : ""}>
          <span>${escapeHtml(month)}</span>
        </label>
      `;
    })
    .join("");

  monthChooser.querySelectorAll('input[type="checkbox"]').forEach((checkbox) => {
    checkbox.addEventListener("change", (event) => {
      const month = event.target.value;
      if (event.target.checked) {
        state.customMonths = uniqueSorted([...state.customMonths, month]);
      } else {
        state.customMonths = state.customMonths.filter((item) => item !== month);
      }
      state.monthPreset = "custom";
      monthPresetSelect.value = "custom";
      populateMonthChooser(agentCode);
      rerenderCurrent();
    });
  });
}

function populateTypeChooser() {
  typeChooser.innerHTML = TYPE_ORDER
    .map((typeKey) => {
      const checked = state.selectedTypes.includes(typeKey);
      return `
        <label class="selection-chip ${checked ? "active" : ""}">
          <input type="checkbox" value="${escapeHtml(typeKey)}" ${checked ? "checked" : ""}>
          <span>${escapeHtml(TYPE_META[typeKey].label)}</span>
        </label>
      `;
    })
    .join("");

  typeChooser.querySelectorAll('input[type="checkbox"]').forEach((checkbox) => {
    checkbox.addEventListener("change", (event) => {
      const typeKey = event.target.value;
      if (event.target.checked) {
        state.selectedTypes = TYPE_ORDER.filter((item) => item === typeKey || state.selectedTypes.includes(item));
      } else {
        state.selectedTypes = state.selectedTypes.filter((item) => item !== typeKey);
      }
      populateTypeChooser();
      rerenderCurrent();
    });
  });
}

function aggregateAgentData(agentCode, monthsToUse) {
  const record = getAgentRecord(agentCode);
  if (!record) return null;

  const summary = {
    total_commission: 0,
    renewal_commission: 0,
    nonrenewal_commission: 0,
    self_case_credit: 0,
    total_overriding: 0,
    renewal_overriding: 0,
    nonrenewal_overriding: 0,
  };

  const commissionDetails = [];
  const overridingDetails = [];

  monthsToUse.forEach((month) => {
    const monthRecord = record.months[month];
    if (!monthRecord) return;
    monthRecord.commission_details.forEach((item) => commissionDetails.push(item));
    monthRecord.overriding_details.forEach((item) => overridingDetails.push(item));
  });

  commissionDetails.forEach((item) => {
    const amount = Number(item.credit || 0);
    summary.total_commission += amount;
    summary.self_case_credit += item.is_self_case === "Y" ? amount : 0;
    if (item.is_renewal_hint === "Y") {
      summary.renewal_commission += amount;
    } else {
      summary.nonrenewal_commission += amount;
    }
  });

  overridingDetails.forEach((item) => {
    const amount = Number(item.net_amount || 0);
    summary.total_overriding += amount;
    if (item.is_renewal === "Y") {
      summary.renewal_overriding += amount;
    } else {
      summary.nonrenewal_overriding += amount;
    }
  });

  return {
    agent_code: record.agent_code,
    agent_name: record.agent_name,
    display_name: record.display_name,
    usedMonths: monthsToUse,
    summary,
    commissionDetails: commissionDetails.sort((a, b) => {
      if (a.statement_month !== b.statement_month) return b.statement_month.localeCompare(a.statement_month);
      return a.policy_no.localeCompare(b.policy_no);
    }),
    overridingDetails: overridingDetails.sort((a, b) => {
      if (a.statement_month !== b.statement_month) return b.statement_month.localeCompare(a.statement_month);
      if (a.section !== b.section) return a.section.localeCompare(b.section);
      return a.policy_no.localeCompare(b.policy_no);
    }),
  };
}

function buildView(agentData, selectedTypes) {
  const personalCommission = agentData.commissionDetails.filter((item) => item.is_renewal_hint !== "Y");
  const renewalCommission = agentData.commissionDetails.filter((item) => item.is_renewal_hint === "Y");
  const overriding = agentData.overridingDetails.filter((item) => item.is_renewal !== "Y");
  const renewalOverriding = agentData.overridingDetails.filter((item) => item.is_renewal === "Y");

  const buckets = {
    personal_commission: {
      meta: TYPE_META.personal_commission,
      items: personalCommission,
      total: personalCommission.reduce((sum, item) => sum + Number(item.credit || 0), 0),
      headline: "Personal commission total",
      extra: "",
    },
    renewal_commission: {
      meta: TYPE_META.renewal_commission,
      items: renewalCommission,
      total: renewalCommission.reduce((sum, item) => sum + Number(item.credit || 0), 0),
      headline: "Renewal commission total",
      extra: "",
    },
    overriding: {
      meta: TYPE_META.overriding,
      items: overriding,
      total: overriding.reduce((sum, item) => sum + Number(item.net_amount || 0), 0),
      headline: "Overriding total",
      extra: [
        overriding.some((item) => item.section === "personal_or") ? "Personal OR" : "",
        overriding.some((item) => item.section === "direct_or") ? "Direct OR" : "",
        overriding.some((item) => item.section === "indirect_or") ? "Indirect OR" : "",
      ].filter(Boolean).join(", ") || "No rows",
    },
    renewal_overriding: {
      meta: TYPE_META.renewal_overriding,
      items: renewalOverriding,
      total: renewalOverriding.reduce((sum, item) => sum + Number(item.net_amount || 0), 0),
      headline: "Renewal overriding total",
      extra: "",
    },
  };

  const orderedSelection = TYPE_ORDER.filter((typeKey) => selectedTypes.includes(typeKey));
  const sections = orderedSelection.map((typeKey) => ({
    typeKey,
    kind: buckets[typeKey].meta.kind,
    title: `${buckets[typeKey].meta.label} statement`,
    note: buckets[typeKey].meta.description,
    items: buckets[typeKey].items,
    total: buckets[typeKey].total,
  }));
  const creditLines = orderedSelection.map((typeKey) => [buckets[typeKey].meta.label, buckets[typeKey].total, buckets[typeKey].extra]);
  const selectedLabels = orderedSelection.map((typeKey) => buckets[typeKey].meta.label);

  return {
    selectedTypes: orderedSelection,
    selectedLabels,
    description: orderedSelection.length
      ? `Showing ${selectedLabels.join(", ")}.`
      : "No commission type selected.",
    sections,
    creditLines,
    headlineTotal: creditLines.reduce((sum, line) => sum + Number(line[1] || 0), 0),
    headlineLabel: orderedSelection.length > 1 ? "Selected commission types total" : (orderedSelection[0] ? buckets[orderedSelection[0]].headline : "Total"),
  };
}

function renderMatchList(matches) {
  if (!matches.length) {
    matchList.innerHTML = `<div class="match-chip">No matching agent found.</div>`;
    return;
  }
  matchList.innerHTML = matches
    .map(
      (agent) => `
        <button class="match-chip" type="button" data-agent-code="${escapeHtml(agent.agent_code)}">
          ${escapeHtml(agent.agent_code)} · ${escapeHtml(agent.display_name)}
        </button>
      `
    )
    .join("");

  matchList.querySelectorAll("[data-agent-code]").forEach((button) => {
    button.addEventListener("click", () => {
      agentSearch.value = button.dataset.agentCode;
      runSearch(button.dataset.agentCode);
    });
  });
}

function setSourceStatus(message, isError = false) {
  sourceStatus.textContent = message;
  sourceStatus.style.color = isError ? "#b42318" : "";
}

function renderSourceFileItems(items, documentType) {
  if (!items.length) {
    return `<div class="source-file-item"><strong>No files yet</strong><span class="muted">Upload PDF files to start.</span></div>`;
  }
  return items
    .map(
      (item) => `
        <div class="source-file-item">
          <div class="source-file-meta">
            <strong>${escapeHtml(item.name)}</strong>
            <span class="muted">${escapeHtml(item.modified_at)} · ${escapeHtml((item.size / 1024).toFixed(1))} KB</span>
          </div>
          <div class="source-file-actions">
            <button class="danger-btn delete-file-btn" type="button" data-document-type="${escapeHtml(documentType)}" data-file-name="${escapeHtml(item.name)}">Delete</button>
          </div>
        </div>
      `
    )
    .join("");
}

function bindDeleteButtons() {
  document.querySelectorAll(".delete-file-btn").forEach((button) => {
    button.addEventListener("click", () => {
      deleteSourceFiles(button.dataset.documentType, button.dataset.fileName);
    });
  });
}

function renderSourceSummary(summary) {
  masterFileList.innerHTML = renderSourceFileItems(summary.master_lists || [], "master");
  agentFileList.innerHTML = renderSourceFileItems(summary.agent_statements || [], "agent");
  bindDeleteButtons();
}

async function loadSourceSummary() {
  setSourceStatus("Loading source document summary...");
  try {
    const response = await fetch("/api/source-summary");
    if (!response.ok) throw new Error("Unable to load source summary.");
    const payload = await response.json();
    renderSourceSummary(payload);
    setSourceStatus("Source document summary loaded.");
  } catch (error) {
    setSourceStatus(`Unable to load source summary: ${error.message}`, true);
  }
}

async function uploadSourceFiles(documentType, inputElement) {
  const files = Array.from(inputElement.files || []);
  if (!files.length) {
    setSourceStatus("Please choose at least one PDF file before uploading.", true);
    return;
  }

  const formData = new FormData();
  formData.append("document_type", documentType);
  files.forEach((file) => formData.append("files", file));
  setSourceStatus(`Uploading ${files.length} file(s)...`);

  try {
    const response = await fetch("/api/upload", {
      method: "POST",
      body: formData,
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error || "Upload failed.");
    }
    inputElement.value = "";
    setSourceStatus(payload.message || "Upload completed.");
    renderSourceSummary(payload.summary || {});
  } catch (error) {
    setSourceStatus(`Upload failed: ${error.message}`, true);
  }
}

async function deleteSourceFiles(documentType, fileName = "", deleteAll = false) {
  const confirmText = deleteAll
    ? `Delete all ${documentType === "master" ? "master list" : "agent statement"} files?`
    : `Delete file ${fileName}?`;
  if (!window.confirm(confirmText)) return;

  setSourceStatus(deleteAll ? "Deleting files..." : `Deleting ${fileName}...`);
  try {
    const response = await fetch("/api/delete", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        document_type: documentType,
        file_name: fileName,
        delete_all: deleteAll,
      }),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error || "Delete failed.");
    }
    setSourceStatus(payload.message || "Delete completed.");
    renderSourceSummary(payload.summary || {});
  } catch (error) {
    setSourceStatus(`Delete failed: ${error.message}`, true);
  }
}

async function refreshReportData() {
  setSourceStatus("Refreshing report data. This may take a little while...");
  try {
    const response = await fetch("/api/refresh", {
      method: "POST",
    });
    const payload = await response.json();
    if (!response.ok || !payload.ok) {
      throw new Error(payload.stderr || payload.error || "Refresh failed.");
    }
    setSourceStatus(payload.stdout || "Report data refreshed successfully.");
    renderSourceSummary(payload.summary || {});
    window.location.reload();
  } catch (error) {
    setSourceStatus(`Refresh failed: ${error.message}`, true);
  }
}

function renderMetrics(agentData, view, monthLabel) {
  const cards = [];
  if (!view.selectedTypes.length) {
    cards.push(["Commission types", "0", "Select at least one commission type"]);
  } else {
    view.creditLines.forEach(([label, value, extra]) => {
      cards.push([label, money(value), typeof extra === "string" ? extra : ""]);
    });
  }
  cards.push(["Months used", `${agentData.usedMonths.length}`, monthLabel]);

  return `
    <section class="metric-grid">
      ${cards
        .slice(0, 4)
        .map(
          ([label, value, note]) => `
            <article class="metric-card">
              <p class="metric-label">${escapeHtml(label)}</p>
              <p class="metric-value">${escapeHtml(value)}</p>
              <p class="metric-note">${escapeHtml(note)}</p>
            </article>
          `
        )
        .join("")}
    </section>
  `;
}

function renderTable(headers, rows, emptyText) {
  if (!rows.length) {
    return `<div class="note-card"><p>${escapeHtml(emptyText)}</p></div>`;
  }

  const getColumnClass = (header) => {
    const classes = [];
    if (header.number) classes.push("number");
    if (header.className) classes.push(header.className);
    return classes.join(" ");
  };

  return `
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            ${headers.map((header) => `<th class="${getColumnClass(header)}">${escapeHtml(header.label)}</th>`).join("")}
          </tr>
        </thead>
        <tbody>
          ${rows
            .map(
              (row) => `
                <tr>
                  ${headers.map((header) => `<td class="${getColumnClass(header)}">${escapeHtml(row[header.key] ?? "")}</td>`).join("")}
                </tr>
              `
            )
            .join("")}
        </tbody>
      </table>
    </div>
  `;
}

function mapCommissionRows(items) {
  return items.map((item) => ({
    statement_month: item.statement_month,
    policy_no: item.policy_no,
    customer_name: item.customer_name || "",
    product_type: item.product_type,
    premium_year_hint: item.premium_year_hint || "",
    credit: money(item.credit),
  }));
}

function mapOverridingRows(items) {
  return items.map((item) => ({
    statement_month: item.statement_month,
    section: item.section.replace(/_/g, " "),
    policy_no: item.policy_no,
    customer_name: item.customer_name || "",
    product_type: item.product_type,
    premium_year: item.premium_year,
    net_amount: money(item.net_amount),
  }));
}

function renderStatementSection(section) {
  if (section.kind === "commission") {
    return `
      <section style="margin-top:18px;">
        <div class="section-heading">
          <h3>${escapeHtml(section.title)}</h3>
          ${section.note ? `<p>${escapeHtml(section.note)}</p>` : ""}
        </div>
        ${renderTable(
          [
            { key: "statement_month", label: "Month", className: "col-month" },
            { key: "policy_no", label: "Policy no.", className: "col-policy" },
            { key: "customer_name", label: "Customer name", className: "col-customer" },
            { key: "product_type", label: "Type", className: "col-type" },
            { key: "premium_year_hint", label: "Premium year", className: "col-premium-year" },
            { key: "credit", label: "Credit", number: true, className: "col-credit" },
          ],
          mapCommissionRows(section.items),
          "No commission rows found for the selected commission type."
        )}
      </section>
    `;
  }

  return `
    <section style="margin-top:18px;">
      <div class="section-heading">
        <h3>${escapeHtml(section.title)}</h3>
        ${section.note ? `<p>${escapeHtml(section.note)}</p>` : ""}
      </div>
      ${renderTable(
        [
          { key: "statement_month", label: "Month", className: "col-month" },
          { key: "section", label: "Section", className: "col-section" },
          { key: "policy_no", label: "Policy no.", className: "col-policy" },
          { key: "customer_name", label: "Customer name", className: "col-customer" },
          { key: "premium_year", label: "Premium year", className: "col-premium-year" },
          { key: "net_amount", label: "Net OR", number: true, className: "col-credit" },
        ],
        mapOverridingRows(section.items),
        "No overriding rows found for the selected commission type."
      )}
    </section>
  `;
}

function renderStatementView(view) {
  return `
    <section class="statement-block ${state.mode === "credit" ? "hidden" : ""}">
      <div class="section-heading">
        <h3>Statement form</h3>
      </div>
      ${
        view.sections.length
          ? view.sections.map((section) => renderStatementSection(section)).join("")
          : `<div class="note-card"><p>Select at least one commission type.</p></div>`
      }
    </section>
  `;
}

function renderCreditView(agentData, view, monthLabel) {
  return `
    <section class="credit-block ${state.mode === "statement" ? "hidden" : ""}">
      <div class="section-heading">
        <h3>Credit form</h3>
      </div>
      <div class="credit-sheet">
        <div class="credit-sheet-header">
          <div>
            <h3>EPTS credit statement</h3>
            <p>${escapeHtml(agentData.display_name)} (${escapeHtml(agentData.agent_code)})</p>
            <p>${escapeHtml(view.selectedLabels.join(", ") || "No commission type selected")}</p>
          </div>
          <div>
            <p><strong>Period</strong></p>
            <p>${escapeHtml(monthLabel)}</p>
          </div>
        </div>

        <div class="credit-lines">
          ${
            view.creditLines.length
              ? view.creditLines
                  .map(
                    ([label, value, extra]) => `
                      <div class="credit-line">
                        <div class="label">${escapeHtml(label)}${extra ? `<div class="muted">${escapeHtml(extra)}</div>` : ""}</div>
                        <div class="value">${money(value)}</div>
                      </div>
                    `
                  )
                  .join("")
              : `<div class="credit-line"><div class="label">No commission type selected</div><div class="value">0.00</div></div>`
          }
          <div class="credit-line total">
            <div class="label">${escapeHtml(view.headlineLabel)}</div>
            <div class="value">${money(view.headlineTotal)}</div>
          </div>
        </div>

        <div class="credit-foot">
          <div class="signature-box">
            <strong>Prepared by</strong>
            <span class="muted">EPTS commission system</span>
          </div>
          <div class="signature-box">
            <strong>Acknowledged by agent</strong>
            <span class="muted">Signature / date</span>
          </div>
        </div>
      </div>
    </section>
  `;
}

function formatMonthLabel(usedMonths) {
  if (!usedMonths.length) return "No month selected";
  if (state.monthPreset === "whole_year") return `Whole year (${usedMonths.join(", ")})`;
  if (state.monthPreset === "latest_3") return `Latest 3 months (${usedMonths.join(", ")})`;
  if (state.monthPreset === "latest_2") return `Latest 2 months (${usedMonths.join(", ")})`;
  if (state.monthPreset === "custom") return `Custom months (${usedMonths.join(", ")})`;
  return `Latest 1 month (${usedMonths.join(", ")})`;
}

function renderResult(agentData) {
  const view = buildView(agentData, state.selectedTypes);
  const monthLabel = formatMonthLabel(agentData.usedMonths);
  const activeViewHtml =
    state.mode === "credit"
      ? renderCreditView(agentData, view, monthLabel)
      : renderStatementView(view);

  resultRoot.innerHTML = `
    <article class="result-card" data-mode="${escapeHtml(state.mode)}">
      <header class="result-header">
        <div>
          <h2>${escapeHtml(agentData.display_name)}</h2>
          <p>Agent code: ${escapeHtml(agentData.agent_code)}</p>
          <p>Period: ${escapeHtml(monthLabel)}</p>
          <p>Commission type: ${escapeHtml(view.selectedLabels.join(", ") || "None selected")}</p>
        </div>
      </header>
      ${renderMetrics(agentData, view, monthLabel)}
      ${activeViewHtml}
    </article>
  `;
}

function runSearch(forcedValue) {
  const query = (forcedValue || agentSearch.value || "").trim();
  const matches = getAgentMatches(query);
  renderMatchList(matches);
  if (!matches.length) {
    resultRoot.innerHTML = `
      <section class="empty-state">
        <h2>No matching agent found</h2>
        <p>Try a code like 723136 or a name like LIM SIEW LAN.</p>
      </section>
    `;
    return;
  }

  const selected = matches[0];
  state.selectedAgentCode = selected.agent_code;
  populateMonthChooser(selected.agent_code);
  rerenderCurrent();
}

function rerenderCurrent() {
  if (!state.selectedAgentCode) return;
  const availableMonths = getAvailableMonths(state.selectedAgentCode);
  const monthsToUse = getMonthsFromPreset(availableMonths, state.monthPreset, state.customMonths);
  const agentData = aggregateAgentData(state.selectedAgentCode, monthsToUse);
  if (agentData) renderResult(agentData);
}

searchBtn.addEventListener("click", () => runSearch());
agentSearch.addEventListener("keydown", (event) => {
  if (event.key === "Enter") runSearch();
});

monthPresetSelect.addEventListener("change", (event) => {
  state.monthPreset = event.target.value;
  if (state.selectedAgentCode) populateMonthChooser(state.selectedAgentCode);
  rerenderCurrent();
});

selectAllTypesBtn.addEventListener("click", () => {
  state.selectedTypes = [...TYPE_ORDER];
  populateTypeChooser();
  rerenderCurrent();
});

clearTypesBtn.addEventListener("click", () => {
  state.selectedTypes = [];
  populateTypeChooser();
  rerenderCurrent();
});

uploadMasterBtn.addEventListener("click", () => uploadSourceFiles("master", masterUploadInput));
uploadAgentBtn.addEventListener("click", () => uploadSourceFiles("agent", agentUploadInput));
refreshDataBtn.addEventListener("click", refreshReportData);
deleteAllMasterBtn.addEventListener("click", () => deleteSourceFiles("master", "", true));
deleteAllAgentBtn.addEventListener("click", () => deleteSourceFiles("agent", "", true));

statementModeBtn.addEventListener("click", () => {
  state.mode = "statement";
  setWorkspaceView("report");
  rerenderCurrent();
});

creditModeBtn.addEventListener("click", () => {
  state.mode = "credit";
  setWorkspaceView("report");
  rerenderCurrent();
});

printBtn.addEventListener("click", () => window.print());
sourceUpdateBtn.addEventListener("click", () => {
  setWorkspaceView("documents");
});

populateDatalist();
populateTypeChooser();
normalizeHeroActionsLayout();
setWorkspaceView("report");
resultRoot.innerHTML = `
  <section class="empty-state">
    <h2>Search an agent to start</h2>
    <p>The page supports real multiple selection for both month and commission type, and you can now update source PDFs and refresh the report directly from the portal.</p>
  </section>
`;
renderMatchList(dataStore.agents.slice(0, 12));
loadSourceSummary();
