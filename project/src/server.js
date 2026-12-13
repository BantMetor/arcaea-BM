import { createApp } from "./app.js";
import { createTaskRepository } from "./db.js";
import {
  hashPassword,
  normalizeUsername,
  validatePassword,
  validateUsername,
} from "./auth.js";

const host = process.env.HOST || "0.0.0.0";
const port = Number.parseInt(process.env.PORT || "3000", 10);
const databasePath = process.env.DB_PATH || "data/tasks.db";
const adminUsername = normalizeUsername(process.env.ADMIN_USERNAME);
const adminPassword = process.env.ADMIN_PASSWORD || "";
const configuredSessionDays = Number.parseInt(
  process.env.SESSION_DAYS || "7",
  10,
);

if (Boolean(adminUsername) !== Boolean(adminPassword)) {
  throw new Error("ADMIN_USERNAME 和 ADMIN_PASSWORD 必须同时配置。");
}

if (adminUsername) {
  const usernameError = validateUsername(adminUsername);
  const passwordError = validatePassword(adminPassword);

  if (usernameError || passwordError) {
    throw new Error(`管理员配置无效：${usernameError || passwordError}`);
  }
}

if (!Number.isInteger(configuredSessionDays) || configuredSessionDays < 1) {
  throw new Error("SESSION_DAYS 必须是大于等于 1 的整数。");
}

const repository = createTaskRepository(databasePath);

if (adminUsername) {
  const admin = await repository.ensureAdminUser(
    adminUsername,
    await hashPassword(adminPassword),
  );
  console.log(`管理员账号已就绪：${admin.username}`);
}

repository.deleteExpiredSessions(new Date().toISOString());

const app = createApp({
  repository,
  sessionTtlMs: configuredSessionDays * 24 * 60 * 60 * 1000,
});
const server = app.listen(port, host, () => {
  console.log(`Bantmetor 已启动：http://localhost:${port}`);
  console.log(`数据库位置：${repository.path}`);
});

function shutdown(signal) {
  console.log(`${signal}：正在关闭 Bantmetor……`);
  server.close(() => {
    repository.close();
    process.exit(0);
  });
}

process.on("SIGINT", () => shutdown("SIGINT"));
process.on("SIGTERM", () => shutdown("SIGTERM"));
