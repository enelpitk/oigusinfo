"""Riigi Teataja XML (tyviseadus_1_10.02.2010) -> lamedad andmeklassid."""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date

SUP_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

# XML element -> (kind, number element, title element, cite prefix)
LEVELS = {
    "osa": ("osa", "osaNr", "osaPealkiri", "osa"),
    "peatykk": ("peatykk", "peatykkNr", "peatykkPealkiri", "ptk"),
    "jagu": ("jagu", "jaguNr", "jaguPealkiri", "jagu"),
    "jaotis": ("jaotis", "jaotisNr", "jaotisPealkiri", "jaotis"),
    "alljaotis": ("alljaotis", "alljaotisNr", "alljaotisPealkiri", "alljaotis"),
    "paragrahv": ("paragrahv", "paragrahvNr", "paragrahvPealkiri", "p"),
    "loige": ("loige", "loigeNr", None, "l"),
    "alampunkt": ("alampunkt", "alampunktNr", None, "pt"),
}
CONTAINERS = {"osa", "peatykk", "jagu", "jaotis", "alljaotis"}


@dataclass
class Amendment:
    provision_index: int | None  # None = akti tasand
    amending_ref: str | None = None
    amending_rt_id: str | None = None
    adopted_on: date | None = None
    published_on: date | None = None
    in_force_on: date | None = None
    note_text: str | None = None


@dataclass
class Provision:
    index: int  # dokumendi järjekord (= ord)
    parent_index: int | None
    kind: str
    xml_id: str | None
    number: str | None
    superscript: str | None
    display_no: str | None
    title: str | None
    cite_key: str
    paragraph_key: str | None  # ümbritseva paragrahvi võti (viidete lahendamiseks)
    body_text: str | None = None
    body_html: str | None = None
    is_repealed: bool = False


@dataclass
class ParsedAct:
    meta: dict
    provisions: list[Provision] = field(default_factory=list)
    amendments: list[Amendment] = field(default_factory=list)


# ---------- abifunktsioonid ----------

def _strip_ns(root: ET.Element) -> None:
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]


_SUP_TAG = re.compile(r"<sup>(.*?)</sup>", re.S)
_ANY_TAG = re.compile(r"<[^>]+>")


def _txt(el: ET.Element | None) -> str | None:
    if el is None or el.text is None:
        return None
    t = el.text.strip()
    if "<" in t:  # RT paneb mõnes kuvatavNr/pealkirjas märgenduse tekstina ("(1&lt;sup&gt;1&lt;/sup&gt;)")
        t = _ANY_TAG.sub("", _SUP_TAG.sub(lambda m: m.group(1).translate(SUP_DIGITS), t))
    return t or None


def parse_date(s: str | None) -> date | None:
    """'2026-12-31+02:00' / '2026-12-31' -> date (ajavööndi sufiks ära)."""
    if not s:
        return None
    s = s.strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _inline(el: ET.Element, as_html: bool) -> str:
    out = [html.escape(el.text or "", quote=False) if as_html else (el.text or "")]
    for c in el:
        inner = _inline(c, as_html)
        if c.tag == "sup":
            out.append(f"<sup>{inner}</sup>" if as_html else inner.translate(SUP_DIGITS))
        elif c.tag == "i":
            out.append(f"<i>{inner}</i>" if as_html else inner)
        elif c.tag == "viide":
            kt = c.find("kuvatavTekst")
            out.append(_inline(kt, as_html) if kt is not None else "")
        elif c.tag == "viideURID":
            pass
        elif c.tag == "reavahetus":
            out.append("<br>" if as_html else "\n")
        else:
            out.append(inner)
        out.append(html.escape(c.tail or "", quote=False) if as_html else (c.tail or ""))
    return "".join(out)


def _body(node: ET.Element) -> tuple[str | None, str | None]:
    plain, rich = [], []
    for st in node.findall("sisuTekst"):
        for tt in st.findall("tavatekst"):
            plain.append(" ".join(_inline(tt, False).split()))
            rich.append(" ".join(_inline(tt, True).split()))
    p = " ".join(x for x in plain if x)
    h = " ".join(x for x in rich if x)
    return (p or None, h or None)


def _amendment(mm: ET.Element, provision_index: int | None) -> Amendment:
    am = mm.find("avaldamismarge")
    ref = rtid = None
    pub = None
    if am is not None:
        osa = _txt(am.find("RTosa")) or "RT"
        pub = parse_date(_txt(am.find("avaldamineKuupaev")))
        art = _txt(am.find("RTartikkel"))
        year, nr = _txt(am.find("RTaasta")), _txt(am.find("RTnr"))
        rtid = _txt(am.find("aktViide"))
        if pub:
            ref = f"{osa}, {pub:%d.%m.%Y}, {art}"
        elif year:
            ref = f"{osa} {year}, {nr}, {art}" if nr else f"{osa} {year}, {art}"
    note = " ".join(" ".join(_inline(t, False).split()) for t in mm.findall("tavatekst")) or None
    return Amendment(
        provision_index=provision_index,
        amending_ref=ref,
        amending_rt_id=rtid,
        adopted_on=parse_date(_txt(mm.find("aktikuupaev"))),
        published_on=pub,
        in_force_on=parse_date(_txt(mm.find("joustumine"))),
        note_text=note,
    )


def _num_key(number: str | None, sup: str | None) -> str:
    return (number or "") + (f"_{sup}" if sup else "")


# ---------- peaparser ----------

def parse_act(xml_bytes: bytes) -> ParsedAct:
    root = ET.fromstring(xml_bytes)
    _strip_ns(root)
    meta = _parse_meta(root)
    result = ParsedAct(meta=meta)

    sisu = root.find("sisu")
    if sisu is not None:
        _walk(sisu, None, "", None, result)

    # akti tasandi muutmismärked
    for mm in root.findall("muutmismarge"):
        result.amendments.append(_amendment(mm, None))
    for ntm in root.findall("normtehnmarkus"):
        for mm in ntm.findall("muutmismarge"):
            result.amendments.append(_amendment(mm, None))
    return result


def _parse_meta(root: ET.Element) -> dict:
    m = root.find("metaandmed")  # vanemates failides võib neid olla mitu; esimene
    g = lambda n: _txt(m.find(n)) if m is not None else None  # noqa: E731
    vast = m.find("vastuvoetud") if m is not None else None
    orig_ref = adopted = None
    if vast is not None:
        adopted = parse_date(_txt(vast.find("aktikuupaev")))
        oa = vast.find("avaldamismarge")
        if oa is not None:
            osa = _txt(oa.find("RTosa")) or "RT"
            orig_ref = f"{osa} {_txt(oa.find('RTaasta'))}, {_txt(oa.find('RTnr'))}, {_txt(oa.find('RTartikkel'))}"
    pub = rt_ref = None
    ma = m.find("avaldamismarge") if m is not None else None
    if ma is not None:
        pub = parse_date(_txt(ma.find("avaldamineKuupaev")))
        if pub:
            rt_ref = f"{_txt(ma.find('RTosa')) or 'RT'}, {pub:%d.%m.%Y}, {_txt(ma.find('RTartikkel'))}"
    keh = m.find("kehtivus") if m is not None else None
    title_el = root.find("aktinimi/nimi/pealkiri")
    return {
        "global_id": g("globaalID"),
        "group_id": int(g("terviktekstiGrupiID")) if g("terviktekstiGrupiID") else None,
        "title": _txt(title_el),
        "abbreviation": g("lyhend"),
        "issuer": g("valjaandja"),
        "doc_type": g("dokumentLiik") or "seadus",
        "text_kind": g("tekstiliik"),
        "adopted_on": adopted,
        "original_ref": orig_ref,
        "published_on": pub,
        "rt_ref": rt_ref,
        "valid_from": parse_date(_txt(keh.find("kehtivuseAlgus"))) if keh is not None else None,
        "valid_to": parse_date(_txt(keh.find("kehtivuseLopp"))) if keh is not None else None,
        "schema": g("skeemiNimi"),
    }


def _walk(node: ET.Element, parent_index: int | None, container_path: str,
          par_key: str | None, res: ParsedAct) -> None:
    unnumbered = {"loige": 0, "alampunkt": 0}
    for ch in node:
        spec = LEVELS.get(ch.tag)
        if spec is None:
            continue
        kind, nr_tag, title_tag, prefix = spec
        nr_el = ch.find(nr_tag)
        number = _txt(nr_el)
        sup = nr_el.attrib.get("ylaIndeks") if nr_el is not None else None
        if number is None and kind in unnumbered:
            unnumbered[kind] += 1
            key_part = f"{prefix}~{unnumbered[kind]}"
        else:
            key_part = f"{prefix}{_num_key(number, sup)}"

        if kind in CONTAINERS:
            cite = f"{container_path}/{key_part}".lstrip("/")
            child_container, child_par = cite, par_key
        elif kind == "paragrahv":
            cite = key_part
            child_container, child_par = container_path, cite
        else:
            cite = f"{par_key}/{key_part}" if par_key else key_part
            child_container, child_par = container_path, par_key

        body_text, body_html = _body(ch)
        disp = _txt(ch.find("kuvatavNr"))
        title = _txt(ch.find(title_tag)) if title_tag else None
        repealed = False
        if nr_el is not None and nr_el.attrib.get("kehtiv") == "0":
            repealed = True
        notes = [mm for mm in ch.findall("muutmismarge")] + [
            mm for st in ch.findall("sisuTekst") for mm in st.findall("muutmismarge")]
        if not body_text and any((n.findtext("tavatekst") or "").strip().lower().startswith("kehtetu")
                                 for n in notes):
            repealed = True

        idx = len(res.provisions)
        res.provisions.append(Provision(
            index=idx, parent_index=parent_index, kind=kind, xml_id=ch.attrib.get("id"),
            number=number, superscript=sup, display_no=disp, title=title, cite_key=cite,
            paragraph_key=child_par if kind != "paragrahv" else cite,
            body_text=body_text, body_html=body_html, is_repealed=repealed))
        for mm in notes:
            res.amendments.append(_amendment(mm, idx))

        # lõikeid/punkte kannab oma võtmekontekst: lõike võti on par_key/lN, alampunkti oma lõike võti/ptN
        if kind == "loige":
            _walk_loige(ch, idx, cite, child_par, res)
        else:
            _walk(ch, idx, child_container, child_par, res)


def _walk_loige(node: ET.Element, idx: int, loige_key: str, par_key: str | None, res: ParsedAct) -> None:
    unnumbered = 0
    for ch in node:
        if ch.tag != "alampunkt":
            continue
        nr_el = ch.find("alampunktNr")
        number = _txt(nr_el)
        sup = nr_el.attrib.get("ylaIndeks") if nr_el is not None else None
        if number is None:
            unnumbered += 1
            part = f"pt~{unnumbered}"
        else:
            part = f"pt{_num_key(number, sup)}"
        body_text, body_html = _body(ch)
        notes = ch.findall("muutmismarge") + [mm for st in ch.findall("sisuTekst")
                                              for mm in st.findall("muutmismarge")]
        i2 = len(res.provisions)
        res.provisions.append(Provision(
            index=i2, parent_index=idx, kind="alampunkt", xml_id=ch.attrib.get("id"),
            number=number, superscript=sup, display_no=_txt(ch.find("kuvatavNr")), title=None,
            cite_key=f"{loige_key}/{part}", paragraph_key=par_key,
            body_text=body_text, body_html=body_html,
            is_repealed=(not body_text and any(
                (n.findtext("tavatekst") or "").strip().lower().startswith("kehtetu") for n in notes))))
        for mm in notes:
            res.amendments.append(_amendment(mm, i2))
