const progress = document.querySelector("#reading-progress");
const article = document.querySelector(".article-content");
const tocLinks = [...document.querySelectorAll(".article-toc a")];

function updateReadingProgress() {
  if (!progress || !article) {
    return;
  }

  const rect = article.getBoundingClientRect();
  const total = Math.max(1, rect.height - window.innerHeight * 0.55);
  const read = Math.min(total, Math.max(0, -rect.top + window.innerHeight * 0.2));
  progress.style.width = `${Math.round((read / total) * 100)}%`;
}

if (progress && article) {
  updateReadingProgress();
  window.addEventListener("scroll", updateReadingProgress, { passive: true });
  window.addEventListener("resize", updateReadingProgress);
}

if (tocLinks.length > 0) {
  const headingMap = new Map(
    tocLinks
      .map((link) => {
        const id = decodeURIComponent(link.hash.slice(1));
        const heading = document.getElementById(id);
        return heading ? [heading, link] : null;
      })
      .filter(Boolean),
  );

  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) {
          continue;
        }

        tocLinks.forEach((link) => link.classList.remove("is-active"));
        headingMap.get(entry.target)?.classList.add("is-active");
      }
    },
    { rootMargin: "-18% 0px -68% 0px", threshold: 0 },
  );

  headingMap.forEach((link, heading) => observer.observe(heading));
}
