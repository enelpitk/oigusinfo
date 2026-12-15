# Eesti õigusinfo rakendus (xLaw-laadne, isiklik kasutus)

Seaduste lugemine, otsing ja ristviited; hiljem kohtulahendid.

## Tehnoloogia
- Backend: Python 3.11+ + FastAPI
- Andmebaas: PostgreSQL (pgvector lisandub hiljem)
- Frontend: Next.js + Tailwind (alles hilisemas etapis)
- Majutus: Railway; kood GitHubis
- Arenduskeskkond: Windows 11, PowerShell. Käsud anna PowerShellis. Failid loe/kirjuta alati UTF-8-ga.

## Reeglid
- Seadused tulevad Riigi Teatajast, XML kujul. Ametlikud allikad:
  - REST API: `https://www.riigiteataja.ee/public-api/api/v1` (akt XML: `/akt/{globaalID}/xml`,
    redaktsioonide loend: `/akt/{terviktekstiGrupiID}/redaktsioonid`, metaandmed: `/akt/{globaalID}`)
  - Aastaarhiivid `https://www.riigiteataja.ee/avaandmed/ERT/xml.<aasta>.zip` (väga suured, 2026: ~44 GB). Ei kasuta.
  - Enne API kasutamist kontrolli ise, et lõpp-punktid kehtivad. Ära arva.
- Päringuid tee aeglaselt (>= 2-3 s vahe, ühe lõimega), vahemällu kettale (`data/raw/`), tuvasta oma User-Agent
  üldnimega, mitte isikuandmetega. Ära lae sama faili uuesti alla.
- Kohtulahendeid Riigi Teatajast massiliselt EI kraabita (kohtuteabe avaandmetena töötlemine on piiratud).
  Lahendid lisatakse hiljem käsitsi.
- Eesti keele otsinguks lemmatiseerimine (EstNLTK / Vabamorf, kontrolli versioonid Windowsis ja Railway Linuxis).
  Postgresil Eesti keele sõnastikku pole: hoia lemmad eraldi veerus ja indekseeri `simple` konfiguratsiooniga.
  Päring lemmatiseeritakse samamoodi nagu tekst.
- Kehtivus on redaktsioonide kaupa. Iga redaktsiooni tekst säilitatakse eraldi ja on päritav kuupäeva järgi
  ("mis oli kehtiv 2024-03-01"). Ära kunagi kirjuta olemasolevat redaktsiooni üle.
- Aja- ja kuupäevad: RT API JSON annab UTC aegu (`2026-12-13T22:00:00Z` = 14.12.2026 Eesti aja järgi).
  Teisenda alati Europe/Tallinn ja salvesta `date`. XML-i `kehtivuseLopp` on kaasa arvatud (inclusive) ja
  võib sisaldada ajavööndi sufiksit (`2026-12-31+02:00`), eemalda see.
- Ristviidete tuvastus: XML-i `<viide>` elemente on vähe; suurem osa ristviiteid on tavatekstis
  ("§ 42 lõike 3 punktis 14"). Parsi regexiga ja salvesta viide sihtmärgi võtme (akt + sätte võti), mitte
  redaktsiooni ID-ga; redaktsioon lahendatakse lugemisel kuupäeva järgi.

## Etapid
1. (tehtud) Uuring ja plaan: `docs/riigi-teataja-xml.md`.
2. (tehtud) Importer + lemmatiseerimine + testid, vt allpool. Skeem: `lawdb/sql/schema.sql` (+ valikuline `lawdb/sql/extras.sql`).
3. (tehtud) FastAPI: `lawdb/api.py` (lugemine, otsing, ristviited).
4. (frontend tehtud, deploy ettevalmistatud, EI ole tehtud) `web/` Next.js 16 + Tailwind; `Dockerfile`, `railway.json`, `docs/deploy.md`.
5. Kohtulahendid (käsitsi lisamine).

## Konventsioonid
- Kood ja identifikaatorid inglise keeles, kasutajale nähtav tekst eesti keeles.
- Proovifailid: `research/` (Võlaõigusseaduse XML-id, ei lähe gitti, lisa `.gitignore`-i).
- Ära kirjuta frontendi, deploy'd ega importi enne, kui kasutaja plaani kinnitab.

## Kood (etapp 2)
- `lawdb/parser.py` XML -> sätted (`cite_key`), `refs.py` tekstiviited, `lemmas.py` EstNLTK, `rt_client.py` API (3 s vahe, vahemälu `data/raw/`),
  `db.py` laadija/otsing, `cli.py`.
- Virtuaalkeskkond: Windowsi pikk tee murrab Vabamorfi DLL-i laadimise ("filename too long"). Hoia venv LÜHIKESES kataloogis (nt `C:\Users\<kasutaja>\lawenv`).
- Testid: `python -m pytest` (kasutab `pgserver` ajutist Postgresi ja `research/` XML-e; ~90 s, enamik lemmatiseerimine).
- `cite_key` on püsiv sätte identiteet üle redaktsioonide: `p48_1/l2/pt3` (§ 48¹ lõige 2 punkt 3); peatükid `osa1/ptk2/jagu3`;
  nummerdamata lõige `l~1`. Lõiketa viide punktile (`p2/pt6`) lahendatakse tagasilangemisega `p2/l~1/pt6` (`db.resolve_provision`).
- Otsing: lemmad veerus `body_lemmas`, indekseeritakse ja päritakse `simple` konfiguratsiooniga; liitsõnaosad ainult indeksis.
- Import vaikimisi ainult kehtiv redaktsioon; `--history` toob eelnevad, `--future` tulevased.

## API (etapp 3)
- Käivitus: `uvicorn lawdb.api:app --reload` (vajab `DATABASE_URL`); dokumentatsioon `/docs`. Arenduseks Postgresita: `python scripts/devdb.py`
  (pgserver, andmed `data/pg`), siis `python -m lawdb.cli apply-schema` ja `import-act`.
- Lõpp-punktid: `/acts`, `/acts/{slug}`, `/acts/{slug}/versions`, `/acts/{slug}/toc`, `/acts/{slug}/provisions/{cite_key}`
  (alluvad, muutmismärked, väljuvad ja sissetulevad viited), `/search`. Kõik võtavad `?on=YYYY-MM-DD`.
- Redaktsiooni valik: täpne kuupäeva vaste; kui `on` on pärast viimase imporditud redaktsiooni lõppu, tagastatakse see ja `version.stale=true`;
  lünk imporditud redaktsioonide vahel annab 404 (mitte vale teksti).
- Windows + curl + UTF-8: kasuta `curl -G --data-urlencode` või Pythonit, muidu rikub shell täpitähed.

## Frontend (etapp 4)
- `web/`: Next.js (App Router, serveripoolsed lehed, `API_URL` env; Next 16: `params`/`searchParams` on Promise, loe `web/node_modules/next/dist/docs/`).
- Lehed: `/` aktid, `/search`, `/acts/[slug]` sisukord, `/acts/[slug]/[...key]` säte (viited lingina, muutmismärked, "viidatud sätetes").
- Arendus: devdb + `uvicorn lawdb.api:app --port 8000` + `cd web; npm run dev`.
- Eesti tekst on `body_text`-ina (ülaindeksid unicode'is); `body_html` (kaldkiri) pole veel kasutusel, sest viidete nihked on body_text'i sees.
- Parool on valikuline: `web/proxy.ts` nõuab HTTP basic authi ainult siis, kui `SITE_PASSWORD` on seatud (`SITE_USER`, vaikimisi `oigusinfo`); muidu on sait avatud.

## Mitme akti import
- `python -m lawdb.cli list-acts --filter tarbija` näitab kehtivaid akte (lühend, groupId, pealkiri); loend vahemälus `data/raw/list_seadused.json` (7 päeva).
- `import-acts --preset core` (36 põhiseadust, vt `PRESETS` failis `lawdb/cli.py`), `--abbr KarS TsMS`, `--title tekst`; `--dry-run` näitab ainult valikut.
  Vaikimisi ainult kehtiv redaktsioon, `--history` toob kõik varasemad. Üks vigane akt ei katkesta ülejäänuid. Lõpus seotakse teistele aktidele viitavad tekstiviited (`resolve_act_hints`).
- Lühendid RT-s: PKS = Perekonnaseadus, PS = põhiseadus.
