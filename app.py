import os

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
MAX_PROMPT_LENGTH = 200


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify(
        ok=True,
        service="Forma AI",
        provider="AWS integration pending",
        generation_configured=False,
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

    return jsonify(
        error=(
            "AWS storage is configured separately from 3D generation. "
            "The AWS-hosted 3D generation model has not been connected yet."
        )
    ), 503


@app.get("/api/generate/status")
def generation_status():
    return jsonify(
        error="The AWS-hosted 3D generation model has not been connected yet."
    ), 503


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=False,
    )
