import * as THREE from 'three';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';

// Project both meshes through the same current camera. Two independent
// depth tests preserve opaque silhouettes and occlusion. Complete SMAA on
// each surface first. Changing edge classification mid-blend causes flicker.
export class DetailTransition {
  constructor(composer) {
    this.seen = new WeakMap();
    this.active = new Map();
    this.waiting = new Map();
    this.clip = new THREE.Frustum();
    this.proj = new THREE.Matrix4();
    this.sphere = new THREE.Sphere();
    this.target = null;
    this.mix = new ShaderPass({
      uniforms: {tDiffuse:{value:null}, prior:{value:null}, alpha:{value:1}},
      vertexShader: `varying vec2 coord;void main(){coord=uv;gl_Position=vec4(position.xy,0.,1.);}`,
      fragmentShader: `varying vec2 coord; uniform sampler2D tDiffuse,prior; uniform float alpha;
        void main(){gl_FragColor=mix(texture2D(prior,coord),texture2D(tDiffuse,coord),alpha);}`
    });
    this.mix.material.depthWrite=false;
    this.mix.material.depthTest=false;
    this.mix.enabled=false;
    composer.addPass(this.mix);
  }
  releaseActive() {
    for (const c of this.active.keys()) delete c.userData.detailBlendActive;
    this.active.clear();
  }
  reset(room) {
    this.room=room;
    this.releaseActive();
    this.waiting.clear();
    this.seen = new WeakMap();
    this.target?.dispose();
    this.target=null;
    this.mix.uniforms.prior.value=null;
  }
  prepare(app) {
    const room=app.reviewMode?.active ? null : app.currentRoom;
    if(this.room!==room) this.reset(room);
    if(!room || !app.isLoaded) return;
    const camera=app.camera;
    camera.updateMatrixWorld();
    this.clip.setFromProjectionMatrix(this.proj.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));
    for(const entry of room.interactables) {
      const c=entry.sculpture;
      if(!c) continue;
      const data=c.userData;
      const old=this.seen.get(c);
      const mesh=c.children[0];
      if(!mesh || entry.priceHidden || !c.visible || !data.glbLoaded) {
        this.seen.delete(c); if (this.active.delete(c)) delete data.detailBlendActive; this.waiting.delete(c);
        continue;
      }
      if(old?.mesh===mesh) continue;
      this.seen.set(c,{mesh,level:data.lodLevel,rot:data.revolveTarget});
      if (this.active.delete(c)) delete data.detailBlendActive;this.waiting.delete(c);
      // Reduced meshes remain in the room cache for its entire lifetime.
      // Demoted full-detail meshes can already be GPU-disposed.
      if(old?.level!==1 || data.lodLevel!==0) continue;
      this.sphere.center.copy(entry.focusTarget || c.getWorldPosition(this.sphere.center));
      this.sphere.radius=(data.actualSize?.length() || .6)*.61+.06;
      if (!this.clip.intersectsSphere(this.sphere) &&
          !room.reflectedInView?.(camera,this.clip,this.sphere)) continue;
      this.waiting.set(c,old);
    }
    const now=performance.now();
    if(!this.active.size && this.waiting.size) {
      [this.active,this.waiting]=[this.waiting,this.active];
      // Eviction must not discard the new mesh midway through the blend.
      // Waiting items still display only their cached low-detail mesh.
      for (const c of this.active.keys()) c.userData.detailBlendActive=true;
      this.start=now;this.phase=0;
    } else if (this.active.size) {
      this.phase=Math.min(this.phase+.067,(now-this.start)/320,1);
    }
  }
  draw(app) {
    this.prepare(app);
    const {composer,renderer}=app;
    const mirrors = () => this.room?.renderMirrors?.(renderer, app.scene, app.camera);
    if(!this.active.size && !this.waiting.size) {
      mirrors();
      return composer.render();
    }
    const swap=(batch,old)=>{
      for(const [c,item] of batch) {
        if(old) {
          item.next=c.children[0];
          if(item.rot && c.userData.revolveTarget) item.rot.rotation.copy(c.userData.revolveTarget.rotation);
        }
        c.remove(c.children[0]);
        c.add(old ? item.mesh : item.next);
      }
    };
    const read=composer.readBuffer;
    if(!this.target) this.target=new THREE.WebGLRenderTarget(read.width,read.height,{depthBuffer:false,type:read.texture.type});
    this.target.setSize(read.width,read.height);
    swap(this.waiting,true);
    try {
      const prior=renderer.getRenderTarget();
      swap(this.active,true);
      try {
        const [renderPass,output,smaa]=composer.passes;
        renderer.shadowMap.needsUpdate=true;
        mirrors();
        renderPass.render(renderer,composer.writeBuffer,read);
        output.render(renderer,composer.writeBuffer,read);
        smaa.renderToScreen=false;
        smaa.render(renderer,this.target,composer.writeBuffer);
      } finally {
        renderer.setRenderTarget(prior);
        swap(this.active,false);
      }
      renderer.shadowMap.needsUpdate=true;
      mirrors();
      this.mix.uniforms.prior.value=this.target.texture;
      this.mix.uniforms.alpha.value=THREE.MathUtils.smoothstep(this.phase,0,1);
      this.mix.enabled=true;
      composer.render();
    } finally {
      this.mix.enabled=false;
      swap(this.waiting,false);
    }
    if(this.phase>=1) this.releaseActive();
    app.requestRender();
  }
}
