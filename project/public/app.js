document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) {
      event.preventDefault();
    }
  });
});

document.querySelectorAll(".task details").forEach((details) => {
  details.addEventListener("toggle", () => {
    if (details.open) {
      details.querySelector("input")?.focus();
    }
  });
});
