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
parser.add_argument("--repeat", type=int, default=1, help="Repeat the room sequence in the same session")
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
if args.repeat < 1:
    parser.error("--repeat must be positive")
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
# Record first-read validity independently of any investigation of that read.
# Coordinates use WebGL's bottom-left origin. Never substitute a retry for a failure.
DIAGNOSTICS = """
  function readFace(g, handle, size, index) {
    const face={index,axis:['+X','-X','+Y','-Y','+Z','-Z'][index],size};
    g.framebufferTexture2D(g.READ_FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_CUBE_MAP_POSITIVE_X+index,handle,0);
    face.status=g.checkFramebufferStatus(g.READ_FRAMEBUFFER);
    if(face.status!==g.FRAMEBUFFER_COMPLETE){
      face.error=g.getError();
      face.failure='Incomplete cube';
      return face;
    }
    const data=new Float32Array(size*size*4);
    data.fill(NaN); // Distinguish an unwritten destination from a cleared framebuffer.
    const rows=4;
    for(let y=0;y<size;y+=rows){
      const n=Math.min(rows,size-y);
      g.readPixels(0,y,size,n,g.RGBA,g.FLOAT,data.subarray(4*size*y,4*size*(y+n)));
    }
    face.error=g.getError();
    if(face.error){
      face.failure='Readback '+face.error;
      return face;
    }
    let empty=0, black=0, invalid=0, energy=0, lit=false;
    const samples=[];
    let x0=size,y0=size,x1=-1,y1=-1;
    for(let j=0;j<data.length;j+=4){
      const v=(data[j]+data[j+1]+data[j+2])/3;
      energy+=v;
      if(!data[j+3])empty++;
      if(v<.001)black++;
      if(!Number.isFinite(v)||!Number.isFinite(data[j+3]))invalid++;
      if(!lit)lit=data[j]>0||data[j+1]>0||data[j+2]>0||data[j+3]>0;
      if(!data[j+3]||!Number.isFinite(v)||!Number.isFinite(data[j+3])||v<.001){
        const x=j/4%size,y=Math.floor(j/4/size);
        x0=Math.min(x0,x); x1=Math.max(x1,x);
        y0=Math.min(y0,y); y1=Math.max(y1,y);
        if(samples.length<12)samples.push({x,y,rgba:Array.from(data.subarray(j,j+4),String)});
      }
    }
    Object.assign(face,{empty,black,invalid,lit,mean:Number.isFinite(energy)?energy/(size*size):null});
    if(!(energy>0)||!Number.isFinite(energy)||empty>0||invalid>0||black===size*size){
      face.failure='Unlit cube face '+index;
      face.bounds=x1<0?null:[x0,y0,x1,y1];
      face.samples=samples;
      // Same attachment and same rendering. Check the flagged texels independently.
      for(const s of samples){
        const texel=new Float32Array(4);
        g.readPixels(s.x,s.y,1,1,g.RGBA,g.FLOAT,texel);
        s.reread=Array.from(texel,String);
      }
      face.rereadError=g.getError();
    }
    return face;
  }
"""
SNAP = """async ({detail,baseline,motion},info)=>{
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
  Object.assign(info,{capture:a.canvas.toDataURL('image/jpeg',.96).split(',')[1],
              pixels:[a.canvas.width,a.canvas.height],camera:c.position.toArray(),
              fov:c.fov,stats:r.getProbeStats?.()??null});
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
      for(let i=0;i<6;i++)info.faces.push(readFace(g,h,size,i));
      const failure=info.faces.find(f=>f.failure);
      if(failure)throw Error(failure.failure);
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
  info.hold={peak,count};
  if(count) throw Error("Unstable camera hold, pixels over eight levels: "+count);
  info.steps=steps;
  info.after=r.getProbeStats?.()??null;
  if(!baseline && info.stats.captures!==info.after.captures)throw Error('Unexpected recapture during motion');
  return info;
}"""
EXERCISE = """async (_,info) => {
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
  const drawFB=g.getParameter(g.DRAW_FRAMEBUFFER_BINDING);
  const readFB=g.getParameter(g.READ_FRAMEBUFFER_BINDING);
  const state=()=>({
    mip:rd.getActiveMipmapLevel(), face:rd.getActiveCubeFace(), xr:rd.xr.enabled,
    shadows:rd.shadowMap.needsUpdate, visible:mirror.visible,
    mipmaps:face.material.uniforms.roomProbe.value.generateMipmaps,
    binderRestored:rd.setRenderTarget===bind, targetRestored:rd.getRenderTarget()===active,
    drawRestored:g.getParameter(g.DRAW_FRAMEBUFFER_BINDING)===drawFB,
    readRestored:g.getParameter(g.READ_FRAMEBUFFER_BINDING)===readFB,
    drawStatus:g.checkFramebufferStatus(g.DRAW_FRAMEBUFFER),
    readStatus:g.checkFramebufferStatus(g.READ_FRAMEBUFFER),
    viewport:Array.from(g.getParameter(g.VIEWPORT)), lost:g.isContextLost(), error:g.getError()
  });
  const interruption=info.interruption={before:state()};
  let injected=false;
  try {
    rd.render=function(...args) {
      if(rd.getRenderTarget()?.isWebGLCubeRenderTarget && rd.getActiveCubeFace()===2){
        interruption.during=state();
        throw Error('test interrupt');
      }
      return render.apply(this,args);
    };
    refresh();
  } catch(e) {
    if(e.message!=='test interrupt')throw e;
    injected=true;
  } finally {
    rd.render=render;
    interruption.after=state();
  }
  info.interrupted=injected;
  if(!injected || Object.values(interruption).some(s=>s.error||s.lost||
     s.drawStatus!==g.FRAMEBUFFER_COMPLETE||s.readStatus!==g.FRAMEBUFFER_COMPLETE) ||
     JSON.stringify(interruption.before)!==JSON.stringify(interruption.after))throw Error('Renderer state not restored');
  refresh();
  // Exercise the r170 transmission pass even in a release with no glass
  // models in this room. Use the existing ceiling for this test only.
  // All screenshots have already been written from the untouched scene.
  const original=wall.material;
  const transmission=new three.MeshPhysicalMaterial({transmission:.7,side:three.DoubleSide});
  const fb=g.createFramebuffer();
  const old=g.getParameter(g.READ_FRAMEBUFFER_BINDING);
  const blanks=info.blanks=[], faces=info.transmissionFaces=[];
  try {
    wall.material=transmission;
    refresh();
    const tex=face.material.uniforms.roomProbe.value;
    const handle=rd.properties.get(tex).__webglTexture;
    const size=tex.image[0].width;
    g.bindFramebuffer(g.READ_FRAMEBUFFER,fb);
    for(let i=0;i<6;i++){
      const f=readFace(g,handle,size,i);
      faces.push(f);
      if(!f.lit)blanks.push(i);
    }
    if(faces.some(f=>f.error||f.status!==g.FRAMEBUFFER_COMPLETE))throw Error('Transmission diagnostic unreadable');
  } finally {
    g.bindFramebuffer(g.READ_FRAMEBUFFER,old);
    g.deleteFramebuffer(fb);
    wall.material=original;
    transmission.dispose();
    refresh();
  }
  if(blanks.length)throw Error('Missing transmission faces '+blanks);
  const counts=info.counts=[r.getProbeStats()];
  for(const show of [false,true]){
    r.applyPriceVisibility(()=>show);
    await new Promise(resolve=>setTimeout(resolve,250));
    a.renderFrame();
    counts.push(r.getProbeStats());
  }
  if(counts[1].captures!==counts[0].captures+1||
     counts[2].captures+counts[2].restores!==counts[1].captures+counts[1].restores+1||
     counts[2].saved || counts[2].probeDirty || g.getError())throw Error('Filter capture or restore failed');
  return info;
}
"""


# Export partial measurements to Python before failing the gate.
def measured(page, operation, arg=None):
    return page.evaluate(
        "async arg=>{const info={};"
        + DIAGNOSTICS
        + "try{return await ("
        + operation
        + ")(arg,info)}"
        + "catch(e){info.failure=String(e);return info;}}",
        arg,
    )


def persist(result, root, phase):
    (root / "result.json").write_text(json.dumps(result, indent=2))
    failure = result[phase].get("failure")
    if failure:
        errors.append(f"{result['room']} {phase}: {failure}")
        (args.output / "summary.json").write_text(
            json.dumps({"results": results, "errors": errors}, indent=2)
        )
        raise RuntimeError(errors[-1])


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
    for turn, room in enumerate(ids * args.repeat):
        root = args.output / (f"{turn:03d}-{room}" if args.repeat > 1 else room)
        root.mkdir(exist_ok=True)
        count = page.evaluate(START, room)
        page.wait_for_timeout(600)
        result = {
            "room": room,
            "products": count,
            "browser": browser.version,
            "utc": datetime.now(UTC).isoformat(),
        }
        results.append(result)
        for detail, name in [(False, "entrance"), (True, "mirror")]:
            data = measured(
                page,
                SNAP,
                {"detail": detail, "baseline": args.baseline, "motion": args.motion},
            )
            if "capture" in data:
                (root / (name + ".jpg")).write_bytes(
                    base64.b64decode(data.pop("capture"))
                )
            for i, b64 in enumerate(data.pop("motion", [])):
                (root / f"frame-{i:02d}.png").write_bytes(base64.b64decode(b64))
            result[name] = data
            persist(result, root, name)
        if args.exercise and not args.baseline:
            result["exercise"] = measured(page, EXERCISE)
            persist(result, root, "exercise")
        print(room, count, data["stats"], data["hold"], flush=True)
    browser.close()
(args.output / "summary.json").write_text(
    json.dumps({"results": results, "errors": errors}, indent=2)
)
if errors:
    raise RuntimeError(errors)
