// What the browser test and the screenshot script share: the stand-in server, the browser, waiting.

import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, firefox, webkit } from "playwright-core";

export const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
export const DIST = path.join(REPO, "dist");
export const PYTHON = process.env.SPMM_PYTHON || "python3";
export const START = 240000; // milliseconds allowed for a start of the app (first visit: all downloads)

export function startServer(root = DIST, python = PYTHON) {
  const script = path.join(REPO, "app", "tools", "serve_site.py");
  const child = spawn(python, [script, "--root", root, "--port", "0"], { stdio: ["ignore", "pipe", "inherit"] });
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

export function launch(name) {
  const start = {
    chrome: () => chromium.launch({ channel: "chrome", headless: true }),
    firefox: () => firefox.launch({ headless: true }),
    webkit: () => webkit.launch({ headless: true }),
  }[name];
  if (!start) throw new Error(`unknown browser: ${name}`);
  return start();
}

export const heading = (page, name) => page.getByRole("heading", { level: 1, name, exact: true });

// Wait until no run of the app is in progress for half a second.
export async function quiet(page, limit = 60000) {
  const end = Date.now() + limit;
  for (let calm = 0; calm < 5; ) {
    if (Date.now() > end) throw new Error("the page is still running");
    calm = (await page.getByTestId("stStatusWidget").count()) ? 0 : calm + 1;
    await page.waitForTimeout(100);
  }
}

// Open a page of the menu (on a narrow screen the menu is folded away first).
export async function openFromMenu(page, title) {
  const link = page.getByTestId("stSidebarNav").getByRole("link", { name: title, exact: true });
  const unfold = page.getByTestId("stExpandSidebarButton");
  if (await unfold.isVisible()) await unfold.click();
  await link.click({ timeout: 15000 });
}

// The charts of the open page, and what is wrong with them. The width of what a chart draws tells a
// broken axis: everything then lies in one column. A figure of more than 2,000 marks is drawn by
// Streamlit on a canvas; there the width is that of the coloured pixels of the lower half, below the legend.
// A slow machine draws after the run of the app has ended: the page gets ten seconds to show the charts that it
// should have (``enough`` says it of their number).
export async function chartsOf(page, enough = () => true, patience = 10000) {
  for (const end = Date.now() + patience; ; await page.waitForTimeout(200)) {
    const found = await measure(page);
    if ((enough(found.count) && !found.fault) || Date.now() > end) return found;
  }
}

// The WebKit that comes with Playwright does not answer to its mouse on every system (seen on macOS 26, also on
// an empty page). There a click is sent to the element itself, once it is on screen and may be used.
export function clickWithoutMouse(page) {
  const locator = Object.getPrototypeOf(page.locator("body"));
  locator.click = async function click({ timeout = 30000 } = {}) {
    await this.waitFor({ state: "visible", timeout });
    for (const end = Date.now() + timeout; !(await this.isEnabled()) && Date.now() < end; ) await page.waitForTimeout(50);
    await this.dispatchEvent("click", {}, { timeout });
  };
}

async function measure(page) {
  const widths = await page.getByTestId("stVegaLiteChart").evaluateAll((all) => all.map((chart) => {
    const canvas = chart.querySelector("canvas");
    if (!canvas) {
      return Math.max(0, ...[...chart.querySelectorAll("svg path")].map((e) => e.getBoundingClientRect().width));
    }
    const top = Math.floor(canvas.height / 2);
    const { data, width, height } = canvas.getContext("2d").getImageData(0, top, canvas.width, canvas.height - top);
    let first = width, last = -1;
    for (let y = 0; y < height; y += 2) {
      for (let x = 0; x < width; x += 1) {
        const [r, g, b] = data.subarray(4 * (y * width + x), 4 * (y * width + x) + 3);
        if (Math.max(r, g, b) - Math.min(r, g, b) < 40) continue; // white, grey or text
        first = Math.min(first, x);
        last = Math.max(last, x);
      }
    }
    return last < 0 ? 0 : ((last - first + 1) * canvas.getBoundingClientRect().width) / canvas.width;
  }));
  const narrow = widths.filter((w) => w < 150).length;
  const wrong = (await page.getByTestId("stException").count()) + (await page.getByTestId("stAlertContentError").count());
  const fault = (narrow ? `, ${narrow} too narrow` : "") + (wrong ? `, ${wrong} message(s) of an error` : "");
  return { count: widths.length, widths, fault };
}
