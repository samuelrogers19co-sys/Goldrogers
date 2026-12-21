# Gold Rogers

Production-ready Django website for Gold Rogers, a Kakuma, Kenya business offering digital products and services alongside physical technology gadgets.

## Local setup — Windows

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py seed_content
python manage.py createsuperuser
python manage.py runserver
```

## Local setup — Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py seed_content
python manage.py createsuperuser
python manage.py runserver
```

Set `SECRET_KEY` and other environment values in `.env`. Development uses SQLite and console emails. Optional upload-size defaults are `CMS_MAX_IMAGE_MB=8` and `CMS_MAX_VIDEO_MB=25`; the Site Settings record can override them for media-library uploads. `ADMIN_URL` changes the admin path (default `admin`).

## Demo content

`python manage.py seed_demo` creates clearly marked DEMO categories, services and products. Remove only demo products with `python manage.py purge_demo`; review demo categories/services in the admin before launch.

Never run `seed_demo` as a production startup command.

`python manage.py seed_content` creates the CMS pages, sections, menus, theme presets, email templates, delivery areas and staff groups. It also calls `seed_demo`; review and replace demo products before launch. The command can be rerun to restore the starter content without removing unrelated records.

See the owner-friendly [Admin Guide](docs/ADMIN_GUIDE.md) for editing pages, media, products and themes.

## Replace the logo

Replace `static/img/logo.jpg` with the final full logo. Keep a square monogram crop for the mobile/rail brand; update the favicon reference automatically uses this file.

## Adding products

In Django admin, open **Products**, choose a category, add the name, slug, specification, price, old price, stock and image. Use **Product Images** for a gallery. Images are limited to 5 MB and converted to WebP on save.

Digital listings use the same **Products** admin form. Select a listing type, then fill its digital or external-link fields. New digital listings should remain inactive until the payment and download-release work in Phase 2 is complete. The migration adds the categories `software-apps`, `templates`, `dashboards`, `design-assets`, `themes-plugins`, `ebooks` and `ai-tools` without changing existing categories.

### Private digital file storage

Digital files use a separate private storage backend; they are not served from the public `/media/` path. Development defaults to the ignored `private-downloads/` directory. For Backblaze B2, set `DIGITAL_FILE_STORAGE=backblaze` and configure `B2_BUCKET_NAME`, `B2_ENDPOINT_URL`, `B2_REGION_NAME`, `B2_APPLICATION_KEY_ID` and `B2_APPLICATION_KEY` in `.env`. Use a private bucket and a bucket-scoped application key; never commit credentials. With the B2 backend selected, startup fails clearly if a required setting is missing.

There is no product-file size validator in the application. Django streams larger uploads to disk, while the hosting proxy, request timeout and storage provider may still impose limits. Check those limits before uploading very large files. The B2 backend creates private, time-limited URLs; public product templates do not expose the file URL. Phase 2 will add the verified-order download flow.

## Deployment

### 1. VPS with Nginx, Gunicorn and systemd

1. Install Python 3.12, PostgreSQL, Nginx and Certbot.
2. Create an application user and clone the project into `/var/www/goldrogers`.
3. Create `.env` with production `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL`, SMTP and `OWNER_EMAIL`.
4. Create a virtualenv and run `pip install -r requirements.txt`, `python manage.py migrate`, `python manage.py collectstatic --noinput`, `python manage.py createsuperuser`.
5. Create `/etc/systemd/system/goldrogers.service` with `WorkingDirectory=/var/www/goldrogers`, `ExecStart=/var/www/goldrogers/.venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3`, and `EnvironmentFile=/var/www/goldrogers/.env`.
6. Enable and start the service.
7. Configure Nginx:

```nginx
server {
    listen 80;
    server_name your-domain.example;
    location /static/ { alias /var/www/goldrogers/staticfiles/; expires 30d; }
    location /media/ { alias /var/www/goldrogers/media/; expires 7d; }
    location / { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host; proxy_set_header X-Forwarded-Proto $scheme; proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for; }
}
```

8. Run Certbot for HTTPS: `sudo certbot --nginx -d your-domain.example`.

### 2. cPanel Setup Python App

1. Create a Python 3.12 application and set its application directory and startup file `config/wsgi.py`.
2. Upload the project and add environment variables through the app interface.
3. Use cPanel Terminal to create a virtualenv and install requirements.
4. Run migrations and `collectstatic --noinput`.
5. Point the app domain to the application URL and configure passenger restart.
6. Add persistent media storage outside deploy-cleaned directories. Configure S3/django-storages when needed.

### 3. Render or Railway

1. Create a PostgreSQL service and a Web Service from the repository.
2. Set `PYTHON_VERSION=3.12`, `DJANGO_SETTINGS_MODULE=config.settings.prod`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL`, SMTP values and `OWNER_EMAIL`.
3. Set build command to `./build.sh` and start command to `gunicorn config.wsgi --bind 0.0.0.0:$PORT`.
4. Provision persistent disk storage at `/app/media` or configure S3/Cloudinary. Uploaded media is not durable on ephemeral containers.

## Media storage

Development stores uploaded files and generated image variants in `media/`. Back up both the database and this folder. A VPS must preserve the VPS disk and Nginx should serve `/media/` as shown above. PaaS containers need persistent volume mounts or django-storages S3-compatible configuration. cPanel needs persistent application disk storage. Static fonts are self-hosted under `static/fonts/`; deployment must run `collectstatic`.

## Pre-launch checklist

- Set `DEBUG=False` and use a unique `SECRET_KEY`.
- Set `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL` and SMTP environment values.
- Run `python manage.py check --deploy`.
- Test owner and customer emails.
- Change `ADMIN_URL` from `admin` to a private admin path.
- Add real products and categories; remove demo products/data.
- Replace `static/img/logo.jpg`.
- Test delivery checkout and WhatsApp confirmation on a real phone.
- Confirm Lipa na M-Pesa on delivery/pickup wording is visible.
- Test 320px mobile layout and keyboard sidebar navigation.
