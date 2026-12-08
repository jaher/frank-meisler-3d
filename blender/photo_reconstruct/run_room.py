"""
Parallel Room Reconstruction Orchestrator.
Shards a room's photographed SKUs evenly across N persistent workers (default 4 workers x 5 threads = 20 cores),
so each worker loads Hunyuan3D-2mini-turbo + Hunyuan3D-Paint-v2-0-turbo once and runs at ~3.7x wall-clock throughput.
"""

import argparse
import os
import subprocess
import sys
import time

sys.path.insert(0, "/workspace")
from blender.photo_reconstruct.catalog_index import get_room_tasks

VENV_PY = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/ai3d_venv/bin/python"
WORKER_SCRIPT = "/workspace/blender/photo_reconstruct/worker.py"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("room", help="Gallery room slug (e.g. jerusalem)")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--threads", type=int, default=5)
    parser.add_argument("--shape-model", choices=["v2", "mini"], default="v2")
    parser.add_argument("--shape-steps", type=int, default=8)
    parser.add_argument("--octree-res", type=int, default=320)
    parser.add_argument("--paint-views", type=int, choices=[4, 6], default=4)
    parser.add_argument("--tex-size", type=int, default=1536)
    parser.add_argument("--skus", nargs="*", default=None)
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()

    tasks = get_room_tasks(args.room)
    if args.skus:
        wanted = set(args.skus)
        tasks = [t for t in tasks if t["fname"] in wanted or t["sku"] in wanted]

    runnable = []
    for t in tasks:
        if not t["ref_photo"] or t["is_wall"]:
            print(f"[run_room] Note: skipping {t['fname']} (ref={bool(t['ref_photo'])}, wall={t['is_wall']})")
            continue
        if args.skip_existing and os.path.exists(os.path.join(t["work_dir"], "DONE.json")) and os.path.exists(t["out_glb"]):
            try:
                import json as _json
                if _json.load(open(os.path.join(t["work_dir"], "DONE.json"))).get("pipeline") == "v3_sculpt":
                    continue
            except Exception:
                pass
        runnable.append(t["fname"])

    if not runnable:
        print(f"[run_room] All SKUs in '{args.room}' already reconstructed!")
        return

    n_workers = min(args.workers, len(runnable))
    threads = max(1, min(args.threads, 20 // n_workers))
    shards = [runnable[i::n_workers] for i in range(n_workers)]

    print(f"[run_room] Reconstructing room '{args.room}': {len(runnable)} SKUs across {n_workers} workers x {threads} threads", flush=True)
    t0 = time.time()
    procs = []
    for wi, shard in enumerate(shards):
        env = os.environ.copy()
        env["OMP_NUM_THREADS"] = str(threads)
        env["MKL_NUM_THREADS"] = str(threads)
        env["OPENBLAS_NUM_THREADS"] = str(threads)
        cmd = [
            VENV_PY, WORKER_SCRIPT,
            "--room", args.room,
            "--threads", str(threads),
            "--shape-model", args.shape_model,
            "--shape-steps", str(args.shape_steps),
            "--octree-res", str(args.octree_res),
            "--paint-views", str(args.paint_views),
            "--tex-size", str(args.tex_size),
            "--skus", *shard,
        ]
        if args.skip_existing:
            cmd.append("--skip-existing")
        print(f"  Worker {wi}: {shard}", flush=True)
        procs.append((wi, subprocess.Popen(cmd, env=env)))

    failed = []
    for wi, p in procs:
        rc = p.wait()
        if rc != 0:
            failed.append((wi, rc))

    dt = time.time() - t0
    print(f"[run_room] Room '{args.room}' finished in {dt/60:.1f} min ({dt:.0f}s). Failed workers: {failed}", flush=True)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
