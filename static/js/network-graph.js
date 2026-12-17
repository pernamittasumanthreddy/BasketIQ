/**
 * Interactive SVG Product Association Network Visualizer (offline, zero external CDN).
 */
window.BasketNetworkGraph = (function () {
  "use strict";

  function render(containerId, graphData, onNodeSelect) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const nodes = (graphData && graphData.nodes) || [];
    const edges = (graphData && graphData.edges) || [];

    if (!nodes.length || !edges.length) {
      container.innerHTML =
        '<div class="text-center py-5 text-muted">No product association edges available. Run Apriori in Basket Intelligence first.</div>';
      return;
    }

    const width = container.clientWidth || 720;
    const height = 420;
    const cx = width / 2;
    const cy = height / 2;

    // Place selected node at center if present, others in layered radial layout
    const selectedNode = nodes.find(function (n) { return n.is_selected; });
    const otherNodes = nodes.filter(function (n) { return !n.is_selected; });
    const pos = {};

    if (selectedNode) {
      pos[selectedNode.id] = { x: cx, y: cy };
    }
    const radiusX = Math.min(width * 0.36, 260);
    const radiusY = Math.min(height * 0.36, 155);
    otherNodes.forEach(function (n, idx) {
      const angle = (2 * Math.PI * idx) / Math.max(1, otherNodes.length) - Math.PI / 2;
      pos[n.id] = {
        x: cx + radiusX * Math.cos(angle),
        y: cy + radiusY * Math.sin(angle),
      };
    });

    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    svg.setAttribute("width", "100%");
    svg.setAttribute("height", String(height));
    svg.style.background = "#fffdf8";
    svg.style.borderRadius = "4px";

    // Draw edges
    edges.forEach(function (edge) {
      const p1 = pos[edge.source];
      const p2 = pos[edge.target];
      if (!p1 || !p2) return;
      const line = document.createElementNS(ns, "line");
      line.setAttribute("x1", String(p1.x));
      line.setAttribute("y1", String(p1.y));
      line.setAttribute("x2", String(p2.x));
      line.setAttribute("y2", String(p2.y));
      const strokeW = Math.max(1.2, Math.min(5, edge.lift * 1.1));
      line.setAttribute("stroke", edge.lift >= 2.0 ? "#bc6c25" : "#8da397");
      line.setAttribute("stroke-width", String(strokeW));
      line.setAttribute("stroke-opacity", "0.7");
      const title = document.createElementNS(ns, "title");
      title.textContent =
        edge.source_name + " <-> " + edge.target_name +
        " | Lift: " + edge.lift + "x | Confidence: " + edge.confidence + "%";
      line.appendChild(title);
      svg.appendChild(line);
    });

    // Draw nodes
    nodes.forEach(function (node) {
      const p = pos[node.id];
      if (!p) return;
      const g = document.createElementNS(ns, "g");
      g.style.cursor = "pointer";

      const r = node.is_selected ? 18 : Math.max(10, Math.min(16, 8 + node.weight * 0.45));
      const circle = document.createElementNS(ns, "circle");
      circle.setAttribute("cx", String(p.x));
      circle.setAttribute("cy", String(p.y));
      circle.setAttribute("r", String(r));
      circle.setAttribute("fill", node.is_selected ? "#bc6c25" : (node.color || "#163a2c"));
      circle.setAttribute("stroke", "#fffdf8");
      circle.setAttribute("stroke-width", "2.5");
      g.appendChild(circle);

      const label = document.createElementNS(ns, "text");
      label.setAttribute("x", String(p.x));
      label.setAttribute("y", String(p.y + r + 14));
      label.setAttribute("text-anchor", "middle");
      label.setAttribute("font-size", node.is_selected ? "12" : "10.5");
      label.setAttribute("font-weight", node.is_selected ? "700" : "600");
      label.setAttribute("fill", "#1e2320");
      label.textContent = node.label.length > 22 ? node.label.slice(0, 20) + ".." : node.label;
      g.appendChild(label);

      const tip = document.createElementNS(ns, "title");
      tip.textContent = node.label + " (" + node.category + ")";
      g.appendChild(tip);

      g.addEventListener("click", function () {
        if (typeof onNodeSelect === "function") {
          onNodeSelect(node.id);
        }
      });
      svg.appendChild(g);
    });

    container.innerHTML = "";
    container.appendChild(svg);
  }

  return { render: render };
})();
