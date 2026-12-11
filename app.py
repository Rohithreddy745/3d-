import os
import re

import requests
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
MAX_PROMPT_LENGTH = 200
JOB_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def gpu_service_config():
    base_url = os.getenv("AWS_3D_API_URL", "").strip().rstrip("/")
    token = os.getenv("AWS_3D_API_TOKEN", "").strip()
    if not base_url or not token:
        return None, None
    if not base_url.startswith("https://"):
        app.logger.error("AWS_3D_API_URL must use HTTPS.")
        return None, None
    return base_url, token


def gpu_headers(token):
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    base_url, token = gpu_service_config()
    return jsonify(
        ok=True,
        service="Forma AI",
        provider="AWS TRELLIS GPU",
        generation_configured=bool(base_url and token),
    )


@app.post("/api/generate")
def generate_model():
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str):
        return jsonify(error="Prompt must be text."), 400

    prompt = prompt.strip()
    if not prompt:
        return jsonify(error="Please enter a description of the 3D object."), 400
    if len(prompt) > MAX_PROMPT_LENGTH:
        return jsonify(error=f"Prompt must be {MAX_PROMPT_LENGTH} characters or fewer."), 400

    base_url, token = gpu_service_config()
    if not base_url or not token:
        return jsonify(
            error="AWS GPU is not connected yet. Configure AWS_3D_API_URL and AWS_3D_API_TOKEN in Render."
        ), 503

    try:
        response = requests.post(
            f"{base_url}/generate",
            json={"prompt": prompt},
            headers=gpu_headers(token),
            timeout=(10, 25),
        )
        try:
            result = response.json()
        except ValueError:
            result = {}

        if response.status_code not in (200, 202):
            message = result.get("detail") or result.get("error") or "AWS GPU could not start generation."
            return jsonify(error=str(message)), 502

        job_id = result.get("job_id")
        if not job_id or not isinstance(job_id, str):
            return jsonify(error="AWS GPU returned an invalid job ID."), 502

        return jsonify(
            status="pending",
            job=job_id,
            retryAfter=int(result.get("retry_after", 10)),
        )
    except requests.Timeout:
        return jsonify(error="AWS GPU did not respond in time. Please try again."), 504
    except requests.RequestException:
        app.logger.exception("AWS GPU submit request failed")
        return jsonify(error="Could not connect to the AWS GPU service. Please try again later."), 502


@app.get("/api/generate/status")
def generation_status():
    job_id = request.args.get("job", "").strip()
    if not JOB_ID_PATTERN.fullmatch(job_id):
        return jsonify(error="Invalid generation job ID."), 400

    base_url, token = gpu_service_config()
    if not base_url or not token:
        return jsonify(error="AWS GPU connection settings are missing from Render."), 503

    try:
        response = requests.get(
            f"{base_url}/status/{job_id}",
            headers=gpu_headers(token),
            timeout=(10, 20),
        )
        try:
            result = response.json()
        except ValueError:
            result = {}

        if response.status_code != 200:
            message = result.get("detail") or result.get("error") or "Could not check AWS GPU generation status."
            return jsonify(error=str(message)), 502

        task_status = result.get("status")
        if task_status == "done":
            glb_url = result.get("glb_url", "")
            if not isinstance(glb_url, str) or not glb_url.startswith("https://"):
                return jsonify(error="AWS GPU returned an invalid GLB download link."), 502
            return jsonify(status="done", glbUrl=glb_url)

        if task_status == "failed":
            return jsonify(error=result.get("error") or "The 3D model could not be generated."), 502

        return jsonify(status="pending", retryAfter=int(result.get("retry_after", 10)))
    except requests.Timeout:
        return jsonify(error="AWS GPU status check timed out. Please try again."), 504
    except requests.RequestException:
        app.logger.exception("AWS GPU status request failed")
        return jsonify(error="Could not check AWS GPU generation status."), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
