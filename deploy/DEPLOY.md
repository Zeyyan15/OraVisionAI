# Deploying OraVisionAI

Frontend on Vercel, backend on an InterServer VPS. Shared web hosting cannot run this backend; it needs a VPS.

## 1. The server (InterServer VPS)

- Order a **KVM** VPS with **Ubuntu 22.04 or 24.04**.
- Size: **2 slices (4 GB RAM)** or more. One screening uses about 1 GB, and a second worker process starts for each screening, so 2 GB is too tight.
- Heatmaps and screenings are slower on 1–2 CPU cores than on a laptop. Expect a minute or two per screening, and longer for Occlusion and Integrated gradients.

## 2. A web address for the API

The browser only talks to an HTTPS API from a Vercel page, so the server needs a domain name.

- Use a domain you own: add an **A record** such as `api` → the server's IP address.
- No domain? A free name from duckdns.org works the same way.

## 3. Prepare the server

```bash
ssh root@SERVER_IP
curl -fsSL https://get.docker.com | sh

# 2 GB of swap as a safety net
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

# Firewall: SSH and web only. Port 8000 stays closed.
ufw allow 22 && ufw allow 80 && ufw allow 443 && ufw --force enable

# The ViT-Large checkpoint is stored in GitHub LFS.
apt-get update && apt-get install -y git-lfs
git lfs install
```

## 4. Put the code on the server

```bash
git clone https://github.com/Zeyyan15/OraVisionAI.git
cd OraVisionAI
git checkout Feat/UI        # or the branch you deploy
git lfs pull                # fetch model.safetensors, not only its pointer
cd deploy
cp .env.example .env        # set API_DOMAIN
cp api.env.example api.env  # fill in the values from your local backend/.env
chmod 600 api.env
```

For the current AI/OTP deployment, make sure `api.env` contains:

- `SMTP_USERNAME`, `SMTP_PASSWORD`, and the Gmail SMTP settings for OTP email delivery. Use a Google App Password, not the normal Gmail password.
- `HUGGINGFACE_TOKEN` from an account authorized for the gated
  `Fertroll10/oral-lesions-multisource-classification` repository.
- `SCREENING_MODEL_FOLDER=ViT-Large/pooled`.
- `SCREENING_DECISION_THRESHOLD=0.85` and `SCREENING_MIN_MARGIN=0.15`.
- `SIGLIP_MODEL_REPO=google/siglip2-base-patch16-224`, plus its configurable
  acceptance threshold and margin.

`api.env` is deliberately not committed. The checkpoint is stored through Git
LFS and is fetched by `git lfs pull` on the host. Compose mounts that host
directory into the API container at runtime; it is intentionally excluded from
the Docker image to avoid exhausting disk space during image export.

If the repository is private, GitHub asks for a username and a personal access token instead of a password.

## 5. Start it

```bash
docker compose up -d --build
docker compose logs -f api   # Ctrl+C to leave
```

Apply database migrations after the new image is built:

```bash
docker compose exec api alembic upgrade head
docker compose restart api
docker compose logs -f api
```

The first build takes several minutes because TensorFlow and PyTorch are large.
Then check `https://YOUR_API_DOMAIN/health`. It should answer `{"status":"healthy"}`.

The existing tables remain intact; the latest migration adds the per-image
screening decision fields.

Make your admin account:

```bash
docker compose exec api python scripts/provision_admin.py --email YOUR_ADMIN_EMAIL
```

Register that email on the site first.

## 6. The frontend on Vercel

1. Import the GitHub repository.
2. **Root Directory:** `frontend`. The Vite settings are detected automatically.
3. **Environment variables** (Settings → Environment Variables):
   - `VITE_API_BASE_URL` = `https://YOUR_API_DOMAIN`
   - the six `VITE_FIREBASE_*` values from your local `frontend/.env`
4. Choose the branch to deploy under Settings → Git → Production Branch.
5. Deploy. Environment variables only apply to builds made after you set them.

`frontend/vercel.json` makes every page address (such as `/dentist/dashboard`) open the app when refreshed.

## 7. Connect them

- **Firebase:** Authentication → Settings → **Authorized domains** → add your Vercel domain. Without this, sign-in fails.
- **API:** put the Vercel address in `CORS_ORIGINS` and `FRONTEND_URL` in `deploy/api.env`, then `docker compose up -d`.
  Add every address people will use, such as your custom domain as well as `*.vercel.app`.

## 8. Check it

1. Open the Vercel address and register a patient. Sign-in should work.
2. Upload a photo. The first screening is slowest because the models load.
3. Open the report PDF.

## Updating later

```bash
cd OraVisionAI && git pull && git lfs pull && cd deploy && docker compose up -d --build
```

## Safety

- `deploy/api.env` holds secrets: keep it on the server only (it is ignored by git).
- Use SSH keys instead of the root password, and change the test passwords (`Password123!`).
- The API documentation pages are switched off in production.
- Run one API container only. Do not scale it to several.
- If the API stops with `Illegal instruction`, the server's CPU lacks features TensorFlow needs. Ask InterServer for a different node.
