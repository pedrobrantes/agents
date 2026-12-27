/* Template recipe for BloodSheetFX.buildObjectPlates(recipe, theme).
 * Copy and edit only the geometry, solid/outline shading, and optional moving parts.
 */
(function () {
  "use strict";

  var FX = window.BloodSheetFX;

  var exampleObject = {
    w: 120,
    h: 108,
    scale: 2.5,
    drawPlate: function (ctx, outline, pal) {
      var r = 36;
      ctx.beginPath();
      ctx.arc(0, 0, r, 0, FX.TAU);
      FX.shade(ctx, function (x, y) {
        var d = Math.hypot(x, y);
        var n = FX.lightDir(x, y) / (d || 1);
        if (outline) return d > r - 5 ? 0.14 * FX.unit(-n) : 0.025;
        if (d > r - 6) return FX.steel(n, (d - (r - 3)) / 3);
        return 0.22 + 0.45 * FX.unit(n) + 0.08 * FX.noise(x / 6, y / 6);
      }, {
        bg: outline ? pal.outlineBg : pal.plateBg,
        fg: outline ? pal.outlineFg : pal.plateFg,
        step: 1.5,
        rx: 48,
        ry: 48,
        seed: 101
      });
      FX.ring(ctx, 0, 0, r, outline ? pal.muted : pal.line, 1.1);
    }
  };

  /* Render transition between solid (fill = 1) and outline (fill = 0):
   *
   *   var plates = FX.buildObjectPlates(exampleObject, "dark");
   *   var fillSpring = FX.makeSpring(1, 0.42);
   *   FX.surface(ctx, exampleObject.w, exampleObject.h, plates, fillSpring.x);
   *
   * For reversible dust breakup (Borrowing.tsx pattern):
   *   push [x, y, side, rnd(), rnd() - 0.5] while running FX.screen(), then
   *   offset each square by collapse amount q in [0, 1].
   */
  window.ExampleBloodObject = exampleObject;
})();
