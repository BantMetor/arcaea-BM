const path = require("node:path");
const { chromium } = require("playwright-core");

const edgePath = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const forumBase = "https://bbs.43-128-47-72.sslip.io";

async function loginLegacy(page) {
  const password = process.env.LAB_LEGACY_PASSWORD;
  if (!password) {
    throw new Error("LAB_LEGACY_PASSWORD is required");
  }

  await page.goto(`${forumBase}/login`, {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  await page.waitForTimeout(9000);
  await page.locator("#login-account-name:visible").fill("legacyuser");
  await page.locator("#login-account-password:visible").fill(password);
  await Promise.all([
    page.waitForResponse(
      (response) =>
        response.url().endsWith("/session") &&
        response.request().method() === "POST",
      { timeout: 90000 },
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
      return (await response.json()).current_user?.username === "legacyuser";
    },
    null,
    { timeout: 90000 },
  );
}

async function main() {
  const oidcPassword = process.env.LAB_OIDC_PASSWORD;
  if (!oidcPassword) {
    throw new Error("LAB_OIDC_PASSWORD is required");
  }

  const browser = await chromium.launch({
    executablePath: edgePath,
    headless: true,
  });
  const context = await browser.newContext();
  const page = await context.newPage();

  await loginLegacy(page);
  await page.goto(`${forumBase}/my/preferences/account`, {
    waitUntil: "domcontentloaded",
    timeout: 90000,
  });
  await page.waitForTimeout(10000);

  await Promise.all([
    page.waitForURL(/auth\.43-128-47-72\.sslip\.io/, {
      timeout: 90000,
      waitUntil: "domcontentloaded",
    }),
    page.getByRole("button", { name: "Connect", exact: true }).click(),
  ]);
  await page.waitForTimeout(10000);

  await page.screenshot({
    path: path.join(__dirname, "authentik-login.png"),
    fullPage: true,
  });
  console.log(
    JSON.stringify(
      {
        title: await page.title(),
        url: page.url(),
        text: (await page.locator("body").innerText()).slice(0, 8000),
        buttons: await page.locator("button").evaluateAll((nodes) =>
          nodes.map((node) => ({
            text: node.innerText.trim(),
            disabled: node.disabled,
          })),
        ),
        inputs: await page.locator("input").evaluateAll((nodes) =>
          nodes.map((node) => ({
            type: node.type,
            name: node.name,
            id: node.id,
            placeholder: node.placeholder,
            ariaLabel: node.getAttribute("aria-label"),
            visible: Boolean(node.offsetWidth || node.offsetHeight),
          })),
        ),
      },
      null,
      2,
    ),
  );

  await page.locator("#ak-identifier-input:visible").fill("oidcuser");
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.waitForFunction(
    () => {
      const input = document.querySelector('input[name="password"]');
      return input && input.offsetWidth > 0 && input.offsetHeight > 0;
    },
    null,
    { timeout: 60000 },
  );
  const passwordInput = page.locator('input[name="password"]:visible');
  await passwordInput.click();
  await passwordInput.pressSequentially(oidcPassword, { delay: 30 });
  if (!(await passwordInput.inputValue())) {
    throw new Error("Authentik password field is empty after input");
  }
  await page.waitForTimeout(1000);
  await page.getByRole("button", { name: /^(继续|Log in)$/ }).click();

  await page.waitForURL(/bbs\.43-128-47-72\.sslip\.io/, {
    timeout: 120000,
    waitUntil: "domcontentloaded",
  });
  await page.waitForTimeout(12000);
  await page.screenshot({
    path: path.join(__dirname, "association-result.png"),
    fullPage: true,
  });
  console.log(
    JSON.stringify(
      {
        associationTitle: await page.title(),
        associationUrl: page.url(),
        associationText: (await page.locator("body").innerText()).slice(0, 10000),
        buttons: await page.locator("button").evaluateAll((nodes) =>
          nodes.map((node) => ({
            text: node.innerText.trim(),
            disabled: node.disabled,
          })),
        ),
      },
      null,
      2,
    ),
  );

  const dialog = page.locator('[role="dialog"]:visible, .modal-container:visible').first();
  await dialog.getByRole("button", { name: "Connect", exact: true }).click();
  await page.waitForTimeout(12000);
  await page.screenshot({
    path: path.join(__dirname, "association-complete.png"),
    fullPage: true,
  });
  console.log(
    JSON.stringify(
      {
        finalTitle: await page.title(),
        finalUrl: page.url(),
        finalText: (await page.locator("body").innerText()).slice(0, 10000),
        buttons: await page.locator("button").evaluateAll((nodes) =>
          nodes.map((node) => ({
            text: node.innerText.trim(),
            disabled: node.disabled,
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
