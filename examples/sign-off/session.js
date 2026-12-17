// One short attempt. Do not ask the LMS for names, identifiers or previous answers.
function startSession() {
  function findAPI(win) {
    for (let i = 0; win && i < 12; i++) {
      try {
        if (typeof win.API?.LMSInitialize === "function") return win.API;
      } catch { /* An intermediate player may have a different origin. */ }
      try {
        if (win.parent === win) break;
        win = win.parent;
      } catch { break; }
    }
  }

  function fromOpener(win) {
    try { return findAPI(win?.opener); } catch { return undefined; }
  }

  // A lesson inside a popup frame usually has no opener of its own.
  const api = findAPI(window) || fromOpener(window) || fromOpener(window.top);
  const mode = document.querySelector("#mode");
  const yes = value => String(value).toLowerCase() === "true";
  let active = false;
  let writable = false;
  const set = (field, value) => yes(api.LMSSetValue("cmi.core." + field, value));
  const local = "Practice only. No score will be sent.";
  const uncertain = "The learning platform did not confirm this result. Check your gradebook before retrying.";

  function finish() {
    if (!active) return false;
    active = false;
    try { return yes(api.LMSFinish("")); } catch { return false; }
  }

  function read(field) {
    const value = api.LMSGetValue("cmi.core." + field);
    return String(api.LMSGetLastError()) === "0" ? value : null;
  }

  mode.textContent = local;
  if (api) {
    try {
      active = yes(api.LMSInitialize(""));
      if (active) {
        window.addEventListener("pagehide", () => {
          if (writable) {
            // A cached page may return with its UI intact, but the session is over.
            writable = false;
            mode.textContent = "The graded session ended. Reopen the lesson from your course to restart. " + local;
            document.querySelector("#check").textContent = "Check answer";
          }
          finish();
        }, { once:true });
        const prior = read("lesson_status");
        if (read("lesson_mode") === "normal" && read("credit") === "credit") {
          // Some platforms complete an untouched attempt on LMSFinish.
          writable = prior === "incomplete" || (prior === "not attempted"
            && set("lesson_status", "incomplete") && yes(api.LMSCommit("")));
        }
        if (writable) {
          mode.textContent = "Graded attempt. Checking the fifth answer submits your score and completion to the platform.";
        } else {
          mode.textContent = "Practice only. This session cannot record a new score.";
        }
      } else {
        mode.textContent = "Could not start a graded session. " + local;
      }
    } catch {
      writable = false;
      mode.textContent = "Could not verify a graded session. " + local;
      finish();
    }
  }

  function report(points) {
    if (!writable || !active) {
      if (writable) mode.textContent = "This graded session ended. " + local;
      finish();
      return;
    }
    writable = false;
    let confirmed = false;
    try {
      confirmed = set("score.raw", String(points)) && set("lesson_status", "completed")
        && yes(api.LMSCommit(""));
    } catch { /* A partial write is possible. Avoid automatic retries. */ }
    const closed = finish();
    mode.textContent = confirmed && closed
      ? "The platform acknowledged your score and completion. Further practice stays local."
      : uncertain;
  }
  return { report, graded: () => writable && active };
}
