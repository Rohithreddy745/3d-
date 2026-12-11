# Forma AI — Free 3D Studio

Forma AI provides a browser-based workspace for preparing prompts, opening a free hosted 3D generation demo, and previewing/downloading generated GLB models.

## What it uses
- Flask serves the website.
- A hosted Hunyuan3D community demo is opened for AI generation: https://huggingface.co/spaces/Ktwoailabs/hunyuan3d-2.1-demo
- The user downloads a GLB from the hosted demo and uploads it to Forma AI.
- Google's `<model-viewer>` previews the GLB locally in the browser.
- Forma AI does not call three.ws, OpenAI, or Meshy.

## Run locally
```bash
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## Deploy to Render
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app --bind 0.0.0.0:$PORT`
- No API keys are required.

## Free-use notes
The hosted community demo is operated independently and may require sign-in, have queues, usage limits, or be temporarily unavailable. Free access is not guaranteed. Generation occurs on the provider's site; Forma AI only previews the model file the user downloads and uploads. Do not upload confidential content.

## Model file
Use a GLB file (`.glb`) for the most reliable preview because geometry and textures are packaged together.
