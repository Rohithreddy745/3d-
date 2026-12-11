import os, uuid, time
from pathlib import Path
import requests
from flask import Flask, render_template, request, jsonify, url_for
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
MESHY_API_KEY = os.getenv("MESHY_API_KEY", "").strip()
OPENAI_IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-2.6-flare")
OPENAI_TEXT_MODEL = os.getenv("OPENAI_TEXT_MODEL", "gpt-4.1-mini")
MESHY_BASE = "https://api.meshy.ai/openapi/v2"
GENERATED_DIR = Path(app.static_folder) / "generated"
GENERATED_DIR.mkdir(parents=True, exist_ok=True)

def openai_client():
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is missing. Add it to your .env file.")
    return OpenAI(api_key=OPENAI_API_KEY)

def improve_prompt(user_prompt):
    """Agent step: turn a short idea into a useful visual-production prompt."""
    client = openai_client()
    response = client.responses.create(
        model=OPENAI_TEXT_MODEL,
        instructions=(
            "You are a professional 3D art director. Rewrite the user's idea as one "
            "clear, production-ready prompt for a single 3D object. Specify shape, "
            "materials, colors, surface details, proportions, and visual style. "
            "Do not add a scene full of unrelated objects. Return only the prompt."
        ),
        input=user_prompt[:1500],
    )
    return response.output_text.strip()

def make_image(prompt):
    client = openai_client()
    result = client.images.generate(
        model=OPENAI_IMAGE_MODEL,
        prompt=(
            "Create a polished 3D product-render style image of this subject: "
            + prompt
            + ". Centered single subject, full object visible, studio lighting, "
              "clean neutral background, realistic materials, high detail."
        ),
        size="1024x1024",
    )
    b64 = result.data[0].b64_json
    if not b64:
        raise RuntimeError("The image API did not return image data.")
    import base64
    filename = f"{uuid.uuid4().hex}.png"
    path = GENERATED_DIR / filename
    path.write_bytes(base64.b64decode(b64))
    return url_for("static", filename=f"generated/{filename}")

def create_meshy_task(prompt):
    if not MESHY_API_KEY:
        raise RuntimeError("MESHY_API_KEY is missing. Add your Meshy API key to .env.")
    body = {
        "prompt": prompt[:800],
        "ai_model": "meshy-7.5",
        "should_texture": True,
        "texture_model": "meshy-7",
        "target_formats": ["glb"],
        "enable_pbr": True,
        "moderation": True
    }
    r = requests.post(
        f"{MESHY_BASE}/text-to-3d",
        headers={"Authorization": f"Bearer {MESHY_API_KEY}",
                 "Content-Type": "application/json"},
        json=body, timeout=60
    )
    if not r.ok:
        raise RuntimeError(f"Meshy create task failed ({r.status_code}): {r.text[:700]}")
    data = r.json()
    task_id = data.get("id") or data.get("result")
    if not task_id:
        raise RuntimeError(f"Meshy did not return a task ID: {data}")
    return task_id

@app.get("/")
def home():
    return render_template("index.html")

@app.post("/api/generate")
def generate():
    payload = request.get_json(silent=True) or {}
    prompt = (payload.get("prompt") or "").strip()
    if not prompt:
        return jsonify(error="Enter a description first."), 400
    if len(prompt) > 1500:
        return jsonify(error="Please keep your description under 1,500 characters."), 400
    try:
        enhanced = improve_prompt(prompt)
        image_url = make_image(enhanced)
        task_id = create_meshy_task(enhanced)
        return jsonify(
            enhanced_prompt=enhanced,
            image_url=image_url,
            task_id=task_id,
            message="Image created. Your 3D model is processing."
        )
    except Exception as e:
        return jsonify(error=str(e)), 500

@app.get("/api/status/<task_id>")
def mesh_status(task_id):
    if not MESHY_API_KEY:
        return jsonify(error="MESHY_API_KEY is missing."), 500
    r = requests.get(
        f"{MESHY_BASE}/tasks/{task_id}",
        headers={"Authorization": f"Bearer {MESHY_API_KEY}"},
        timeout=45
    )
    if not r.ok:
        return jsonify(error=f"Meshy status error ({r.status_code}): {r.text[:500]}"), 502
    task = r.json()
    output = task.get("output") or {}
    urls = output.get("model_urls") or {}
    return jsonify(
        status=task.get("status", "UNKNOWN"),
        progress=task.get("progress", 0),
        thumbnail_url=output.get("thumbnail_url"),
        glb_url=urls.get("glb"),
        error=task.get("task_error")
    )

@app.get("/health")
def health():
    return jsonify(ok=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
