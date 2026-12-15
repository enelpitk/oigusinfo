# Deploy Railwayle (ettevalmistus, EI ole tehtud)

Struktuur: üks Railway projekt, kolm teenust: **Postgres**, **api** (Root Directory `/`, `Dockerfile`), **web** (Root Directory `web`).
Importer ei ole eraldi teenus: seda käivitatakse käsitsi (samm 4) või hiljem cron-teenusena samast api image'ist.

**Config-as-code:** repo juure `railway.json` (Dockerfile + `/health`) on mõeldud ainult api teenusele. Pane web teenuse
Settings -> Config-as-code path = `/web/railway.json`, et juure fail talle ei kehtiks.

## 1. GitHub
```powershell
git init
git add .
git commit -m "Esialgne versioon"
git branch -M main
git remote add origin https://github.com/<kasutaja>/oigusinfo.git
git push -u origin main
```
(`research/`, `data/` ja `.env` on `.gitignore`-is.)

## 2. Railway
1. New Project -> Deploy PostgreSQL.
2. New -> GitHub Repo -> see repo. Teenuse nimi `api`. Seaded: Root Directory = `/`, builder tuleb `railway.json`-ist.
   Variables: `DATABASE_URL` = `${{Postgres.DATABASE_URL}}`, `CORS_ORIGINS` = web teenuse avalik URL (hiljem).
   Settings -> Networking -> Generate Domain (api avalik URL).
3. New -> GitHub Repo (sama repo) -> teenus `web`. Root Directory = `web`. Variables: `API_URL` = `http://${{api.RAILWAY_PRIVATE_DOMAIN}}:${{api.PORT}}`
   (privaatvõrk; `PORT` pane api teenusele käsitsi, nt 8000) ja Generate Domain.
4. Skeem ja andmed (kohalikust masinast, Postgres'e avalik URL Railway Variables'ist `DATABASE_PUBLIC_URL`):
```powershell
$env:DATABASE_URL = "<DATABASE_PUBLIC_URL>"
python -m lawdb.cli apply-schema --extras
python -m lawdb.cli import-act --group-id 153569          # kehtiv; --history toob eelnevad
```
   `--extras` vajab laiendeid `btree_gist` ja `pg_trgm`; kui Railway Postgres neid ei luba, jäta `--extras` ära
   (kattuvate redaktsioonide kontroll toimub ka koodis).

## 3. Jälgi
- Autentimist EI ole: avalik URL on kõigile avatud. Isiklikuks kasutuseks lisa Railway'is või ette (nt Cloudflare Access / basic auth)
  enne, kui lingi jagad.
- Kehtivad redaktsioonid vahetuvad; kord nädalas `import-act --group-id ...` uuesti (olemasolevaid jätab vahele).
