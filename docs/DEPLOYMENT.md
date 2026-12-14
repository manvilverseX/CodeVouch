# Putting CodeVouch online

| Part | Where | Why |
| :--- | :--- | :--- |
| Page | Vercel | Already connected to this repository |
| API, COBOL and Java sandboxes | Any host that runs a container | `deploy/Dockerfile` holds all three |

Use at least 1 processor and 1 GB of memory; 2 and 2 GB are better. With 0.1 processor and 512 MB (Render's free
size) a single re-check did not finish in almost 7 minutes.

## 1. The API on Google Cloud Run

You need a Google Cloud project with billing turned on. In [Cloud Shell](https://shell.cloud.google.com):

```bash
git clone https://github.com/manvilverseX/CodeVouch && cd CodeVouch
cp deploy/Dockerfile Dockerfile
gcloud run deploy codevouch-api --source . --region asia-south1 --allow-unauthenticated \
  --cpu 2 --memory 2Gi --timeout 3600 --max-instances 1 --no-cpu-throttling
```

- `--max-instances 1` is required: runs are kept in that one container. It also caps the cost.
- `--no-cpu-throttling` lets a run finish if the visitor's connection drops.
- Do not set `GEMINI_API_KEY`. The image ignores it.

The command prints the API address. Check that `<address>/api/health` shows `"gemini":"user_key"`.

## 2. The page on Vercel

In the Vercel project, open **Settings → Environment Variables**, set `NEXT_PUBLIC_API_URL` to the API address, and
redeploy. The address is built into the page, so it changes only after a redeploy.

The API accepts requests from `https://codevouch.vercel.app`. For another address, set `CORS_ORIGINS` on the API.

## What visitors should know

- They need their own Gemini key for a live run. Saved runs, edits, the benchmark and the ledger work without one.
- The key is kept in the browser tab and sent over HTTPS with each live run. The server uses it for that request
  only. It is not written to the database, the files or the log.
- Runs are public: any visitor can open and review any run.
- New runs are lost when the host restarts the container. Two real runs are added again at each start. To keep
  runs, set `APP_DATABASE_URL` to a PostgreSQL database.

## How visitors' code is contained

The Review screen lets a visitor edit the Java, and the server runs it. Without Docker's internal network, the
image uses these limits instead:

- The API, the COBOL sandbox and the Java sandbox run as three users. Only the API user can read the database.
- The sandboxes start with an empty environment.
- The Java runs under [`deploy/java.policy`](../deploy/java.policy): its own folder only, no network and no other
  programs. Compiling is stopped after 60 seconds and a run after 15. Jobs run one at a time.

## Redeploying the Public API

The public API is redeployed by hand. Redeploying it clears runs made on the public site.
