import os
import uuid
import requests
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

THREE_WS_API = "https://three.ws/api/3d/generate"
MAX_PROMPT_LENGTH = 1000


def account_headers():
    key = os.getenv("THREE_WS_API_KEY", "").strip()
    if not key:
        return None
    return {"Authorization": f"Bearer {key}", "Accept": "application/json"}


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify(
        ok=True,
        service="Forma AI",
        generation_configured=bool(os.getenv("THREE_WS_API_KEY", "").strip())
    )


@app.post("/api/generate")
def generate_model():
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str):
        return jsonify(error="Prompt must be text."), 400
    prompt = prompt.strip()
    if len(prompt) < 3:
        return jsonify(error="Please enter a description of at least 3 characters."), 400
    if len(prompt) > MAX_PROMPT_LENGTH:
        return jsonify(error=f"Prompt must be {MAX_PROMPT_LENGTH} characters or fewer."), 400

    headers = account_headers()
    if not headers:
        return jsonify(error="Create a free three.ws account, make an API key, and add it to Render as THREE_WS_API_KEY. See the setup instructions below."), 503

    headers["Content-Type"] = "application/json"
    headers["Idempotency-Key"] = str(uuid.uuid4())
    try:
        response = requests.post(
            THREE_WS_API,
            json={"prompt": prompt, "format": "glb"},
            headers=headers,
            timeout=(10, 180),
        )
    except requests.Timeout:
        return jsonify(error="The 3D service took too long to accept the job. Please try again."), 504
    except requests.RequestException:
        app.logger.exception("Could not reach three.ws text-to-3D API")
        return jsonify(error="Could not connect to the 3D generation service. Please try again later."), 502

    if response.status_code == 401:
        return jsonify(error="Your three.ws API key was not accepted. Check it in Render Environment."), 401
    if response.status_code == 429:
        retry = response.headers.get("Retry-After", "60")
        return jsonify(error=f"The free daily/hourly generation allowance is busy or used up. Try again in about {retry} seconds."), 429
    if not response.ok:
        app.logger.warning("three.ws API returned HTTP %s: %s", response.status_code, response.text[:500])
        try:
            err = response.json()
            message = err.get("message") or err.get("error_description") or err.get("error")
        except ValueError:
            message = None
        return jsonify(error=message or "The 3D generation service is temporarily unavailable."), 502

    try:
        result = response.json()
    except ValueError:
        return jsonify(error="The 3D service returned an unreadable response."), 502

    if result.get("status") == "done" and result.get("glbUrl"):
        return jsonify(status="done", glbUrl=result["glbUrl"])
    if result.get("status") == "pending" and result.get("job"):
        return jsonify(status="pending", job=result["job"], retryAfter=result.get("retryAfter", 5))
    return jsonify(error=result.get("message") or result.get("error") or "The 3D service did not return a generation job."), 502


@app.get("/api/generate/status")
def generation_status():
    job = request.args.get("job", "").strip()
    if not job or len(job) > 4000:
        return jsonify(error="Invalid generation job ID."), 400
    try:
        response = requests.get(
            THREE_WS_API,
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

    if result.get("status") == "done" and result.get("glbUrl"):
        return jsonify(status="done", glbUrl=result["glbUrl"])
    if result.get("status") == "error":
        return jsonify(error=result.get("message") or result.get("error") or "The 3D model could not be generated.")
    return jsonify(status="pending", retryAfter=result.get("retryAfter", 5))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
