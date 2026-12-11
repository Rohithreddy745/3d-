import hmac
import os
import sys
import tempfile
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("SPCONV_ALGO", "native")

TRELLIS_ROOT = os.getenv("TRELLIS_ROOT", "/opt/TRELLIS")
if TRELLIS_ROOT not in sys.path:
    sys.path.insert(0, TRELLIS_ROOT)

import boto3
import torch
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from trellis.pipelines import TrellisTextTo3DPipeline
from trellis.utils import postprocessing_utils

app = FastAPI(title="Forma AI AWS GPU Service", version="1.0.0")
executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="trellis-generation")
jobs = {}
jobs_lock = threading.Lock()
pipeline = None


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=200)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def require_api_token(authorization: str = Header(default="")):
    expected = os.getenv("FORMA_GPU_API_TOKEN", "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="GPU API token is not configured.")
    supplied = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Unauthorized.")
    return True


@app.on_event("startup")
def load_model():
    global pipeline
    if not os.getenv("FORMA_GPU_API_TOKEN", "").strip():
        raise RuntimeError("Set FORMA_GPU_API_TOKEN before starting the service.")
    if not os.getenv("S3_BUCKET", "").strip():
        raise RuntimeError("Set S3_BUCKET before starting the service.")
    if not torch.cuda.is_available():
        raise RuntimeError("No NVIDIA CUDA GPU is available. Start this service on an AWS GPU instance.")
    model_id = os.getenv("TRELLIS_MODEL_ID", "microsoft/TRELLIS-text-large")
    pipeline = TrellisTextTo3DPipeline.from_pretrained(model_id)
    pipeline.cuda()


@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "Forma AI AWS GPU",
        "gpu_available": torch.cuda.is_available(),
        "model_loaded": pipeline is not None,
    }


def run_generation(job_id: str, prompt: str):
    try:
        with jobs_lock:
            jobs[job_id]["status"] = "running"
            jobs[job_id]["updated_at"] = utc_now()

        outputs = pipeline.run(prompt, seed=int.from_bytes(os.urandom(4), "big"))
        if not outputs.get("gaussian") or not outputs.get("mesh"):
            raise RuntimeError("TRELLIS did not return the geometry needed to create a GLB.")

        glb = postprocessing_utils.to_glb(
            outputs["gaussian"][0],
            outputs["mesh"][0],
            simplify=0.95,
            texture_size=1024,
        )

        with tempfile.NamedTemporaryFile(suffix=".glb", delete=False) as tmp:
            local_path = tmp.name

        try:
            glb.export(local_path)
            bucket = os.environ["S3_BUCKET"]
            region = os.getenv("AWS_REGION", "ap-south-1")
            object_key = f"generated/{job_id}.glb"
            s3 = boto3.client("s3", region_name=region)
            s3.upload_file(
                local_path,
                bucket,
                object_key,
                ExtraArgs={
                    "ContentType": "model/gltf-binary",
                    "CacheControl": "private, max-age=0, no-cache",
                },
            )
            with jobs_lock:
                jobs[job_id].update(
                    status="done",
                    bucket=bucket,
                    object_key=object_key,
                    updated_at=utc_now(),
                )
        finally:
            Path(local_path).unlink(missing_ok=True)
            del outputs
            del glb
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    except Exception as exc:
        with jobs_lock:
            jobs[job_id].update(
                status="failed",
                error="3D generation failed. Check the AWS GPU service logs.",
                updated_at=utc_now(),
            )
        print(f"Generation job {job_id} failed: {exc}", flush=True)


@app.post("/generate", status_code=202)
def generate(payload: GenerateRequest, _authorized=Depends(require_api_token)):
    prompt = payload.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Please enter a prompt.")

    job_id = uuid.uuid4().hex
    with jobs_lock:
        jobs[job_id] = {
            "status": "queued",
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }

    executor.submit(run_generation, job_id, prompt)
    return {"status": "pending", "job_id": job_id, "retry_after": 10}


@app.get("/status/{job_id}")
def generation_status(job_id: str, _authorized=Depends(require_api_token)):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Generation job was not found.")
        snapshot = dict(job)

    if snapshot["status"] == "done":
        s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION", "ap-south-1"))
        url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": snapshot["bucket"], "Key": snapshot["object_key"]},
            ExpiresIn=3600,
        )
        return {"status": "done", "glb_url": url}

    if snapshot["status"] == "failed":
        return {"status": "failed", "error": snapshot.get("error", "Generation failed.")}

    return {"status": snapshot["status"], "retry_after": 10}
