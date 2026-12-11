# Forma AI — AWS GPU service

This service replaces the Tencent HY API with Microsoft's TRELLIS text-to-3D model running on your own AWS GPU instance.

## Model and license

- Model: `microsoft/TRELLIS-text-large`
- The TRELLIS repository lists its models and most code under the MIT License.
- TRELLIS supports text prompts and can export a textured GLB.
- Microsoft recommends image-conditioned generation for better detail; its text-conditioned models can be less creative. This service uses text-to-3D because Forma AI's current UI accepts a text prompt.
- The upstream project states that an NVIDIA GPU with at least 16 GB VRAM is required. The planned L40S instance has enough VRAM on paper, but the service must be smoke-tested on the actual AWS instance before public use.

Read the upstream documentation and review the license of every dependency/model before commercial launch:
https://github.com/microsoft/TRELLIS

## Required AWS resources

- An EC2 Linux GPU instance with NVIDIA drivers and CUDA.
- The EC2 instance profile `FormaAIGpuS3Role`, with only the S3 permissions needed for the Forma AI bucket.
- The private S3 bucket `forma-ai-glb-storage-2026-unique`.
- A secure HTTPS address for this service. Do not send the Render API token over plain HTTP.
- The EC2 instance must be in the same AWS account as the bucket and role.

The AWS quota approval must also belong to the same AWS account as the EC2 instance. A quota request made in another account does not carry over.

## Install on the GPU instance

Use an AWS Linux GPU image with NVIDIA drivers, CUDA, and Conda available. Then:

1. Clone the Forma AI repository onto the instance.
2. Clone TRELLIS with submodules:
   `git clone --recurse-submodules https://github.com/microsoft/TRELLIS.git /opt/TRELLIS`
3. Follow the official TRELLIS setup instructions for the GPU/CUDA version on the instance. The upstream full setup command is:
   `. ./setup.sh --new-env --basic --xformers --flash-attn --diffoctreerast --spconv --mipgaussian --kaolin --nvdiffrast`
4. In the TRELLIS Conda environment, install the API dependencies:
   `pip install fastapi "uvicorn[standard]" boto3`
5. Set the environment variables below, then run the API from the Forma AI repository root:
   `uvicorn aws_gpu_service:app --host 127.0.0.1 --port 8000`

Environment variables on EC2:

- `FORMA_GPU_API_TOKEN`: a long random secret (at least 32 random bytes).
- `S3_BUCKET=forma-ai-glb-storage-2026-unique`
- `AWS_REGION=ap-south-1`
- `TRELLIS_ROOT=/opt/TRELLIS`
- `TRELLIS_MODEL_ID=microsoft/TRELLIS-text-large`

The EC2 service uses its attached IAM role for S3. Do not create or store AWS access keys on the instance.

## Connect Render

After the GPU service has a working HTTPS URL, set these two Render environment variables:

- `AWS_3D_API_URL`: the HTTPS base URL for the GPU service (no trailing slash).
- `AWS_3D_API_TOKEN`: the same random token configured on EC2.

Do not add Tencent credentials. Do not put the AWS API token in GitHub or in frontend JavaScript.

## API contract

- `POST /generate` with JSON `{"prompt":"..."}` and an Authorization Bearer token. Returns a job ID.
- `GET /status/{job_id}` with the same token. Returns pending, failed, or done with a temporary S3 download URL.
- `GET /health` reports service/GPU readiness without exposing secrets.

The S3 bucket must allow browser GET requests from the Forma AI website origin for the 3D preview to load the temporary download URL. Keep the bucket private; do not enable public access.

## Important deployment cautions

- This is an initial single-worker service. Its in-memory job list is cleared if the process restarts; do not restart the service during generation.
- Start with one GPU instance and one generation at a time.
- Stop the EC2 instance when you are not using the service. GPU instances can be expensive while running.
- Do not launch the instance until the correct account's GPU quota is approved and the IAM role has been reduced to least-privilege permissions.
