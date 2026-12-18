// Helper functions shared by every page (needs jQuery).

const numberFormat = new Intl.NumberFormat("en-PK", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

// 150000 -> "Rs 150,000.00"
function money(value) {
  return "Rs " + numberFormat.format(value);
}

// Today's date as "YYYY-MM-DD" in local time (for <input type="date">).
function today() {
  return addDays(new Date(), 0);
}

function addDays(fromDate, days) {
  const d = new Date(fromDate);
  d.setDate(d.getDate() + days);
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${month}-${day}`;
}

// Prevent HTML injection when putting user text into tables.
function esc(text) {
  return $("<div>").text(text == null ? "" : text).html();
}

function statusBadge(status) {
  const cssClass = status.toLowerCase().replace(/\s+/g, "-");
  return `<span class="badge ${cssClass}">${esc(status)}</span>`;
}

// Read all inputs of a form into a plain object: {name: value, ...}
function formToObject($form) {
  const data = {};
  $form.serializeArray().forEach((field) => { data[field.name] = field.value; });
  return data;
}

// POST JSON to the API.
function apiPost(url, data) {
  return $.ajax({
    url: url,
    method: "POST",
    contentType: "application/json",
    data: JSON.stringify(data),
  });
}

function errorText(xhr) {
  return (xhr.responseJSON && xhr.responseJSON.error) || "Something went wrong. Is the server running?";
}

// Show a green/red message box above a form.
function showMessage($box, text, type) {
  $box.removeClass("success error").addClass(type).text(text).show();
  if (type === "success") {
    setTimeout(() => $box.fadeOut(), 3000);
  }
}

// Wire up a form: submit as JSON, show result, then call onSuccess.
function setupForm($form, url, onSuccess) {
  const $msg = $form.find(".message");
  $form.on("submit", function (event) {
    event.preventDefault();
    const $button = $form.find("button[type=submit]").prop("disabled", true);
    apiPost(url, formToObject($form))
      .done((saved) => onSuccess(saved, $msg))
      .fail((xhr) => showMessage($msg, errorText(xhr), "error"))
      .always(() => $button.prop("disabled", false));
  });
}

// Put rows in a table body, or a "nothing here" row if the list is empty.
function fillTable($tbody, items, rowHtml, emptyText) {
  if (items.length === 0) {
    const columns = $tbody.closest("table").find("thead th").length;
    $tbody.html(`<tr><td colspan="${columns}" class="empty">${esc(emptyText)}</td></tr>`);
    return;
  }
  $tbody.html(items.map(rowHtml).join(""));
}

// ---------------------------------------------------------------- Export

// Download any table on the page as a CSV file (opens in Excel).
// Columns marked .no-print (e.g. action buttons) are left out.
// Money cells ("Rs 1,500.00") are saved as plain numbers (1500.00)
// so Excel can add them up.
function exportTableToCsv(tableSelector, fileName) {
  const lines = [];
  $(tableSelector).find("tr").each(function () {
    const $cells = $(this).children("th, td").not(".no-print");
    if ($cells.length === 1 && $cells.hasClass("empty")) return; // "No data" row

    const values = [];
    $cells.each(function () {
      let text = $(this).text().replace(/\s+/g, " ").trim();
      if ($(this).hasClass("num")) text = text.replace(/^Rs\s*/, "").replace(/,/g, "");
      values.push(csvCell(text));
      // keep columns lined up when a cell spans several columns (footer totals)
      for (let i = 1; i < (this.colSpan || 1); i++) values.push("");
    });
    lines.push(values.join(","));
  });

  // \uFEFF (byte-order mark) tells Excel the file is UTF-8
  const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `${fileName}-${today()}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function csvCell(text) {
  // A value starting with = + - @ could run as a formula in Excel; make it plain text.
  if (/^[=+\-@]/.test(text) && !/^-?\d/.test(text) && text !== "-") text = "'" + text;
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

// Read a value from the page URL, e.g. ?invoice=3
function queryParam(name) {
  return new URLSearchParams(window.location.search).get(name);
}
