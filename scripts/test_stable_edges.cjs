const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '../js/stable-edges.js'), 'utf8');
const api = import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));

const desktop = {isMobile:false, lowMem:false};
const fast = {maxSamples:8, maxSize:8192, twoSamples:true};
const standard = {samples:8, scale:1};
const area = {samples:2, scale:2};

test('preserve raster coverage and shade four pixels per output pixel', async () => {
  const {edgePlan} = await api;
  assert.deepEqual(edgePlan(1440, 900, desktop, fast), area);
  assert.equal(area.samples * area.scale ** 2, standard.samples);
  assert.deepEqual(edgePlan(1500, 1500, desktop, fast), area);
  assert.deepEqual(edgePlan(1501, 1500, desktop, fast), standard);
  assert.deepEqual(edgePlan(4097, 420, desktop, fast), standard);
  assert.deepEqual(edgePlan(0, 900, desktop, fast), standard);
});

test('preserve the original target on memory or sample constrained hardware', async () => {
  const {edgePlan} = await api;
  const plan = (profile, limits) => edgePlan(1440, 900, profile, limits);
  assert.deepEqual(plan({...desktop, lowMem:true}, fast), standard);
  assert.deepEqual(plan({...desktop, isMobile:true}, fast), {scale:1, samples:4});
  assert.deepEqual(plan(desktop, {...fast, twoSamples:false}), standard);
  assert.deepEqual(plan(desktop, {...fast, maxSamples:4}), {scale:1, samples:4});
  assert.deepEqual(plan(desktop, {...fast, maxSamples:0}), {scale:1, samples:0});
});

test('check color and depth formats before selecting the smaller sample count', async () => {
  const {edgeLimits} = await api;
  const caps = {isWebGL2:true, maxSamples:8, maxTextureSize:16384};
  const gl = {
    RGBA16F:1, DEPTH_COMPONENT24:2, getParameter:()=>8192,
    getInternalformatParameter:(_, format) => new Int32Array(format===1 ? [8,4,2] : [8,4]),
  };
  assert.equal(edgeLimits(gl,caps).twoSamples, false);
  gl.getInternalformatParameter = () => new Int32Array([8,4,2]);
  assert.deepEqual(edgeLimits(gl,caps), fast);
  assert.equal(edgeLimits(null,{}).twoSamples, false);
});

test('resize physical pixels exactly and reallocate both sample buffers on mode switches', async () => {
  const {resizeEdges, colorOnlyTarget} = await api;
  const target = () => ({samples:8, releases:0, dispose(){this.releases++;}});
  const sizes = [], pass = {enabled:false};
  const composer = {
    renderTarget1:target(), renderTarget2:target(), render(){}, setSize:(w,h)=>sizes.push([w,h])
  };
  colorOnlyTarget(composer);
  resizeEdges(composer,pass,area,1441,901);
  assert.ok(pass.enabled);
  resizeEdges(composer,pass,area,1443,903);
  resizeEdges(composer,pass,standard,3840,2160);
  assert.equal(pass.enabled,false);
  assert.deepEqual(sizes,[[2882,1802],[2886,1806],[3840,2160]]);
  assert.equal(composer.renderTarget2.releases,2);
  assert.equal(composer.renderTarget2.samples,8);
  assert.equal(composer.renderTarget1.releases,0);
  assert.equal(composer.renderTarget1.samples,0);
  assert.equal(composer.renderTarget1.depthBuffer,false);
});

test('before each frame the scene goes to the depth target regardless of transition parity', async () => {
  const {colorOnlyTarget} = await api;
  const scene = {depthBuffer:true,samples:2};
  const color = {depthBuffer:true,samples:2};
  const composer = {
    renderTarget1:color, renderTarget2:scene, readBuffer:scene, writeBuffer:color,
    render(delta) {
      assert.equal(this.readBuffer,scene);
      assert.equal(this.writeBuffer,color);
      assert.equal(scene.samples,2);
      assert.equal(scene.depthBuffer,true);
      assert.equal(color.samples,0);
      assert.equal(color.depthBuffer,false);
      if(delta) [this.readBuffer,this.writeBuffer] = [color,scene];
      if(delta<0) throw Error('frame interrupted');
    }
  };
  colorOnlyTarget(composer);
  composer.render(1);
  composer.render(0);
  assert.throws(()=>composer.render(-1),/frame interrupted/);
  composer.render(0);
});

test('the two fixed-resolution mirror paths keep their own sample budget', () => {
  const main = fs.readFileSync(path.join(__dirname, '../js/main.js'), 'utf8');
  assert.equal(main.split('msaaSamples: Math.min(this.edgeLimits?.maxSamples || 4, 4)').length, 3);
  assert.equal(main.includes('msaaSamples: this._msaaSamples || 4'), false);
});

test('the resize event also resizes an idle previous surface without creating one', async () => {
  const {edgePlan, resizeEdges} = await api;
  const main = fs.readFileSync(path.join(__dirname, '../js/main.js'), 'utf8');
  const begin = main.indexOf("window.addEventListener('resize', () => {", main.indexOf('  bindEvents() {'));
  const body = main.slice(begin, main.indexOf("document.addEventListener('visibilitychange'", begin));
  const win = {addEventListener(name, cb) { assert.equal(name,'resize'); this.run = cb; }};
  const canvas = {};
  const calls = [];
  const app = {
    canvas, camera:{updateProjectionMatrix(){}}, edgeLimits:fast, areaPass:{},
    getEffectivePixelRatio(){ return 1.5; }, requestRender(){},
    renderer:{
      setPixelRatio(dpr){ this.dpr=dpr; },
      setSize(w,h){ canvas.width=Math.floor(w*this.dpr); canvas.height=Math.floor(h*this.dpr); },
    },
    composer:{
      renderTarget2:{samples:8,dispose(){}},
      setSize(width,height){ this.readBuffer={width,height}; },
    },
    detailTransition:{target:null},
  };
  new Function('window','edgePlan','resizeEdges','getMemoryProfile',body)
    .call(app,win,edgePlan,resizeEdges,()=>desktop);
  win.innerWidth=960;
  win.innerHeight=601;
  win.run();
  assert.equal(app.detailTransition.target,null);
  app.detailTransition.target={setSize(w,h){ calls.push([w,h]); }};
  for (const width of [961,1999,820]) {
    win.innerWidth=width;
    win.run();
  }
  assert.deepEqual(calls,[[2882,1802],[2998,901],[2460,1802]]);
});
