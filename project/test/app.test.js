import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { createApp } from "../src/app.js";
import { hashPassword } from "../src/auth.js";
import { createTaskRepository } from "../src/db.js";
import { listPosts, renderMarkdown } from "../src/posts.js";

async function withServer(run) {
  const directory = await mkdtemp(join(tmpdir(), "bantmetor-site-"));
  const databasePath = join(directory, "test.db");
  const repository = createTaskRepository(databasePath);
  const app = createApp({ repository });
  const server = app.listen(0, "127.0.0.1");

  await new Promise((resolve) => server.once("listening", resolve));
  const address = server.address();
  const baseUrl = `http://127.0.0.1:${address.port}`;

  try {
    await run({ baseUrl, repository });
  } finally {
    await new Promise((resolve, reject) => {
      server.close((error) => (error ? reject(error) : resolve()));
    });
    repository.close();
    await rm(directory, { recursive: true, force: true });
  }
}

function createClient(baseUrl) {
  const cookies = new Map();

  async function request(path, { method = "GET", form = null } = {}) {
    const headers = {};

    if (cookies.size > 0) {
      headers.cookie = [...cookies.entries()]
        .map(([name, value]) => `${name}=${value}`)
        .join("; ");
    }

    let body;

    if (form) {
      headers["content-type"] = "application/x-www-form-urlencoded";
      body = new URLSearchParams(form);
    }

    const response = await fetch(`${baseUrl}${path}`, {
      method,
      headers,
      body,
      redirect: "manual",
    });
    const setCookieHeaders =
      response.headers.getSetCookie?.() ??
      [response.headers.get("set-cookie")].filter(Boolean);

    for (const setCookie of setCookieHeaders) {
      const [pair] = setCookie.split(";");
      const separator = pair.indexOf("=");
      const name = pair.slice(0, separator);
      const value = pair.slice(separator + 1);

      if (value) {
        cookies.set(name, value);
      } else {
        cookies.delete(name);
      }
    }

    return response;
  }

  return {
    request,
    cookie(name) {
      return cookies.get(name) ?? "";
    },
  };
}

async function register(client, username, password = "correct-horse-battery") {
  await client.request("/register");
  const csrf = client.cookie("bm_csrf");
  const response = await client.request("/register", {
    method: "POST",
    form: {
      _csrf: csrf,
      username,
      password,
      confirmation: password,
      returnTo: "/blog/essayfrance",
    },
  });

  assert.equal(response.status, 303);
  assert.ok(client.cookie("bm_session"));
  const setCookies = response.headers.getSetCookie();
  const sessionCookie = setCookies.find((value) =>
    value.startsWith("bm_session="),
  );
  assert.match(sessionCookie, /HttpOnly/);
  assert.match(sessionCookie, /SameSite=Lax/);
  return response;
}

async function login(client, username, password = "correct-horse-battery") {
  await client.request("/login");
  const csrf = client.cookie("bm_csrf");
  const response = await client.request("/login", {
    method: "POST",
    form: {
      _csrf: csrf,
      username,
      password,
      returnTo: "/blog/essayfrance",
    },
  });

  return response;
}

test("renders the interactive landing page with privacy headers", async () => {
  await withServer(async ({ baseUrl }) => {
    const page = await fetch(baseUrl);
    const html = await page.text();

    assert.equal(page.status, 200);
    assert.match(html, /越过/);
    assert.match(html, /事件视界/);
    assert.match(html, /landing\.js/);
    assert.match(html, /theme\.js\?v=/);
    assert.match(html, /data-theme-toggle/);
    assert.match(page.headers.get("content-security-policy"), /default-src 'self'/);
    assert.equal(page.headers.get("x-robots-tag"), "noindex, nofollow");
  });
});

test("lists posts and renders a complete article", async () => {
  await withServer(async ({ baseUrl }) => {
    const blog = await fetch(`${baseUrl}/blog`);
    const blogHtml = await blog.text();

    assert.equal(blog.status, 200);
    assert.match(blogHtml, /法语功能词占比的历时演变/);
    assert.match(blogHtml, /AI生成文本去除重复性方面的研究/);
    assert.match(blogHtml, /树链剖分模板/);
    assert.match(blogHtml, /洛谷专栏文章索引/);
    assert.match(blogHtml, /Treap 与红黑树：从旋转到删除的完整实现/);
    assert.match(blogHtml, /珂学算法 7｜第十分块与时间回滚/);
    assert.match(blogHtml, /2026\/12\/05/);
    assert.match(blogHtml, /2026\/09\/02/);
    assert.match(blogHtml, /2026\/09\/01/);
    assert.match(blogHtml, /2026\/08\/28/);
    assert.doesNotMatch(blogHtml, /第一束光/);
    assert.doesNotMatch(blogHtml, /为什么入口是一颗黑洞/);
    assert.match(blogHtml, /更早的记录/);
    assert.ok(
      blogHtml.indexOf("洛谷专栏文章索引") <
        blogHtml.indexOf("Treap 与红黑树：从旋转到删除的完整实现"),
    );
    assert.ok(
      blogHtml.indexOf("Treap 与红黑树：从旋转到删除的完整实现") <
        blogHtml.indexOf("珂学算法 7｜第十分块与时间回滚"),
    );
    assert.ok(
      blogHtml.indexOf("珂学算法 7｜第十分块与时间回滚") <
        blogHtml.indexOf("法语功能词占比的历时演变"),
    );
    assert.ok(
      blogHtml.indexOf("法语功能词占比的历时演变") <
        blogHtml.indexOf("AI生成文本去除重复性方面的研究"),
    );
    assert.ok(
      blogHtml.indexOf("AI生成文本去除重复性方面的研究") <
        blogHtml.indexOf("树链剖分模板"),
    );

    const article = await fetch(`${baseUrl}/blog/essayfrance`);
    const articleHtml = await article.text();

    assert.equal(article.status, 200);
    assert.match(articleHtml, /结论速览/);
    assert.match(articleHtml, /table-scroll/);
    assert.match(articleHtml, /本文目录/);
    assert.match(articleHtml, /article-content/);
    assert.match(articleHtml, /vendor\/katex\/katex\.min\.css/);

    const indexArticle = await fetch(`${baseUrl}/blog/luogu-column-index`);
    const indexHtml = await indexArticle.text();
    assert.equal(indexArticle.status, 200);
    assert.match(
      indexHtml,
      /https:\/\/www\.luogu\.com\.cn\/user\/389729\/article/,
    );
    assert.match(indexHtml, /算法简述/);
    assert.match(indexHtml, /CSP-2023 游记/);
    assert.match(indexHtml, /P5717/);

    const balanceArticle = await fetch(
      `${baseUrl}/blog/treap-red-black-tree`,
    );
    const balanceHtml = await balanceArticle.text();
    assert.equal(balanceArticle.status, 200);
    assert.match(balanceHtml, /class Treap/);
    assert.match(balanceHtml, /class RedBlackTree/);
    assert.match(balanceHtml, /删除详解：从“双重黑”到四种修复/);
  });
});

test("renders GFM markdown and inline and display LaTeX", () => {
  const { html } = renderMarkdown(`
| 项目 | 数值 |
| --- | --- |
| 质能方程 | $E = mc^2$ |

\\[
\\sum_{i=1}^{n} i = \\frac{n(n+1)}{2}
\\]
`);

  assert.match(html, /<table>/);
  assert.match(html, /class="katex"/);
  assert.match(html, /class="katex-display"/);
});

test("renders safe Bilibili embeds and imports the eight Kexue groups", () => {
  const { html } = renderMarkdown(
    "::bilibili BV1F6Wk6JEBS | 合集 OP",
  );
  assert.match(html, /player\.bilibili\.com\/player\.html\?bvid=BV1F6Wk6JEBS/);
  assert.match(html, /https:\/\/www\.bilibili\.com\/video\/BV1F6Wk6JEBS/);
  assert.match(html, /class="video-embed"/);

  const groupPosts = listPosts()
    .filter((post) => post.slug.startsWith("ke-xue-algorithm-"))
    .sort((left, right) => left.slug.localeCompare(right.slug));
  assert.equal(groupPosts.length, 8);
  assert.equal(
    groupPosts.reduce(
      (count, post) => count + (post.html.match(/class="video-embed"/g) ?? []).length,
      0,
    ),
    22,
  );
  assert.equal(groupPosts[0].date, "2026-11-14T13:35:00");
  assert.equal(groupPosts[7].date, "2026-12-04T23:30:00");
});

test("renders archive, about, and filtered tag pages", async () => {
  await withServer(async ({ baseUrl }) => {
    assert.equal((await fetch(`${baseUrl}/archive`)).status, 200);
    assert.equal((await fetch(`${baseUrl}/about`)).status, 200);

    const tagPage = await fetch(`${baseUrl}/blog?tag=${encodeURIComponent("论文")}`);
    const tagHtml = await tagPage.text();
    assert.equal(tagPage.status, 200);
    assert.match(tagHtml, /标签：论文/);
    assert.match(tagHtml, /法语功能词占比的历时演变/);
    assert.match(tagHtml, /AI生成文本去除重复性方面的研究/);
  });
});

test("returns health status and a useful 404 page", async () => {
  await withServer(async ({ baseUrl }) => {
    const health = await fetch(`${baseUrl}/healthz`);
    assert.deepEqual(await health.json(), { status: "ok" });

    const missing = await fetch(`${baseUrl}/blog/not-a-real-post`);
    const html = await missing.text();
    assert.equal(missing.status, 404);
    assert.match(html, /没有这篇记录/);

    const robots = await fetch(`${baseUrl}/robots.txt`);
    assert.match(await robots.text(), /Disallow: \//);
  });
});

test("anonymous visitors can read but receive a login prompt for interaction", async () => {
  await withServer(async ({ baseUrl }) => {
    const client = createClient(baseUrl);
    const response = await client.request("/blog/essayfrance");
    const html = await response.text();

    assert.equal(response.status, 200);
    assert.match(html, /游客可以阅读全部内容/);
    assert.match(html, /登录后加入共振/);
    assert.match(html, /登录后可评论和点赞/);
    assert.doesNotMatch(html, /id="comment-body"/);
  });
});

test("registers a user, comments, and toggles likes", async () => {
  await withServer(async ({ baseUrl, repository }) => {
    const client = createClient(baseUrl);
    await register(client, "reader_one");

    const user = repository.findUserByUsername("reader_one");
    assert.equal(user.role, "member");
    assert.notEqual(user.passwordHash, "correct-horse-battery");
    assert.match(user.passwordHash, /^scrypt\$/);

    let response = await client.request("/blog/essayfrance");
    let html = await response.text();
    assert.match(html, /@reader_one/);
    assert.match(html, /id="comment-body"/);

    const csrf = client.cookie("bm_csrf");
    response = await client.request("/blog/essayfrance/comments", {
      method: "POST",
      form: {
        _csrf: csrf,
        body: "这是第一条回应。",
      },
    });
    assert.equal(response.status, 303);

    response = await client.request("/blog/essayfrance");
    html = await response.text();
    assert.match(html, /这是第一条回应。/);
    assert.match(html, /@reader_one/);

    response = await client.request("/blog/essayfrance/like", {
      method: "POST",
      form: { _csrf: csrf },
    });
    assert.equal(response.status, 303);

    response = await client.request("/blog/essayfrance");
    html = await response.text();
    assert.match(html, /取消共振/);
    assert.match(html, /<dd>1<\/dd>/);

    response = await client.request("/blog/essayfrance/like", {
      method: "POST",
      form: { _csrf: csrf },
    });
    assert.equal(response.status, 303);

    response = await client.request("/blog/essayfrance");
    html = await response.text();
    assert.match(html, /加入共振/);
    assert.match(html, /<dd>0<\/dd>/);
  });
});

test("escapes comment HTML and rejects a second comment during cooldown", async () => {
  await withServer(async ({ baseUrl }) => {
    const client = createClient(baseUrl);
    await register(client, "safe_writer");
    const csrf = client.cookie("bm_csrf");

    await client.request("/blog/essayfrance/comments", {
      method: "POST",
      form: {
        _csrf: csrf,
        body: "<script>alert(1)</script>",
      },
    });

    const article = await client.request("/blog/essayfrance");
    const html = await article.text();
    assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
    assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);

    const second = await client.request("/blog/essayfrance/comments", {
      method: "POST",
      form: {
        _csrf: csrf,
        body: "第二条回应",
      },
    });
    assert.equal(second.status, 303);
    assert.match(second.headers.get("location"), /error=comment-slow/);
  });
});

test("requires login and CSRF for mutations", async () => {
  await withServer(async ({ baseUrl }) => {
    const client = createClient(baseUrl);
    await client.request("/blog/essayfrance");
    const csrf = client.cookie("bm_csrf");

    const noCsrf = await client.request("/blog/essayfrance/like", {
      method: "POST",
      form: {},
    });
    assert.equal(noCsrf.status, 403);

    const guestLike = await client.request("/blog/essayfrance/like", {
      method: "POST",
      form: { _csrf: csrf },
    });
    assert.equal(guestLike.status, 303);
    assert.match(
      guestLike.headers.get("location"),
      /\/login\?next=%2Fblog%2Fessayfrance%23echoes/,
    );
  });
});

test("lets users remove their own comments and admins remove any comment", async () => {
  await withServer(async ({ baseUrl, repository }) => {
    const writer = createClient(baseUrl);
    const other = createClient(baseUrl);
    const admin = createClient(baseUrl);

    await register(writer, "comment_owner");
    await register(other, "other_reader");
    repository.createUser({
      username: "site_admin",
      passwordHash: await hashPassword("admin-password-long"),
      role: "admin",
    });

    const writerCsrf = writer.cookie("bm_csrf");
    await writer.request("/blog/essayfrance/comments", {
      method: "POST",
      form: {
        _csrf: writerCsrf,
        body: "这是一条需要管理的回应。",
      },
    });

    const comment = repository.getPostEngagement("essayfrance").comments[0];
    const otherCsrf = other.cookie("bm_csrf");
    let response = await other.request(`/comments/${comment.id}/hide`, {
      method: "POST",
      form: { _csrf: otherCsrf },
    });
    assert.equal(response.status, 403);

    response = await login(
      admin,
      "site_admin",
      "admin-password-long",
    );
    assert.equal(response.status, 303);

    response = await admin.request(`/comments/${comment.id}/hide`, {
      method: "POST",
      form: { _csrf: admin.cookie("bm_csrf") },
    });
    assert.equal(response.status, 303);
    assert.equal(repository.getPostEngagement("essayfrance").comments.length, 0);
  });
});

test("logs out by invalidating the server-side session", async () => {
  await withServer(async ({ baseUrl, repository }) => {
    const client = createClient(baseUrl);
    await register(client, "leaving_user");
    assert.equal(repository.findUserByUsername("leaving_user").role, "member");

    const response = await client.request("/logout", {
      method: "POST",
      form: { _csrf: client.cookie("bm_csrf") },
    });
    assert.equal(response.status, 303);
    assert.equal(client.cookie("bm_session"), "");

    const page = await client.request("/blog");
    const html = await page.text();
    assert.doesNotMatch(html, /@leaving_user/);
    assert.match(html, /登录/);
  });
});
