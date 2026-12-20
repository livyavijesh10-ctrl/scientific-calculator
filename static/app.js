const exprEl = document.getElementById("expr");
const resultEl = document.getElementById("result");
const modeEl = document.getElementById("mode");

let expr = "";
let lastAnswer = "";
let angleMode = "deg";

function show() {
  exprEl.textContent = expr || "0";
}

async function calculate() {
  if (!expr) return;
  try {
    const response = await fetch("/api/calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ expression: expr, angle_mode: angleMode })
    });
    const data = await response.json();

    if (response.ok) {
      resultEl.textContent = "= " + data.result;
      resultEl.classList.remove("error");
      lastAnswer = data.result;
      loadHistory();
    } else {
      resultEl.textContent = data.error;
      resultEl.classList.add("error");
    }
  } catch (err) {
    resultEl.textContent = "Cannot reach server";
    resultEl.classList.add("error");
  }
}

document.querySelectorAll(".key").forEach(function (key) {
  key.addEventListener("click", function () {
    const value = key.dataset.value || key.textContent;

    if (value === "AC") {
      expr = "";
      resultEl.textContent = "";
    } else if (value === "⌫") {
      expr = expr.slice(0, -1);
    } else if (value === "=") {
      calculate();
    } else if (value === "Ans") {
      expr += lastAnswer;
    } else {
      expr += value;
    }
    show();
  });
});

modeEl.addEventListener("click", function () {
  angleMode = angleMode === "deg" ? "rad" : "deg";
  modeEl.textContent = angleMode.toUpperCase();
});
const historyEl = document.getElementById("history-list");
const clearHistoryBtn = document.getElementById("clear-history");

async function loadHistory() {
  const response = await fetch("/api/history");
  const items = await response.json();

  historyEl.innerHTML = "";

  if (items.length === 0) {
    historyEl.innerHTML = '<p class="empty">No history yet</p>';
    return;
  }

  items.forEach(function (item) {
    const row = document.createElement("div");
    row.className = "history-item";

    const text = document.createElement("div");
    text.className = "history-text";

    const exprLine = document.createElement("div");
    exprLine.className = "h-expr";
    exprLine.textContent = item.expression + " [" + item.angle_mode + "]";

    const resultLine = document.createElement("div");
    resultLine.className = "h-result";
    resultLine.textContent = "= " + item.result;

    text.appendChild(exprLine);
    text.appendChild(resultLine);

    // click a history item to put it back on the screen
    text.addEventListener("click", function () {
      expr = item.expression;
      show();
    });

    const del = document.createElement("button");
    del.className = "h-delete";
    del.textContent = "×";
    del.addEventListener("click", async function () {
      await fetch("/api/history/" + item.id, { method: "DELETE" });
      loadHistory();
    });

    row.appendChild(text);
    row.appendChild(del);
    historyEl.appendChild(row);
  });
}

clearHistoryBtn.addEventListener("click", async function () {
  await fetch("/api/history", { method: "DELETE" });
  loadHistory();
});

loadHistory();
