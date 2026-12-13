import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import matter from "gray-matter";
import katex from "katex";
import { Marked, Renderer } from "marked";

const moduleDirectory = dirname(fileURLToPath(import.meta.url));
const contentDirectory = join(moduleDirectory, "..", "content", "posts");

function stripMarkup(value) {
  return value
    .replace(/<[^>]*>/g, "")
    .replace(/&[a-z]+;/gi, " ")
    .trim();
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function slugifyHeading(value) {
  const normalized = stripMarkup(value)
    .toLowerCase()
    .replace(/[^\p{Letter}\p{Number}\s-]/gu, "")
    .trim()
    .replace(/\s+/g, "-");

  return normalized || "section";
}

function formatDate(value) {
  const datePart = String(value).split("T")[0];
  const date = new Date(`${datePart}T00:00:00+08:00`);

  if (Number.isNaN(date.valueOf())) {
    return value;
  }

  return new Intl.DateTimeFormat("zh-CN", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(date);
}

function normalizeDate(value) {
  const raw = String(value ?? "").trim();
  const match = raw.match(
    /^(\d{4})[/-](\d{1,2})[/-](\d{1,2})(?:[T\s](\d{1,2}):(\d{2})(?::(\d{2}))?)?/,
  );

  if (!match) {
    return raw;
  }

  const [, year, month, day, hour, minute, second] = match;
  const date = `${year}-${month.padStart(2, "0")}-${day.padStart(2, "0")}`;

  if (hour === undefined) {
    return date;
  }

  return `${date}T${hour.padStart(2, "0")}:${minute}:${second ?? "00"}`;
}

function estimateReadingMinutes(markdown) {
  const chineseCharacters = (markdown.match(/[\p{Script=Han}]/gu) ?? []).length;
  const englishWords = (markdown.match(/[A-Za-z0-9]+/g) ?? []).length;
  return Math.max(1, Math.ceil(chineseCharacters / 360 + englishWords / 220));
}

function renderTex(source, displayMode) {
  return katex.renderToString(source.trim(), {
    displayMode,
    throwOnError: false,
    strict: "ignore",
    trust: false,
    output: "htmlAndMathml",
  });
}

const blockMathExtension = {
  name: "blockMath",
  level: "block",
  start(source) {
    const match = source.match(/\$\$|\\\[/);
    return match?.index;
  },
  tokenizer(source) {
    const match =
      /^(?:\$\$[ \t]*\n?([\s\S]*?)\n?\$\$|\\\[[ \t]*\n?([\s\S]*?)\n?\\\])(?:\n+|$)/.exec(
        source,
      );

    if (!match) {
      return undefined;
    }

    return {
      type: "blockMath",
      raw: match[0],
      text: match[1] ?? match[2] ?? "",
    };
  },
  renderer(token) {
    return renderTex(token.text, true);
  },
};

const inlineMathExtension = {
  name: "inlineMath",
  level: "inline",
  start(source) {
    const match = source.match(/(?<!\\)\$(?!\$)|\\\(/);
    return match?.index;
  },
  tokenizer(source) {
    const match =
      /^\$(?!\$)((?:\\.|[^$\\])+?)(?<!\\)\$|^\\\(([\s\S]*?)\\\)/.exec(
        source,
      );

    if (!match) {
      return undefined;
    }

    return {
      type: "inlineMath",
      raw: match[0],
      text: match[1] ?? match[2] ?? "",
    };
  },
  renderer(token) {
    return renderTex(token.text, false);
  },
};

const bilibiliExtension = {
  name: "bilibiliEmbed",
  level: "block",
  start(source) {
    const match = source.match(/^::bilibili[ \t]+/m);
    return match?.index;
  },
  tokenizer(source) {
    const match =
      /^::bilibili[ \t]+(BV[0-9A-Za-z]{8,16})(?:[ \t]*\|[ \t]*([^\n]+))?[ \t]*(?:\n+|$)/.exec(
        source,
      );

    if (!match) {
      return undefined;
    }

    return {
      type: "bilibiliEmbed",
      raw: match[0],
      bvid: match[1],
      title: (match[2] ?? "B站视频").trim(),
    };
  },
  renderer(token) {
    const bvid = escapeHtml(token.bvid);
    const title = escapeHtml(token.title);
    return `
<figure class="video-embed">
  <div class="video-frame">
    <iframe
      src="https://player.bilibili.com/player.html?bvid=${bvid}&page=1&high_quality=1&danmaku=0"
      title="${title}"
      loading="lazy"
      allow="autoplay; fullscreen; picture-in-picture"
      allowfullscreen
      referrerpolicy="strict-origin-when-cross-origin"
    ></iframe>
  </div>
  <figcaption>
    <span>${title}</span>
    <a href="https://www.bilibili.com/video/${bvid}" target="_blank" rel="noopener noreferrer">在 B 站打开</a>
  </figcaption>
</figure>`.trim();
  },
};

export function renderMarkdown(markdown) {
  const toc = [];
  const usedIds = new Map();
  const renderer = new Renderer();

  renderer.html = () => "";
  const renderTable = renderer.table;
  renderer.table = function tableWithOverflowContainer(token) {
    return `<div class="table-scroll">${renderTable.call(this, token)}</div>`;
  };
  renderer.heading = function heading({ tokens, depth }) {
    const rendered = this.parser.parseInline(tokens);
    const plainText = stripMarkup(rendered);
    const baseId = slugifyHeading(plainText);
    const count = (usedIds.get(baseId) ?? 0) + 1;
    usedIds.set(baseId, count);
    const id = count === 1 ? baseId : `${baseId}-${count}`;

    if (depth === 2 || depth === 3) {
      toc.push({ id, text: plainText, depth });
    }

    return `<h${depth} id="${id}">${rendered}</h${depth}>`;
  };

  const marked = new Marked({
    renderer,
    gfm: true,
    extensions: [
      blockMathExtension,
      inlineMathExtension,
      bilibiliExtension,
    ],
  });
  return { html: marked.parse(markdown), toc };
}

function readPost(fileName) {
  const raw = readFileSync(join(contentDirectory, fileName), "utf8");
  const { data, content } = matter(raw);
  const { html, toc } = renderMarkdown(content);
  const slug = fileName.replace(/\.md$/i, "");
  const date = normalizeDate(data.date);
  const tags = Array.isArray(data.tags)
    ? data.tags.map(String)
    : data.tag
      ? String(data.tag)
          .split(/[,，]/)
          .map((tag) => tag.trim())
          .filter(Boolean)
      : [];

  return {
    slug,
    title: String(data.title ?? slug),
    date,
    displayDate: formatDate(date),
    description: String(data.description ?? ""),
    tags,
    featured: Boolean(data.featured),
    draft: Boolean(data.draft),
    readingMinutes: estimateReadingMinutes(content),
    html,
    toc,
  };
}

export function listPosts() {
  return readdirSync(contentDirectory)
    .filter((fileName) => fileName.endsWith(".md"))
    .map(readPost)
    .filter((post) => !post.draft)
    .sort((left, right) => right.date.localeCompare(left.date));
}

export function findPost(slug) {
  return listPosts().find((post) => post.slug === slug);
}

export function getPostNavigation(slug) {
  const posts = listPosts();
  const index = posts.findIndex((post) => post.slug === slug);

  return {
    newer: index > 0 ? posts[index - 1] : null,
    older: index >= 0 && index < posts.length - 1 ? posts[index + 1] : null,
  };
}

export function listTags() {
  const counts = new Map();

  for (const post of listPosts()) {
    for (const tag of post.tags) {
      counts.set(tag, (counts.get(tag) ?? 0) + 1);
    }
  }

  return [...counts.entries()]
    .map(([name, count]) => ({ name, count }))
    .sort((left, right) => left.name.localeCompare(right.name, "zh-CN"));
}

export function listArchive() {
  const groups = new Map();

  for (const post of listPosts()) {
    const year = post.date.slice(0, 4);
    const posts = groups.get(year) ?? [];
    posts.push(post);
    groups.set(year, posts);
  }

  return [...groups.entries()]
    .sort(([left], [right]) => right.localeCompare(left))
    .map(([year, posts]) => ({ year, posts }));
}
