const path = require("node:path");
const { chromium } = require("playwright-core");

const edgePath = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const forumBase = "https://bbs.43-128-47-72.sslip.io";

async function main() {
  const password = process.env.LAB_LEGACY_PASSWORD;
  if (!password) {
    throw new Error("LAB_LEGACY_PASSWORD is required");
  }

  const browser = await chromium.launch({
    executablePath: edgePath,
    headless: true,
  });
  const context = await browser.newContext();
  const page = await context.newPage();

  await page.goto(`${forumBase}/login`, {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  await page.waitForTimeout(10000);
  await page.locator("#login-account-name:visible").fill("legacyuser");
  await page.locator("#login-account-password:visible").fill(password);
  await Promise.all([
    page.waitForResponse(
      (response) =>
        response.url().endsWith("/session") &&
        response.request().method() === "POST",
      { timeout: 60000 },
    ),
    page.getByRole("button", { name: "Log In", exact: true }).click(),
  ]);
  await page.waitForFunction(
    async () => {
      const response = await fetch("/session/current.json", {
        headers: { Accept: "application/json" },
      });
      if (!response.ok) {
        return false;
      }
      const data = await response.json();
      return data.current_user?.username === "legacyuser";
    },
    null,
    { timeout: 90000 },
  );
  await page.waitForTimeout(8000);

  console.log(
    JSON.stringify(
      {
        afterLoginTitle: await page.title(),
        afterLoginUrl: page.url(),
        afterLoginText: (await page.locator("body").innerText()).slice(0, 3000),
      },
      null,
      2,
    ),
  );

  await page.goto(`${forumBase}/my/preferences/security`, {
    waitUntil: "domcontentloaded",
    timeout: 90000,
  });
  await page.waitForTimeout(12000);
  await page.screenshot({
    path: path.join(__dirname, "security-page.png"),
    fullPage: true,
  });

  console.log(
    JSON.stringify(
      {
        securityTitle: await page.title(),
        securityUrl: page.url(),
        securityText: (await page.locator("body").innerText()).slice(0, 8000),
        buttons: await page.locator("button").evaluateAll((nodes) =>
          nodes.map((node) => ({
            text: node.innerText.trim(),
            disabled: node.disabled,
          })),
        ),
        links: await page.locator("a").evaluateAll((nodes) =>
          nodes.map((node) => ({
            text: node.innerText.trim(),
            href: node.getAttribute("href"),
          })),
        ),
      },
      null,
      2,
    ),
  );

  await page.goto(`${forumBase}/my/preferences/account`, {
    waitUntil: "domcontentloaded",
    timeout: 90000,
  });
  await page.waitForTimeout(10000);
  console.log(
    JSON.stringify(
      {
        accountTitle: await page.title(),
        accountUrl: page.url(),
        accountText: (await page.locator("body").innerText()).slice(0, 10000),
        accountButtons: await page.locator("button").evaluateAll((nodes) =>
          nodes.map((node) => ({
            text: node.innerText.trim(),
            disabled: node.disabled,
          })),
        ),
        accountLinks: await page.locator("a").evaluateAll((nodes) =>
          nodes.map((node) => ({
            text: node.innerText.trim(),
            href: node.getAttribute("href"),
          })),
        ),
      },
      null,
      2,
    ),
  );

  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
