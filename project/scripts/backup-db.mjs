import { mkdir } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { DatabaseSync, backup } from "node:sqlite";

const sourcePath = resolve(process.env.DB_PATH || "data/tasks.db");
const timestamp = new Date()
  .toISOString()
  .replaceAll(":", "-")
  .replace(/\.\d{3}Z$/, "Z");
const defaultDestination = `backups/tasks-${timestamp}.db`;
const destinationPath = resolve(process.argv[2] || defaultDestination);

await mkdir(dirname(destinationPath), { recursive: true });

const source = new DatabaseSync(sourcePath, { readOnly: true });

try {
  await backup(source, destinationPath);
  console.log(`数据库已备份到：${destinationPath}`);
} finally {
  source.close();
}
