import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";

export function createTaskRepository(databasePath = "data/tasks.db") {
  const absolutePath = resolve(databasePath);
  mkdirSync(dirname(absolutePath), { recursive: true });

  const database = new DatabaseSync(absolutePath);

  database.exec(`
    PRAGMA journal_mode = WAL;
    PRAGMA foreign_keys = ON;

    CREATE TABLE IF NOT EXISTS tasks (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
      completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1)),
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    );

    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      username TEXT NOT NULL UNIQUE COLLATE NOCASE
        CHECK (length(username) BETWEEN 3 AND 24),
      password_hash TEXT NOT NULL,
      role TEXT NOT NULL DEFAULT 'member'
        CHECK (role IN ('member', 'admin')),
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    );

    CREATE TABLE IF NOT EXISTS sessions (
      token_hash TEXT PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      expires_at TEXT NOT NULL,
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    );

    CREATE TABLE IF NOT EXISTS likes (
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      post_slug TEXT NOT NULL,
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
      PRIMARY KEY (user_id, post_slug)
    );

    CREATE TABLE IF NOT EXISTS comments (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      post_slug TEXT NOT NULL,
      body TEXT NOT NULL CHECK (length(body) BETWEEN 1 AND 1000),
      hidden INTEGER NOT NULL DEFAULT 0 CHECK (hidden IN (0, 1)),
      created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    );

    CREATE INDEX IF NOT EXISTS sessions_expiry_idx
      ON sessions(expires_at);
    CREATE INDEX IF NOT EXISTS likes_post_idx
      ON likes(post_slug);
    CREATE INDEX IF NOT EXISTS comments_post_idx
      ON comments(post_slug, hidden, created_at);
  `);

  const listStatement = database.prepare(`
    SELECT id, title, completed, created_at AS createdAt
    FROM tasks
    ORDER BY completed ASC, created_at DESC, id DESC
  `);
  const createStatement = database.prepare(
    "INSERT INTO tasks (title) VALUES (?)",
  );
  const toggleStatement = database.prepare(`
    UPDATE tasks
    SET completed = CASE completed WHEN 0 THEN 1 ELSE 0 END
    WHERE id = ?
  `);
  const updateStatement = database.prepare(
    "UPDATE tasks SET title = ? WHERE id = ?",
  );
  const deleteStatement = database.prepare("DELETE FROM tasks WHERE id = ?");
  const pingStatement = database.prepare("SELECT 1 AS ok");
  const findUserByUsernameStatement = database.prepare(`
    SELECT id, username, password_hash AS passwordHash, role, created_at AS createdAt
    FROM users
    WHERE username = ?
  `);
  const findUserByIdStatement = database.prepare(`
    SELECT id, username, role, created_at AS createdAt
    FROM users
    WHERE id = ?
  `);
  const createUserStatement = database.prepare(`
    INSERT INTO users (username, password_hash, role)
    VALUES (?, ?, ?)
  `);
  const updateAdminStatement = database.prepare(`
    UPDATE users
    SET password_hash = ?, role = 'admin'
    WHERE id = ?
  `);
  const findSessionUserStatement = database.prepare(`
    SELECT
      u.id,
      u.username,
      u.role,
      u.created_at AS createdAt
    FROM sessions s
    JOIN users u ON u.id = s.user_id
    WHERE s.token_hash = ? AND s.expires_at > ?
  `);
  const createSessionStatement = database.prepare(`
    INSERT INTO sessions (token_hash, user_id, expires_at)
    VALUES (?, ?, ?)
  `);
  const deleteSessionStatement = database.prepare(
    "DELETE FROM sessions WHERE token_hash = ?",
  );
  const deleteExpiredSessionsStatement = database.prepare(
    "DELETE FROM sessions WHERE expires_at <= ?",
  );
  const likeCountStatement = database.prepare(
    "SELECT COUNT(*) AS count FROM likes WHERE post_slug = ?",
  );
  const hasLikedStatement = database.prepare(`
    SELECT 1 AS liked
    FROM likes
    WHERE user_id = ? AND post_slug = ?
  `);
  const insertLikeStatement = database.prepare(`
    INSERT OR IGNORE INTO likes (user_id, post_slug)
    VALUES (?, ?)
  `);
  const deleteLikeStatement = database.prepare(
    "DELETE FROM likes WHERE user_id = ? AND post_slug = ?",
  );
  const listCommentsStatement = database.prepare(`
    SELECT
      c.id,
      c.user_id AS userId,
      c.body,
      c.created_at AS createdAt,
      u.username,
      u.role
    FROM comments c
    JOIN users u ON u.id = c.user_id
    WHERE c.post_slug = ? AND c.hidden = 0
    ORDER BY c.created_at ASC, c.id ASC
  `);
  const createCommentStatement = database.prepare(`
    INSERT INTO comments (user_id, post_slug, body)
    VALUES (?, ?, ?)
  `);
  const findCommentStatement = database.prepare(`
    SELECT
      c.id,
      c.user_id AS userId,
      c.post_slug AS postSlug,
      c.hidden,
      u.username,
      u.role
    FROM comments c
    JOIN users u ON u.id = c.user_id
    WHERE c.id = ?
  `);
  const hideCommentStatement = database.prepare(`
    UPDATE comments
    SET hidden = 1
    WHERE id = ? AND hidden = 0
  `);
  const lastCommentStatement = database.prepare(`
    SELECT created_at AS createdAt
    FROM comments
    WHERE user_id = ?
    ORDER BY created_at DESC, id DESC
    LIMIT 1
  `);

  return {
    path: absolutePath,

    list() {
      return listStatement.all().map((task) => ({
        ...task,
        completed: task.completed === 1,
      }));
    },

    create(title) {
      const result = createStatement.run(title);
      return Number(result.lastInsertRowid);
    },

    toggle(id) {
      return Number(toggleStatement.run(id).changes);
    },

    update(id, title) {
      return Number(updateStatement.run(title, id).changes);
    },

    remove(id) {
      return Number(deleteStatement.run(id).changes);
    },

    findUserByUsername(username) {
      return findUserByUsernameStatement.get(username) ?? null;
    },

    findUserById(id) {
      return findUserByIdStatement.get(id) ?? null;
    },

    createUser({ username, passwordHash, role = "member" }) {
      const result = createUserStatement.run(username, passwordHash, role);
      return Number(result.lastInsertRowid);
    },

    ensureAdminUser(username, passwordHash) {
      const existing = findUserByUsernameStatement.get(username);

      if (existing) {
        updateAdminStatement.run(passwordHash, existing.id);
        return { ...findUserByIdStatement.get(existing.id), created: false };
      }

      const result = createUserStatement.run(username, passwordHash, "admin");
      return {
        ...findUserByIdStatement.get(Number(result.lastInsertRowid)),
        created: true,
      };
    },

    createSession(tokenHash, userId, expiresAt) {
      createSessionStatement.run(tokenHash, userId, expiresAt);
    },

    findSessionUser(tokenHash, now) {
      return findSessionUserStatement.get(tokenHash, now) ?? null;
    },

    deleteSession(tokenHash) {
      return Number(deleteSessionStatement.run(tokenHash).changes);
    },

    deleteExpiredSessions(now) {
      return Number(deleteExpiredSessionsStatement.run(now).changes);
    },

    getPostEngagement(postSlug, viewer = null) {
      const comments = listCommentsStatement.all(postSlug).map((comment) => ({
        ...comment,
        canDelete:
          viewer?.id === comment.userId ||
          Boolean(viewer && viewer.role === "admin"),
      }));

      return {
        likeCount: Number(likeCountStatement.get(postSlug).count),
        likedByViewer: Boolean(
          viewer && hasLikedStatement.get(viewer.id, postSlug),
        ),
        comments,
      };
    },

    toggleLike(userId, postSlug) {
      const inserted = Number(
        insertLikeStatement.run(userId, postSlug).changes,
      );
      let liked = inserted === 1;

      if (!liked) {
        deleteLikeStatement.run(userId, postSlug);
        liked = false;
      }

      return {
        liked,
        likeCount: Number(likeCountStatement.get(postSlug).count),
      };
    },

    createComment(userId, postSlug, body) {
      const result = createCommentStatement.run(userId, postSlug, body);
      return Number(result.lastInsertRowid);
    },

    findComment(id) {
      return findCommentStatement.get(id) ?? null;
    },

    hideComment(id) {
      return Number(hideCommentStatement.run(id).changes);
    },

    lastCommentAt(userId) {
      return lastCommentStatement.get(userId)?.createdAt ?? null;
    },

    ping() {
      return pingStatement.get().ok === 1;
    },

    close() {
      database.close();
    },
  };
}
