import express from "express";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { statSync } from "node:fs";
import {
  CSRF_COOKIE,
  CSRF_TTL_MS,
  SESSION_COOKIE,
  SESSION_TTL_MS,
  createOpaqueToken,
  createRateLimiter,
  hashOpaqueToken,
  hashPassword,
  isOpaqueToken,
  normalizeUsername,
  readCookie,
  safeReturnTo,
  safeTokenEquals,
  secureCookieOptions,
  validatePassword,
  validateUsername,
  verifyPassword,
} from "./auth.js";
import {
  findPost,
  getPostNavigation,
  listArchive,
  listPosts,
  listTags,
} from "./posts.js";

const currentDirectory = dirname(fileURLToPath(import.meta.url));
const projectRoot = join(currentDirectory, "..");
const stylesVersion = Math.trunc(
  statSync(join(projectRoot, "public", "styles.css")).mtimeMs,
).toString(36);
const COMMENT_MAX_LENGTH = 1000;
const COMMENT_COOLDOWN_MS = 20_000;
const DUMMY_PASSWORD_HASH =
  "scrypt$sJM7VisfCJa5DdJv4CtlSA$Zkbq_NayVvCvCMa4Zi_iPUht3gFB_7Bj-UNKaYfqqqZeMv0_rfRjHExv0a5Xd_lGEZ7uJodwzZw3my-YSarvvQ";

const notices = {
  welcome: "账号已建立。现在可以点赞和留下回应。",
  "signed-out": "已安全退出。",
  liked: "已加入这篇记录的共振。",
  unliked: "已取消共振。",
  commented: "回应已经留下。",
  "comment-removed": "回应已移除。",
};

const errors = {
  "comment-empty": "回应不能为空。",
  "comment-long": `回应最多 ${COMMENT_MAX_LENGTH} 个字符。`,
  "comment-slow": "回应太快了，请稍等一会儿再发送。",
};

const loginLimiter = createRateLimiter({
  limit: 5,
  windowMs: 15 * 60 * 1000,
  blockMs: 15 * 60 * 1000,
});

const registerLimiter = createRateLimiter({
  limit: 5,
  windowMs: 60 * 60 * 1000,
  blockMs: 60 * 60 * 1000,
});

function formatCommunityTime(value) {
  const date = new Date(value);

  if (Number.isNaN(date.valueOf())) {
    return "";
  }

  return new Intl.DateTimeFormat("zh-CN", {
    timeZone: "Asia/Shanghai",
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

function commentLength(value) {
  return Array.from(value).length;
}

function setCsrfCookie(request, response) {
  const token = createOpaqueToken();
  response.cookie(
    CSRF_COOKIE,
    token,
    secureCookieOptions(request, CSRF_TTL_MS),
  );
  response.locals.csrfToken = token;
  return token;
}

function establishSession({
  request,
  response,
  repository,
  userId,
  sessionTtlMs,
  now,
}) {
  const token = createOpaqueToken();
  const expiresAt = new Date(now().getTime() + sessionTtlMs).toISOString();

  repository.createSession(hashOpaqueToken(token), userId, expiresAt);
  repository.deleteExpiredSessions(now().toISOString());
  response.cookie(
    SESSION_COOKIE,
    token,
    secureCookieOptions(request, sessionTtlMs),
  );
}

function clearSession(request, response, repository) {
  const token = readCookie(request, SESSION_COOKIE);

  if (isOpaqueToken(token)) {
    repository.deleteSession(hashOpaqueToken(token));
  }

  response.clearCookie(SESSION_COOKIE, {
    httpOnly: true,
    sameSite: "lax",
    secure: request.secure,
    path: "/",
  });
}

function renderAuthPage(
  response,
  {
    mode,
    error = "",
    username = "",
    returnTo = "/blog",
    status = 200,
  },
) {
  const isRegister = mode === "register";

  response.set("Cache-Control", "no-store");
  return response.status(status).render("auth", {
    pageTitle: isRegister ? "建立观测身份" : "登录",
    pageDescription: isRegister
      ? "建立 Bantmetor 观测身份，参与文章讨论。"
      : "登录 Bantmetor，点赞并参与文章讨论。",
    bodyClass: "page-auth",
    activeSection: "account",
    mode,
    title: isRegister ? "建立观测身份" : "回到观测站",
    intro: isRegister
      ? "账号只用于点赞、评论和区分回应者。文章仍对所有人公开。"
      : "登录后可以点赞和评论；不登录也可以阅读全部记录。",
    submitLabel: isRegister ? "建立身份" : "登录",
    error,
    username,
    returnTo,
  });
}

function redirectToLogin(response, returnTo) {
  return response.redirect(
    303,
    `/login?next=${encodeURIComponent(safeReturnTo(returnTo))}`,
  );
}

function renderNotFound(response) {
  return response.status(404).render("error", {
    pageTitle: "找不到文章",
    pageDescription: "这篇文章不在当前记录中。",
    bodyClass: "page-journal",
    title: "没有这篇记录",
    message: "地址可能已经改变，或者文章仍停留在事件视界另一侧。",
  });
}

function withNotice(path, notice) {
  const hashIndex = path.indexOf("#");
  const pathname = hashIndex === -1 ? path : path.slice(0, hashIndex);
  const hash = hashIndex === -1 ? "" : path.slice(hashIndex);
  const separator = pathname.includes("?") ? "&" : "?";
  return `${pathname}${separator}notice=${notice}${hash}`;
}

export function createApp({
  repository,
  sessionTtlMs = SESSION_TTL_MS,
  now = () => new Date(),
}) {
  const app = express();

  app.disable("x-powered-by");
  app.set("trust proxy", "loopback");
  app.set("view engine", "ejs");
  app.set("views", join(projectRoot, "views"));

  app.use((request, response, next) => {
    response.set({
      "Content-Security-Policy":
        "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src https://player.bilibili.com; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
      "Referrer-Policy": "strict-origin-when-cross-origin",
      "X-Content-Type-Options": "nosniff",
      "X-Frame-Options": "DENY",
      "X-Robots-Tag": "noindex, nofollow",
    });
    next();
  });

  app.use(express.static(join(projectRoot, "public"), { maxAge: "1h" }));
  app.use(express.urlencoded({ extended: false, limit: "24kb" }));

  app.use((request, response, next) => {
    response.locals.siteName = "Bantmetor";
    response.locals.currentPath = request.path;
    response.locals.currentUrl = request.originalUrl;
    response.locals.activeSection = "";
    response.locals.isSecure = request.secure;
    response.locals.stylesVersion = stylesVersion;

    let csrfToken = readCookie(request, CSRF_COOKIE);

    if (!isOpaqueToken(csrfToken)) {
      csrfToken = setCsrfCookie(request, response);
    }

    response.locals.csrfToken = csrfToken;

    const sessionToken = readCookie(request, SESSION_COOKIE);
    const currentUser = isOpaqueToken(sessionToken)
      ? repository.findSessionUser(
          hashOpaqueToken(sessionToken),
          now().toISOString(),
        )
      : null;

    request.user = currentUser;
    response.locals.currentUser = currentUser;
    response.locals.isAdmin = currentUser?.role === "admin";
    next();
  });

  app.use((request, response, next) => {
    if (request.method !== "POST") {
      return next();
    }

    const expected = readCookie(request, CSRF_COOKIE);
    const supplied =
      typeof request.body?._csrf === "string" ? request.body._csrf : "";

    if (!safeTokenEquals(expected, supplied)) {
      return response.status(403).render("error", {
        pageTitle: "请求已拒绝",
        pageDescription: "页面校验信息已经失效。",
        bodyClass: "page-journal",
        title: "请求已拒绝",
        message: "页面校验信息已经失效，请刷新页面后再试。",
      });
    }

    return next();
  });

  app.get("/", (request, response) => {
    response.render("index", {
      pageTitle: "越过事件视界",
      pageDescription:
        "Bantmetor 的个人记录站。穿过黑洞入口，阅读文章、笔记与正在生长的项目。",
      bodyClass: "page-landing",
    });
  });

  app.get("/login", (request, response) => {
    const returnTo = safeReturnTo(request.query.next, "/blog");

    if (request.user) {
      return response.redirect(303, returnTo);
    }

    return renderAuthPage(response, { mode: "login", returnTo });
  });

  app.post("/login", async (request, response) => {
    const username = normalizeUsername(request.body.username);
    const password =
      typeof request.body.password === "string" ? request.body.password : "";
    const returnTo = safeReturnTo(request.body.returnTo, "/blog");
    const rateKey = `${request.ip}|${username.toLocaleLowerCase("zh-CN")}`;
    const rate = loginLimiter.check(rateKey);

    if (!rate.allowed) {
      response.set("Retry-After", String(Math.ceil(rate.retryAfterMs / 1000)));
      return renderAuthPage(response, {
        mode: "login",
        status: 429,
        username,
        returnTo,
        error: "登录尝试过多，请十五分钟后再试。",
      });
    }

    if (!username || !password) {
      return renderAuthPage(response, {
        mode: "login",
        status: 400,
        username,
        returnTo,
        error: "请输入用户名和密码。",
      });
    }

    const user = repository.findUserByUsername(username);
    const passwordMatches = await verifyPassword(
      password,
      user?.passwordHash ?? DUMMY_PASSWORD_HASH,
    );

    if (!user || !passwordMatches) {
      loginLimiter.fail(rateKey);
      return renderAuthPage(response, {
        mode: "login",
        status: 401,
        username,
        returnTo,
        error: "用户名或密码不正确。",
      });
    }

    loginLimiter.reset(rateKey);
    establishSession({
      request,
      response,
      repository,
      userId: user.id,
      sessionTtlMs,
      now,
    });
    setCsrfCookie(request, response);
    return response.redirect(303, returnTo);
  });

  app.get("/register", (request, response) => {
    const returnTo = safeReturnTo(request.query.next, "/blog");

    if (request.user) {
      return response.redirect(303, returnTo);
    }

    return renderAuthPage(response, { mode: "register", returnTo });
  });

  app.post("/register", async (request, response) => {
    const username = normalizeUsername(request.body.username);
    const password =
      typeof request.body.password === "string" ? request.body.password : "";
    const confirmation =
      typeof request.body.confirmation === "string"
        ? request.body.confirmation
        : "";
    const returnTo = safeReturnTo(request.body.returnTo, "/blog");
    const rateKey = `register|${request.ip}`;
    const rate = registerLimiter.check(rateKey);

    if (!rate.allowed) {
      response.set("Retry-After", String(Math.ceil(rate.retryAfterMs / 1000)));
      return renderAuthPage(response, {
        mode: "register",
        status: 429,
        username,
        returnTo,
        error: "注册尝试过多，请一小时后再试。",
      });
    }

    const usernameError = validateUsername(username);
    const passwordError = validatePassword(password);
    let error = usernameError || passwordError;

    if (!error && password !== confirmation) {
      error = "两次输入的密码不一致。";
    }

    if (!error && repository.findUserByUsername(username)) {
      error = "这个用户名已经被使用。";
    }

    if (error) {
      registerLimiter.fail(rateKey);
      return renderAuthPage(response, {
        mode: "register",
        status: 400,
        username,
        returnTo,
        error,
      });
    }

    try {
      const userId = repository.createUser({
        username,
        passwordHash: await hashPassword(password),
      });
      registerLimiter.reset(rateKey);
      establishSession({
        request,
        response,
        repository,
        userId,
        sessionTtlMs,
        now,
      });
      setCsrfCookie(request, response);
      return response.redirect(303, withNotice(returnTo, "welcome"));
    } catch (error) {
      registerLimiter.fail(rateKey);
      console.error(error);
      return renderAuthPage(response, {
        mode: "register",
        status: 409,
        username,
        returnTo,
        error: "账号暂时无法建立，请更换用户名后再试。",
      });
    }
  });

  app.post("/logout", (request, response) => {
    clearSession(request, response, repository);
    setCsrfCookie(request, response);
    return response.redirect(303, "/blog?notice=signed-out");
  });

  app.get("/blog", (request, response) => {
    const posts = listPosts();
    const selectedTag = typeof request.query.tag === "string" ? request.query.tag : "";
    const visiblePosts = selectedTag
      ? posts.filter((post) => post.tags.includes(selectedTag))
      : posts;
    const [leadPost, ...remainingPosts] = visiblePosts;

    response.render("blog", {
      pageTitle: selectedTag ? `标签：${selectedTag}` : "记录",
      pageDescription:
        "关于设计、代码、系统与日常观察的长文和短记。来自事件视界之后的个人记录站。",
      bodyClass: "page-journal",
      activeSection: "journal",
      leadPost,
      posts: remainingPosts,
      selectedTag,
      tags: listTags(),
      notice: notices[request.query.notice] ?? "",
    });
  });

  app.get("/blog/:slug", (request, response) => {
    const post = findPost(request.params.slug);

    if (!post) {
      return renderNotFound(response);
    }

    const navigation = getPostNavigation(post.slug);
    const engagement = repository.getPostEngagement(
      post.slug,
      request.user,
    );

    return response.render("post", {
      pageTitle: post.title,
      pageDescription: post.description,
      bodyClass: "page-article",
      activeSection: "journal",
      post,
      navigation,
      engagement: {
        ...engagement,
        comments: engagement.comments.map((comment) => ({
          ...comment,
          displayTime: formatCommunityTime(comment.createdAt),
        })),
      },
      notice: notices[request.query.notice] ?? "",
      error: errors[request.query.error] ?? "",
    });
  });

  app.post("/blog/:slug/like", (request, response) => {
    const post = findPost(request.params.slug);

    if (!post) {
      return renderNotFound(response);
    }

    if (!request.user) {
      return redirectToLogin(response, `/blog/${post.slug}#echoes`);
    }

    const result = repository.toggleLike(request.user.id, post.slug);
    return response.redirect(
      303,
      `/blog/${post.slug}?notice=${result.liked ? "liked" : "unliked"}#echoes`,
    );
  });

  app.post("/blog/:slug/comments", (request, response) => {
    const post = findPost(request.params.slug);

    if (!post) {
      return renderNotFound(response);
    }

    if (!request.user) {
      return redirectToLogin(response, `/blog/${post.slug}#echoes`);
    }

    const body =
      typeof request.body.body === "string" ? request.body.body.trim() : "";
    let errorCode = "";

    if (!body) {
      errorCode = "comment-empty";
    } else if (commentLength(body) > COMMENT_MAX_LENGTH) {
      errorCode = "comment-long";
    } else {
      const lastCommentAt = repository.lastCommentAt(request.user.id);
      const elapsed = lastCommentAt
        ? now().getTime() - new Date(lastCommentAt).getTime()
        : Number.POSITIVE_INFINITY;

      if (elapsed < COMMENT_COOLDOWN_MS) {
        errorCode = "comment-slow";
      }
    }

    if (errorCode) {
      return response.redirect(
        303,
        `/blog/${post.slug}?error=${errorCode}#echoes`,
      );
    }

    repository.createComment(request.user.id, post.slug, body);
    return response.redirect(
      303,
      `/blog/${post.slug}?notice=commented#echoes`,
    );
  });

  app.post("/comments/:id/hide", (request, response) => {
    if (!request.user) {
      return redirectToLogin(response, "/blog");
    }

    const id = Number.parseInt(request.params.id, 10);
    const comment = Number.isSafeInteger(id)
      ? repository.findComment(id)
      : null;

    if (!comment || comment.hidden) {
      return response.status(404).render("error", {
        pageTitle: "回应不存在",
        pageDescription: "这条回应已经不存在。",
        bodyClass: "page-journal",
        title: "回应不存在",
        message: "这条回应已经不存在，或者已经被移除。",
      });
    }

    if (
      request.user.id !== comment.userId &&
      request.user.role !== "admin"
    ) {
      return response.status(403).render("error", {
        pageTitle: "无权操作",
        pageDescription: "你不能移除这条回应。",
        bodyClass: "page-journal",
        title: "无权操作",
        message: "你只能移除自己的回应。",
      });
    }

    repository.hideComment(comment.id);
    return response.redirect(
      303,
      `/blog/${comment.postSlug}?notice=comment-removed#echoes`,
    );
  });

  app.get("/archive", (request, response) => {
    response.render("archive", {
      pageTitle: "归档",
      pageDescription: "按年份和标签浏览 Bantmetor 的全部记录。",
      bodyClass: "page-journal",
      activeSection: "archive",
      archive: listArchive(),
      tags: listTags(),
    });
  });

  app.get("/about", (request, response) => {
    response.render("about", {
      pageTitle: "关于",
      pageDescription: "关于 Bantmetor 和这座仍在生长的观测站。",
      bodyClass: "page-journal",
      activeSection: "about",
    });
  });

  app.get("/healthz", (request, response) => {
    try {
      repository.ping();
      response.json({ status: "ok" });
    } catch {
      response.status(503).json({ status: "unavailable" });
    }
  });

  app.use((request, response) => {
    response.status(404).render("error", {
      pageTitle: "找不到页面",
      pageDescription: "这个地址没有对应页面。",
      bodyClass: "page-journal",
      title: "信号中断",
      message: "这个地址没有对应的页面。",
    });
  });

  app.use((error, request, response, next) => {
    console.error(error);

    if (response.headersSent) {
      return next(error);
    }

    return response.status(500).render("error", {
      pageTitle: "服务器暂时出错",
      pageDescription: "请求暂时无法完成。",
      bodyClass: "page-journal",
      title: "观测暂时中断",
      message: "服务器遇到了一点问题，稍后刷新再试。",
    });
  });

  return app;
}
