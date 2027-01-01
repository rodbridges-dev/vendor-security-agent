// Shows the recorded agent runs, and lets a visitor start a live one.
// Each recording is a JSON file in recordings/.

const onMyComputer = location.hostname === "localhost";
const SERVER = onMyComputer
  ? "http://localhost:8000"
  : "https://investigation-platform-api-353128179004.us-central1.run.app";

// Make an HTML element with a class and some text.
function make(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

// "search_vendor_documents" reads better as "search vendor documents".
function readable(toolName) {
  return toolName.replaceAll("_", " ");
}

// Make a "click to open" section with a list of paragraphs inside.
function makeDetails(title, paragraphs) {
  const details = make("details", "", "");
  details.append(make("summary", "", title));
  for (const text of paragraphs) {
    details.append(make("p", "document", text));
  }
  return details;
}

// One tool call is one row: what the agent asked, what Eric AI said, what came back.
function showToolCall(step) {
  const agent = make("div", "agent", "");
  agent.append(make("b", "", "Agent asks to " + readable(step.tool)));
  agent.append(make("p", "", "Search: “" + step.inputs.query + "”"));

  const eric = make("div", "eric", "");
  eric.append(make("b", "eric-ai", "Eric AI"));
  eric.append(step.allowed_by_eric ? make("span", "pill yes", "Allowed") : make("span", "pill no", "Denied"));
  eric.append(make("p", "", step.eric_reason));

  const tool = make("div", "tool", "");
  if (step.allowed_by_eric) {
    tool.append(make("b", "", "Tool runs"));
    const texts = step.evidence.map((item) => item.text);
    tool.append(makeDetails("Read what it found", texts));
  } else {
    tool.append(make("b", "", "Tool never runs"));
  }

  const row = make("div", step.allowed_by_eric ? "call" : "call denied", "");
  row.append(agent, eric, tool);
  return row;
}

// Green, red or gray, using the class names in style.css.
function statusColor(status) {
  if (status === "Supported") return "yes";
  if (status === "Not supported") return "no";
  return "unsure";
}

function showReport(report) {
  const box = make("div", "outcome", "");
  box.append(make("h4", "", "The agent writes its report"));
  box.append(make("p", "", report.summary));

  for (const finding of report.findings) {
    const row = make("div", "finding", "");
    row.append(make("span", "pill " + statusColor(finding.status), finding.status));
    row.append(make("b", "", finding.title));
    row.append(make("p", "", finding.evidence));
    box.append(row);
  }

  box.append(makeDetails("Recommendations", report.recommendations));
  box.append(make("p", "note",
    "This is the agent’s own output, unedited, and it can be wrong. When a " +
    "document doesn’t settle a requirement, the status should be “Cannot be " +
    "determined”, but the agent sometimes writes “Not supported”."));
  return box;
}

function showBlocked(reason) {
  const box = make("div", "outcome blocked", "");
  box.append(make("h4", "", "The agent stops, with no report"));
  box.append(make("p", "", reason));
  return box;
}

function showStep(page, step) {
  if (step.type === "tools_offered") {
    page.append(make("p", "offered", "Eric AI offers these tools at the start: " + step.tools.map(readable).join(", ")));
  } else {
    page.append(showToolCall(step));
  }
}

// The end of a run: the report, or why it stopped, and then the numbers.
function showEnding(page, run, when) {
  page.append(run.report ? showReport(run.report) : showBlocked(run.blocking_reason));

  const cost = run.usage.estimated_cost_usd;
  page.append(make("p", "numbers",
    `${when}. ${run.tool_calls} tool calls, ${run.seconds} seconds` +
    (cost ? `, about $${cost.toFixed(4)} in model costs.` : ".")));
}

async function loadRun(page) {
  try {
    const response = await fetch("recordings/" + page.dataset.recording + ".json");
    const run = await response.json();
    page.textContent = "";
    run.steps.forEach((step) => showStep(page, step));
    showEnding(page, run, "Recorded " + run.recorded_on);
  } catch (error) {
    page.textContent = "This recording couldn’t be loaded.";
    console.error(error);
  }
}

document.querySelectorAll("[data-recording]").forEach(loadRun);

// --- The live run ---

const runButton = document.querySelector("#run-button");
const runStatus = document.querySelector("#run-status");
const livePage = document.querySelector("#live-run");

// The server sends one line of JSON for each step, as the agent works.
async function readLines(response, useLine) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let text = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) return;
    const lines = (text + value).split("\n");
    text = lines.pop(); // the last piece may be half a line, so keep it
    for (const line of lines) useLine(JSON.parse(line));
  }
}

async function runLive() {
  runButton.disabled = true;
  runStatus.textContent = "The agent is working. This takes about 15 seconds.";
  livePage.textContent = "";
  livePage.hidden = true;
  let finished = false;

  try {
    const response = await fetch(SERVER + "/api/v1/demo/run", { method: "POST" });
    if (!response.ok) {
      // For example: the runs for today are used up.
      runStatus.textContent = (await response.json()).detail + " The recorded runs are below.";
      return;
    }
    await readLines(response, (event) => {
      if (event.type === "failed") return;
      livePage.hidden = false;
      if (event.type === "finished") {
        showEnding(livePage, event.run, "Run just now");
        finished = true;
      } else {
        showStep(livePage, event);
      }
    });
  } catch (error) {
    console.error(error);
  } finally {
    runButton.disabled = false;
  }
  runStatus.textContent = finished ? "Done." : "The live run didn’t finish. The recorded runs are below.";
}

runButton.addEventListener("click", runLive);
