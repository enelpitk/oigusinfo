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
2. New -> GitHub Repo -> see repo. Teenuse nimi **`api`** (nimi peab ühtima viidetega `${{api...}}`).
   Settings: Root Directory = tühi (`/`), Config-as-code path = `/railway.json` (Dockerfile + `/health`).
   Variables: `DATABASE_URL` = `${{Postgres.DATABASE_URL}}`, `PORT` = `8000`.
   API kuulab `$PORT` (`python -m lawdb.serve`) hostil `::` dual-stack pesaga, st võtab vastu nii IPv6 (privaatvõrk) kui IPv4.
   Avalikku domeeni EI ole vaja.
3. New -> GitHub Repo (sama repo) -> teenus `web`. Root Directory = `web`. Variables: `API_URL` = `http://${{api.RAILWAY_PRIVATE_DOMAIN}}:8000` (privaatvõrk) ja Generate Domain (port = see, mida web kuulab).
4. Skeem ja andmed (kohalikust masinast, Postgres'e avalik URL Railway Variables'ist `DATABASE_PUBLIC_URL`):
```powershell
$env:DATABASE_URL = "<DATABASE_PUBLIC_URL>"
python -m lawdb.cli apply-schema --extras
python -m lawdb.cli import-act --group-id 153569          # kehtiv; --history toob eelnevad
python -m lawdb.cli import-acts --preset core             # 36 põhiseadust (kehtivad redaktsioonid)
```
   `--extras` vajab laiendeid `btree_gist` ja `pg_trgm`; kui Railway Postgres neid ei luba, jäta `--extras` ära
   (kattuvate redaktsioonide kontroll toimub ka koodis).

## 3. Jälgi
- **web parool on valikuline** (`web/proxy.ts`, HTTP basic auth). Kui web teenusel on muutuja `SITE_PASSWORD`, nõutakse parooli
  (kasutaja `SITE_USER`, vaikimisi `oigusinfo`). **Kui `SITE_PASSWORD` puudub, on sait kõigile avatud.** Pane see enne avaliku URL-i jagamist.
- **api on endiselt avalik.** Kui api'l on avalik domeen, saab seda otse lugeda. Kustuta api'lt avalik domeen (Settings -> Networking)
  ja jäta ainult privaatvõrk (`API_URL=http://${{api.RAILWAY_PRIVATE_DOMAIN}}:8000`); imporditakse Postgresi avaliku URL-i kaudu, mitte api kaudu.
- Kehtivad redaktsioonid vahetuvad; kord nädalas `import-act --group-id ...` uuesti (olemasolevaid jätab vahele).
