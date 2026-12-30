/* SolanaBench race media. The video is muted, loops and plays inline.
   It starts when it scrolls into view, so its 4.6 MB are not loaded before that, and it pauses out of view.
   Visitors who ask for reduced motion get the still poster until they press play. */
(function () {
  "use strict";
  var still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");
  if ((still && still.matches) || !("IntersectionObserver" in window)) return;
  var seen = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      var video = entry.target;
      if (entry.isIntersecting) {
        if (video.dataset.paused === "visitor") return;
        var started = video.play();
        if (started) started.catch(function () {});
      } else if (!video.paused) {
        video.dataset.paused = "scroll";
        video.pause();
      }
    });
  }, { threshold: 0.25 });
  document.querySelectorAll("video.race-video").forEach(function (video) {
    video.addEventListener("pause", function () {
      if (video.dataset.paused !== "scroll" && !document.hidden) video.dataset.paused = "visitor";
    });
    video.addEventListener("play", function () { video.dataset.paused = ""; });
    seen.observe(video);
  });
})();
