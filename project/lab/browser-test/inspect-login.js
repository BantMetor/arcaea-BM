const path = require("node:path");
const { chromium } = require("playwright-core");

const edgePath = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const forumUrl = "https://bbs.43-128-47-72.sslip.io/login";

async function main() {
  const browser = await chromium.launch({
    executablePath: edgePath,
    headless: true,
  });
  const context = await browser.newContext({
    ignoreHTTPSErrors: false,
  });
  const page = await context.newPage();
  await page.goto(forumUrl, {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  await page.waitForTimeout(12000);

  await page.screenshot({
    path: path.join(__dirname, "forum-login.png"),
    fullPage: true,
  });

  const result = {
    title: await page.title(),
    url: page.url(),
    text: (await page.locator("body").innerText()).slice(0, 6000),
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
    inputs: await page.locator("input").evaluateAll((nodes) =>
      nodes.map((node) => ({
        type: node.type,
        name: node.name,
        id: node.id,
        placeholder: node.placeholder,
        ariaLabel: node.getAttribute("aria-label"),
      })),
    ),
  };

  console.log(JSON.stringify(result, null, 2));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
