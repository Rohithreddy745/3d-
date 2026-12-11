import os
import re
import requests
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

ENGINE_URL = "https://three.ws/api/3d/generate"
MAX_PROMPT_LENGTH = 1000
REQUEST_TIMEOUT = (10, 300)


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify(ok=True, service="Forma AI", engine="three.ws free 3D lane")


@app.post("/api/generate")
def generate_model():
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str):
        return jsonify(error="Prompt must be text."), 400

    prompt = prompt.strip()
    if not prompt:
        return jsonify(error="Please enter a description of the 3D model."), 400
    if len(prompt) > MAX_PROMPT_LENGTH:
        return jsonify(error=f"Prompt must be {MAX_PROMPT_LENGTH} characters or fewer."), 400

    try:
        response = requests.post(
            ENGINE_URL,
            json={"prompt": prompt},
            headers={"Accept": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
    except requests.Timeout:
        return jsonify(error="The 3D service took too long to respond. The generation may still be processing; wait a moment before trying again."), 504
    except requests.RequestException:
        app.logger.exception("Could not reach the 3D generation service")
        return jsonify(error="Could not connect to the 3D generation service. Please try again later."), 502

    if response.status_code == 429:
        return jsonify(error="The free 3D generation lane is busy. Please wait a little and try again."), 429
    if not response.ok:
        app.logger.warning("3D service returned HTTP %s: %s", response.status_code, response.text[:500])
        return jsonify(error="The 3D generation service is temporarily unavailable. Please try again."), 502

    try:
        result = response.json()
    except ValueError:
        return jsonify(error="The 3D service returned an unreadable response."), 502

    status = result.get("status")
    if status == "done" and result.get("glbUrl"):
        return jsonify(status="done", glbUrl=result["glbUrl"], viewerUrl=result.get("viewerUrl"))
    if status == "pending" and result.get("job"):
        return jsonify(status="pending", job=result["job"], retryAfter=result.get("retryAfter", 5))
    if status in ("error", "failed"):
        return jsonify(error=result.get("error", "The 3D model could not be generated. Try a simpler prompt.")), 502

    app.logger.warning("Unexpected 3D service response: %s", str(result)[:500])
    return jsonify(error="The 3D service returned an unexpected response. Please try again."), 502


@app.get("/api/generate/status")
def generation_status():
    job = request.args.get("job", "")
    title = request.args.get("title", "")
    if not job or len(job) > 4000 or not re.fullmatch(r"[A-Za-z0-9._~-]+", job):
        return jsonify(error="Invalid generation job ID."), 400

    try:
        response = requests.get(
            ENGINE_URL,
            params={"job": job, "title": title[:MAX_PROMPT_LENGTH]},
            headers={"Accept": "application/json"},
            timeout=(10, 60),
        )
    except requests.RequestException:
        return jsonify(error="Could not check generation status. Please try again."), 502

    if response.status_code == 429:
        return jsonify(status="pending", retryAfter=response.headers.get("Retry-After", "5"))
    if not response.ok:
        return jsonify(error="The 3D service could not check this generation."), 502
    try:
        result = response.json()
    except ValueError:
        return jsonify(error="The 3D service returned an unreadable status."), 502

    if result.get("status") == "done" and result.get("glbUrl"):
        return jsonify(status="done", glbUrl=result["glbUrl"], viewerUrl=result.get("viewerUrl"))
    if result.get("status") in ("error", "failed"):
        return jsonify(error=result.get("error", "The 3D model could not be generated."))
    return jsonify(status="pending", retryAfter=result.get("retryAfter", 5))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
