// Exercise the production tier selection in a fresh context per device.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const shader = fs.readFileSync(path.join(__dirname, '../js/pom-shader.js'), 'utf8');
function setup({renderer = 'GPU', userAgent = '', innerWidth = 1440, search = ''}) {
  const env = { URLSearchParams, navigator: {userAgent}, window: {innerWidth, location: {search}} };
  vm.runInNewContext(shader.replace(/^import .*;$/m, '').replace(/^export /gm, ''), env);
  const gl = {
    getExtension: () => ({UNMASKED_RENDERER_WEBGL: 0x9246}),
    getParameter: () => renderer,
  };
  env.initPomSystem({getContext: () => gl});
  return env;
}

for (const [device, settings, expected] of [
  ['desktop', {}, 64],
  ['mobile', {userAgent: 'Android'}, 32],
  ['narrow screen', {innerWidth: 390}, 32],
  ['software', {renderer: 'ANGLE SwiftShader'}, 32],
  ['explicit high', {renderer: 'llvmpipe', search: '?pom=high'}, 64],
  ['explicit medium', {search: '?pom=32'}, 32],
  ['explicit low', {search: '?pom=low'}, 16],
  ['explicit off', {search: '?pom=0'}, 0],
]) {
  test('stable parallax budget on ' + device, () => {
    const env = setup(settings);
    assert.equal(env.getPomStatus().maxSteps, expected);
    // Reproduces both automatic tier drops on the old shader with slow frames.
    for (let frame = 0; frame < 160; frame++) {
      env.updatePomPerfWatchdog?.(0.05);
      assert.equal(env.getPomStatus().maxSteps, expected);
    }
    for (const [mode, steps] of [['low',16], ['off',0], ['medium',32], ['64',64]]) {
      assert.equal(env.setPomMode(mode).maxSteps, steps);
    }
  });
}
