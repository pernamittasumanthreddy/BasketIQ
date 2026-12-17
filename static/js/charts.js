/**
 * BasketIQ Chart.js Wrapper with Editorial Palette & Reduced-Motion Support.
 */
window.BasketCharts = (function () {
  "use strict";

  const PALETTE = {
    forest: "#163a2c",
    forestMid: "#2d6a4f",
    sage: "#52796f",
    terracotta: "#bc6c25",
    amber: "#ca6702",
    olive: "#6b705c",
    crimson: "#9b2226",
    ivory: "#faf7f0",
    grid: "#e6dfd0",
    ink: "#2f3632",
  };

  function isReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function baseOptions(extra) {
    return Object.assign(
      {
        responsive: true,
        maintainAspectRatio: false,
        animation: isReducedMotion() ? false : { duration: 650 },
        plugins: {
          legend: {
            labels: { color: PALETTE.ink, font: { size: 11 } },
          },
          tooltip: {
            backgroundColor: PALETTE.forest,
            titleColor: "#fffdf8",
            bodyColor: "#faf7f0",
            padding: 10,
            cornerRadius: 4,
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: PALETTE.ink, font: { size: 11 } },
          },
          y: {
            grid: { color: PALETTE.grid },
            ticks: { color: PALETTE.ink, font: { size: 11 } },
          },
        },
      },
      extra || {}
    );
  }

  function renderLine(canvasId, labels, values, labelText) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === "undefined") return null;
    return new Chart(ctx, {
      type: "line",
      data: {
        labels: labels,
        datasets: [
          {
            label: labelText || "Revenue ($)",
            data: values,
            borderColor: PALETTE.forest,
            backgroundColor: "rgba(22, 58, 44, 0.10)",
            borderWidth: 2.4,
            fill: true,
            tension: 0.28,
            pointBackgroundColor: PALETTE.terracotta,
            pointRadius: 4,
          },
        ],
      },
      options: baseOptions(),
    });
  }

  function renderBar(canvasId, labels, values, labelText, horizontal, colorList) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === "undefined") return null;
    const opts = baseOptions(horizontal ? { indexAxis: "y" } : {});
    return new Chart(ctx, {
      type: "bar",
      data: {
        labels: labels,
        datasets: [
          {
            label: labelText || "Value",
            data: values,
            backgroundColor: colorList || PALETTE.forestMid,
            borderRadius: 3,
          },
        ],
      },
      options: opts,
    });
  }

  function renderDoughnut(canvasId, labels, values, colors) {
    const ctx = document.getElementById(canvasId);
    if (!ctx || typeof Chart === "undefined") return null;
    const defaultColors = [
      PALETTE.forest,
      PALETTE.terracotta,
      PALETTE.forestMid,
      PALETTE.amber,
      PALETTE.sage,
      PALETTE.olive,
      PALETTE.crimson,
    ];
    return new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: labels,
        datasets: [
          {
            data: values,
            backgroundColor: colors && colors.length ? colors : defaultColors,
            borderColor: "#fffdf8",
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: isReducedMotion() ? false : { duration: 650 },
        cutout: "62%",
        plugins: {
          legend: {
            position: "bottom",
            labels: { color: PALETTE.ink, boxWidth: 12, font: { size: 11 } },
          },
        },
      },
    });
  }

  return {
    PALETTE: PALETTE,
    renderLine: renderLine,
    renderBar: renderBar,
    renderDoughnut: renderDoughnut,
  };
})();
