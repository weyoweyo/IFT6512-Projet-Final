// Browser test of the built site: the last step of app/tools/check.sh and the gate of a deployment.
//
//   node app/tools/e2e.mjs                    the site in dist/, behind the stand-in server
//   node app/tools/e2e.mjs --base <address>   a site that is already served (the public one)
//
// Options: --shots <folder>  also save screenshots (light and dark, 1280 and 390 pixels wide)
//          --browser chrome|firefox|webkit    (chrome uses the installed Google Chrome)
//          --root <folder>   the built site (default: dist)
//          --python <exe>    the Python that runs the stand-in server (default: python3)
//
// It fails on any console error, on any request that fails, and on any request to a host other
// than the site itself and the package CDN.

import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { chromium, firefox, webkit } from "playwright-core";

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const CDN = "cdn.jsdelivr.net";
const START = 240000; // milliseconds allowed for a start of the app (first visit: all downloads)

const { values: opt } = parseArgs({
  options: {
    base: { type: "string" },
    shots: { type: "string" },
    browser: { type: "string", default: "chrome" },
    root: { type: "string", default: path.join(REPO, "dist") },
    python: { type: "string", default: process.env.SPMM_PYTHON || "python3" },
  },
});

const failures = [];
function check(name, ok, detail = "") {
  console.log(`${ok ? "ok  " : "FAIL"}  ${name}${detail ? `  (${detail})` : ""}`);
  if (!ok) failures.push(name);
}

function startServer() {
  const script = path.join(REPO, "app", "tools", "serve_site.py");
  const child = spawn(opt.python, [script, "--root", opt.root, "--port", "0"], { stdio: ["ignore", "pipe", "inherit"] });
  const url = new Promise((resolve, reject) => {
    let text = "";
    child.stdout.on("data", (chunk) => {
      text += chunk;
      if (text.includes("\n")) resolve(JSON.parse(text.split("\n")[0]).url);
    });
    child.on("exit", (code) => reject(new Error(`the stand-in server stopped (code ${code})`)));
    setTimeout(() => reject(new Error("the stand-in server did not start in 15 s")), 15000);
  });
  return { child, url };
}

const launch = {
  chrome: () => chromium.launch({ channel: "chrome", headless: true }),
  firefox: () => firefox.launch({ headless: true }),
  webkit: () => webkit.launch({ headless: true }),
}[opt.browser];
if (!launch) throw new Error(`unknown browser: ${opt.browser}`);

// ------------------------------------------------------------------ what the page does, recorded
const seen = { hosts: new Set(), bad: [], errors: [], expected404: new Set() };
function record(page) {
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (u.protocol === "http:" || u.protocol === "https:") seen.hosts.add(u.host);
  });
  page.on("response", (r) => {
    if (r.status() >= 400 && !seen.expected404.has(r.url())) seen.bad.push(`${r.status()} ${r.url()}`);
  });
  page.on("requestfailed", (r) => {
    const why = (r.failure() || {}).errorText || "";
    if (!/ABORTED/i.test(why)) seen.bad.push(`failed ${r.url()} ${why}`); // a navigation aborts what was loading
  });
  page.on("pageerror", (e) => seen.errors.push(`page error: ${String(e).slice(0, 300)}`));
  page.on("console", (m) => {
    if (m.type() !== "error") return;
    if (seen.expected404.has(m.location().url)) return; // the browser reports the 404 of a page address
    seen.errors.push(`console: ${m.text().slice(0, 300)}`);
  });
}

const heading = (page, name) => page.getByRole("heading", { level: 1, name });
const pathOf = (page) => new URL(page.url()).pathname;

async function diagnostics(page) {
  await page.getByText("Diagnostics as JSON").click();
  const block = page.locator('[data-testid="stCode"] pre').first();
  await block.waitFor({ timeout: 30000 });
  return JSON.parse(await block.textContent());
}

async function shoot(page, file) {
  // The app scrolls inside its own container: make the window as tall as the page.
  const size = page.viewportSize();
  const tall = await page.evaluate(() => {
    const main = document.querySelector('[data-testid="stMain"]');
    return main ? main.scrollHeight : document.body.scrollHeight;
  });
  await page.setViewportSize({ width: size.width, height: Math.min(Math.max(tall + 40, size.height), 8000) });
  await page.waitForTimeout(400);
  await page.screenshot({ path: file });
  await page.setViewportSize(size);
}

// ------------------------------------------------------------------ the test
const server = opt.base ? null : startServer();
let browser;
try {
  const base = opt.base ? opt.base.replace(/\/?$/, "/") : await server.url;
  const basePath = new URL(base).pathname;
  console.log(`site: ${base}   browser: ${opt.browser}`);

  const version = await (await fetch(`${base}version.json`)).json();
  const html = await (await fetch(base)).text();
  check("version.json names the commit and the archive", Boolean(version.commit && version.archive), version.commit);
  check("the page loads the archive of version.json", html.includes(version.archive), version.archive);
  check("the archive is served", (await fetch(`${base}${version.archive}`, { method: "HEAD" })).status === 200);

  browser = await launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await context.newPage();
  record(page);

  // 1. first visit
  let t0 = Date.now();
  await page.goto(base);
  await page.locator("#root h1").first().waitFor({ timeout: START });
  const first = (Date.now() - t0) / 1000;
  check("the first page opens", (await page.title()).startsWith("Overview"), `${first.toFixed(1)} s`);
  check("the loading screen has left", (await page.locator("#boot").count()) === 0);
  check("the first page is at the base address", pathOf(page) === basePath, pathOf(page));

  // 2. the menu gives each page its own address
  await page.getByTestId("stSidebarNav").getByRole("link", { name: "About" }).click();
  await heading(page, "About").waitFor({ timeout: 60000 });
  check("the menu opens About at its own address", pathOf(page) === `${basePath}about`, pathOf(page));
  const announced = await page
    .getByText("Loading the research package")
    .waitFor({ timeout: 4000 })
    .then(() => true, () => false);
  check("a waiting message is on screen before a slow call", announced);

  // 3. the research code runs here, unchanged
  await page.getByText("both solvers return the known answers").waitFor({ timeout: 120000 });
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

  // 4. a reload on a page address comes back to that page (404.html, then ?page=)
  seen.expected404.add(`${base}about`);
  t0 = Date.now();
  await page.reload();
  await heading(page, "About").waitFor({ timeout: START });
  const again = (Date.now() - t0) / 1000;
  check("a reload on a page address returns to that page", pathOf(page) === `${basePath}about`, `${again.toFixed(1)} s`);

  // 5. a shared link keeps its query
  seen.expected404.add(`${base}about?probe=1`);
  await page.goto(`${base}about?probe=1`);
  await heading(page, "About").waitFor({ timeout: START });
  const query = new URL(page.url()).searchParams;
  check("a link to a page keeps its query", query.get("probe") === "1" && !query.has("page"), page.url());

  // 6. an unknown page name opens the first page
  seen.expected404.add(`${base}no-such-page`);
  await page.goto(`${base}no-such-page`);
  await page.locator("#root h1").first().waitFor({ timeout: START });
  await page.waitForTimeout(500);
  check(
    "an unknown page name opens the first page",
    (await page.title()).startsWith("Overview") && !new URL(page.url()).searchParams.has("page"),
    page.url(),
  );

  // 7. optional screenshots, for a review by eye
  if (opt.shots) {
    mkdirSync(opt.shots, { recursive: true });
    for (const scheme of ["light", "dark"]) {
      await page.emulateMedia({ colorScheme: scheme });
      for (const width of [1280, 390]) {
        await page.setViewportSize({ width, height: 900 });
        for (const name of ["overview", "about"]) {
          await page.goto(`${base}?page=${name}`);
          await page.locator("#root h1").first().waitFor({ timeout: START });
          if (name === "about") await page.getByText("Diagnostics as JSON").waitFor({ timeout: 120000 });
          await shoot(page, path.join(opt.shots, `${name}_${scheme}_${width}.png`));
        }
      }
      if (scheme === "dark") {
        const background = await page.evaluate(
          () => getComputedStyle(document.querySelector('[data-testid="stApp"]')).backgroundColor,
        );
        check("the dark theme of the app is used", background === "rgb(25, 25, 25)", background);
      }
    }
    console.log(`note  screenshots in ${opt.shots}`);
  }

  // 8. nothing went wrong on the way, and nothing was asked from another host
  const allowed = new Set([new URL(base).host, CDN]);
  const others = [...seen.hosts].filter((h) => !allowed.has(h));
  check("requests go to the site and to the package CDN only", others.length === 0, others.join(", "));
  check("no request failed", seen.bad.length === 0, seen.bad.slice(0, 5).join(" | "));
  check("no error in the browser console", seen.errors.length === 0, seen.errors.slice(0, 5).join(" | "));
} catch (error) {
  check("the test ran to its end", false, String(error).slice(0, 500));
} finally {
  if (browser) await browser.close();
  if (server) server.child.kill();
}

console.log(failures.length ? `\n${failures.length} check(s) failed` : "\nall checks passed");
process.exit(failures.length ? 1 : 0);
