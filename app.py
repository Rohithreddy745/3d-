import json
import os

from flask import Flask, render_template, jsonify, request
from tencentcloud.common import credential
from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException
from tencentcloud.common.profile.client_profile import ClientProfile
from tencentcloud.common.profile.http_profile import HttpProfile
from tencentcloud.hunyuan.v20230901 import hunyuan_client, models

app = Flask(__name__)
MAX_PROMPT_LENGTH = 200


def generation_client():
    secret_id = os.getenv("TENCENTCLOUD_SECRET_ID", "").strip()
    secret_key = os.getenv("TENCENTCLOUD_SECRET_KEY", "").strip()
    if not secret_id or not secret_key:
        return None

    cred = credential.Credential(secret_id, secret_key)
    http_profile = HttpProfile()
    http_profile.endpoint = "hunyuan.intl.tencentcloudapi.com"
    client_profile = ClientProfile()
    client_profile.httpProfile = http_profile
    region = os.getenv("TENCENTCLOUD_REGION", "ap-singapore").strip() or "ap-singapore"
    return hunyuan_client.HunyuanClient(cred, region, client_profile)


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    configured = bool(
        os.getenv("TENCENTCLOUD_SECRET_ID", "").strip()
        and os.getenv("TENCENTCLOUD_SECRET_KEY", "").strip()
    )
    return jsonify(ok=True, service="Forma AI", provider="Tencent HY 3D", generation_configured=configured)


@app.post("/api/generate")
def generate_model():
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    if not isinstance(prompt, str):
        return jsonify(error="Prompt must be text."), 400
    prompt = prompt.strip()
    if len(prompt) < 1:
        return jsonify(error="Please enter a description of the 3D object."), 400
    if len(prompt) > MAX_PROMPT_LENGTH:
        return jsonify(error=f"Prompt must be {MAX_PROMPT_LENGTH} characters or fewer."), 400

    client = generation_client()
    if not client:
        return jsonify(error="Tencent HY is not connected yet. Add TENCENTCLOUD_SECRET_ID and TENCENTCLOUD_SECRET_KEY in your Render Environment settings."), 503

    try:
        req = models.SubmitHunyuanTo3DRapidJobRequest()
        req.from_json_string(json.dumps({
            "Prompt": prompt,
            "ResultFormat": "GLB",
            "EnablePBR": True,
            "ResultFormat": "GLB"
        }))
        result = client.SubmitHunyuanTo3DRapidJob(req)
        if not getattr(result, "JobId", None):
            return jsonify(error="Tencent HY did not return a generation job. Please try again."), 502
        return jsonify(status="pending", job=result.JobId, retryAfter=8)
    except TencentCloudSDKException as exc:
        app.logger.warning("Tencent HY submit failed: %s", exc)
        return jsonify(error=f"Tencent HY could not start generation: {exc.message}"), 502
    except Exception:
        app.logger.exception("Unexpected Tencent HY submit error")
        return jsonify(error="Could not start 3D generation. Please try again later."), 502


@app.get("/api/generate/status")
def generation_status():
    job = request.args.get("job", "").strip()
    if not job or len(job) > 128:
        return jsonify(error="Invalid generation job ID."), 400

    client = generation_client()
    if not client:
        return jsonify(error="Tencent HY credentials are missing from Render."), 503

    try:
        req = models.QueryHunyuanTo3DRapidJobRequest()
        req.from_json_string(json.dumps({"JobId": job}))
        result = client.QueryHunyuanTo3DRapidJob(req)
        task_status = (getattr(result, "Status", "") or "").upper()

        if task_status == "DONE":
            files = getattr(result, "ResultFile3Ds", None) or []
            for model_file in files:
                model_type = (getattr(model_file, "Type", "") or "").upper()
                model_url = getattr(model_file, "Url", "") or ""
                if model_url and (model_type == "GLB" or model_url.lower().split("?")[0].endswith(".glb")):
                    return jsonify(status="done", glbUrl=model_url)
            return jsonify(error="Tencent HY finished, but did not return a GLB file. Please try again."), 502

        if task_status == "FAIL":
            message = getattr(result, "ErrorMessage", "") or "The 3D model could not be generated."
            return jsonify(error=message), 502

        return jsonify(status="pending", retryAfter=8)
    except TencentCloudSDKException as exc:
        app.logger.warning("Tencent HY status check failed: %s", exc)
        return jsonify(error=f"Could not check the generation status: {exc.message}"), 502
    except Exception:
        app.logger.exception("Unexpected Tencent HY status error")
        return jsonify(error="Could not check generation status. Please try again."), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
