// Regression tests in projected coordinates at a 90 degree vertical field
// of view. For the complete product meshes run audit_placement.cjs.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../js/main.js'), 'utf8');
const start = source.indexOf('const inspect = fov =>', source.indexOf('  getZoomFovForEntry(entry)'));
const end = source.indexOf('const current = Math.tan', start);
assert.ok(start > 0 && end > start);
const fit = new vm.Script(source.slice(start, end) + '\ninspect(90)');
const center = {leftX: -.3, rightX: .3, front: .72, back: .91, inner: -.3};

function inspect({right = .83, top = .6, bottom = -.73, side = center, main = center} = {}) {
  const context = {
    focusPan: 0, focusRise: 0,
    THREE: {MathUtils: {
      degToRad: d => Math.PI * d / 180,
      clamp: (v, lo, hi) => Math.max(lo, Math.min(hi, v)),
    }},
    eyes: [0, 1, 2], cards: [main, side, main], ends: [main],
    minX: -.6, maxX: .85, minY: -.75, maxY: .69, topLimit: .845,
    sweep: {left: -.6, right, top, bottom},
  };
  assert.equal(fit.runInNewContext(context), 90);
  return [context.focusPan, context.focusRise].map(x => Math.round(x * 1e5) / 1e5);
}

test('A080 raised hand clears the right edge on a phone', () => {
  assert.deepEqual(inspect({right: 1.012}), [-.047, 0]);
});
test('SP-COLUM clears the control strip while keeping the plaque below the frame', () => {
  const hidden = {...center, front: 1.04, back: 1.1};
  assert.deepEqual(inspect({top: .8973, main: hidden, side: hidden}), [0, -.0523]);
});
test('WA-001 lower bezel gets a margin on both side views', () => {
  assert.deepEqual(inspect({side: {...center, back: 1}}), [0, .018]);
});
test('keep the centered fit if the card cannot fit alongside the product', () => {
  assert.deepEqual(inspect({side: {...center, leftX: -1.1, rightX: 1.1}}), [0, 0]);
  assert.deepEqual(inspect({top: .92, side: {...center, back: .99}}), [0, 0]);
  assert.deepEqual(inspect(), [0, 0]);
});
