// main.js — site-wide behavior shared by every page.
// 1. Frosts the transparent homepage navbar once the user scrolls past the hero.
// 2. Reveals elements marked .reveal as they enter the viewport (respecting
//    prefers-reduced-motion, which the CSS forces visible anyway).
// Page-specific scripts (map picker, stat counters, tracker accordion) still
// live inline in their own templates via the body_scripts block.

(function () {
  "use strict";

  // ---- Frosted navbar on scroll (homepage transparent variant) ----
  var navbar = document.getElementById("site-navbar");
  if (navbar && navbar.classList.contains("navbar--transparent")) {
    var onScroll = function () {
      navbar.classList.toggle("is-scrolled", window.scrollY > 60);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  // ---- Scroll reveal ----
  var reveals = document.querySelectorAll(".reveal");
  if (reveals.length) {
    var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || !("IntersectionObserver" in window)) {
      reveals.forEach(function (el) { el.classList.add("is-visible"); });
    } else {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        });
      }, { threshold: 0.12, rootMargin: "0px 0px -8% 0px" });
      reveals.forEach(function (el) { io.observe(el); });
    }
  }
})();
