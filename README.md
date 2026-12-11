# Forma AI — Free 3D Generator

This version removes the OpenAI and Meshy API calls from the Flask backend.

## What it uses
- Flask serves the website.
- The browser loads `@three-ws/forge` and requests a draft 3D model from three.ws Forge.
- The resulting GLB is shown with Google's `<model-viewer>` and can be downloaded.

## Run locally
```bash
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## Deploy to Render
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app --bind 0.0.0.0:$PORT`
- No `OPENAI_API_KEY` or `MESHY_API_KEY` environment variables are required by this version.

## Free-use notes
The 3D generation service is external. Its free engines, account requirements, queue, rate limits and availability are controlled by three.ws. A free account may be required. This project cannot guarantee unlimited generation or uninterrupted availability. Choose the free/draft engine only; do not select paid tiers or connect paid provider keys.

## Important
The frontend imports `@three-ws/forge` from esm.sh and connects to three.ws. This requires an internet connection and the provider's service to be available. No API secret is stored in this repository.
