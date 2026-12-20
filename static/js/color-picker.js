document.addEventListener("input", function (event) {
  const input = event.target;
  if (!(input instanceof HTMLInputElement)) return;
  if (input.type === "color") {
    const text = document.getElementById(input.id.replace(/-picker$/, ""));
    if (text) text.value = input.value;
    return;
  }
  if (input.type === "text" && /^#[\da-f]{6}$/i.test(input.value)) {
    const picker = document.getElementById(input.id + "-picker");
    if (picker) picker.value = input.value;
  }
});
