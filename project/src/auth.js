import {
  createHash,
  randomBytes,
  scrypt as scryptCallback,
  timingSafeEqual,
} from "node:crypto";
import { promisify } from "node:util";

const scrypt = promisify(scryptCallback);
const usernamePattern = /^[\p{Letter}\p{Number}_-]{3,24}$/u;

export const SESSION_COOKIE = "bm_session";
export const CSRF_COOKIE = "bm_csrf";
export const SESSION_TTL_MS = 7 * 24 * 60 * 60 * 1000;
export const CSRF_TTL_MS = 24 * 60 * 60 * 1000;

export function normalizeUsername(value) {
  return typeof value === "string" ? value.trim() : "";
}

export function validateUsername(username) {
  if (!username) {
    return "请输入用户名。";
  }

  if (!usernamePattern.test(username)) {
    return "用户名需要 3–24 个字符，只能包含文字、数字、下划线或连字符。";
  }

  return "";
}

export function validatePassword(password) {
  if (typeof password !== "string" || password.length < 10) {
    return "密码至少需要 10 个字符。";
  }

  if (Array.from(password).length > 128) {
    return "密码最多 128 个字符。";
  }

  return "";
}

export async function hashPassword(password) {
  const salt = randomBytes(16);
  const derived = await scrypt(password, salt, 64);
  return `scrypt$${salt.toString("base64url")}$${derived.toString("base64url")}`;
}

export async function verifyPassword(password, storedHash) {
  if (typeof storedHash !== "string") {
    return false;
  }

  const [algorithm, saltValue, hashValue] = storedHash.split("$");

  if (algorithm !== "scrypt" || !saltValue || !hashValue) {
    return false;
  }

  try {
    const salt = Buffer.from(saltValue, "base64url");
    const expected = Buffer.from(hashValue, "base64url");
    const actual = await scrypt(password, salt, expected.length);
    return expected.length === actual.length && timingSafeEqual(expected, actual);
  } catch {
    return false;
  }
}

export function createOpaqueToken() {
  return randomBytes(32).toString("base64url");
}

export function isOpaqueToken(value) {
  return typeof value === "string" && /^[A-Za-z0-9_-]{40,64}$/.test(value);
}

export function hashOpaqueToken(value) {
  return createHash("sha256").update(value).digest("hex");
}

export function safeTokenEquals(left, right) {
  if (!isOpaqueToken(left) || !isOpaqueToken(right)) {
    return false;
  }

  const leftBuffer = Buffer.from(left);
  const rightBuffer = Buffer.from(right);
  return (
    leftBuffer.length === rightBuffer.length &&
    timingSafeEqual(leftBuffer, rightBuffer)
  );
}

export function readCookie(request, name) {
  const cookieHeader = request.headers.cookie;

  if (!cookieHeader) {
    return "";
  }

  for (const part of cookieHeader.split(";")) {
    const separator = part.indexOf("=");

    if (separator === -1) {
      continue;
    }

    const key = part.slice(0, separator).trim();

    if (key !== name) {
      continue;
    }

    try {
      return decodeURIComponent(part.slice(separator + 1).trim());
    } catch {
      return "";
    }
  }

  return "";
}

export function secureCookieOptions(request, maxAge) {
  return {
    httpOnly: true,
    sameSite: "lax",
    secure: request.secure,
    path: "/",
    maxAge,
  };
}

export function safeReturnTo(value, fallback = "/blog") {
  if (
    typeof value === "string" &&
    value.startsWith("/") &&
    !value.startsWith("//") &&
    !value.includes("\\")
  ) {
    return value;
  }

  return fallback;
}

export function createRateLimiter({
  limit,
  windowMs,
  blockMs = windowMs,
  maxEntries = 5_000,
}) {
  const entries = new Map();

  function current(key) {
    const entry = entries.get(key);

    if (!entry) {
      return null;
    }

    if (entry.blockedUntil > Date.now()) {
      return entry;
    }

    if (Date.now() - entry.startedAt >= windowMs) {
      entries.delete(key);
      return null;
    }

    return entry;
  }

  return {
    check(key) {
      const entry = current(key);
      return {
        allowed: !entry || entry.blockedUntil <= Date.now(),
        retryAfterMs:
          entry && entry.blockedUntil > Date.now()
            ? entry.blockedUntil - Date.now()
            : 0,
      };
    },

    fail(key) {
      const now = Date.now();
      const entry = current(key) ?? {
        count: 0,
        startedAt: now,
        blockedUntil: 0,
      };
      entry.count += 1;

      if (entry.count >= limit) {
        entry.blockedUntil = now + blockMs;
      }

      entries.set(key, entry);

      if (entries.size > maxEntries) {
        const oldest = [...entries.entries()]
          .sort(
            ([, left], [, right]) => left.startedAt - right.startedAt,
          )
          .slice(0, Math.floor(maxEntries * 0.1) || 1);

        for (const [oldKey] of oldest) {
          entries.delete(oldKey);
        }
      }
    },

    reset(key) {
      entries.delete(key);
    },
  };
}
