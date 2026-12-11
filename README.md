# Forma AI — AI Agent 3D Image Generator

A Flask web app that creates BOTH:
1. A 3D-style rendered PNG using OpenAI's Images API.
2. An actual textured 3D asset (GLB) using Meshy's Text-to-3D API.

The AI-agent step improves the user's prompt using OpenAI Responses API before sending it to the image and 3D generators.

## Requirements
- Python 3.10+
- OpenAI API key with image generation access and billing enabled.
- Meshy API key / plan with API access and enough credits.
- Internet access.

## Install

### Windows
1. Extract this ZIP.
2. Open Command Prompt inside the extracted `ai_3d_agent_project` folder.
3. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

4. Copy `.env.example` to `.env`.
5. Open `.env` and add your own keys:

```env
OPENAI_API_KEY=your_real_openai_key
MESHY_API_KEY=your_real_meshy_key
OPENAI_IMAGE_MODEL=gpt-image-2.6-flare
OPENAI_TEXT_MODEL=gpt-4.1-mini
PORT=5000
```

6. Start the website:

```bash
python app.py
```

7. Open http://127.0.0.1:5000 in your browser.

### macOS / Linux
Use `python3 -m venv .venv`, activate with `source .venv/bin/activate`, then install requirements and run `python app.py`.

## How it works
1. User enters a prompt in the web page.
2. OpenAI Responses API improves the prompt (AI agent / art director).
3. OpenAI Images API creates a PNG preview.
4. Meshy v2 Text-to-3D API starts a textured 3D generation task.
5. The browser polls the backend for task status.
6. The generated GLB is shown in an interactive 3D viewer and can be downloaded.

## API key safety
- Keep keys in `.env` on the server only.
- Never paste keys into HTML/JavaScript or upload `.env` to GitHub.
- `.env` is intentionally not included with real credentials.
- If you deploy publicly, add user authentication, request limits, quotas, and HTTPS before allowing others to use it.

## Costs and timing
Both providers may charge for requests/credits. Image generation and 3D generation are separate paid operations. Meshy generation is asynchronous and may take several minutes. Review provider pricing and credit balances before generating. Generated Meshy asset URLs are signed URLs and should be downloaded while valid; Meshy tasks/assets have retention limits.

## Useful official docs
- OpenAI image generation: https://developers.openai.com/api/docs/guides/image-generation
- OpenAI Images API: https://developers.openai.com/api/reference/resources/images/methods/generate
- Meshy Text-to-3D API v2: https://docs.meshy.ai/en/api/v2/text-to-3d
- Meshy quickstart: https://docs.meshy.ai/en/api/quick-start

## Troubleshooting
- `OPENAI_API_KEY is missing`: check `.env` is in the same folder as `app.py`.
- OpenAI authentication / quota errors: verify key, organization access, billing and model access.
- Meshy 401: verify the Meshy API key.
- Meshy 402: check plan and remaining credits.
- Meshy 429: wait and retry; you may have hit a rate/task limit.
- Image created but 3D generation failed: image and 3D are separate services; check Meshy API status and credits.


## Deploy online with Render
1. Extract this project ZIP.
2. Create a GitHub repository and upload the project files (do not upload `.env`).
3. Sign in to https://render.com and choose **New > Web Service**.
4. Connect the GitHub repository.
5. Set:
   - Runtime: Python
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app --bind 0.0.0.0:$PORT`
6. In Render's Environment settings, add `OPENAI_API_KEY`, `MESHY_API_KEY`, `OPENAI_IMAGE_MODEL=gpt-image-2.6-flare`, and `OPENAI_TEXT_MODEL=gpt-4.1-mini`.
7. Deploy. Render will provide an `https://....onrender.com` address.

For a continuously available production website, choose a paid Render web-service instance. Free instances sleep after 15 minutes of inactivity and have ephemeral storage; generated PNG files stored on the local filesystem can be lost after restart/redeploy. For durable user galleries, use object storage (for example, S3-compatible storage) and a database. Set request limits/authentication before sharing publicly.
