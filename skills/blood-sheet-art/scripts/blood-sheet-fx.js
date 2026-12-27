/* BloodSheetFX — reusable halftone, scribble, spring, and idle-zero clock engine.
 * Adapted from the printed-sheet rendering primitives of blood-lang.org (MIT).
 * Zero dependencies, strict-CSP safe, dark/light theme aware, DOM-only text.
 */
(function (global) {
  "use strict";

  var TAU = Math.PI * 2;
  var NOISE_GRID = null;

  function unit(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  function smooth(t) { var x = unit(t); return x * x * (3 - 2 * x); }

  function seed(value) {
    var s = value >>> 0;
    return function () {
      s = Math.imul(s, 16807) >>> 0;
      return s / 4294967296;
    };
  }

  function ensureNoise() {
    if (NOISE_GRID) return NOISE_GRID;
    var rnd = seed(314159);
    NOISE_GRID = new Float32Array(256 * 256);
    for (var i = 0; i < NOISE_GRID.length; i++) NOISE_GRID[i] = rnd();
    return NOISE_GRID;
  }

  function sampleNoise(x, y) {
    var grid = ensureNoise();
    return grid[(x & 255) | ((y & 255) << 8)];
  }

  function noise(x, y) {
    var i = Math.floor(x);
    var j = Math.floor(y);
    var fx = x - i;
    var fy = y - j;
    var u = fx * fx * (3 - 2 * fx);
    var v = fy * fy * (3 - 2 * fy);
    return (
      ((1 - u) * sampleNoise(i, j) + u * sampleNoise(i + 1, j)) * (1 - v) +
      ((1 - u) * sampleNoise(i, j + 1) + u * sampleNoise(i + 1, j + 1)) * v
    );
  }

  function lightDir(x, y) { return -0.77 * x - 0.64 * y; }

  function steel(normal, u) {
    var z = Math.sqrt(Math.max(0, 1 - u * u));
    var n = normal * u;
    return (
      0.07 +
      0.56 * unit(n + 0.56 * z) +
      0.8 * Math.pow(unit(0.85 * z + 0.53 * n), 12) +
      0.27 * Math.pow(unit(-n), 6)
    );
  }

  function palette(theme) {
    if (theme === "light") {
      return {
        theme: "light",
        paper: "#FAF8F6",
        ink: "#161412",
        muted: "#6E6862",
        line: "#2B2724",
        plateBg: "#1E1B18",
        plateFg: "#FAF8F6",
        outlineBg: "#EFEAE4",
        outlineFg: "#2B2724",
        accent: "#C81933",
        good: "#141211"
      };
    }
    return {
      theme: "dark",
      paper: "#EDECE7",
      ink: "#0C0C0C",
      muted: "#8A8783",
      line: "#ADA9A1",
      plateBg: "#0C0C0C",
      plateFg: "#EDECE7",
      outlineBg: "#141312",
      outlineFg: "#EDECE7",
      accent: "#DC1F3A",
      good: "#EDECE7"
    };
  }

  function plate(w, h, scale) {
    var s = scale || 2;
    var canvas = document.createElement("canvas");
    canvas.width = Math.round(w * s);
    canvas.height = Math.round(h * s);
    var ctx = canvas.getContext("2d");
    ctx.scale(s, s);
    return ctx;
  }

  function centeredTile(w, h, scale) {
    var ctx = plate(w, h, scale || 2.5);
    ctx.translate(w / 2, h / 2);
    return ctx;
  }

  /* Staggered square halftone screen: light value maps to square side length. */
  function screen(ctx, rx, ry, toneFn, step, color) {
    var st = step || 1.6;
    var nx = Math.floor(rx / st);
    var ny = Math.floor(ry / st);
    if (color) ctx.fillStyle = color;
    for (var j = -ny; j <= ny; j++) {
      var y = j * st;
      var shift = (j & 1) * 0.5;
      for (var i = -nx; i <= nx; i++) {
        var x = (i + shift) * st;
        var d = st * Math.min(1.05, toneFn(x, y));
        if (d > 0.08) ctx.fillRect(x - d / 2, y - d / 2, d, d);
      }
    }
  }

  function shade(ctx, toneFn, opts) {
    var o = opts || {};
    var angle = o.angle === undefined ? Math.PI / 9 : o.angle;
    var step = o.step || 1.6;
    var rx = o.rx || 76;
    var ry = o.ry || 64;
    var rnd = seed(o.seed || 451);
    var co = Math.cos(angle);
    var si = Math.sin(angle);
    ctx.save();
    ctx.clip();
    ctx.fillStyle = o.bg || "#0C0C0C";
    ctx.fill();
    ctx.fillStyle = o.fg || "#EDECE7";
    ctx.rotate(angle);
    screen(ctx, rx, ry, function (x, y) {
      var t = unit(toneFn(x * co - y * si, x * si + y * co));
      return Math.sqrt(t) * (0.94 + 0.12 * rnd());
    }, step);
    ctx.restore();
  }

  /* Wipe between solid (plates[0]) and outline (plates[1]) using destination-out. */
  function surface(ctx, w, h, plates, fill) {
    ctx.clearRect(-w / 2, -h / 2, w, h);
    if (fill > 0) ctx.drawImage(plates[0], -w / 2, -h / 2, w, h);
    if (fill >= 1) return;
    if (fill > 0) {
      var y = h * 0.72 - h * 1.44 * fill;
      var fade = ctx.createLinearGradient(0, y - 16, 4, y + 16);
      fade.addColorStop(0, "black");
      fade.addColorStop(1, "transparent");
      ctx.globalCompositeOperation = "destination-out";
      ctx.fillStyle = fade;
      ctx.fillRect(-w / 2, -h / 2, w, h);
      ctx.globalCompositeOperation = "destination-over";
    }
    ctx.drawImage(plates[1], -w / 2, -h / 2, w, h);
    ctx.globalCompositeOperation = "source-over";
  }

  function stroke(ctx, color, width) {
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.stroke();
  }

  function ring(ctx, x, y, r, color, width) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, TAU);
    stroke(ctx, color, width);
  }

  function disc(ctx, x, y, r, color) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, TAU);
    if (color) ctx.fillStyle = color;
    ctx.fill();
  }

  function line(ctx, x1, y1, x2, y2, color, width) {
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    stroke(ctx, color, width);
  }

  /* Hand-drawn jittered cubic chain whose wobble vanishes at both endpoints. */
  function r1(n) { return Math.round(n * 10) / 10; }
  function hashJitter(s) {
    var v = Math.sin(s * 127.1 + 311.7) * 43758.5453;
    return (v - Math.floor(v)) * 2 - 1;
  }
  function smoothPath(pts) {
    var d = "M " + r1(pts[0][0]) + " " + r1(pts[0][1]);
    for (var i = 1; i < pts.length - 1; i++) {
      var p = pts[i];
      var n = pts[i + 1];
      d += " Q " + r1(p[0]) + " " + r1(p[1]) + " " + r1((p[0] + n[0]) / 2) + " " + r1((p[1] + n[1]) / 2);
    }
    var end = pts[pts.length - 1];
    return d + " L " + r1(end[0]) + " " + r1(end[1]);
  }
  function scribble(route, seedVal, wobble) {
    var amp = wobble === undefined ? 1.8 : wobble;
    var pts = [route[0]];
    for (var k = 0; k + 3 < route.length; k += 3) {
      var a = route[k], b = route[k + 1], c = route[k + 2], e = route[k + 3];
      for (var i = 1; i <= 13; i++) {
        var t = i / 13, m = 1 - t;
        pts.push([
          m * m * m * a[0] + 3 * m * m * t * b[0] + 3 * m * t * t * c[0] + t * t * t * e[0],
          m * m * m * a[1] + 3 * m * m * t * b[1] + 3 * m * t * t * c[1] + t * t * t * e[1]
        ]);
      }
    }
    var n = pts.length - 1;
    var pen = [], ghost = [];
    for (var j = 0; j < pts.length; j++) {
      var env = n > 0 ? Math.sqrt(Math.max(0, Math.sin(Math.PI * j / n))) : 0;
      var dx = hashJitter(seedVal * 19 + j * 3.1) * amp * env;
      var dy = hashJitter(seedVal * 29 + j * 5.7) * amp * env;
      pen.push([pts[j][0] + dx, pts[j][1] + dy]);
      ghost.push([
        pts[j][0] - dx * 0.8 + hashJitter(seedVal + j * 7) * 0.9 * env,
        pts[j][1] + dy * 0.65 + hashJitter(seedVal + j * 11) * 1.2 * env
      ]);
    }
    var len = 0;
    for (var s = 1; s <= n; s++) {
      len += Math.hypot(pen[s][0] - pen[s - 1][0], pen[s][1] - pen[s - 1][1]);
    }
    return { d: smoothPath(pen), ghost: smoothPath(ghost), len: len, start: route[0], end: route[route.length - 1] };
  }

  /* Closed-form damped harmonic spring step. */
  function springStep(x, v, target, dt, duration, bounce) {
    if (dt <= 0) return { x: x, v: v };
    var dur = Math.max(0.05, duration || 0.36);
    var zeta = Math.max(0.25, 1 - (bounce || 0));
    var w = TAU / dur;
    var x0 = x - target;
    var nx, nv;
    if (zeta < 0.999) {
      var wd = w * Math.sqrt(1 - zeta * zeta);
      var env = Math.exp(-zeta * w * dt);
      var c = Math.cos(wd * dt);
      var s = Math.sin(wd * dt);
      var k = (v + zeta * w * x0) / wd;
      nx = target + env * (x0 * c + k * s);
      nv = env * ((k * wd - zeta * w * x0) * c - (x0 * wd + zeta * w * k) * s);
    } else {
      var e = Math.exp(-w * dt);
      var b = v + w * x0;
      nx = target + e * (x0 + b * dt);
      nv = e * (v - w * b * dt);
    }
    return { x: nx, v: nv };
  }

  function makeSpring(initial, duration, bounce) {
    var x = initial;
    var v = 0;
    return {
      get x() { return x; },
      step: function (target, dt, snap) {
        if (snap) { x = target; v = 0; return x; }
        var next = springStep(x, v, target, dt, duration, bounce);
        if (Math.abs(next.x - target) < 0.001 && Math.abs(next.v) < 0.008) {
          x = target; v = 0;
        } else {
          x = next.x; v = next.v;
        }
        return x;
      }
    };
  }

  function reducedMotion() {
    return typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  /* Idle-zero clock: runs rAF only while active, onscreen, and tab visible. */
  function simClock(stage, frame, onArrive) {
    var raf = 0, last = 0, want = false, visible = false, arrived = false;
    function tick(now) {
      raf = 0;
      var dt = last ? Math.min((now - last) / 1000, 0.05) : 0;
      last = now;
      want = frame(dt, now);
      if (want && visible && !document.hidden) raf = requestAnimationFrame(tick);
      else last = 0;
    }
    function run() {
      if (!raf && want && visible && !document.hidden) { last = 0; raf = requestAnimationFrame(tick); }
    }
    function pause() { if (raf) cancelAnimationFrame(raf); raf = 0; last = 0; }
    var io = null;
    if (window.IntersectionObserver) {
      io = new IntersectionObserver(function (entries) {
        var e = entries[entries.length - 1];
        if (!e) return;
        visible = e.isIntersecting;
        if (!visible) { pause(); return; }
        if (!arrived && e.intersectionRatio >= 0.25) { arrived = true; if (onArrive) onArrive(); }
        run();
      }, { threshold: [0, 0.25] });
      io.observe(stage);
    } else {
      visible = true;
    }
    function onVis() { if (document.hidden) pause(); else run(); }
    document.addEventListener("visibilitychange", onVis);
    return {
      wake: function () { want = true; run(); },
      dispose: function () {
        pause();
        if (io) io.disconnect();
        document.removeEventListener("visibilitychange", onVis);
      }
    };
  }

  /* Dual-plate object builder for any declarative shape recipe. */
  function buildObjectPlates(recipe, themeName) {
    var pal = palette(themeName);
    function make(outline) {
      var ctx = centeredTile(recipe.w, recipe.h, recipe.scale || 2.5);
      recipe.drawPlate(ctx, outline, pal);
      return ctx.canvas;
    }
    return [make(false), make(true)];
  }

  /* Category halftone icon cache (rendered once per theme as data URLs). */
  var iconCache = {};

  function drawCategoryGlyph(ctx, cat, pal) {
    ctx.beginPath();
    ctx.roundRect(-17, -17, 34, 34, 5);
    shade(ctx, function (x, y) {
      var n = lightDir(x, y) / 24;
      var edge = Math.max(Math.abs(x), Math.abs(y));
      if (edge > 14.5) return 0.14 + 0.5 * unit(n);
      return 0.12 + 0.14 * unit(n);
    }, { bg: pal.plateBg, fg: pal.plateFg, step: 1.9, rx: 28, ry: 28, seed: 97 + cat.length * 13 });
    stroke(ctx, pal.line, 1.0);

    ctx.strokeStyle = pal.accent;
    ctx.fillStyle = pal.plateFg;
    ctx.lineWidth = 2.0;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";

    if (cat === "terminal") {
      ctx.strokeStyle = pal.plateFg;
      ctx.beginPath();
      ctx.moveTo(-9, -6); ctx.lineTo(-2, 0); ctx.lineTo(-9, 6);
      ctx.stroke();
      line(ctx, 1, 6, 10, 6, pal.accent, 2.2);
    } else if (cat === "development") {
      ctx.strokeStyle = pal.plateFg;
      ctx.beginPath();
      ctx.moveTo(-6, -6); ctx.lineTo(-11, 0); ctx.lineTo(-6, 6);
      ctx.moveTo(6, -6); ctx.lineTo(11, 0); ctx.lineTo(6, 6);
      ctx.stroke();
      line(ctx, 2, -8, -2, 8, pal.accent, 2.0);
    } else if (cat === "data") {
      ctx.strokeStyle = pal.plateFg;
      ctx.lineWidth = 1.7;
      for (var dy = -6; dy <= 6; dy += 6) {
        ctx.beginPath();
        ctx.ellipse(0, dy, 9, 3.2, 0, 0, TAU);
        ctx.stroke();
      }
      disc(ctx, 7, -6, 2.2, pal.accent);
    } else if (cat === "system") {
      ctx.strokeStyle = pal.plateFg;
      ctx.strokeRect(-7, -7, 14, 14);
      for (var p = -4; p <= 4; p += 4) {
        line(ctx, p, -11, p, -7, pal.plateFg, 1.4);
        line(ctx, p, 7, p, 11, pal.plateFg, 1.4);
        line(ctx, -11, p, -7, p, pal.plateFg, 1.4);
        line(ctx, 7, p, 11, p, pal.plateFg, 1.4);
      }
      disc(ctx, 0, 0, 2.7, pal.accent);
    } else if (cat === "desktop") {
      ctx.strokeStyle = pal.plateFg;
      ctx.strokeRect(-10, -8, 20, 16);
      line(ctx, -10, -3, 10, -3, pal.plateFg, 1.5);
      disc(ctx, -6, -5.5, 1.3, pal.accent);
      disc(ctx, -2.5, -5.5, 1.3, pal.plateFg);
      ctx.fillStyle = pal.accent;
      ctx.fillRect(-5, 1, 10, 3);
    } else if (cat === "ai") {
      ring(ctx, 0, 0, 9.5, pal.plateFg, 1.5);
      ring(ctx, 0, 0, 5.2, pal.plateFg, 1.2);
      disc(ctx, 0, 0, 2.7, pal.accent);
      for (var a = 0; a < 4; a++) {
        var ang = a * Math.PI / 2;
        disc(ctx, Math.cos(ang) * 9.5, Math.sin(ang) * 9.5, 1.7, pal.plateFg);
      }
    } else if (cat === "server") {
      ctx.strokeStyle = pal.plateFg;
      ctx.strokeRect(-10, -9, 20, 7);
      ctx.strokeRect(-10, 2, 20, 7);
      line(ctx, -6, -5.5, 2, -5.5, pal.plateFg, 1.5);
      line(ctx, -6, 5.5, 2, 5.5, pal.plateFg, 1.5);
      disc(ctx, 6.5, -5.5, 1.7, pal.accent);
      disc(ctx, 6.5, 5.5, 1.7, pal.plateFg);
    } else if (cat === "library") {
      ctx.strokeStyle = pal.plateFg;
      ctx.strokeRect(-9, -8, 7, 16);
      ctx.strokeRect(-1, -10, 7, 18);
      line(ctx, 9, -6, 9, 8, pal.accent, 2.4);
    } else {
      /* learning */
      ctx.strokeStyle = pal.plateFg;
      ctx.beginPath();
      ctx.moveTo(0, -10);
      ctx.lineTo(10, -4);
      ctx.lineTo(0, 2);
      ctx.lineTo(-10, -4);
      ctx.closePath();
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(-6, -1);
      ctx.lineTo(-6, 6);
      ctx.quadraticCurveTo(0, 10, 6, 6);
      ctx.lineTo(6, -1);
      ctx.stroke();
      line(ctx, 10, -4, 10, 5, pal.accent, 1.8);
    }
  }

  function categoryIcon(cat, themeName) {
    var key = (themeName || "dark") + ":" + (cat || "terminal");
    if (iconCache[key]) return iconCache[key];
    var pal = palette(themeName);
    var ctx = centeredTile(40, 40, 2);
    drawCategoryGlyph(ctx, cat || "terminal", pal);
    var url = ctx.canvas.toDataURL("image/png");
    iconCache[key] = url;
    return url;
  }

  /* Declarative hardware recipes for #effects (how it works). */
  var DEVICE_RECIPES = {
    fnChip: {
      w: 152, h: 92, scale: 2.5,
      drawPlate: function (ctx, outline, pal) {
        var hw = 54, hh = 30;
        for (var px = -36; px <= 36; px += 18) {
          line(ctx, px, -hh - 8, px, -hh, outline ? pal.muted : pal.line, 2.6);
          line(ctx, px, hh, px, hh + 8, outline ? pal.muted : pal.line, 2.6);
        }
        ctx.beginPath();
        ctx.roundRect(-hw, -hh, hw * 2, hh * 2, 7);
        shade(ctx, function (x, y) {
          var dx = Math.max(0, Math.abs(x) - hw + 7);
          var dy = Math.max(0, Math.abs(y) - hh + 7);
          var edge = 7 - Math.hypot(dx, dy);
          var n = lightDir(x, y) / (Math.hypot(x, y) || 1);
          if (outline) return edge < 3 ? 0.16 * unit(-n) : 0.025;
          if (edge < 3.5) return steel(n, (2 - edge) / 1.8);
          return 0.16 + 0.08 * noise(x / 6, y / 6) + 0.12 * unit(n);
        }, {
          bg: outline ? pal.outlineBg : pal.plateBg,
          fg: outline ? pal.outlineFg : pal.plateFg,
          step: 1.5, rx: 76, ry: 50, seed: 311
        });
        stroke(ctx, outline ? pal.muted : pal.line, outline ? 1.1 : 1.3);
        ctx.beginPath();
        ctx.roundRect(-hw + 6, -hh + 6, hw * 2 - 12, hh * 2 - 12, 4);
        stroke(ctx, outline ? pal.muted : pal.plateFg, 0.7);
      }
    },
    shield: {
      w: 132, h: 56, scale: 2.5,
      drawPlate: function (ctx, outline, pal) {
        var hw = 54, hh = 18;
        ctx.beginPath();
        ctx.roundRect(-hw, -hh, hw * 2, hh * 2, 18);
        shade(ctx, function (x, y) {
          var n = lightDir(x, y) / (Math.hypot(x, y) || 1);
          if (outline) return 0.03 + 0.08 * unit(n);
          return 0.22 + 0.34 * unit(n) * (1 - Math.abs(y) / 30);
        }, {
          bg: outline ? pal.outlineBg : pal.plateBg,
          fg: outline ? pal.outlineFg : pal.plateFg,
          step: 1.5, rx: 66, ry: 30, seed: 409
        });
        if (outline) ctx.setLineDash([3, 3]);
        stroke(ctx, outline ? pal.muted : pal.good, 1.3);
        ctx.setLineDash([]);
      }
    },
    dial: {
      w: 120, h: 108, scale: 2.5,
      drawPlate: function (ctx, outline, pal) {
        var R = 42;
        ctx.beginPath();
        ctx.arc(0, 0, R, 0, TAU);
        shade(ctx, function (x, y) {
          var d = Math.hypot(x, y);
          var n = lightDir(x, y) / (d || 1);
          if (d > R - 7) {
            if (outline) return 0.04 + 0.2 * unit(-n);
            return steel(n, (d - (R - 3.5)) / 3.5);
          }
          if (outline) return 0.02 + 0.1 * smooth((d - 28) / 8) * unit(n);
          return 0.86 + lightDir(x, y) * 0.004 - 0.06 * Math.pow(d / 35, 2);
        }, {
          bg: outline ? pal.outlineBg : pal.plateBg,
          fg: outline ? pal.outlineFg : pal.plateFg,
          step: 1.4, rx: 56, ry: 56, seed: 521
        });
        ring(ctx, 0, 0, R, outline ? pal.muted : pal.line, 1.1);
        ring(ctx, 0, 0, R - 7, outline ? pal.muted : pal.plateBg, 0.9);
        var tickCol = outline ? pal.outlineFg : pal.plateBg;
        for (var i = 0; i < 12; i++) {
          ctx.save();
          ctx.rotate(i * TAU / 12);
          line(ctx, 0, -(R - 9), 0, i % 3 === 0 ? -(R - 15) : -(R - 12.5), tickCol, i % 3 === 0 ? 1.8 : 0.8);
          ctx.restore();
        }
      }
    },
    drive: {
      w: 120, h: 108, scale: 2.5,
      drawPlate: function (ctx, outline, pal) {
        var HW = 46, HH = 44, PX = -3, PY = -4, R = 33;
        ctx.beginPath();
        ctx.roundRect(-HW, -HH, HW * 2, HH * 2, 9);
        shade(ctx, function (x, y) {
          var dx = Math.max(0, Math.abs(x) - HW + 9);
          var dy = Math.max(0, Math.abs(y) - HH + 9);
          var edge = 9 - Math.hypot(dx, dy);
          var n = lightDir(x, y) / (Math.hypot(x, y) || 1);
          if (outline) return edge < 3 ? 0.16 * unit(-n) : 0.02;
          if (edge < 3.6) return steel(n, (2.2 - edge) / 1.4);
          return 0.22 + lightDir(x, y) * 0.002;
        }, {
          bg: outline ? pal.outlineBg : pal.plateBg,
          fg: outline ? pal.outlineFg : pal.plateFg,
          step: 1.5, rx: 60, ry: 58, seed: 613
        });
        stroke(ctx, outline ? pal.muted : pal.line, 1.0);
        for (var sx = -37; sx <= 37; sx += 74) {
          for (var sy = -35; sy <= 35; sy += 70) {
            disc(ctx, sx, sy, 2.8, pal.plateBg);
            ring(ctx, sx, sy, 2.1, outline ? pal.muted : pal.plateFg, 0.8);
          }
        }
        ctx.beginPath();
        ctx.arc(PX, PY, R, 0, TAU);
        shade(ctx, function (x, y) {
          var ux = x - PX, uy = y - PY;
          var r = Math.hypot(ux, uy);
          var n = lightDir(ux, uy) / (r || 1);
          if (r > R - 2) return steel(n, r - R + 1);
          if (r < 9) return outline ? 0.02 : 0.2 + steel(n, (r - 5) / 4);
          var sheen = 0.1 + 0.9 * Math.pow(unit(n), 4) + 0.65 * Math.pow(unit(-n), 6);
          return outline ? 0.02 + 0.04 * sheen : sheen * (0.88 + 0.12 * Math.cos(3.4 * r));
        }, {
          bg: outline ? pal.outlineBg : pal.plateBg,
          fg: outline ? pal.outlineFg : pal.plateFg,
          step: 1.35, rx: 56, ry: 56, seed: 701
        });
        ring(ctx, PX, PY, R, outline ? pal.muted : pal.line, 0.9);
        ring(ctx, PX, PY, 9, outline ? pal.muted : pal.plateBg, 0.9);
        disc(ctx, PX, PY, 3.2, outline ? pal.muted : pal.plateFg);
        for (var rr = 12; rr < R - 3; rr += 2.2) {
          ring(ctx, PX, PY, rr, outline ? "rgba(180,180,180,0.16)" : "rgba(0,0,0,0.28)", 0.35);
        }
      }
    },
    scope: {
      w: 120, h: 108, scale: 2.5,
      drawPlate: function (ctx, outline, pal) {
        var HW = 46, HH = 38;
        ctx.beginPath();
        ctx.roundRect(-HW, -HH, HW * 2, HH * 2, 8);
        shade(ctx, function (x, y) {
          var dx = Math.max(0, Math.abs(x) - HW + 8);
          var dy = Math.max(0, Math.abs(y) - HH + 8);
          var edge = 8 - Math.hypot(dx, dy);
          var n = lightDir(x, y) / (Math.hypot(x, y) || 1);
          if (outline) return edge < 3 ? 0.14 * unit(-n) : 0.02;
          return edge < 3.4 ? steel(n, (2.1 - edge) / 1.4) : 0.18 + 0.05 * unit(n);
        }, {
          bg: outline ? pal.outlineBg : pal.plateBg,
          fg: outline ? pal.outlineFg : pal.plateFg,
          step: 1.5, rx: 60, ry: 52, seed: 809
        });
        stroke(ctx, outline ? pal.muted : pal.line, 1.0);
        ctx.fillStyle = outline ? pal.outlineBg : "#080808";
        ctx.fillRect(-35, -26, 70, 38);
        ctx.strokeStyle = outline ? pal.muted : pal.line;
        ctx.lineWidth = 0.9;
        ctx.strokeRect(-35, -26, 70, 38);
        for (var gx = -21; gx <= 21; gx += 14) line(ctx, gx, -26, gx, 12, "rgba(180,180,180,0.16)", 0.5);
        for (var gy = -14; gy <= 2; gy += 16) line(ctx, -35, gy, 35, gy, "rgba(180,180,180,0.16)", 0.5);
        disc(ctx, -26, 24, 3.2, outline ? pal.muted : pal.plateFg);
        disc(ctx, -14, 24, 3.2, outline ? pal.muted : pal.plateFg);
      }
    }
  };

  /* Build and manage the interactive #effects stage (halftone plates + scribble cables). */
  function createEffectsStage(stageEl, svgEl, canvases) {
    var theme = document.documentElement.getAttribute("data-theme") || "dark";
    var plates = {};
    var pal = palette(theme);
    var mode = { pure: true, env: false, fs: false, stdio: false, fault: false };
    var sp = {
      pure: makeSpring(1, 0.42),
      env: makeSpring(0, 0.44),
      fs: makeSpring(0, 0.44),
      stdio: makeSpring(0, 0.44),
      needle: makeSpring(0, 0.36, 0.25),
      armR: makeSpring(36, 0.32, 0.15)
    };
    var spin = 0, phase = 0, faultFlash = 0;
    var cables = {};

    function rebuildPlates() {
      theme = document.documentElement.getAttribute("data-theme") || "dark";
      pal = palette(theme);
      Object.keys(DEVICE_RECIPES).forEach(function (k) {
        plates[k] = buildObjectPlates(DEVICE_RECIPES[k], theme);
      });
    }

    function sizeCanvas(canvas, w, h) {
      var dpr = Math.min(2.5, Math.max(2, window.devicePixelRatio || 1));
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      var ctx = canvas.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, canvas.width / 2, canvas.height / 2);
      return ctx;
    }

    var ctxs = {
      fnChip: sizeCanvas(canvases.fnChip, 152, 92),
      shield: sizeCanvas(canvases.shield, 132, 56),
      dial: sizeCanvas(canvases.dial, 120, 108),
      drive: sizeCanvas(canvases.drive, 120, 108),
      scope: sizeCanvas(canvases.scope, 120, 108)
    };

    function makeCable(groupEl) {
      var paths = groupEl.querySelectorAll("path");
      var dots = groupEl.querySelectorAll("circle");
      var pulse = 1;
      function pt(el, p) { el.setAttribute("cx", String(p[0])); el.setAttribute("cy", String(p[1])); }
      return {
        route: function (route, seedVal) {
          var curve = scribble(route, seedVal, 1.4);
          paths[0].setAttribute("d", curve.ghost);
          paths[1].setAttribute("d", curve.d);
          paths[2].setAttribute("d", curve.d);
          pt(dots[0], curve.start);
          pt(dots[1], curve.end);
        },
        setActive: function (on, isFault) {
          groupEl.classList.toggle("is-active", on);
          groupEl.classList.toggle("is-fault", !!isFault);
        },
        send: function (delay) { pulse = -(delay || 0); },
        busy: function () { return pulse < 1; },
        step: function (dt, reduced) {
          if (pulse >= 1) return;
          pulse = reduced ? 1 : Math.min(1, pulse + dt / 0.34);
          paths[2].setAttribute("opacity", String(Math.max(0, Math.sin(Math.PI * Math.max(0, pulse)))));
          paths[2].setAttribute("stroke-dashoffset", String(0.2 - Math.max(0, pulse) * 1.2));
        }
      };
    }

    ["pure", "env", "fs", "stdio"].forEach(function (key) {
      cables[key] = makeCable(svgEl.querySelector('[data-cable="' + key + '"]'));
    });

    function boxIn(el) {
      var s = stageEl.getBoundingClientRect();
      var r = el.getBoundingClientRect();
      return { x: r.left - s.left, y: r.top - s.top, w: r.width, h: r.height };
    }

    function layout() {
      var sr = stageEl.getBoundingClientRect();
      if (!sr.width || !sr.height) return;
      svgEl.setAttribute("viewBox", "0 0 " + Math.round(sr.width) + " " + Math.round(sr.height));
      var fnB = boxIn(canvases.fnChip);
      var shB = boxIn(canvases.shield);
      var envB = boxIn(canvases.dial);
      var fsB = boxIn(canvases.drive);
      var ioB = boxIn(canvases.scope);
      var stackNarrow = Math.abs(fnB.y - fsB.y) > 90;

      if (stackNarrow) {
        var midY = (Math.max(fnB.y + fnB.h, shB.y + shB.h) + envB.y) / 2;
        cables.pure.route([
          [fnB.x + fnB.w / 2, fnB.y + fnB.h - 2],
          [fnB.x + fnB.w / 2, fnB.y + fnB.h + 8],
          [shB.x + shB.w / 2, shB.y - 8],
          [shB.x + shB.w / 2, shB.y + 2]
        ], 11);
        cables.env.route([
          [shB.x + shB.w * 0.25, shB.y + shB.h],
          [shB.x + shB.w * 0.25, midY],
          [envB.x + envB.w / 2, midY],
          [envB.x + envB.w / 2, envB.y + 6]
        ], 17);
        cables.fs.route([
          [shB.x + shB.w * 0.5, shB.y + shB.h],
          [shB.x + shB.w * 0.5, midY + 5],
          [fsB.x + fsB.w / 2, midY + 5],
          [fsB.x + fsB.w / 2, fsB.y + 6]
        ], 23);
        cables.stdio.route([
          [shB.x + shB.w * 0.75, shB.y + shB.h],
          [shB.x + shB.w * 0.75, midY],
          [ioB.x + ioB.w / 2, midY],
          [ioB.x + ioB.w / 2, ioB.y + 6]
        ], 29);
      } else {
        var fxR = fnB.x + fnB.w - 4;
        var fxY = fnB.y + fnB.h / 2;
        var topBase = Math.min(envB.y, fsB.y, ioB.y);
        cables.pure.route([
          [fnB.x + fnB.w / 2, fnB.y + fnB.h - 4],
          [fnB.x + fnB.w / 2, fnB.y + fnB.h + 12],
          [shB.x + shB.w / 2, shB.y - 12],
          [shB.x + shB.w / 2, shB.y + 4]
        ], 11);
        cables.env.route([
          [fxR, fxY - 12],
          [fxR + 36, fxY - 12],
          [fxR + 28, topBase - 28],
          [envB.x + envB.w / 2, topBase - 28],
          [envB.x + envB.w / 2, topBase - 14],
          [envB.x + envB.w / 2, envB.y - 4],
          [envB.x + envB.w / 2, envB.y + 8]
        ], 17);
        cables.fs.route([
          [fxR, fxY],
          [fxR + 48, fxY],
          [fxR + 44, topBase - 18],
          [fsB.x + fsB.w / 2, topBase - 18],
          [fsB.x + fsB.w / 2, topBase - 10],
          [fsB.x + fsB.w / 2, fsB.y - 4],
          [fsB.x + fsB.w / 2, fsB.y + 8]
        ], 23);
        cables.stdio.route([
          [fxR, fxY + 12],
          [fxR + 60, fxY + 12],
          [fxR + 64, topBase - 8],
          [ioB.x + ioB.w / 2, topBase - 8],
          [ioB.x + ioB.w / 2, topBase - 4],
          [ioB.x + ioB.w / 2, ioB.y - 2],
          [ioB.x + ioB.w / 2, ioB.y + 8]
        ], 29);
      }
    }

    /* Inverse-kinematics angle for the hard-drive actuator arm. */
    function armAngle(r) {
      var PX = -3, PY = -4, VX = 34, VY = 34, ARM = 42;
      var d = Math.hypot(PX - VX, PY - VY);
      var clamped = Math.max(Math.abs(ARM - d) + 0.5, Math.min(ARM + d - 0.5, r));
      var cosA = Math.max(-1, Math.min(1, (ARM * ARM + d * d - clamped * clamped) / (2 * ARM * d)));
      return Math.atan2(PY - VY, PX - VX) + Math.acos(cosA);
    }

    function drawFrame() {
      /* 1. Left function chip (always filled; LED switches green vs crimson on fault). */
      surface(ctxs.fnChip, 152, 92, plates.fnChip, 1);
      disc(ctxs.fnChip, 42, -18, 3.2, mode.fault ? pal.accent : (mode.pure ? pal.plateFg : pal.accent));

      /* 2. Pure seal plate */
      surface(ctxs.shield, 132, 56, plates.shield, sp.pure.x);

      /* 3. Env dial with spring-driven needle */
      surface(ctxs.dial, 120, 108, plates.dial, sp.env.x);
      ctxs.dial.save();
      ctxs.dial.rotate(sp.needle.x);
      line(ctxs.dial, 0, 8, 0, -28, mode.env ? pal.accent : pal.muted, 2.0);
      disc(ctxs.dial, 0, 0, 3.6, pal.plateBg);
      ring(ctxs.dial, 0, 0, 3.6, mode.env ? pal.plateFg : pal.muted, 1.0);
      ctxs.dial.restore();

      /* 4. Fs drive with rotating platter & inverse-kinematics actuator arm */
      surface(ctxs.drive, 120, 108, plates.drive, sp.fs.x);
      var PX = -3, PY = -4;
      ctxs.drive.save();
      ctxs.drive.translate(PX, PY);
      ctxs.drive.rotate(spin);
      for (var i = 0; i < 4; i++) {
        ctxs.drive.rotate(TAU / 4);
        disc(ctxs.drive, 0, 16, 1.2, mode.fs ? pal.plateFg : pal.muted);
      }
      if (mode.fs) {
        ctxs.drive.beginPath();
        ctxs.drive.arc(0, 0, 23, 0, 1.4);
        stroke(ctxs.drive, pal.accent, 2.2);
      }
      ctxs.drive.restore();
      ctxs.drive.save();
      ctxs.drive.translate(34, 34);
      var ang = armAngle(sp.armR.x);
      ctxs.drive.rotate(ang);
      line(ctxs.drive, 0, 0, 42, 0, pal.plateBg, 5.2);
      line(ctxs.drive, 0, 0, 42, 0, mode.fs ? pal.plateFg : pal.muted, 2.4);
      disc(ctxs.drive, 42, 0, 2.4, mode.fs ? pal.accent : pal.muted);
      ctxs.drive.restore();
      disc(ctxs.drive, 34, 34, 6.2, pal.plateBg);
      ring(ctxs.drive, 34, 34, 5.4, mode.fs ? pal.plateFg : pal.muted, 1.1);

      /* 5. Stdio oscilloscope trace */
      surface(ctxs.scope, 120, 108, plates.scope, sp.stdio.x);
      ctxs.scope.save();
      ctxs.scope.beginPath();
      ctxs.scope.rect(-34, -25, 68, 36);
      ctxs.scope.clip();
      var traceCol = mode.fault ? pal.accent : (mode.stdio ? pal.plateFg : pal.muted);
      var amp = mode.stdio ? (mode.fault ? 10 : 7) : 1.5;
      ctxs.scope.beginPath();
      for (var tx = -34; tx <= 34; tx += 2) {
        var norm = (tx + 34) / 68;
        var ty = -7 + Math.sin(norm * TAU * (mode.fault ? 3 : 2) - phase) * amp * Math.sin(norm * Math.PI);
        if (tx === -34) ctxs.scope.moveTo(tx, ty);
        else ctxs.scope.lineTo(tx, ty);
      }
      stroke(ctxs.scope, traceCol, mode.stdio ? 1.8 : 1.0);
      ctxs.scope.restore();
      disc(ctxs.scope, 24, 24, 3.0, mode.fault ? pal.accent : (mode.stdio ? pal.plateFg : pal.muted));
    }

    function step(dt) {
      var reduced = reducedMotion();
      var p0 = sp.pure.x, e0 = sp.env.x, f0 = sp.fs.x, s0 = sp.stdio.x, n0 = sp.needle.x, r0 = sp.armR.x;
      sp.pure.step(mode.pure ? 1 : 0, dt, reduced);
      sp.env.step(mode.env ? 1 : 0, dt, reduced);
      sp.fs.step(mode.fs ? 1 : 0, dt, reduced);
      sp.stdio.step(mode.stdio ? 1 : 0, dt, reduced);
      sp.needle.step(mode.env ? 1.15 : -1.05, dt, reduced);
      sp.armR.step(mode.fs ? 23 : 36, dt, reduced);
      if (!reduced && mode.fs) spin += dt * 1.4;
      if (!reduced && mode.stdio) phase += dt * (mode.fault ? 5.2 : 3.2);
      if (faultFlash > 0) faultFlash = Math.max(0, faultFlash - dt);

      cables.pure.step(dt, reduced);
      cables.env.step(dt, reduced);
      cables.fs.step(dt, reduced);
      cables.stdio.step(dt, reduced);

      drawFrame();

      var moving =
        sp.pure.x !== p0 || sp.env.x !== e0 || sp.fs.x !== f0 || sp.stdio.x !== s0 ||
        sp.needle.x !== n0 || sp.armR.x !== r0 ||
        cables.pure.busy() || cables.env.busy() || cables.fs.busy() || cables.stdio.busy() ||
        (!reduced && (mode.fs || mode.stdio));
      return !reduced && moving;
    }

    rebuildPlates();
    layout();
    var clock = simClock(stageEl, step, function () { clock.wake(); });
    var ro = window.ResizeObserver ? new ResizeObserver(function () { layout(); drawFrame(); }) : null;
    if (ro) ro.observe(stageEl);

    return {
      setMode: function (next) {
        mode = next;
        cables.pure.setActive(next.pure, false);
        cables.env.setActive(next.env, false);
        cables.fs.setActive(next.fs, false);
        cables.stdio.setActive(next.stdio, next.fault);
        if (next.pure) cables.pure.send(0);
        if (next.env) cables.env.send(0.05);
        if (next.fs) cables.fs.send(0.12);
        if (next.stdio) cables.stdio.send(0.18);
        drawFrame();
        if (reducedMotion()) step(0);
        else clock.wake();
      },
      refreshTheme: function () {
        rebuildPlates();
        drawFrame();
        if (!reducedMotion() && (mode.fs || mode.stdio)) clock.wake();
      },
      dispose: function () {
        clock.dispose();
        if (ro) ro.disconnect();
      }
    };
  }

  global.BloodSheetFX = {
    TAU: TAU,
    unit: unit,
    smooth: smooth,
    seed: seed,
    noise: noise,
    lightDir: lightDir,
    steel: steel,
    palette: palette,
    plate: plate,
    centeredTile: centeredTile,
    screen: screen,
    shade: shade,
    surface: surface,
    stroke: stroke,
    ring: ring,
    disc: disc,
    line: line,
    scribble: scribble,
    springStep: springStep,
    makeSpring: makeSpring,
    reducedMotion: reducedMotion,
    simClock: simClock,
    buildObjectPlates: buildObjectPlates,
    categoryIcon: categoryIcon,
    createEffectsStage: createEffectsStage
  };
})(window);
