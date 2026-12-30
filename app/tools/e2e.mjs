// Browser test of the built site: the last step of app/tools/check.sh and the gate of a deployment.
//
//   node app/tools/e2e.mjs                    the site in dist/, behind the stand-in server
//   node app/tools/e2e.mjs --base <address>   a site that is already served (the public one)
//
// Options: --browser chrome|firefox|webkit    (chrome uses the installed Google Chrome; the two others are installed
//                                              with: node app/tools/node_modules/playwright-core/cli.js install firefox webkit)
//          --root <folder>   the built site (default: dist)
//          --python <exe>    the Python that runs the stand-in server (default: python3)
//
// It fails on any console error, on any request that fails, and on any request to a host other
// than the site itself and the package CDN. A page that is left before it has finished
// reports what was cut: these messages (UNFINISHED) are ignored within a second of the change, and only then.
// Takes about 75 s. Screenshots for a review by eye: shots.mjs.

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { DIST, PYTHON, REPO, START, chartsOf, clickWithoutMouse, heading, launch, openFromMenu, quiet, startServer } from "./site.mjs";

const CDN = "cdn.jsdelivr.net";
const DARK = "rgb(25, 25, 25)"; // the background of the dark theme

const { values: opt } = parseArgs({
  options: {
    base: { type: "string" },
    browser: { type: "string", default: "chrome" },
    root: { type: "string", default: DIST },
    python: { type: "string", default: PYTHON },
  },
});

const failures = [];
function check(name, ok, detail = "") {
  console.log(`${ok ? "ok  " : "FAIL"}  ${name}${detail ? `  (${detail})` : ""}`);
  if (ok) return;
  failures.push(name);
  // on GitHub, a failure is also a note on the run, which can be read without the log
  if (process.env.GITHUB_ACTIONS) console.log(`::error title=Browser test::${`${name} (${detail})`.replace(/\s+/g, " ")}`);
}

// ------------------------------------------------------------------ what the page does, recorded
const seen = { hosts: new Set(), sent: [], bad: [], errors: [], expected404: new Set() };
// What a browser writes when a page is left before it has finished: a module (Firefox, WebKit) or a font (Firefox:
// 0x804B0002, the load was aborted) that was loading, and Python stopped in the middle of its work (Firefox).
const UNFINISHED = new RegExp(
  [
    "dynamically imported module",
    "Importing a module script failed",
    "font: download failed .*status=2152398850",
    "uncaught exception: undefined.*pyodide\\.asm\\.mjs",
  ].join("|"),
);
function record(page) {
  const left = []; // when this tab went to another document
  const note = (kind, text) => {
    seen.errors.push({ text: `${pathOf(page)}: ${kind}: ${text.slice(0, 300)}`, at: Date.now(), left });
  };
  page.on("request", (r) => {
    if (r.isNavigationRequest() && r.frame() === page.mainFrame()) left.push(Date.now());
    const u = new URL(r.url());
    if (u.protocol === "http:" || u.protocol === "https:") {
      seen.hosts.add(u.host);
      if (!["GET", "HEAD"].includes(r.method())) seen.sent.push(`${r.method()} ${r.url()}`);
    }
  });
  page.on("response", (r) => {
    if (r.status() >= 400 && !seen.expected404.has(r.url())) seen.bad.push(`${r.status()} ${r.url()}`);
  });
  page.on("requestfailed", (r) => {
    const why = (r.failure() || {}).errorText || "";
    if (!/ABORTED|cancell?ed/i.test(why)) seen.bad.push(`failed ${r.url()} ${why}`); // left while it was loading
  });
  page.on("pageerror", (e) => note("page error", String(e)));
  page.on("console", (m) => {
    if (m.type() !== "error") return;
    if (seen.expected404.has(m.location().url)) return; // the browser reports the 404 of a page address
    note("console", m.text());
  });
}
const realErrors = () =>
  seen.errors
    .filter((e) => !(UNFINISHED.test(e.text) && e.left.some((time) => Math.abs(time - e.at) < 1000)))
    .map((e) => e.text);

const pathOf = (page) => new URL(page.url()).pathname;
const asked = (page) => new URL(page.url()).searchParams;

// After a click: wait until the address says what was chosen (a check then reads it).
const addressed = (page, name, value) =>
  page.waitForURL((u) => u.searchParams.getAll(name).join() === value, { timeout: 60000 }).catch(() => {});

const background = (page) =>
  page.evaluate(() => getComputedStyle(document.querySelector('[data-testid="stApp"]')).backgroundColor);

async function diagnostics(page) {
  await page.getByText("Diagnostics as JSON").click();
  const block = page.locator('[data-testid="stCode"] pre').first();
  await block.waitFor({ timeout: 30000 });
  return JSON.parse(await block.textContent());
}

// ------------------------------------------------------------------ the test
const server = opt.base ? null : startServer(opt.root, opt.python);
let browser, base, basePath, version;
try {
  base = opt.base ? opt.base.replace(/\/?$/, "/") : await server.url;
  basePath = new URL(base).pathname;
  console.log(`site: ${base}   browser: ${opt.browser}`);

  version = await (await fetch(`${base}version.json`)).json();
  const html = await (await fetch(base)).text();
  check("version.json names the commit and the archive", Boolean(version.commit && version.archive), version.commit);
  check("the page loads the archive of version.json", html.includes(version.archive), version.archive);
  check("the archive is served", (await fetch(`${base}${version.archive}`, { method: "HEAD" })).status === 200);

  browser = await launch(opt.browser);
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, acceptDownloads: true });
  // Firefox reports an error object without its text: the page writes the text itself
  await context.addInitScript(() => {
    const write = console.error;
    console.error = (...parts) => write(...parts.map((v) => (v instanceof Error ? `${v.name}: ${v.message}` : v)));
  });
  const tab = async () => {
    const page = await context.newPage();
    record(page);
    if (opt.browser === "webkit") clickWithoutMouse(page);
    return page;
  };
  // Seven tabs that do not depend on each other. The first starts with an empty cache; the others
  // open once everything has been downloaded, so nothing is downloaded twice.
  let opened;
  const downloaded = new Promise((resolve) => { opened = resolve; });
  const visits = await Promise.allSettled([
    tab().then((page) => walk(page, opened)).finally(opened),
    downloaded.then(tab).then(comeBack),
    downloaded.then(tab).then(followLinks),
    downloaded.then(tab).then(readTheStudy),
    downloaded.then(tab).then(solveAWeek),
    downloaded.then(tab).then(runABacktest),
    downloaded.then(tab).then(changeTheLanguage),
  ]);
  for (const v of visits) if (v.status === "rejected") check("a visit ran to its end", false, String(v.reason).slice(0, 500));

  // nothing went wrong on the way, and nothing was asked from another host
  const allowed = new Set([new URL(base).host, CDN]);
  const others = [...seen.hosts].filter((h) => !allowed.has(h));
  check("requests go to the site and to the package CDN only", others.length === 0, others.join(", "));
  check("nothing is sent: every request only asks for a file", seen.sent.length === 0, seen.sent.slice(0, 5).join(" | "));
  check("no request failed", seen.bad.length === 0, seen.bad.slice(0, 5).join(" | "));
  const errors = realErrors();
  check("no error in the browser console", errors.length === 0, errors.slice(0, 5).join(" | "));
} catch (error) {
  check("the test ran to its end", false, String(error).slice(0, 500));
} finally {
  if (browser) await browser.close();
  if (server) server.child.kill();
}

console.log(failures.length ? `\n${failures.length} check(s) failed` : "\nall checks passed");
process.exit(failures.length ? 1 : 0);

// ------------------------------------------------------------------ the first tab walks through the app
async function walk(page, opened) {
  // 1. first visit
  const t0 = Date.now();
  await page.goto(base);
  await page.locator("#root h1").first().waitFor({ timeout: START });
  const first = (Date.now() - t0) / 1000;
  opened();
  check("the first page opens", (await page.title()).startsWith("Overview"), `${first.toFixed(1)} s`);
  check("the loading screen has left", (await page.locator("#boot").count()) === 0);
  check("the first page is at the base address", pathOf(page) === basePath, pathOf(page));

  // 2. the menu gives each page its own address
  await openFromMenu(page, "About");
  await heading(page, "About").waitFor({ timeout: 60000 });
  check("the menu opens About at its own address", pathOf(page) === `${basePath}about`, pathOf(page));
  const announced = await page
    .getByText("Loading the research package")
    .waitFor({ timeout: 4000 })
    .then(() => true, () => false);
  check("a waiting message is on screen before a slow call", announced);

  // 3. the research code runs here, unchanged
  await page.getByText("both solvers return the known answers").waitFor({ timeout: 120000 });
  const asking = Date.now();
  await page.getByRole("button", { name: "Solve them again here" }).click();
  await page.getByText("The seven books found here are the books that the study saved").waitFor({ timeout: 180000 }).catch(() => {});
  const replaySeconds = ((Date.now() - asking) / 1000).toFixed(1);
  const facts = await diagnostics(page);
  const [lp, qp] = facts.engine.checks;
  check("Python runs in the browser", facts.runtime.kind === "browser", `Python ${facts.runtime.python}`);
  check("Python is 3.14", facts.runtime.python.startsWith("3.14."), facts.runtime.python);
  check(
    "the code version computed in the browser is the frozen one",
    facts.engine.code_matches && facts.engine.code_version === version.code_version,
    `${facts.engine.code_version} against ${version.code_version}`,
  );
  check("HiGHS returns the known value of the linear program", lp.ok && Math.abs(lp.found + 1) < 1e-9, `${lp.found}`);
  check("Clarabel returns the known value of the quadratic program", qp.ok && Math.abs(qp.found - 0.25) < 1e-6, `${qp.found}`);
  check("the engine may solve", facts.engine.can_solve === true);
  // the largest difference of a position, not a digest: the last digit of a number may differ between processors
  const again = facts.engine.replay;
  check(
    "seven saved decisions, one per method, are found again in the browser",
    again.length === 7 && again.every((r) => r.same && r.held > 2),
    `${again.map((r) => `${r.method} ${r.difference.toExponential(0)} in ${r.seconds.toFixed(2)} s`).join(", ")}; ${replaySeconds} s in all`,
  );
  check(
    "every file of the results bundle is read in the browser",
    facts.bundle.files > 40 && facts.bundle.faults.length === 0,
    `${facts.bundle.files} files ${facts.bundle.faults.slice(0, 3).join(" | ")}`,
  );
  check("the results bundle is the one of version.json", facts.bundle.manifest === version.bundle, facts.bundle.manifest);
  check("the archive carries the commit of version.json", facts.build.commit === version.commit, `${facts.build.commit}`);
  const missing = Object.entries(facts.packages).filter(([, v]) => v === "not installed").map(([k]) => k);
  check("every package is installed", missing.length === 0, missing.join(", "));
  console.log(`note  packages: ${Object.entries(facts.packages).map(([k, v]) => `${k} ${v}`).join(", ")}`);

  // 4. the results pages: the controls are in the address and stay from page to page
  await openFromMenu(page, "Scoreboard");
  await heading(page, "Scoreboard").waitFor({ timeout: 60000 });
  await quiet(page);
  check("the address of a page with its default controls is short", new URL(page.url()).search === "", page.url());
  const button = page.getByTestId("stDownloadButton").getByRole("button").first();
  const arriving = page.waitForEvent("download", { timeout: 10000 });
  await button.click();
  const file = readFileSync(await (await arriving).path(), "utf8");
  check(
    "a table can be downloaded and names the code and the results it comes from",
    file.startsWith(`# code version ${version.code_version}`) && file.includes(version.bundle) && file.split("\n").length === 10,
    file.split("\n")[1],
  );
  await page.getByRole("button", { name: "Test", exact: true }).or(page.getByRole("radio", { name: "Test", exact: true })).click();
  await page.getByText("Every setting was frozen before these years were used").waitFor({ timeout: 60000 });
  await page.getByRole("button", { name: "B2", exact: true }).or(page.getByRole("checkbox", { name: "B2", exact: true })).click();
  await addressed(page, "methods", "B1,B3,CC,SP,SP-CVaR,SP-MS");
  await quiet(page);
  check(
    "the controls are written in the address",
    asked(page).get("period") === "Test" && asked(page).getAll("methods").join() === "B1,B3,CC,SP,SP-CVaR,SP-MS",
    new URL(page.url()).search,
  );
  // the last figure of a row says whether the page has the controls: two pages of experiments have none
  const results = [
    ["Performance", 6, true],
    ["Costs and trading", 4, true],
    ["Risk and limits", 7, true],
    ["Books and attribution", 8, true],
    ["Stochastic programming", 1, false],
    ["Algorithms", 5, false],
    ["Reliability", 3, true],
  ];
  for (const [title, least, controlled] of results) {
    const start = Date.now();
    await openFromMenu(page, title);
    await heading(page, title).waitFor({ timeout: 60000 });
    await quiet(page);
    const seconds = ((Date.now() - start) / 1000).toFixed(1);
    const kept = !controlled || (asked(page).get("period") === "Test" && asked(page).getAll("methods").length === 6);
    const { count, fault } = await chartsOf(page, (n) => n >= least);
    check(
      `${title}: ${controlled ? "the controls are kept and " : ""}every chart is drawn`,
      kept && count >= least && !fault,
      `${count} charts, ${seconds} s${fault}`,
    );
  }
  const light = await background(page);
  await page.emulateMedia({ colorScheme: "dark" });
  let dark = await background(page);
  for (const end = Date.now() + 15000; dark !== DARK && Date.now() < end; dark = await background(page)) {
    await page.waitForTimeout(100); // a slow machine redraws the whole page first
  }
  check("the app follows the light or dark choice of the system", light !== dark && dark === DARK, `${light}, then ${dark}`);
}

// ------------------------------------------------------------------ the second tab reloads a page
async function comeBack(page) {
  // 5. a reload on a page address comes back to that page (404.html, then ?page=)
  await page.goto(base);
  await page.locator("#root h1").first().waitFor({ timeout: START });
  await openFromMenu(page, "About");
  await heading(page, "About").waitFor({ timeout: 60000 });
  seen.expected404.add(`${base}about`);
  const t0 = Date.now();
  await page.reload();
  await heading(page, "About").waitFor({ timeout: START });
  const again = (Date.now() - t0) / 1000;
  check("a reload on a page address returns to that page", pathOf(page) === `${basePath}about`, `${again.toFixed(1)} s`);

}

// ------------------------------------------------------------------ the third tab opens links
async function followLinks(page) {
  // 6. a shared link opens its view
  const link = `${base}risk?period=Test&methods=CC&methods=SP`;
  seen.expected404.add(link);
  await page.goto(link);
  await heading(page, "Risk and limits").waitFor({ timeout: START });
  await page.getByText("Every setting was frozen before these years were used").waitFor({ timeout: 60000 });
  await quiet(page);
  check("a shared link opens its view", asked(page).getAll("methods").join() === "CC,SP" && !asked(page).has("page"), page.url());

  // 7. a link names one experiment, and the control changes the address
  const experiment = `${base}stochastic?experiment=Random+trees`;
  seen.expected404.add(experiment);
  await page.goto(experiment);
  await heading(page, "Stochastic programming").waitFor({ timeout: START });
  await quiet(page);
  const trees = await chartsOf(page, (n) => n >= 1);
  check("a link opens one experiment", asked(page).get("experiment") === "Random trees" && trees.count >= 1 && !trees.fault, page.url());
  const next = { name: "Risk aversion", exact: true };
  await page.getByRole("button", next).or(page.getByRole("radio", next)).click();
  await addressed(page, "experiment", next.name);
  await quiet(page);
  const aversion = await chartsOf(page, (n) => n >= 1);
  check(
    "another experiment opens and is written in the address",
    asked(page).get("experiment") === "Risk aversion" && aversion.count >= 1 && !aversion.fault,
    `${aversion.count} charts${aversion.fault}`,
  );

  // 8. an unknown page name opens the first page
  seen.expected404.add(`${base}no-such-page`);
  await page.goto(`${base}no-such-page`);
  await page.locator("#root h1").first().waitFor({ timeout: START });
  await page.waitForFunction(() => document.title.startsWith("Overview"), null, { timeout: 15000 }).catch(() => {});
  check(
    "an unknown page name opens the first page",
    (await page.title()).startsWith("Overview") && !new URL(page.url()).searchParams.has("page"),
    page.url(),
  );
}

// ------------------------------------------------------------------ the fourth tab reads the study
async function readTheStudy(page) {
  // 9. every page of the first section: its figures are drawn, and on a phone nothing is cut
  await page.goto(base);
  await page.locator("#root h1").first().waitFor({ timeout: START });
  const pages = [
    ["Problem", 0],
    ["Data and universe", 1],
    ["Signals and forecast", 0],
    ["Limits and costs", 1],
    ["Scenarios", 2],
    ["Methods", 4],
    ["Solving the tree", 1],
    ["Backtest and settings", 0],
    ["Measures", 2],
    ["Workflow", 0],
    ["Real-world use", 0],
  ];
  const slow = [];
  for (const [title, figures] of pages) {
    const start = Date.now();
    await openFromMenu(page, title);
    await heading(page, title).waitFor({ timeout: 60000 });
    await quiet(page);
    slow.push([title, (Date.now() - start) / 1000]);
    const { count, fault } = await chartsOf(page, (n) => n === figures);
    const formulas = await page.locator(".katex-error").count();
    const cut = await cutOnAPhone(page);
    check(
      `${title}: ${figures ? "every figure is drawn, and " : ""}nothing is cut on a phone`,
      count === figures && !fault && formulas === 0 && cut.length === 0,
      `${count} figures${fault}${cut.length ? `; cut: ${cut.join(" | ")}` : ""}`,
    );
  }
  const [name, seconds] = slow.sort((a, b) => b[1] - a[1])[0];
  console.log(`note  the slowest page of the study: ${name}, ${seconds.toFixed(1)} s`);

  // 10. a link opens the card of a method on a week, and the card shows the decision of that week
  const link = `${base}methods?method=SP-CVaR&week=2018-02-07+stress`;
  seen.expected404.add(link);
  await page.goto(link);
  await heading(page, "Methods").waitFor({ timeout: START });
  await quiet(page);
  const day = await page.getByText("7 February 2018").count();
  const card = await page.getByRole("heading", { name: "SP-CVaR", exact: false }).count();
  check("a link opens the card of a method on a week", day === 1 && card >= 1, page.url());
}

// ------------------------------------------------------------------ the fifth tab uses the lab
async function choose(page, name) {
  const button = page.getByRole("button", { name, exact: true });
  await button.or(page.getByRole("radio", { name, exact: true })).first().click();
}

async function solved(page) {
  // the message of a solve leaves with the answer
  await page.locator("#answer").waitFor({ timeout: 120000 });
  await page.getByText(/^Solving (B1|CC|SP|one)/).first().waitFor({ state: "hidden", timeout: 180000 });
  await quiet(page);
}

async function solveAWeek(page) {
  // 11. the seven methods on a calm week, with the settings of the study: its own books come out
  const all = ["B1", "B2", "B3", "CC", "SP", "SP-CVaR", "SP-MS"].map((m) => `solve=${m}`).join("&");
  const calm = `${base}decision?week=2014-01-08+calm&${all}`;
  seen.expected404.add(calm);
  await page.goto(calm);
  await heading(page, "Decision lab").waitFor({ timeout: START });
  await quiet(page);
  let start = Date.now();
  await choose(page, "Solve");
  // The second message comes once the six other methods are solved: more than 90 s on GitHub, where seven tabs
  // share four processors. So it gets the time of a solve; a message that never comes still fails.
  const after = (text, timeout) =>
    page.getByText(text).waitFor({ timeout }).then(() => (Date.now() - start) / 1000, () => NaN);
  const quick = await after("Solving B1, B2, B3, SP, SP-CVaR, SP-MS", 60000);
  const slow = await after("Solving CC with Form A, an integer program", 180000);
  check(
    "the lab says what it is solving, and announces the slow method",
    quick < slow, // false when one of them never came
    `after ${quick.toFixed(1)} s and ${slow.toFixed(1)} s`,
  );
  await solved(page);
  const same = await page.getByText("These are the books that the study saved").count();
  const near = await page.getByText("The book of CC differs a little").count(); // another processor, see the page
  const books = await chartsOf(page, (n) => n === 1);
  check(
    "seven methods solve a calm week in the browser and give the books of the study",
    same + near === 1 && books.count === 1 && !books.fault,
    `${((Date.now() - start) / 1000).toFixed(1)} s, CC included${books.fault}`,
  );

  // 12. the other views of the answer
  const views = [["Limits", 1], ["Trades", 1], ["Scenarios", 2], ["Model", 1], ["Value of information", 0]];
  for (const [view, figures] of views) {
    await choose(page, view);
    await addressed(page, "show", view);
    await quiet(page);
    if (view === "Value of information") {
      await page.getByRole("button", { name: /^Compute/ }).click();
      await page.getByText("EVPI", { exact: true }).first().waitFor({ timeout: 120000 });
      await quiet(page);
    }
    const { count, fault } = await chartsOf(page, (n) => n === figures);
    const cut = await cutOnAPhone(page);
    check(
      `the lab shows ${view}, and nothing is cut on a phone`,
      count === figures && !fault && cut.length === 0,
      `${count} figures${fault}${cut.length ? `; cut: ${cut.join(" | ")}` : ""}`,
    );
  }

  // 13. a stress week with another setting: a link fills the form
  const stress = `${base}decision?week=2015-08-26+stress&cc_form=B&${all}`;
  seen.expected404.add(stress);
  await page.goto(stress);
  await heading(page, "Decision lab").waitFor({ timeout: START });
  await quiet(page);
  start = Date.now();
  await choose(page, "Solve");
  await solved(page);
  const changed = await page.getByText("Changed: Form of CC").count();
  const claimed = await page.getByText("These are the books that the study saved").count();
  const stressed = await chartsOf(page, (n) => n === 1);
  check(
    "seven methods solve a stress week with a changed setting",
    changed === 1 && claimed === 0 && stressed.count === 1 && !stressed.fault,
    `${((Date.now() - start) / 1000).toFixed(1)} s, CC with Form B`,
  );
  await choose(page, "A $5bn fund");
  await addressed(page, "size", "$5bn");
  await page.getByText("the fund holds $5bn").waitFor({ timeout: 60000 }).catch(() => {});
  await solved(page);
  await addressed(page, "show", "Trades"); // the view of the example
  await quiet(page);
  const orders = await chartsOf(page, (n) => n === 1);
  check("an example fills the form and solves it", asked(page).get("size") === "$5bn" && orders.count === 1 && !orders.fault, page.url());

  // 14. the saved variants
  await openFromMenu(page, "Saved variants");
  await heading(page, "Saved variants").waitFor({ timeout: 60000 });
  const drawn = [];
  for (const name of ["λ of SP-CVaR", "λ without forced trades", "λ_mv of B3", "ε of CC"]) {
    await choose(page, name);
    await page.waitForTimeout(300);
    await quiet(page);
    const { count, fault } = await chartsOf(page, (n) => n === 1);
    drawn.push(count === 1 && !fault);
  }
  check("the four families of saved variants are drawn", drawn.every(Boolean), drawn.join(", "));
}

// Tables and formulas that reach beyond the right edge at the width of a phone. A formula may scroll.
// A slow machine takes a moment to lay the page out again: what is still cut after five seconds is cut.
async function cutOnAPhone(page) {
  const size = page.viewportSize();
  await page.setViewportSize({ width: 390, height: 900 });
  await page.waitForTimeout(400);
  let cut = await beyondTheEdge(page);
  for (const end = Date.now() + 5000; cut.length && Date.now() < end; cut = await beyondTheEdge(page)) {
    await page.waitForTimeout(200);
  }
  await page.setViewportSize(size);
  await page.waitForTimeout(200);
  return cut;
}

function beyondTheEdge(page) {
  return page.evaluate(() =>
    [...document.querySelectorAll('[data-testid="stMarkdownContainer"] table, .katex-display')]
      .filter((e) => {
        const box = e.getBoundingClientRect();
        return Math.max(box.right, box.left + e.scrollWidth) > window.innerWidth - 14; // the margin of a page
      })
      .map((e) => e.textContent.slice(0, 40)),
  );
}

// ------------------------------------------------------------------ the sixth tab uses the backtest lab
async function runABacktest(page) {
  // 15. the site has no history: the page says so, and asks for the visitor's own file
  const short = "window=2013-01&window=2013-06&run=B2&run=SP-CVaR";
  const link = `${base}backtests?${short}`;
  seen.expected404.add(link);
  await page.goto(link);
  await heading(page, "Backtest lab").waitFor({ timeout: START });
  await page.getByText("which this site does not carry").first().waitFor({ timeout: 60000 }).catch(() => {});
  await quiet(page);
  const upload = page.getByTestId("stFileUploaderDropzone");
  const cut = await cutOnAPhone(page);
  check(
    "without a history the backtest lab asks for the file of the visitor, and nothing is cut on a phone",
    (await upload.count()) === 1 && (await page.getByRole("button", { name: "Run", exact: true }).count()) === 0 && cut.length === 0,
    cut.join(" | "),
  );

  // 16. with the prepared data of this machine, which are not on GitHub: a short backtest in the browser
  const panel = path.join(REPO, "data/processed/panel.parquet");
  if (!existsSync(panel)) {
    console.log("note  no prepared data here: the backtest in the browser is not tried");
    return;
  }
  let start = Date.now();
  await page.locator('input[type="file"]').setInputFiles(panel);
  const run = page.getByRole("button", { name: "Run", exact: true });
  await run.waitFor({ timeout: 120000 });
  await quiet(page);
  check("the file of the visitor opens the lab", true, `${((Date.now() - start) / 1000).toFixed(1)} s`);

  const progress = page.getByText(/weekly decisions, about/).first();
  start = Date.now();
  await run.click();
  await page.getByText(/^[1-9]\d* of 52 weekly decisions/).first().waitFor({ timeout: 60000 });
  await page.getByRole("button", { name: "Pause" }).click({ timeout: 60000 });
  await page.getByRole("button", { name: "Resume" }).waitFor({ timeout: 60000 });
  const paused = await progress.innerText();
  await page.waitForTimeout(2500);
  check("a backtest can be paused", (await progress.innerText()) === paused, paused);
  await page.getByRole("button", { name: "Resume" }).click();
  const answer = page.getByText("give the run that the study saved, week by week");
  await answer.waitFor({ timeout: 180000 }).catch(() => {});
  await quiet(page);
  const drawn = await chartsOf(page, (n) => n === 1);
  const narrow = await cutOnAPhone(page);
  check(
    "a backtest in the browser gives the run of the study",
    (await answer.count()) === 1 && drawn.count === 1 && !drawn.fault && narrow.length === 0,
    `${((Date.now() - start) / 1000).toFixed(1)} s with a pause of 3 s${drawn.fault}${narrow.length ? `; cut: ${narrow.join(" | ")}` : ""}`,
  );

  // 17. an example starts a long one, and it can be cancelled
  await page.getByRole("button", { name: "A lower price of large losses" }).click();
  await progress.waitFor({ timeout: 60000 });
  await page.waitForTimeout(8000);
  console.log(`note  a long backtest after 8 s: ${await progress.innerText()}`);
  await page.getByRole("button", { name: "Cancel" }).click();
  const stopped = page.getByText(/^Cancelled after \d+ of 730 weekly decisions/);
  await stopped.waitFor({ timeout: 60000 }).catch(() => {});
  check("a long backtest can be cancelled", (await stopped.count()) === 1);
}

// ------------------------------------------------------------------ the seventh tab changes the language
async function changeTheLanguage(page) {
  // 18. a link in Chinese: the loading screen, the title of the window, the menu and the page
  await page.goto(`${base}?lang=zh`, { waitUntil: "commit" });
  const waiting = await page.locator('#boot [lang="zh-CN"] h1').waitFor({ timeout: 15000 }).then(() => true, () => false);
  const other = await page.locator('#boot [lang="en"] h1').isVisible();
  check("a link in Chinese has its loading screen in Chinese", waiting && !other);
  await page.locator("#root h1").first().waitFor({ timeout: START });
  await quiet(page);
  check("a link in Chinese opens the first page in Chinese", (await page.title()).startsWith("概览"), await page.title());

  // 19. the pages, the figures and the addresses in Chinese; a change of language keeps the choices
  await openFromMenu(page, "业绩");
  await heading(page, "业绩").waitFor({ timeout: 60000 });
  await choose(page, "测试期");
  await addressed(page, "period", "测试期");
  await quiet(page);
  const said = await chartsOf(page, (n) => n >= 6);
  check("a page of results in Chinese: every chart is drawn", said.count >= 6 && !said.fault, `${said.count} charts${said.fault}`);
  await choose(page, "English");
  await heading(page, "Performance").waitFor({ timeout: 60000 });
  await addressed(page, "period", "Test");
  await quiet(page);
  const english = asked(page).get("period") === "Test" && !asked(page).has("lang");
  await choose(page, "中文");
  await heading(page, "业绩").waitFor({ timeout: 60000 });
  await addressed(page, "period", "测试期");
  await quiet(page);
  const chinese = asked(page).get("period") === "测试期" && asked(page).get("lang") === "zh";
  check("the switch translates the page and keeps the choices", english && chinese, decodeURI(page.url()));

  // 20. a file stays in English: it is read by programs
  await openFromMenu(page, "总成绩");
  await heading(page, "总成绩").waitFor({ timeout: 60000 });
  await quiet(page);
  const arriving = page.waitForEvent("download", { timeout: 10000 });
  await page.getByTestId("stDownloadButton").getByRole("button").first().click();
  const file = readFileSync(await (await arriving).path(), "utf8");
  check("a downloaded table is the same in both languages", !/[\u4e00-\u9fff]/.test(file) && file.startsWith("# code version"));

  // 21. a link copied in one language and opened in the other
  for (const [address, title, period] of [
    ["risk?period=测试期&methods=CC", "Risk and limits", "Test"],
    ["risk?period=Test&methods=CC&lang=zh", "风险与限额", "测试期"],
  ]) {
    const link = new URL(address, base).href;
    seen.expected404.add(link);
    await page.goto(link);
    await heading(page, title).waitFor({ timeout: START });
    await addressed(page, "period", period);
    await quiet(page);
    check(
      `a link of the other language opens ${title}`,
      asked(page).get("period") === period && asked(page).getAll("methods").join() === "CC",
      decodeURI(page.url()),
    );
  }

  // 22. the lab solves in Chinese
  await openFromMenu(page, "单周决策");
  await heading(page, "单周决策").waitFor({ timeout: 60000 });
  await quiet(page);
  await choose(page, "求解");
  await page.locator("#answer").waitFor({ timeout: 120000 });
  await page.getByText(/^正在求解/).first().waitFor({ state: "hidden", timeout: 180000 });
  await quiet(page);
  const books = await chartsOf(page, (n) => n === 1);
  check("the lab solves and answers in Chinese", books.count === 1 && !books.fault, `${books.count} chart${books.fault}`);

  // 23. on a phone: nothing is cut, and the switch is on the screen
  for (const title of ["数据与投资范围", "方法", "指标", "可信度"]) {
    await openFromMenu(page, title);
    await heading(page, title).waitFor({ timeout: 60000 });
    await quiet(page);
    const cut = await cutOnAPhone(page);
    check(`${title}: nothing is cut on a phone`, cut.length === 0, cut.join(" | "));
  }
}
