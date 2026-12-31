(() => {
  const valid = ["cream","carbon","gray","glass","emerald","gold","ice"];
  const picker = document.getElementById("theme-picker");
  if (!picker) return;
  let current = "cream";
  try { const saved = localStorage.getItem("dms-theme-preview"); if (valid.includes(saved)) current = saved; } catch (_) {}
  document.documentElement.dataset.theme = current;
  picker.value = current;
  picker.addEventListener("change", () => {
    if (!valid.includes(picker.value)) return;
    document.documentElement.dataset.theme = picker.value;
    try { localStorage.setItem("dms-theme-preview", picker.value); } catch (_) {}
  });
})();
