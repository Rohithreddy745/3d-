import requests
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

FORGE_API = "https://three.ws/api/forge"
MAX_PROMPT_LENGTH = 1000


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify(ok=True, service="Forma AI", engine="three.ws free Forge draft lane")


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
            FORGE_API,
            json={"prompt": prompt, "tier": "draft", "path": "image", "aspect_ratio": "1:1"},
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            timeout=(10, 120),
        )
    except requests.Timeout:
        return jsonify(error="The 3D service took too long to respond. Wait a little before trying again."), 504
    except requests.RequestException:
        app.logger.exception("Could not reach the three.ws Forge service")
        return jsonify(error="Could not connect to the 3D generation service. Please try again later."), 502

    if response.status_code == 429:
        return jsonify(error="The free generation lane is busy or its quota has been reached. Please wait and try again later."), 429
    if not response.ok:
        app.logger.warning("three.ws Forge returned HTTP %s: %s", response.status_code, response.text[:500])
        return jsonify(error="The 3D generation service is temporarily unavailable. Please try again."), 502

    try:
        result = response.json()
    except ValueError:
        return jsonify(error="The 3D service returned an unreadable response."), 502

    if result.get("status") == "done" and result.get("glb_url"):
        return jsonify(status="done", glbUrl=result["glb_url"])
    if result.get("job_id"):
        return jsonify(status="pending", job=result["job_id"])
    message = result.get("message") or result.get("error") or "The 3D service did not return a generation job."
    return jsonify(error=message), 502


@app.get("/api/generate/status")
def generation_status():
    job = request.args.get("job", "").strip()
    if not job or len(job) > 300:
        return jsonify(error="Invalid generation job ID."), 400
    try:
        response = requests.get(
            FORGE_API,
            params={"job": job},
            headers={"Accept": "application/json"},
            timeout=(10, 45),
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

    if result.get("status") == "done" and result.get("glb_url"):
        return jsonify(status="done", glbUrl=result["glb_url"])
    if result.get("status") in ("failed", "error"):
        return jsonify(error=result.get("error") or "The 3D model could not be generated.")
    return jsonify(status="pending", retryAfter=result.get("retry_after", 5))


if __name__ == "__main__":
    import os
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
