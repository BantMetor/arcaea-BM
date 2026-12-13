"use strict";

// Sanitized from the 2026-12-08 runtime snapshot.
// Keep ADMIN_USERNAME, ADMIN_PASSWORD and other secrets in the private .env.
module.exports = {
  apps: [
    {
      name: "task-ledger",
      cwd: "/srv/task-ledger",
      script: "src/server.js",
      node_args: ["--env-file-if-exists=.env"],
      exec_mode: "cluster",
      instances: 1,
      max_memory_restart: "256M",
      time: true,
      env: {
        NODE_ENV: "production",
        HOST: "127.0.0.1",
        PORT: "3000",
        DB_PATH: "/srv/task-ledger/data/tasks.db"
      }
    }
  ]
};
