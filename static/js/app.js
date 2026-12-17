/**
 * BasketIQ Shell Interactivity: Collapsible Sidebar, Mobile Drawer,
 * Global Search Hints, Loading Indicator, and Reduced-Motion Aware Animations.
 */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    const sidebar = document.getElementById("bqSidebar");
    const collapseBtn = document.getElementById("bqSidebarToggle");
    const mobileBtn = document.getElementById("bqMobileNavToggle");
    const loadingOverlay = document.getElementById("bqLoadingOverlay");

    if (sidebar && collapseBtn) {
      const saved = localStorage.getItem("basketiq_sidebar_collapsed");
      if (saved === "1" && window.innerWidth >= 992) {
        sidebar.classList.add("collapsed");
      }
      collapseBtn.addEventListener("click", function () {
        sidebar.classList.toggle("collapsed");
        localStorage.setItem(
          "basketiq_sidebar_collapsed",
          sidebar.classList.contains("collapsed") ? "1" : "0"
        );
      });
    }

    if (sidebar && mobileBtn) {
      mobileBtn.addEventListener("click", function () {
        sidebar.classList.toggle("mobile-open");
      });
      document.addEventListener("click", function (ev) {
        if (
          window.innerWidth < 992 &&
          sidebar.classList.contains("mobile-open") &&
          !sidebar.contains(ev.target) &&
          !mobileBtn.contains(ev.target)
        ) {
          sidebar.classList.remove("mobile-open");
        }
      });
    }

    // Show subtle loading overlay on long-running ML/import form submissions
    document.querySelectorAll("form[data-loading='true']").forEach(function (form) {
      form.addEventListener("submit", function () {
        if (loadingOverlay) {
          const msgEl = loadingOverlay.querySelector("[data-loading-text]");
          if (msgEl && form.dataset.loadingText) {
            msgEl.textContent = form.dataset.loadingText;
          }
          loadingOverlay.classList.add("active");
        }
      });
    });

    // Confirmation dialogs for destructive actions
    document.querySelectorAll("[data-confirm]").forEach(function (el) {
      el.addEventListener("click", function (ev) {
        if (!window.confirm(el.dataset.confirm)) {
          ev.preventDefault();
        }
      });
    });
  });
})();
