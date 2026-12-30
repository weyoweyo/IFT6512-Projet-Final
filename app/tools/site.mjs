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
