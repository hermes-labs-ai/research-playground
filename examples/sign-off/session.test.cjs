const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "session.js"), "utf8");

function launch(overrides = {}, fail = "", popup = false) {
  const fields = { credit: "credit", lesson_mode: "normal", lesson_status: "not attempted", ...overrides };
  const log = [];
  const mode = {};
  const button = { textContent: "Check answer and submit score" };
  let close;
  const API = {
    LMSInitialize: () => fail !== "init",
    LMSGetValue: field => fields[field.split(".").pop()],
    LMSGetLastError: () => fail === "read" ? "401" : "0",
    LMSSetValue(field, value) {
      log.push([field, value]);
      return field === fail ? "false" : "true";
    },
    LMSCommit() { log.push("commit"); return fail !== "commit"; },
    LMSFinish() { log.push("finish"); return fail !== "finish"; },
  };
  const window = { parent: { API }, addEventListener(_, callback) { close = callback; } };
  if (popup === "intermediate") {
    window.top = window.parent;
    window.parent = {
      get API() { throw new Error("different origin"); },
      parent: window.top,
    };
  } else if (popup) {
    window.parent = window.top = { opener: { API } };
    window.top.parent = window.top;
    window.opener = null;
  }
  const session = vm.runInNewContext(source + "\nstartSession()", {
    window, document: { querySelector: selector => selector === "#mode" ? mode : button },
  });
  return { session, log, mode, close, button };
}

test("only the first round can set score and completion", () => {
  const { session, log, mode, close } = launch();
  assert.ok(session.graded());
  session.report(80);
  session.report(100);
  close();
  assert.match(mode.textContent, /acknowledged/);
  assert.deepEqual(log, [["cmi.core.lesson_status","incomplete"], "commit", ["cmi.core.score.raw","80"], ["cmi.core.lesson_status","completed"], "commit", "finish"]);
});

test("prior results, preview modes and unknown access never write", () => {
  for (const changes of [
    { credit:"no-credit" }, { lesson_mode:"review" }, { lesson_mode:"browse" },
    ...["passed","completed","failed","browsed",""].map(lesson_status => ({ lesson_status })),
  ]) {
    const { session, log } = launch(changes);
    assert.equal(session.graded(), false);
    session.report(100);
    assert.deepEqual(log, ["finish"]);
  }
  for (const fail of ["init","read"]) {
    const { session, log } = launch({}, fail);
    session.report(80);
    assert.deepEqual(log, fail === "init" ? [] : ["finish"]);
  }
});

test("an incomplete round may restart, early exit never posts a score", () => {
  const { session, log, close } = launch({ lesson_status:"incomplete" });
  assert.ok(session.graded());
  close();
  session.report(40);
  assert.deepEqual(log, ["finish"]);
});

test("do not acknowledge partial writes or retry after an error", () => {
  for (const fail of ["cmi.core.score.raw","cmi.core.lesson_status","commit","finish"]) {
    const { session, log, mode } = launch({lesson_status:"incomplete"}, fail);
    session.report(0);
    assert.match(mode.textContent, /did not confirm/);
    const before = log.slice();
    session.report(100);
    assert.deepEqual(log, before);
    assert.equal(log.at(-1), "finish");
    if (fail === "cmi.core.score.raw") assert.equal(log.length, 2);
  }
});

test("a suspended page cannot still offer a graded submission", () => {
  const { session, mode, log, close, button } = launch();
  close({ persisted:true });
  assert.equal(session.graded(), false);
  assert.match(mode.textContent, /graded session ended/);
  assert.equal(button.textContent, "Check answer");
  session.report(100);
  assert.deepEqual(log, [["cmi.core.lesson_status","incomplete"], "commit", "finish"]);
});

test("a failed initialization write never promises a graded attempt", () => {
  for (const fail of ["cmi.core.lesson_status", "commit"]) {
    const { session, mode, log } = launch({}, fail);
    assert.equal(session.graded(), false);
    assert.match(mode.textContent, /Practice only/);
    session.report(100);
    assert.ok(!log.some(row => row[0] === "cmi.core.score.raw"));
  }
});

test("a framed player can find the API through the popup opener", () => {
  const { session, log } = launch({}, "", true);
  assert.ok(session.graded());
  session.report(60);
  assert.deepEqual(log.filter(row => row[0] === "cmi.core.score.raw"),
                   [["cmi.core.score.raw", "60"]]);
});

test("a different-origin player can sit below a same-origin course platform", () => {
  const { session } = launch({}, "", "intermediate");
  assert.ok(session.graded());
});
