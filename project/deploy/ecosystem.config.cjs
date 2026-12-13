const path = require("node:path");

const projectRoot = path.join(__dirname, "..");

module.exports = {
  apps: [
    {
      name: "task-ledger",
      script: "src/server.js",
      cwd: projectRoot,
      node_args: "--env-file-if-exists=.env",
      instances: 1,
      autorestart: true,
      max_memory_restart: "256M",
      time: true,
      env: {
        NODE_ENV: "production",
        HOST: "127.0.0.1",
        PORT: "3000",
        DB_PATH: path.join(projectRoot, "data", "tasks.db"),
      },
    },
  ],
};
