const { chromium } = require("playwright-core");

const edgePath = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const forumBase = "https://bbs.43-128-47-72.sslip.io";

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

  await page.goto(`${forumBase}/login`, {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  await page.waitForTimeout(10000);
  await Promise.all([
    page.waitForURL(/auth\.43-128-47-72\.sslip\.io/, {
      timeout: 90000,
      waitUntil: "domcontentloaded",
    }),
    page
      .getByRole("button", { name: "with OpenID Connect", exact: true })
      .click(),
  ]);
  await page.waitForTimeout(6000);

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
  await page.getByRole("button", { name: /^(继续|Log in)$/ }).click();

  await page.waitForURL(/bbs\.43-128-47-72\.sslip\.io/, {
    timeout: 120000,
    waitUntil: "domcontentloaded",
  });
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
    { timeout: 120000 },
  );

  let current = null;
  for (let attempt = 1; attempt <= 5; attempt += 1) {
    const response = await context.request.get(
      `${forumBase}/session/current.json`,
      { headers: { Accept: "application/json" } },
    );
    const contentType = response.headers()["content-type"] || "";
    if (response.ok() && contentType.includes("application/json")) {
      current = await response.json();
      break;
    }
    await page.waitForTimeout(3000);
  }
  if (!current) {
    throw new Error("Could not read the current Discourse session");
  }

  console.log(
    JSON.stringify(
      {
        title: await page.title(),
        url: page.url(),
        username: current.current_user?.username,
        userId: current.current_user?.id,
        admin: current.current_user?.admin,
        text: (await page.locator("body").innerText()).slice(0, 5000),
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
