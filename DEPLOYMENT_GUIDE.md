### Deployment & CI/CD Guide (GCP)

This document describes a complete, end-to-end deployment and CI/CD workflow for the Django + Supabase backend. It targets a single Google Cloud Platform (GCP) Compute Engine VM (Ubuntu 22.04) running Nginx, Gunicorn, and Supervisor, with automated deployments via GitHub Actions.

---

### Table of contents

1. Deployment strategy overview  
2. Part 1 — GCP Virtual Machine setup  
3. Part 2 — Manual server configuration (first-time setup)  
4. Part 3 — Service configuration (Supervisor and Nginx)  
5. Part 4 — CI/CD automation with GitHub Actions  
6. Appendices: tips, commands and common troubleshooting

---

### 1 Deployment strategy overview

- Infrastructure: single GCP Compute Engine VM (Ubuntu 22.04).  
- Web server: Nginx handles public HTTP(S), serves static files, and reverses proxy to Gunicorn.  
- Application server: Gunicorn runs the Django WSGI app and binds to a Unix socket.  
- Process manager: Supervisor ensures Gunicorn runs continuously and restarts on failure/boot.  
- CI/CD: GitHub Actions triggers on pushes to main, SSHes to the VM, pulls changes, runs migrations, collects static files, and restarts Supervisor-managed services.

---

### 2 Part 1 — GCP Virtual Machine setup

#### 2.1 Create the VM instance

From the GCP Console:
- Compute Engine > VM instances > Create Instance.
- Recommended settings:
  - Name: django-prod-server (or your choice)
  - Region: pick nearest (e.g., us-central1)
  - Machine type: E2 series (e2-micro is free-tier eligible)
  - Boot disk: Ubuntu 22.04 LTS
  - Firewall: check "Allow HTTP traffic" and "Allow HTTPS traffic"
- Click Create.

#### 2.2 Reserve a static IP address

- Go to VPC network > External IP addresses.
- Locate the VM’s External Address (ephemeral) and click Promote to static.
- Name it (e.g., django-prod-ip) and Reserve.
- Save the static IP; you will use it for Nginx server_name and GitHub secrets.

---

### 3 Part 2 — Manual server configuration (first-time setup)

SSH into the VM (GCP console SSH or via ssh user@IP). Run commands on the VM.

#### 3.1 Install system dependencies

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install python3-pip python3-dev python3-venv libpq-dev nginx curl git supervisor -y
```

#### 3.2 Create project directory and set ownership

```bash
sudo mkdir -p /var/www/myproject
sudo chown $USER:$USER /var/www/myproject
```

Replace $USER if needed (run `whoami` to confirm username).

#### 3.3 Clone repository and set up Python environment

```bash
git clone <YOUR_REPOSITORY_URL> /var/www/myproject
cd /var/www/myproject

python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
pip install gunicorn

deactivate
```

#### 3.4 Create production .env file

Open and edit:

```bash
nano /var/www/myproject/.env
```

Example .env (replace values):

```env
SECRET_KEY="your-strong-production-django-secret-key"
DEBUG=False
ALLOWED_HOSTS="<YOUR_VM_STATIC_IP>"

SUPABASE_URL="https://<your-project-ref>.supabase.co"
SUPABASE_KEY="your-supabase-anon-key"
SUPABASE_SERVICE_KEY="your-supabase-service-role-key"
```

Ensure this file is kept secret and the contents are added to GitHub Actions secrets later.

#### 3.5 Run initial Django commands

```bash
cd /var/www/myproject
source venv/bin/activate

python manage.py migrate
python manage.py collectstatic --noinput

deactivate
```

At this point the app is prepared for service configuration.

---

### 4 Part 3 — Service configuration (Supervisor and Nginx)

#### 4.1 Supervisor — manage Gunicorn

Create Supervisor config:

```bash
sudo nano /etc/supervisor/conf.d/myproject.conf
```

Example config (replace user and project_name):

```
[program:myproject]
command=/var/www/myproject/venv/bin/gunicorn --workers 3 --bind unix:/var/run/myproject.sock project_name.wsgi:application
directory=/var/www/myproject
user=your_vm_username
autostart=true
autorestart=true
stderr_logfile=/var/log/myproject.err.log
stdout_logfile=/var/log/myproject.out.log
```

Notes:
- Replace `project_name.wsgi:application` with your Django project’s WSGI path.
- Ensure `user` exists and owns the project directory.

Reload Supervisor:

```bash
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl status myproject
```

#### 4.2 Nginx — reverse proxy and static file serving

Create Nginx site file:

```bash
sudo nano /etc/nginx/sites-available/myproject
```

Example configuration (replace <YOUR_VM_STATIC_IP>):

```
server {
    listen 80;
    server_name <YOUR_VM_STATIC_IP>;

    location /static/ {
        root /var/www/myproject;
    }

    location /media/ {
        root /var/www/myproject;
    }

    location / {
        include proxy_params;
        proxy_pass http://unix:/var/run/myproject.sock;
    }
}
```

Enable site and restart Nginx:

```bash
sudo ln -s /etc/nginx/sites-available/myproject /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx
```

Check Nginx and Supervisor logs if the app does not respond.

---

### 5 Part 4 — CI/CD automation with GitHub Actions

This section automates deployments from the `main` branch to the GCP VM via SSH.

#### 5.1 Generate SSH key pair (local machine)

On your local machine (not the VM):

```bash
ssh-keygen -t rsa -b 4096 -C "github-actions-gcp" -f gcp-key -N ""
```

This generates:
- `gcp-key` (private) — keep secret
- `gcp-key.pub` (public) — add to VM SSH keys

#### 5.2 Add the public key to the VM

- View public key: `cat gcp-key.pub`
- In GCP Console, VM instance > Edit > SSH Keys > Add item.
- Paste the public key. Note the username that appears (e.g., `github-actions-gcp`).
- Save.

#### 5.3 Add GitHub repository secrets

In your GitHub repo: Settings > Secrets and variables > Actions > New repository secret. Add:

- GCP_HOST — VM static IP (e.g., 34.123.45.67)  
- GCP_USER — username you saw when adding the public key (e.g., github-actions-gcp)  
- GCP_SSH_PRIVATE_KEY — contents of `gcp-key` (private key)  
- ENV_FILE_PRODUCTION — entire contents of the `/var/www/myproject/.env` file (so the workflow can re-create it on deploy)

#### 5.4 Create GitHub Actions workflow

Add `.github/workflows/deploy.yml` to your project with the following contents:

```yaml
name: Deploy Django to GCP VM

on:
  push:
    branches:
      - main

jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: Production

    steps:
    - name: Checkout code
      uses: actions/checkout@v4

    - name: Deploy to Server via SSH
      uses: appleboy/ssh-action@v1.0.3
      with:
        host: ${{ secrets.GCP_HOST }}
        username: ${{ secrets.GCP_USER }}
        key: ${{ secrets.GCP_SSH_PRIVATE_KEY }}
        script: |
          cd /var/www/myproject
          echo ">>> 1. Pulling latest code..."
          git pull origin main

          echo ">>> 2. Activating venv and installing dependencies..."
          source venv/bin/activate
          pip install -r requirements.txt

          echo ">>> 3. Creating production .env file..."
          echo "${{ secrets.ENV_FILE_PRODUCTION }}" > .env

          echo ">>> 4. Running migrations..."
          python manage.py migrate

          echo ">>> 5. Collecting static files..."
          python manage.py collectstatic --noinput

          echo ">>> 6. Restarting Gunicorn via Supervisor..."
          sudo supervisorctl restart myproject

          echo "✅ Deployment Complete!"
```

Notes:
- The workflow uses an SSH action to run scripting on the server. The server must trust the public key you added.
- Ensure your repo’s remote main branch is accessible on the VM (the VM needs git access to the repo if private, or use other pull strategies).
- Alternatively, use rsync/ SCP from the workflow to push code instead of `git pull`, depending on your security posture.

---

### 6 Appendices — commands, tips, and troubleshooting

#### Useful commands (VM)

- Check Supervisor status:
  ```bash
  sudo supervisorctl status myproject
  ```
- Restart Supervisor-managed service:
  ```bash
  sudo supervisorctl restart myproject
  ```
- View logs:
  ```bash
  sudo tail -f /var/log/myproject.out.log
  sudo tail -f /var/log/myproject.err.log
  sudo tail -f /var/log/nginx/error.log
  ```
- Test Nginx config:
  ```bash
  sudo nginx -t
  ```
- Recreate venv on VM (if needed):
  ```bash
  cd /var/www/myproject
  python3 -m venv venv
  source venv/bin/activate
  pip install -r requirements.txt
  ```

#### Common troubleshooting

- 502 Bad Gateway from Nginx: usually Gunicorn not running or socket path mismatch. Check Supervisor and socket path.  
- Permission denied writing socket: ensure the Supervisor run user has permission to create /var/run/myproject.sock (use a directory with correct ownership).  
- Static files 404s: verify `collectstatic` ran and files exist under `/var/www/myproject/static/`. Ensure Nginx location /static/ root matches layout.  
- GitHub Actions fail to SSH: check private key content in secret, ensure public key present in VM SSH keys, and confirm the GCP firewall allows SSH and the VM external IP is correct.

#### Security and operational notes

- Use a secure, randomly generated SECRET_KEY in production. Do not commit secrets.  
- Limit SSH access via firewall and IAM; consider using IAP for secure access.  
- Consider using an HTTPS certificate (Let's Encrypt) in production; automate cert renewal with certbot.  
- For scaling or production resilience, consider managed services, multiple VMs behind a load balancer, Cloud SQL, or Kubernetes.
