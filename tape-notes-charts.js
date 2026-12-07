// Tape Notes chart hover (12/6): crosshair + tooltip for any chart that
// carries a <script class="tn-data"> block ({x:[...], xname, series:[{name,color,fmt,v:[...]}]}).
// Bars use their own <title> tooltips. Works with mouse and touch.
(function () {
  function fmt(v, f) {
    if (v === null || v === undefined) return "—";
    if (f === "$") return "$" + v.toFixed(2);
    if (f === "$+") return (v >= 0 ? "+$" : "−$") + Math.abs(v).toFixed(2);
    if (f === "%") return (v >= 0 ? "+" : "") + v.toFixed(Math.abs(v) < 10 ? 2 : 1) + "%";
    return v.toFixed(2);
  }
  document.querySelectorAll(".tn-chart").forEach(function (fig) {
    fig.querySelectorAll("script.tn-data").forEach(function (node) {
      var d; try { d = JSON.parse(node.textContent); } catch (e) { return; }
      var svg = node.previousElementSibling;
      while (svg && svg.tagName.toLowerCase() !== "svg") svg = svg.previousElementSibling;
      if (!svg) return;
      var vb = svg.viewBox.baseVal, ns = "http://www.w3.org/2000/svg";
      if (!d.px) return;
      var x0 = d.px[0], x1 = d.px[1];
      var line = document.createElementNS(ns, "line");
      line.setAttribute("y1", d.py ? d.py[0] : 8); line.setAttribute("y2", d.py ? d.py[1] : vb.height - 26);
      line.setAttribute("stroke", "#8b9aab"); line.setAttribute("stroke-width", "1"); line.setAttribute("stroke-dasharray", "2,3");
      line.style.display = "none"; svg.appendChild(line);
      var tip = document.createElement("div"); tip.className = "tn-tip"; tip.style.display = "none";
      fig.appendChild(tip);
      function move(ev) {
        var pt = ev.touches ? ev.touches[0] : ev;
        var r = svg.getBoundingClientRect();
        var sx = (pt.clientX - r.left) / r.width * vb.width;
        var n = d.x.length, i = Math.round((sx - x0) / (x1 - x0) * (n - 1));
        if (i < 0 || i >= n) { hide(); return; }
        var lx = x0 + (x1 - x0) * i / (n - 1);
        line.setAttribute("x1", lx); line.setAttribute("x2", lx); line.style.display = "";
        tip.innerHTML = "<b>" + (d.xname ? d.xname + " " : "") + d.x[i] + "</b>" + d.series.map(function (s) {
          return '<div><i style="background:' + s.color + '"></i>' + s.name + ": " + fmt(s.v[i], s.fmt) + "</div>";
        }).join("");
        tip.style.display = "";
        var fr = fig.getBoundingClientRect(), left = pt.clientX - fr.left + 10;
        if (left + tip.offsetWidth > fr.width - 4) left = pt.clientX - fr.left - tip.offsetWidth - 10;
        tip.style.left = Math.max(4, left) + "px";
        tip.style.top = (r.top - fr.top + 6) + "px";
      }
      function hide() { line.style.display = "none"; tip.style.display = "none"; }
      svg.addEventListener("mousemove", move);
      svg.addEventListener("mouseleave", hide);
      svg.addEventListener("touchstart", move, { passive: true });
      svg.addEventListener("touchmove", move, { passive: true });
      svg.addEventListener("touchend", function () { setTimeout(hide, 1500); });
    });
  });
})();
