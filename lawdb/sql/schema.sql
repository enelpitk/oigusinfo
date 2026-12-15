-- Põhiskeem: töötab ilma laienditeta (ka pgserver-ga testides).
-- Valikulised laiendid (btree_gist, pg_trgm): sql/extras.sql

CREATE TABLE IF NOT EXISTS act (
    id              bigint PRIMARY KEY,            -- terviktekstiGrupiID
    title           text NOT NULL,
    abbreviation    text,
    issuer          text,
    doc_type        text NOT NULL,
    adopted_on      date,
    original_ref    text,
    slug            text UNIQUE
);
CREATE INDEX IF NOT EXISTS act_abbr ON act (lower(abbreviation));

CREATE TABLE IF NOT EXISTS act_version (
    id              bigserial PRIMARY KEY,
    act_id          bigint NOT NULL REFERENCES act(id),
    global_id       text NOT NULL UNIQUE,          -- RT globaalID
    title           text NOT NULL,
    valid_from      date NOT NULL,
    valid_to        date,                          -- kaasa arvatud; NULL = tähtajatu
    validity        daterange GENERATED ALWAYS AS (daterange(valid_from, valid_to, '[]')) STORED,
    published_on    date,
    rt_ref          text,
    text_kind       text,
    is_future       boolean NOT NULL DEFAULT false,
    xml_sha256      text NOT NULL,
    xml_path        text,
    fetched_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS act_version_lookup ON act_version (act_id, valid_from DESC);

DO $$ BEGIN
    CREATE TYPE provision_kind AS ENUM
      ('osa','peatykk','jagu','jaotis','alljaotis','paragrahv','loige','punkt','alampunkt','muu');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS provision (
    id              bigint PRIMARY KEY,
    version_id      bigint NOT NULL REFERENCES act_version(id) ON DELETE CASCADE,
    parent_id       bigint REFERENCES provision(id) ON DELETE CASCADE,
    kind            provision_kind NOT NULL,
    ord             integer NOT NULL,
    xml_id          text,
    number          text,
    superscript     text,
    display_no      text,
    title           text,
    cite_key        text,
    body_text       text,
    body_html       text,
    body_lemmas     text,
    search_tsv      tsvector GENERATED ALWAYS AS
                      (to_tsvector('simple', coalesce(title,'') || ' ' || coalesce(body_lemmas,''))) STORED,
    is_repealed     boolean NOT NULL DEFAULT false,
    UNIQUE (version_id, ord)
);
CREATE SEQUENCE IF NOT EXISTS provision_id_seq OWNED BY provision.id;
CREATE INDEX IF NOT EXISTS provision_parent ON provision (version_id, parent_id, ord);
CREATE INDEX IF NOT EXISTS provision_cite ON provision (version_id, cite_key);
CREATE INDEX IF NOT EXISTS provision_search ON provision USING gin (search_tsv);

CREATE TABLE IF NOT EXISTS amendment_note (
    id              bigserial PRIMARY KEY,
    provision_id    bigint REFERENCES provision(id) ON DELETE CASCADE,  -- NULL = akti tasand
    version_id      bigint NOT NULL REFERENCES act_version(id) ON DELETE CASCADE,
    amending_ref    text,
    amending_rt_id  text,
    adopted_on      date,
    published_on    date,
    in_force_on     date,
    note_text       text
);
CREATE INDEX IF NOT EXISTS amendment_note_prov ON amendment_note (provision_id);
CREATE INDEX IF NOT EXISTS amendment_note_amender ON amendment_note (amending_rt_id);

DO $$ BEGIN
    CREATE TYPE ref_source AS ENUM ('xml_link','text_parse');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS reference (
    id              bigserial PRIMARY KEY,
    from_provision_id bigint NOT NULL REFERENCES provision(id) ON DELETE CASCADE,
    span_start      integer,
    span_end        integer,
    raw_text        text NOT NULL,
    to_act_id       bigint REFERENCES act(id),
    to_act_hint     text,
    to_cite_key     text,
    to_provision_kind provision_kind,
    source          ref_source NOT NULL,
    resolved        boolean NOT NULL DEFAULT false,
    confidence      real
);
CREATE INDEX IF NOT EXISTS reference_from ON reference (from_provision_id);
CREATE INDEX IF NOT EXISTS reference_to ON reference (to_act_id, to_cite_key);
