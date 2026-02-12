# Signalement App (MVP demo)

Mini-plateforme Flask + SQLite pour:
- Depot de plainte avec code de suivi
- Suivi public (statut, date, nature uniquement)
- Espace admin protege (liste, detail, changement de statut)

## Important (demo)
Ne pas saisir de donnees sensibles. Cette version est destinee a une demonstration.

## Lancement local

1. Creer et activer un environnement virtuel.
2. Installer les dependances:
   - `pip install -r requirements.txt`
3. Copier `.env.example` vers `.env` puis renseigner:
   - `ADMIN_USER`
   - `ADMIN_PASS`
   - `SECRET_KEY`
4. Lancer:
   - `python app.py`
5. Ouvrir:
   - `http://127.0.0.1:5000`

## Securite demo implementee
- Validation serveur sur longueurs de champs
- Upload limite a 3 fichiers, 5MB/fichier
- Types autorises: pdf/jpg/png (extension + mimetype)
- Fichiers renommes en UUID
- Protection simple path traversal sur telechargement
- Session admin via variables d'environnement
- Headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`

## Deploiement
- Render: start command `gunicorn app:app`
- Koyeb: run command `gunicorn app:app`
