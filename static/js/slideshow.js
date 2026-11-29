/* Background slideshow: two cross-fading layers, locally stored images,
   preloads the next frame, falls back to the CSS gradient if an image fails,
   and stays on a single static frame when the user prefers reduced motion. */
(function () {
  var root = document.querySelector(".bg-slides");
  if (!root) return;
  var base = root.getAttribute("data-base") || "";
  var count = parseInt(root.getAttribute("data-count") || "0", 10);
  if (!base || count < 1) return;
  var interval = parseInt(root.getAttribute("data-interval") || "5000", 10);

  function url(i) { return base + "bg-" + (i < 9 ? "0" : "") + (i + 1) + ".webp"; }
  var layers = [document.createElement("div"), document.createElement("div")];
  layers.forEach(function (l) { l.className = "layer"; root.appendChild(l); });

  var order = Array.from({ length: count }, function (_, i) { return i; });
  for (var k = order.length - 1; k > 0; k--) { // shuffle so each visit differs
    var j = Math.floor(Math.random() * (k + 1)); var t = order[k]; order[k] = order[j]; order[j] = t;
  }
  var pos = 0, front = 0, timer = null;

  function load(i, cb) {
    var img = new Image();
    img.onload = function () { cb(true); };
    img.onerror = function () { cb(false); };
    img.src = url(i);
  }
  function show(i) {
    var next = 1 - front;
    layers[next].style.backgroundImage = "url('" + url(i) + "')";
    layers[next].classList.add("on");
    layers[front].classList.remove("on");
    front = next;
  }
  function step() {
    pos = (pos + 1) % order.length;
    var i = order[pos];
    load(i, function (ok) { if (ok) show(i); }); // failed image is skipped, gradient stays as fallback
  }
  load(order[0], function (ok) {
    if (ok) show(order[0]);
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || count < 2) return;
    timer = setInterval(function () { if (!document.hidden) step(); }, interval);
  });
  document.addEventListener("visibilitychange", function () { /* paused automatically via document.hidden check */ });
})();
