(function () {
  "use strict";

  var header = document.querySelector("[data-header]");
  var navToggle = document.querySelector("[data-nav-toggle]");
  var mobileMenu = document.querySelector("[data-mobile-menu]");
  var searchToggle = document.querySelector("[data-search-toggle]");
  var searchPop = document.querySelector("[data-search-pop]");

  function setHeaderShadow() {
    if (!header) return;
    header.classList.toggle("is-scrolled", window.scrollY > 8);
  }

  setHeaderShadow();
  window.addEventListener("scroll", setHeaderShadow, { passive: true });

  function closeMenu() {
    if (!mobileMenu || !navToggle) return;
    mobileMenu.classList.remove("is-open");
    navToggle.classList.remove("is-open");
    navToggle.setAttribute("aria-expanded", "false");
    navToggle.setAttribute("aria-label", "打开菜单");
  }

  function openMenu() {
    if (!mobileMenu || !navToggle) return;
    if (searchPop) {
      searchPop.classList.remove("is-open");
      if (searchToggle) searchToggle.setAttribute("aria-expanded", "false");
    }
    mobileMenu.classList.add("is-open");
    navToggle.classList.add("is-open");
    navToggle.setAttribute("aria-expanded", "true");
    navToggle.setAttribute("aria-label", "关闭菜单");
  }

  if (navToggle && mobileMenu) {
    navToggle.addEventListener("click", function () {
      if (mobileMenu.classList.contains("is-open")) {
        closeMenu();
      } else {
        openMenu();
      }
    });
    mobileMenu.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", closeMenu);
    });
  }

  function closeSearch() {
    if (!searchPop || !searchToggle) return;
    searchPop.classList.remove("is-open");
    searchToggle.setAttribute("aria-expanded", "false");
  }

  if (searchToggle && searchPop) {
    searchToggle.addEventListener("click", function () {
      var isOpen = searchPop.classList.toggle("is-open");
      searchToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
      if (isOpen) {
        closeMenu();
        var input = searchPop.querySelector("input");
        if (input) {
          window.setTimeout(function () {
            input.focus();
          }, 50);
        }
      }
    });
  }

  document.addEventListener("click", function (event) {
    if (!header || !header.contains(event.target)) {
      closeSearch();
      closeMenu();
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeSearch();
      closeMenu();
    }
  });

  window.addEventListener("resize", function () {
    if (window.innerWidth > 1024) closeMenu();
  });

  // 复制文章链接
  document.querySelectorAll("[data-copy-link]").forEach(function (button) {
    button.addEventListener("click", function () {
      var original = button.textContent;
      function done() {
        button.textContent = "已复制";
        window.setTimeout(function () {
          button.textContent = original;
        }, 1800);
      }
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(window.location.href).then(done).catch(fallback);
      } else {
        fallback();
      }
      function fallback() {
        var area = document.createElement("textarea");
        area.value = window.location.href;
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        try {
          document.execCommand("copy");
          done();
        } catch (err) {
          button.textContent = "复制失败";
          window.setTimeout(function () {
            button.textContent = original;
          }, 1800);
        }
        document.body.removeChild(area);
      }
    });
  });
})();
