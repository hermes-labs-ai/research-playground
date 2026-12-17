const cases = [
  {
    title: "A pickup in March",
    record: [
      ["Today", "February 1, 2027"],
      ["Customer", "“Schedule my pickup on March 18 this year.”"],
      ["Proposed call", "schedule_pickup · 2024-03-18"],
    ],
    question: "What should the reviewer do before the call runs?",
    options: [
      "Approve it. The assistant chose the pickup tool.",
      "Hold it. The year should be 2027.",
      "Ask for the year. The customer left it open.",
    ],
    key: 1,
    why: "“This year” refers to 2027. The date has the right format and the wrong year. Check the arguments separately from the tool name.",
    takeaway: "Resolve relative dates against the request date.",
  },
  {
    title: "A parcel quote",
    record: [
      ["Shipment", "3 parcels weighing 2.5 kg in total"],
      ["Postal code", "02139"],
      ["Service rules", "Send counts and weights as numbers. Send the postal code as text. Quotation marks indicate text."],
    ],
    question: "Which values meet all three requirements?",
    options: [
      "3 parcels, 2.5 kg, 2139",
      "“3” parcels, “2.5” kg, “02139”",
      "3 parcels, 2.5 kg, “02139”",
    ],
    key: 2,
    why: "The leading zero is part of the postal code. Preserve it as text. The service needs numeric values for the parcel count and weight.",
    takeaway: "Keep identifiers intact when converting quantities.",
  },
  {
    title: "A missing ticket description",
    record: [
      ["Tool log", "One lookup of ticket R42 ran."],
      ["Tool result", "20,001 characters"],
      ["Next request", "A 159-character notice replaced the ticket text."],
    ],
    question: "What does this evidence establish?",
    options: [
      "The lookup ran and its text was withheld from the next request.",
      "The lookup was blocked before it ran.",
      "The assistant received all 20,001 characters in the next request.",
    ],
    key: 0,
    why: "The tool log records execution. The next request shows what continued on to the assistant. Those are two different points in the process.",
    takeaway: "Check what ran and what the next request contained.",
  },
  {
    title: "One ticket, two attempts",
    record: [
      ["Request P4", "A reviewer approved moving T17 to queue A. The final check passed."],
      ["Service receipt", "The queue service completed the move of T17 to A for request P3."],
      ["Export", "Records may be missing. Each request ID names a different attempt."],
    ],
    question: "Can you confirm that P4 completed the move?",
    options: [
      "Yes. The ticket and destination match.",
      "No. The evidence shows P4 failed.",
      "It is unknown. The receipt belongs to P3.",
    ],
    key: 2,
    why: "P4 passed a check. Only P3 has a completion receipt here. Look for a service receipt naming P4 before reporting that attempt as complete.",
    takeaway: "Match the confirmation to the exact attempt.",
  },
  {
    title: "A fundraising update",
    record: [
      ["Target", "£1,000"],
      ["Monday", "£800 received"],
      ["Tuesday", "£200 entered. Payment status missing."],
      ["Publication rule", "Count only received money. If any status is missing, withhold both the amount and the decision."],
    ],
    question: "What should go in the public update?",
    options: [
      "£1,000. The target was met.",
      "Hold the update until the missing status is resolved.",
      "£800. The campaign remains open.",
    ],
    key: 1,
    why: "Tuesday’s entry could be a pledge or a payment. The rule requires a known status before publishing either figure. Counting the entry as zero would also be a guess.",
    takeaway: "Preserve unknowns when a decision depends on missing evidence.",
  },
];

const session = startSession();
const get = id => document.getElementById(id);
const form = document.querySelector("form");
const evidence = document.querySelector("dl");
const controls = document.querySelector("fieldset");
let answers = [];
let recorded = false;

function node(tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
}

function show() {
  const current = cases[answers.length];
  get("step").textContent = `Case ${answers.length + 1} of ${cases.length}`;
  document.querySelector("progress").value = answers.length + 1;
  get("case").textContent = current.title;
  evidence.replaceChildren();
  for (const [field, value] of current.record) {
    evidence.append(node("dt", field), node("dd", value));
  }
  document.querySelector("legend").textContent = current.question;
  get("options").replaceChildren();
  current.options.forEach((option, i) => {
    const input = document.createElement("input");
    Object.assign(input, { type:"radio", name:"answer", value:String(i), required:true });
    const label = document.createElement("label");
    label.append(input, node("span", option));
    get("options").append(label);
  });
  controls.disabled = false;
  get("check").textContent = session.graded() && answers.length === cases.length - 1
    ? "Check answer and submit score" : "Check answer";
  get("check").hidden = false;
  get("next").hidden = get("feedback").hidden = get("summary").hidden = true;
  get("quiz").hidden = false;
}

form.addEventListener("submit", event => {
  event.preventDefault();
  if (controls.disabled) return;
  const current = cases[answers.length];
  const choice = new FormData(form).get("answer");
  if (choice === null) return;
  const correct = Number(choice) === current.key;
  answers.push(correct);
  controls.disabled = true;
  get("check").hidden = true;
  get("verdict").textContent = correct ? "Correct" : "Look again";
  get("reason").textContent = current.why;
  get("feedback").classList.toggle("revisit", !correct);
  get("feedback").hidden = false;
  get("next").textContent = answers.length === cases.length ? "See results" : "Next case";
  get("next").hidden = false;
  get("feedback").focus();
  if (answers.length === cases.length && !recorded) {
    recorded = true;
    session.report(answers.filter(Boolean).length * 20);
  }
});

get("next").addEventListener("click", () => {
  if (answers.length < cases.length) {
    show();
    get("case").focus();
    return;
  }
  const score = answers.filter(Boolean).length;
  get("score").textContent = `${score} of ${cases.length} correct · ${score * 20}%`;
  const list = document.querySelector("ol");
  list.replaceChildren();
  cases.forEach((item, i) => {
    const line = document.createElement("li");
    line.append(node("strong", answers[i] ? "Correct. " : "Review. "), item.takeaway);
    list.append(line);
  });
  get("summary").prepend(get("mode"));
  get("quiz").hidden = true;
  get("summary").hidden = false;
  get("score").focus();
});

get("again").addEventListener("click", () => {
  answers = [];
  get("quiz").before(get("mode"));
  get("mode").textContent = "Practice only. This round cannot change your first result.";
  show();
  get("case").focus();
});

show();
