// Keep the existing canvas resolution. For small desktop framebuffers
// redistribute eight geometric samples across four shaded pixels. This
// integrates highlights, textures and thin trim as well as triangle edges.
export function edgePlan(width, height, profile, limits) {
  const stock = Math.min(limits.maxSamples, profile.isMobile ? 4 : 8);
  // Bound both composer buffers, the SMAA lookups and the transition
  // surface. Never round an unsupported two-sample target up to four.
  const canScale = !profile.lowMem && !profile.isMobile && stock === 8 &&
    limits.twoSamples && width > 0 && height > 0 &&
    2 * Math.max(width, height) <= limits.maxSize &&
    width * height <= 2_250_000;
  return canScale ? { scale: 2, samples: 2 } : { scale: 1, samples: stock };
}

export function edgeLimits(gl, capabilities) {
  if (!capabilities.isWebGL2) return { maxSamples: 0, maxSize: 0, twoSamples: false };
  const maxSamples = capabilities.maxSamples || 4;
  const supportsTwo = format => gl.getInternalformatParameter(
    gl.RENDERBUFFER, format, gl.SAMPLES
  )?.includes(2);
  return {
    maxSamples,
    maxSize: Math.min(capabilities.maxTextureSize, gl.getParameter(gl.MAX_RENDERBUFFER_SIZE)),
    twoSamples: maxSamples >= 8 && supportsTwo(gl.RGBA16F) && supportsTwo(gl.DEPTH_COMPONENT24),
  };
}

// Linear sampling halfway between four texel centers gives their area
// average. The source dimensions must be exactly twice the drawing buffer,
// including odd CSS widths and fractional device pixel ratios.
export const areaResolve = {
  uniforms: { tDiffuse: { value: null } },
  vertexShader: `varying vec2 coord;
    void main(){coord=uv;gl_Position=vec4(position.xy,0.,1.);}`,
  fragmentShader: `varying vec2 coord;
    uniform sampler2D tDiffuse;
    void main(){gl_FragColor=texture2D(tDiffuse,coord);}`
};

// The first target receives only full-screen color passes. Preserve the
// scene/depth target at the start of each frame, including after fades,
// when the number of swaps changes.
export function colorOnlyTarget(composer) {
  const color = composer.renderTarget1;
  color.depthBuffer = false;
  color.samples = 0;
  const render = composer.render.bind(composer);
  composer.render = delta => {
    try {
      render(delta);
    } finally {
      composer.readBuffer = composer.renderTarget2;
      composer.writeBuffer = composer.renderTarget1;
    }
  };
}

export function resizeEdges(composer, pass, plan, width, height) {
  const scene = composer.renderTarget2;
  if (scene.samples !== plan.samples) {
    scene.dispose();
    scene.samples = plan.samples;
  }
  pass.enabled = plan.scale === 2;
  composer.setSize(width * plan.scale, height * plan.scale);
}
