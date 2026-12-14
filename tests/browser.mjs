// Run after building both the production site and the synthetic integration site.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const modulePath = process.env.PLAYWRIGHT_MODULE;
assert(modulePath, "Set PLAYWRIGHT_MODULE to the path of Playwright's index.mjs");
const { chromium } = await import(pathToFileURL(resolve(modulePath)));
const output = process.env.REGISTRY_BROWSER_OUTPUT || ".build/browser";
const server = (port, directory) => spawn(process.env.REGISTRY_PYTHON || ".venv/bin/python", [
  "-m", "http.server", "--bind", "127.0.0.1", "--directory", directory, String(port),
], { stdio: "ignore" });

const servers = [server(13138, ".build/public"), server(13139, ".build/fixture-site")];
const base = "http://127.0.0.1:13138";
const fixture = "http://127.0.0.1:13139";
const browser = await chromium.launch({
  ...(process.env.REGISTRY_CHROME ? { executablePath: process.env.REGISTRY_CHROME } : {}),
});
const errors = [];
try {
  const desktop = await browser.newContext({ viewport: { width: 1440, height: 1040 }, colorScheme: "light" });
  const page = await desktop.newPage();
  page.setDefaultTimeout(9000);
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(base);
  assert.equal(await page.locator("h1").textContent(), "Icy Seas Standards");
  await page.keyboard.press("Tab");
  assert.equal(await page.locator(":focus").textContent(), "Skip to content");
  await page.keyboard.press("Enter");
  assert.match(page.url(), /#main$/);
  await page.screenshot({ path: output + "/home.png", fullPage: true });
  await page.goto(base + "/standards/");
  await page.getByLabel("Find a standard").fill("instrument");
  assert.equal(await page.locator(".catalog tbody tr:visible").count(), 1);
  await page.getByRole("button", { name: "Reset" }).click();
  await page.waitForFunction(() => document.querySelectorAll(".catalog tbody tr:not([hidden])").length === 7);
  await page.getByLabel("Status", { exact: true }).selectOption("proposal");
  assert.equal(await page.locator(".catalog tbody tr:visible").count(), 3);
  await page.goto(base + "/id/ISC-0001/");
  await page.waitForURL("**/standards/ias/");
  assert.match(await page.locator("h1").textContent(), /Instrument Archive Standard/);
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  await page.reload();
  assert.equal(await page.locator("html").getAttribute("data-theme"), "dark");
  await page.screenshot({ path: output + "/standard-dark.png", fullPage: true });
  await page.goto(base + "/search/?q=instrument");
  const result = page.locator("#search-results a", { hasText: "Instrument Archive Standard" });
  await result.first().waitFor();
  assert.equal(await result.first().getAttribute("href"), "/standards/ias/");
  await page.goto(fixture + "/standards/fictional-renamed/latest/");
  await page.waitForURL("**/standards/fictional/1.1.0/");
  assert.equal(await page.locator("#version-select").inputValue(), "/standards/fictional/1.1.0/");
  await page.locator(".diagram-output iframe").waitFor();
  await page.locator("#version-select").selectOption("/standards/fictional/1.2.0/");
  await page.waitForURL("**/standards/fictional/1.2.0/");
  assert.match(await page.locator(".notice.warning").first().textContent(), /Withdrawn/);
  const file = page.waitForEvent("download");
  await page.getByRole("link", { name: "Specification Markdown" }).click();
  assert.equal((await file).suggestedFilename(), "specification.md");
  await page.goto(fixture + "/search/?q=polar");
  await page.getByRole("status").filter({ hasText: "0 results" }).waitFor();
  await page.getByRole("checkbox", { name: /Include historical/ }).check();
  await page.locator("#search-results a", { hasText: "Working draft" }).waitFor();
  await desktop.close();

  const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const mobilePage = await mobile.newPage();
  await mobilePage.goto(base);
  const menu = mobilePage.getByRole("button", { name: "Toggle navigation" });
  assert.equal(await mobilePage.getByRole("navigation", { name: "Primary", exact: true }).isVisible(), false);
  await menu.click();
  await mobilePage.getByRole("navigation", { name: "Primary", exact: true }).getByRole("link", { name: "Standards" }).waitFor();
  await mobilePage.keyboard.press("Escape");
  assert.equal(await menu.getAttribute("aria-expanded"), "false");
  assert(await mobilePage.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await mobilePage.screenshot({ path: output + "/mobile.png", fullPage: true });
  await mobile.close();

  const noScript = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 844 } });
  const accessible = await noScript.newPage();
  await accessible.goto(base);
  assert(await accessible.getByRole("navigation", { name: "Primary", exact: true }).isVisible());
  await accessible.goto(fixture + "/standards/fictional/1.1.0/");
  assert(await accessible.locator("noscript a[href='/standards/fictional/1.0.0/']").isVisible());
  await noScript.close();

  assert.deepEqual(errors, []);
  console.log("Browser checks passed for desktop, mobile, dark mode, search, versions, downloads, and disabled JavaScript.");
} finally {
  await browser.close();
  for (const process of servers) process.kill();
}
