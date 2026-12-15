# Riigi Teataja XML (näide: Võlaõigusseadus, terviktekst)

Analüüsitud failid (kataloogis `research/`): 104122026017 (kehtiv 14.12.–31.12.2026), 108072025026 (2025), 175519 (2002).

## Kust XML tuleb
- `GET /public-api/api/v1/akt/{globaalID}/xml` annab ühe redaktsiooni XML-i (~2,5 MB VÕS).
- `GET /public-api/api/v1/akt/{globaalID}` annab JSON-metaandmed (grupiId, kehtivuse algus/lõpp UTC-s, staatus).
- `GET /public-api/api/v1/akt/{terviktekstiGrupiID}/redaktsioonid` annab kõik akti redaktsioonid
  (VÕS: 62 tk, sh 3 tulevikus kehtima hakkavat) ja `kehtivRedaktsioon` (täna 104122026017).
- Aastaarhiivid `/avaandmed/ERT/xml.<aasta>.zip` on mõeldud massiimpordiks (2026: ~44 GB), ei kasuta.
- Märkus: esimene proovitud id (120062026018) oli juba aegunud; kehtiva leiab alati `redaktsioonid` vastusest.

## Struktuur
Juur `oigusakt` (nimeruum `tyviseadus_1_10.02.2010`, skeem `tyviseadus_1_10.02.2010.xsd`):

```
oigusakt
├─ metaandmed
│   ├─ valjaandja, dokumentLiik, tekstiliik (terviktekst), lyhend (VÕS), dokumentStaatus
│   ├─ vastuvoetud: aktikuupaev, avaldamismarge{RTosa,RTaasta,RTnr,RTartikkel,aktViide}, joustumine
│   ├─ avaldamismarge   (selle terviktesti avaldamine; aktViide = globaalID)
│   ├─ kehtivus: kehtivuseAlgus, kehtivuseLopp
│   ├─ globaalID, terviktekstiGrupiID, metaandmedVersioon...
├─ aktinimi/nimi/pealkiri   (+ normtehnmarkus)
├─ muutmismarge × 67        (akti tasandi muutmismärked, nt algtekst, koondmärkus)
├─ sisu
│   └─ osa → peatykk → jagu → jaotis → paragrahv → loige → alampunkt
└─ normtehnmarkus × 12       (lõpus: ELi direktiivide loend jm normitehnilised märkused)
```

Hierarhia on **muutuva sügavusega**: paragrahv võib olla otse `sisu` all (3 tk),
`osa`, `peatykk`, `jagu` või `jaotis` all. Tasemeid võib vahele jääda.

Loendur kehtivas redaktsioonis: 11 osa, 53 peatükki, 78 jagu, 21 jaotist, 1172 paragrahvi, 3454 lõiget, 1285 alampunkti.

| Element | Sisu |
|---|---|
| `osa` / `peatykk` / `jagu` / `jaotis` | `…Nr`, `…Pealkiri`, `kuvatavNr` (jaos), lapsed |
| `paragrahv @id="para48"` | `paragrahvNr` (atribuudid `ylaIndeks`, `kehtiv`), `kuvatavNr` ("§ 48."), `paragrahvPealkiri`, `loige*` |
| `loige @id="para1lg4"` | `loigeNr`, `kuvatavNr` "(4)", `sisuTekst/tavatekst`, `alampunkt*`, `muutmismarge*` |
| `alampunkt @id="para3lg1p1"` | `alampunktNr` (ka `ylaIndeks`), `kuvatavNr` "1)", `sisuTekst`. **Punkt = `alampunkt`**, eraldi `punkt` elementi pole |
| `sisuTekst/tavatekst` | tekst, sees inline `<i>` (defineeritud mõiste), `<sup>` (indeks, 348 tk) ja `<viide>` |

Hierarhia näide (VÕS § 1): `paragrahv#para1 → loige#para1lg1…lg6`. § 3: `paragrahv → loige#para3lg1 → alampunkt#para3lg1p1`.
Paragrahvi sisu võib olla ka otse `sisuTekst` all (5 tk, lõigeteta paragrahvid).

### Indeksiga numbrid (§ 107³)
`<paragrahvNr ylaIndeks="3">107</paragrahvNr>`. Number ja indeks on eraldi, võtmes `p107_3`. Sama `ylaIndeks` atribuut on ka `loigeNr`, `alampunktNr` ja `jaotisNr` elementidel.

### Kehtetud sätted
`<paragrahvNr kehtiv="0">716</paragrahvNr>` ja `muutmismarge/tavatekst = "Kehtetud - "`; või tühi `tavatekst` ("§ 715" ilma tekstita). 8 tk. Paragrahv jääb numeratsiooni alles.

### Muutmismärked (`muutmismarge`)
Esinevad 1134 korda (juur 67, lõigetel 606, alampunktidel 191, sisuTekstis 189):
```xml
<muutmismarge>
  <avaldamismarge><RTosa>RT I</RTosa><avaldamineKuupaev>2013-12-31</avaldamineKuupaev>
                  <RTartikkel>1</RTartikkel><aktViide>131122013001</aktViide></avaldamismarge>
  <joustumine>2014-06-13</joustumine>
</muutmismarge>
```
`aktViide` = muutva akti globaalID (RT URL `https://www.riigiteataja.ee/akt/131122013001`). Väli `RTaasta`/`RTnr` on olemas ainult vanematel (2010 ja varem). Vanematel märgetel lisaks `aktikuupaev` ja vabatekst (", osaliselt 01.09.2002 …").
Vastab teksti lõpus nähtavale "[RT I, 31.12.2013, 1 - jõust. 13.06.2014]".

### Viited (`viide`)
Ainult 15 tk, neist 12 kujul `./dyn=104122026017&id=129032011022` (viide sama akti sisemisele märkusele/sättele; kahes vaadatud näites "valdkonna eest vastutav minister") ja 3 `./../vaheleht.html`.
**Tegelikud ristviited (§ 42 lõike 3 punktis 14) on tavatekstis ilma märgenduseta**; hinnang regexiga: ~346 "§ N", ~406 "§ N lõige M", ~178 "lõike(s) N", ~149 "punkt(is) N". Viited teistele seadustele (nt "Vabariigi Valitsuse seaduse § 107³ lõike 4") on samuti tekstis.
Seega: ristviidete tuvastus on **meie tööd**, mitte XML-i põhjal triviaalne.

### Joonealused märkused
Eraldi `joonealune` elementi **pole**. Märkused on kas `normtehnmarkus` (juurel, 12 tk, tekst `normtehnmarkusTekst`, nt ELi direktiivi viide; osal on `normtehnmarkusNr` ainult numbrina) või `muutmismarge` (jõustumis/muutmisinfo).

## Erinevused vanemate redaktsioonide vahel
- Sama skeem (`tyviseadus_1_10.02.2010`) ka 2002. a redaktsioonil. Parser peab olema tolerantne: 2002. a failis on kaks `metaandmed` elementi ja ainult üks muutmismarge.
- Paragrahvi `@id` (`para48`, `para54b1`) on enamasti **stabiilne**: 1167/1167 kattuvust 2025 vs 2026; 1053/1068 kattuvust 2002 vs 2026. Siiski ei toeta see siduvat identiteeti (uued §-d tulevad id-dega nagu `para54b1`, ümbernumberdamisel id muutub), seega kasutame püsiva identiteedina arvutatud `cite_key`.
- 2025-07 → 2026-12: tekst muutus 27 paragrahvis (võrdlus tekstiplokkide kaupa).

## Praktilised nipid
- UTF-8, nimeruum tuleb arvestada (`ET` annab `{tyviseadus_1_10.02.2010}tag`).
- `kehtivuseLopp` on kaasa arvatud: 2003-12-26 lõppenud redaktsiooni järgmine algab 27.12.2003 (API UTC `2003-12-26T22:00Z`). Väärtus võib olla `2026-12-31` või `2026-11-26+02:00`. Eemalda sufiks.
- JSON-API ajad on UTC (`2026-08-31T21:00:00Z` = 1. sept 2026 Eesti aja järgi).
- Tulevikus kehtima hakkavad redaktsioonid (VÕS: 3 tk, kuni 2029) tulevad samast `redaktsioonid` loendist; märgi `is_future`.
- Üks fail on ~2,5 MB; kõik 62 redaktsiooni ≈ 150 MB toorXML.
