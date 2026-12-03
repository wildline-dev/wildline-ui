// The answered dot (wildline-ui#120): a large timeline's answer item gets wl-answered once
// anything in it has a value, so its dot shows a check. CSS already sees typed text and chosen
// buttons; this covers the rest, such as dates, files and a shared location. Tiny and
// dependency-free, so the public site can inline it.
(function () {
  function answered(item) {
    return Array.prototype.some.call(item.querySelectorAll("input, textarea, select"), function (f) {
      if (f.type === "radio" || f.type === "checkbox") return f.checked;
      if (f.type === "file") return !!(f.files && f.files.length);
      if (f.type === "submit" || f.type === "button") return false;
      return f.value.trim() !== "";
    });
  }
  function update(event) {
    const item = event.target.closest && event.target.closest(".wl-timeline-answer");
    if (item) item.classList.toggle("wl-answered", answered(item));
  }
  document.addEventListener("input", update);
  document.addEventListener("change", update);
  function all() {
    document.querySelectorAll(".wl-timeline-answer").forEach(function (item) {
      item.classList.toggle("wl-answered", answered(item));
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", all);
  else all();
})();
