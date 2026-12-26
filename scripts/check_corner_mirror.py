"""Measure the corner mirror at each entrance, in detail, and during a camera move.

Run the gallery from its static server and pass the root URL. Optionally supply
a local Three r170 directory, a subset of rooms, or --baseline for dec3794.
Output paths are local. The browser blocks remote product image requests.
"""

import base64
import json
import os
from argparse import ArgumentParser
from datetime import UTC, datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
parser.add_argument("--url", required=True)
parser.add_argument("--rooms", nargs="+")
parser.add_argument("--three", type=Path)
parser.add_argument("--firefox", action="store_true")
parser.add_argument("--baseline", action="store_true")
parser.add_argument(
    "--motion",
    action="store_true",
    help="Store a private 33-frame camera move in each selected room",
)
parser.add_argument(
    "--exercise",
    action="store_true",
    help="Test renderer interruption, transmission and price filtering after saving screenshots",
)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
errors = []
results = []
START = """async room=>{
  const a=galleryApp;
  if(a.activeRoomId!==room) a.loadRoom(room);
  await a.currentRoom.readyPromise;
  const missing=a.currentRoom.interactables.filter(e=>!e.sculpture.userData.glbLoaded).map(e=>e.product.sku);
  if(missing.length)throw Error('Missing '+missing);
  a.renderer.shadowMap.needsUpdate=true;
  a.renderFrame();
  return a.currentRoom.interactables.length;
}"""
SNAP = """async ({detail,baseline,motion})=>{
  const a=galleryApp,c=a.camera,r=a.currentRoom,rd=a.renderer,g=rd.getContext();
  const draw=()=>{
    a.renderFrame();
    const e=g.getError();
    if(e!==g.NO_ERROR)throw Error('WebGL '+e);
  };
  const pose=x=>{
    const p=c.position.clone().set(r.width/2-1.7+x,1.72,-r.depth/2+2.25);
    const t=p.clone().set(r.width/2-.262,2.53,-r.depth/2+.274);
    a.walkthrough.teleportTo(p,t);
    c.fov=a.targetFov=21;
    c.updateProjectionMatrix();
    c.updateMatrixWorld(true);
  };
  if(detail)pose(0);
  draw();
  const d=a.detailTransition;
  const deadline=performance.now()+60000;
  while(d && (d.active.size||d.waiting.size)){
    if(performance.now()>deadline)throw Error('Transition timeout');
    g.finish();draw();
  }
  draw();
  const info={capture:a.canvas.toDataURL('image/jpeg',.96).split(',')[1],
              pixels:[a.canvas.width,a.canvas.height],camera:c.position.toArray(),
              fov:c.fov,stats:r.getProbeStats?.()??null};
  if(!detail)return info;
  if(!baseline){
    const mirror=r.root.getObjectByName('corner-security-mirror');
    const face=mirror?.children.find(o=>o.material?.uniforms?.roomProbe);
    const tex=face?.material.uniforms.roomProbe.value;
    const h=tex&&rd.properties.get(tex).__webglTexture;
    if(!h||!tex.isCubeTexture||!info.stats?.captures||info.stats.probeDirty)throw Error('Missing active cube texture');
    // Attach each face only as a read framebuffer. A single undrawn
    // face produces a black wedge in the mirror, despite a valid cube.
    const saved=g.getParameter(g.READ_FRAMEBUFFER_BINDING);
    const fb=g.createFramebuffer();
    const size=tex.image[0].width;
    if(size!==512)throw Error("Unexpected corner probe resolution");
    info.size=size;
    info.faces=[];
    try{
      g.bindFramebuffer(g.READ_FRAMEBUFFER,fb);
      for(let i=0;i<6;i++){
        g.framebufferTexture2D(g.READ_FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_CUBE_MAP_POSITIVE_X+i,h,0);
        if(g.checkFramebufferStatus(g.READ_FRAMEBUFFER)!==g.FRAMEBUFFER_COMPLETE)throw Error('Incomplete cube');
        const data=new Float32Array(size*size*4);
        g.readPixels(0,0,size,size,g.RGBA,g.FLOAT,data);
        const e=g.getError();
        if(e!==g.NO_ERROR)throw Error('Readback '+e);
        let empty=0,black=0,energy=0;
        for(let j=0;j<data.length;j+=4){
          const v=(data[j]+data[j+1]+data[j+2])/3;
          energy+=v;
          if(!data[j+3])empty++;
          if(v<.001)black++;
        }
        if(!(energy>0)||!Number.isFinite(energy)||empty>0||black===size*size)throw Error('Unlit cube face '+i);
        info.faces.push({empty,black,mean:energy/(size*size)});
      }
    }finally{
      g.bindFramebuffer(g.READ_FRAMEBUFFER,saved);
      g.deleteFramebuffer(fb);
    }
  }
  const steps=motion?33:7;
  const crop=document.createElement('canvas');
  crop.width=480;crop.height=540;
  const ctx=crop.getContext('2d');
  info.motion=[];
  const held=[];
  for(let i=0;i<steps;i++){
    pose(.66*(i/(steps-1)-.5)); draw();
    if(motion||i===steps-1){
      ctx.drawImage(a.canvas, .5*a.canvas.width-240,.5*a.canvas.height-270,480,540,0,0,480,540);
      if(motion)info.motion.push(crop.toDataURL('image/png').split(',')[1]);
    }
  }
  for(let i=0;i<2;i++){
    draw();
    ctx.drawImage(a.canvas,.5*a.canvas.width-240,.5*a.canvas.height-270,480,540,0,0,480,540);
    held.push(ctx.getImageData(0,0,480,540).data);
  }
  let count=0,peak=0;
  for(let i=0;i<held[0].length;i+=4){
    const d=Math.max(...[0,1,2].map(j=>Math.abs(held[1][i+j]-held[0][i+j])));
    peak=Math.max(peak,d);
    if(d>8)count++;
  }
  if(count) throw Error("Unstable camera hold, pixels over eight levels: "+count);
  info.hold={peak,count};
  info.steps=steps;
  info.after=r.getProbeStats?.()??null;
  if(!baseline && info.stats.captures!==info.after.captures)throw Error('Unexpected recapture during motion');
  return info;
}"""
EXERCISE = """async () => {
  const three=await import('three');
  const a=galleryApp,r=a.currentRoom,rd=a.renderer,g=rd.getContext();
  const mirror=r.root.getObjectByName('corner-security-mirror');
  const wall=r.root.getObjectByName('boutique-jaffa-vault-ceiling');
  const face=mirror.children.find(o=>o.material?.uniforms?.roomProbe);
  const refresh=()=>{
    r.attachNeighborPortal('north',a.nextNeighborRoom);
    r.renderMirrors(rd,a.scene,a.camera);
  };
  // A failed cube update must not strand the renderer on the failed
  // face. Simulate failure before the third directional render.
  const render=rd.render,bind=rd.setRenderTarget,active=rd.getRenderTarget();
  const state=()=>[rd.getActiveMipmapLevel(),rd.getActiveCubeFace(),rd.xr.enabled,
    rd.shadowMap.needsUpdate,mirror.visible,face.material.uniforms.roomProbe.value.generateMipmaps];
  const saved=JSON.stringify(state());
  let injected=false;
  try {
    rd.render=function(...args) {
      if(rd.getRenderTarget()?.isWebGLCubeRenderTarget && rd.getActiveCubeFace()===2)throw Error('test interrupt');
      return render.apply(this,args);
    };
    refresh();
  } catch(e) {
    if(e.message!=='test interrupt')throw e;
    injected=true;
  } finally {
    rd.render=render;
  }
  if(!injected || saved!==JSON.stringify(state()) || rd.setRenderTarget!==bind || rd.getRenderTarget()!==active)throw Error('Renderer state not restored');
  refresh();
  // Exercise the r170 transmission pass even in a release with no glass
  // models in this room. Use the existing ceiling for this test only.
  // All screenshots have already been written from the untouched scene.
  const original=wall.material;
  const transmission=new three.MeshPhysicalMaterial({transmission:.7,side:three.DoubleSide});
  const fb=g.createFramebuffer();
  const old=g.getParameter(g.READ_FRAMEBUFFER_BINDING);
  let blanks=[];
  try {
    wall.material=transmission;
    refresh();
    const tex=face.material.uniforms.roomProbe.value;
    const handle=rd.properties.get(tex).__webglTexture;
    const size=tex.image[0].width;
    const data=new Float32Array(size*size*4);
    g.bindFramebuffer(g.READ_FRAMEBUFFER,fb);
    for(let i=0;i<6;i++) {
      g.framebufferTexture2D(g.READ_FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_CUBE_MAP_POSITIVE_X+i,handle,0);
      g.readPixels(0,0,size,size,g.RGBA,g.FLOAT,data);
      if(g.getError())throw Error('Transmission diagnostic unreadable');
      if(!data.some(x=>x>0))blanks.push(i);
    }
  } finally {
    g.bindFramebuffer(g.READ_FRAMEBUFFER,old);
    g.deleteFramebuffer(fb);
    wall.material=original;
    transmission.dispose();
    refresh();
  }
  if(blanks.length)throw Error('Missing transmission faces '+blanks);
  const counts=[r.getProbeStats()];
  for(const show of [false,true]){
    r.applyPriceVisibility(()=>show);
    await new Promise(resolve=>setTimeout(resolve,250));
    a.renderFrame();
    counts.push(r.getProbeStats());
  }
  if(counts[1].captures!==counts[0].captures+1||
     counts[2].captures+counts[2].restores!==counts[1].captures+counts[1].restores+1||
     counts[2].saved || counts[2].probeDirty || g.getError())throw Error('Filter capture or restore failed');
  return {interrupted:injected,blanks,counts};
}
"""
with sync_playwright() as p:
    if args.firefox:
        browser = p.firefox.launch(
            headless=not bool(os.getenv("DISPLAY")),
            firefox_user_prefs={"webgl.force-enabled": True},
        )
    else:
        flags = ["--ignore-gpu-blocklist", "--enable-gpu", "--disable-dev-shm-usage"]
        if os.getenv("VK_ICD_FILENAMES"):
            flags += [
                "--use-gl=angle",
                "--use-angle=vulkan",
                "--enable-features=Vulkan",
                "--disable-vulkan-surface",
            ]
        browser = p.chromium.launch(executable_path="/usr/bin/chromium", args=flags)
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.set_default_timeout(150000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console", lambda m: errors.append(m.text[:280]) if m.type == "error" else None
    )
    if args.three:
        page.route(
            "https://cdn.jsdelivr.net/npm/three@0.170.0/**",
            lambda r: r.fulfill(
                path=args.three / r.request.url.split("0.170.0/")[1].split("?")[0],
                headers={"access-control-allow-origin": "*"},
            ),
        )
    page.route("https://frank-meisler.com/**", lambda r: r.fulfill(status=204))
    page.goto(
        args.url.rstrip("/") + "/?room=" + (args.rooms or ["jerusalem"])[0],
        wait_until="domcontentloaded",
    )
    page.wait_for_function(
        "window.galleryApp?.isLoaded && galleryApp.scene.environment"
    )
    ids = args.rooms or page.evaluate("[...galleryApp.catalog.byRoom.keys()]")
    print(browser.version, ids, flush=True)
    for room in ids:
        root = args.output / room
        root.mkdir(exist_ok=True)
        count = page.evaluate(START, room)
        page.wait_for_timeout(600)
        result = {
            "room": room,
            "products": count,
            "browser": browser.version,
            "utc": datetime.now(UTC).isoformat(),
        }
        for detail, name in [(False, "entrance"), (True, "mirror")]:
            data = page.evaluate(
                SNAP,
                {"detail": detail, "baseline": args.baseline, "motion": args.motion},
            )
            (root / (name + ".jpg")).write_bytes(base64.b64decode(data.pop("capture")))
            for i, b64 in enumerate(data.pop("motion", [])):
                (root / f"frame-{i:02d}.png").write_bytes(base64.b64decode(b64))
            result[name] = data
        if args.exercise and not args.baseline:
            result["exercise"] = page.evaluate(EXERCISE)
        (root / "result.json").write_text(json.dumps(result, indent=2))
        results.append(result)
        print(room, count, data["stats"], data["hold"], flush=True)
    browser.close()
(args.output / "summary.json").write_text(
    json.dumps({"results": results, "errors": errors}, indent=2)
)
if errors:
    raise RuntimeError(errors)
