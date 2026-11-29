(function () {
  var btn = document.querySelector(".nav-toggle");
  var nav = document.querySelector(".nav");
  if (btn && nav) {
    btn.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }
  // Prevent duplicate POSTs (double taps on OTP/save buttons).
  document.querySelectorAll("form[method='post'], form[method='POST']").forEach(function (f) {
    f.addEventListener("submit", function () {
      if (f.dataset.submitted) { return false; }
      f.dataset.submitted = "1";
      f.querySelectorAll("button[type='submit']").forEach(function (b) { b.disabled = true; });
      setTimeout(function () { delete f.dataset.submitted; f.querySelectorAll("button[type='submit']").forEach(function (b) { b.disabled = false; }); }, 6000);
    });
  });
})();
