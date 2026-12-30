// Screenshots of the built site, for a review by eye: every page, light and dark, wide and phone.
//
//   node app/tools/shots.mjs --out <folder> [--pages "Scoreboard,Performance"] [--query "period=Test"]
//                            [--base <address>] [--root dist] [--schemes light,dark] [--widths 1280,390]
//
// One tab per scheme and width, side by side; each starts the app once and then follows the menu. An error on a page or in the console is printed and makes the script fail.

import { mkdirSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { DIST, START, heading, launch, openFromMenu, quiet, startServer } from "./site.mjs";

const { values: opt } = parseArgs({
  options: {
    out: { type: "string" },
    pages: { type: "string" },
    query: { type: "string", default: "" },
    base: { type: "string" },
    root: { type: "string", default: DIST },
    schemes: { type: "string", default: "light,dark" },
    widths: { type: "string", default: "1280,390" },
  },
});
if (!opt.out) throw new Error("--out <folder> is needed");
mkdirSync(opt.out, { recursive: true });

const server = opt.base ? null : startServer(opt.root);
const browser = await launch("chrome");
const context = await browser.newContext(); // one cache: the app is downloaded once
let faults = 0;
const fault = (text) => {
  faults += 1;
  console.log(`FAIL  ${text}`);
};

async function visit(base, scheme, width) {
  const label = `${scheme} ${width}`;
  const page = await context.newPage();
  await page.emulateMedia({ colorScheme: scheme });
  await page.setViewportSize({ width, height: 900 });
  page.on("console", (m) => m.type() === "error" && fault(`${label}: console: ${m.text().slice(0, 200)}`));
  page.on("pageerror", (e) => fault(`${label}: ${String(e).slice(0, 200)}`));
  await page.goto(`${base}${opt.query ? `?${opt.query}` : ""}`);
  await page.locator("#root h1").first().waitFor({ timeout: START });
  await quiet(page);
  const menu = await page.getByTestId("stSidebarNavLink").allTextContents();
  const titles = opt.pages ? opt.pages.split(",") : menu.map((t) => t.trim());
  for (const title of titles) {
    await page.setViewportSize({ width, height: 900 });
    await openFromMenu(page, title);
    const fold = page.getByTestId("stSidebarCollapseButton").getByRole("button");
    if (width < 768 && (await fold.count())) await fold.click(); // a phone folds the menu by itself
    if (title !== menu[0].trim()) await heading(page, title).waitFor({ timeout: 60000 });
    if (["About", "关于"].includes(title)) await page.getByText(/JSON/).first().waitFor({ timeout: 120000 });
    await quiet(page);
    // The app scrolls inside its own container: make the window as tall as the page.
    const tall = await page.evaluate(() => document.querySelector('[data-testid="stMain"]').scrollHeight);
    await page.setViewportSize({ width, height: Math.min(Math.max(tall + 40, 900), 9000) });
    await page.waitForTimeout(800);
    if (await page.getByTestId("stException").count()) fault(`${label}: ${title}: an exception is shown`);
    const name = title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "_");
    await page.screenshot({ path: path.join(opt.out, `${name}_${scheme}_${width}.png`) });
  }
  await page.close();
  console.log(`ok    ${label}: ${titles.length} pages`);
}

try {
  const base = opt.base ? opt.base.replace(/\/?$/, "/") : await server.url;
  const first = await context.newPage();
  await first.goto(base);
  await first.locator("#root h1").first().waitFor({ timeout: START });
  await first.close();
  const windows = opt.schemes.split(",").flatMap((s) => opt.widths.split(",").map((w) => [s, Number(w)]));
  await Promise.all(windows.map(([s, w]) => visit(base, s, w).catch((e) => fault(`${s} ${w}: ${e}`))));
} finally {
  await browser.close();
  if (server) server.child.kill();
}
process.exit(faults ? 1 : 0);
