BEGIN;

-- Company Master (statutory identity, registrations and licences, people, share capital, agreements, document links).
-- Every statement is idempotent so the file can be applied twice (the dev database takes it through
-- `python -m scripts.pam_install migrate --only company_master`). Identifiers are at most 63 characters. Additive only:
-- organisations and legal_entities are not touched. No Aadhaar number has a column here, on purpose.

-- 1. One statutory profile per legal entity.
CREATE TABLE IF NOT EXISTS company_profiles (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    constitution varchar(80),
    company_category varchar(120),
    cin varchar(21),
    incorporation_date date,
    roc_office varchar(160),
    pan varchar(10),
    tan varchar(10),
    gstin varchar(15),
    gst_registration_type varchar(30),
    gst_registered_on date,
    gst_state_code varchar(2),
    gst_state_name varchar(80),
    address_line1 varchar(200),
    address_line2 varchar(200),
    locality varchar(160),
    city varchar(120),
    district varchar(120),
    state varchar(80),
    pincode varchar(6),
    email varchar(200),
    phone varchar(40),
    website varchar(200),
    business_activities_json jsonb NOT NULL DEFAULT '[]'::jsonb,
    financial_year_start_month integer NOT NULL DEFAULT 4,
    commencement_of_business_date date,
    dpiit_recognition_no varchar(60),
    msme_category varchar(10),
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_company_profiles_entity UNIQUE (legal_entity_id),
    CONSTRAINT ck_company_profiles_fy_month CHECK (financial_year_start_month BETWEEN 1 AND 12),
    CONSTRAINT ck_company_profiles_msme CHECK (msme_category IS NULL OR msme_category IN ('micro', 'small', 'medium', 'none'))
);
CREATE INDEX IF NOT EXISTS ix_company_profiles_org ON company_profiles (organisation_id);

-- 2. Registrations and licences, many per entity. valid_to NULL means perpetual.
CREATE TABLE IF NOT EXISTS company_registrations (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    registration_type varchar(30) NOT NULL,
    number varchar(80) NOT NULL,
    title varchar(200),
    issuing_authority varchar(200),
    issued_on date,
    valid_from date,
    valid_to date,
    status varchar(20) NOT NULL DEFAULT 'active',
    renewal_due_on date,
    renewal_fee numeric(14, 2),
    renewal_notes text,
    details_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    archived_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_company_registrations_key UNIQUE (legal_entity_id, registration_type, number),
    CONSTRAINT ck_company_registrations_type CHECK (registration_type IN
        ('CIN', 'PAN', 'TAN', 'GSTIN', 'UDYAM', 'FSSAI', 'SHOPS_ESTABLISHMENT', 'DPIIT_STARTUP', 'TRADEMARK', 'DSC', 'OTHER')),
    CONSTRAINT ck_company_registrations_status CHECK (status IN ('active', 'expired', 'pending_renewal', 'surrendered')),
    CONSTRAINT ck_company_registrations_dates CHECK (valid_from IS NULL OR valid_to IS NULL OR valid_to >= valid_from),
    CONSTRAINT ck_company_registrations_fee CHECK (renewal_fee IS NULL OR renewal_fee >= 0)
);
CREATE INDEX IF NOT EXISTS ix_company_registrations_list ON company_registrations (organisation_id, legal_entity_id, registration_type);
CREATE INDEX IF NOT EXISTS ix_company_registrations_expiry ON company_registrations (legal_entity_id, valid_to) WHERE archived_at IS NULL;

-- 3. People: individuals, firms (statutory auditor) and bodies corporate (a shareholder can be a company). One master;
--    directors, KMP, signatories and shareholders are role links and holdings on the same row.
CREATE TABLE IF NOT EXISTS company_persons (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    kind varchar(20) NOT NULL DEFAULT 'individual',
    full_name varchar(200) NOT NULL,
    din varchar(8),
    pan varchar(10),
    firm_registration_no varchar(40),
    email varchar(200),
    phone varchar(40),
    residential_address text,
    notes text,
    archived_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_company_persons_kind CHECK (kind IN ('individual', 'firm', 'body_corporate')),
    CONSTRAINT ck_company_persons_din CHECK (din IS NULL OR din ~ '^[0-9]{8}$')
);
CREATE INDEX IF NOT EXISTS ix_company_persons_list ON company_persons (organisation_id, legal_entity_id, full_name);
CREATE UNIQUE INDEX IF NOT EXISTS uq_company_persons_din ON company_persons (legal_entity_id, din) WHERE din IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_company_persons_pan ON company_persons (legal_entity_id, pan) WHERE pan IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_company_persons_frn ON company_persons (legal_entity_id, firm_registration_no) WHERE firm_registration_no IS NOT NULL;

CREATE TABLE IF NOT EXISTS company_person_roles (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    person_id varchar(36) NOT NULL REFERENCES company_persons(id),
    designation varchar(40) NOT NULL,
    appointed_on date NOT NULL,
    ceased_on date,
    appointment_ref varchar(300),
    is_authorised_signatory boolean NOT NULL DEFAULT false,
    bank_mandate varchar(300),
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_company_person_roles_key UNIQUE (person_id, designation, appointed_on),
    CONSTRAINT ck_company_person_roles_dates CHECK (ceased_on IS NULL OR ceased_on >= appointed_on),
    CONSTRAINT ck_company_person_roles_designation CHECK (designation IN
        ('director', 'managing_director', 'whole_time_director', 'additional_director', 'nominee_director', 'company_secretary', 'cfo', 'ceo',
         'manager', 'statutory_auditor', 'internal_auditor', 'secretarial_auditor', 'cost_auditor', 'authorised_signatory', 'kmp_other', 'other'))
);
CREATE INDEX IF NOT EXISTS ix_company_person_roles_person ON company_person_roles (person_id);
CREATE INDEX IF NOT EXISTS ix_company_person_roles_entity ON company_person_roles (organisation_id, legal_entity_id, designation);

-- 4. Share capital: the authorised capital of each class and an append-only register of allotments, transfers and buybacks.
--    Current holdings are always derived from the events, so the register and the cap table cannot disagree.
CREATE TABLE IF NOT EXISTS company_share_classes (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    class_name varchar(80) NOT NULL,
    face_value numeric(14, 4) NOT NULL,
    authorised_shares bigint NOT NULL,
    voting_rights boolean NOT NULL DEFAULT true,
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_company_share_classes_name UNIQUE (legal_entity_id, class_name),
    CONSTRAINT ck_company_share_classes_values CHECK (face_value > 0 AND authorised_shares >= 0)
);

CREATE TABLE IF NOT EXISTS company_share_events (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    share_class_id varchar(36) NOT NULL REFERENCES company_share_classes(id),
    event_type varchar(12) NOT NULL,
    event_date date NOT NULL,
    from_holder_id varchar(36) REFERENCES company_persons(id),
    to_holder_id varchar(36) REFERENCES company_persons(id),
    shares bigint NOT NULL,
    face_value numeric(14, 4) NOT NULL,
    issue_price numeric(14, 4),
    amount_paid numeric(18, 2) NOT NULL DEFAULT 0,
    folio_no varchar(40),
    certificate_no varchar(60),
    distinctive_from bigint,
    distinctive_to bigint,
    external_ref varchar(120),
    reverses_event_id varchar(36) REFERENCES company_share_events(id),
    journal_id varchar(36) REFERENCES journals(id),
    bank_transaction_id varchar(36) REFERENCES bank_transactions(id),
    notes text,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_company_share_events_type CHECK (event_type IN ('allotment', 'transfer', 'buyback', 'reversal')),
    CONSTRAINT ck_company_share_events_values CHECK (shares > 0 AND face_value > 0 AND amount_paid >= 0),
    CONSTRAINT ck_company_share_events_parties CHECK (
        (event_type = 'allotment' AND from_holder_id IS NULL AND to_holder_id IS NOT NULL)
        OR (event_type = 'transfer' AND from_holder_id IS NOT NULL AND to_holder_id IS NOT NULL AND from_holder_id <> to_holder_id)
        OR (event_type = 'buyback' AND from_holder_id IS NOT NULL AND to_holder_id IS NULL)
        OR (event_type = 'reversal' AND reverses_event_id IS NOT NULL AND (from_holder_id IS NOT NULL OR to_holder_id IS NOT NULL))
    )
);
CREATE INDEX IF NOT EXISTS ix_company_share_events_list ON company_share_events (organisation_id, legal_entity_id, event_date, created_at);
CREATE INDEX IF NOT EXISTS ix_company_share_events_to ON company_share_events (to_holder_id);
CREATE INDEX IF NOT EXISTS ix_company_share_events_from ON company_share_events (from_holder_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_company_share_events_ref ON company_share_events (legal_entity_id, external_ref) WHERE external_ref IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_company_share_events_reversal ON company_share_events (reverses_event_id) WHERE reverses_event_id IS NOT NULL;

-- 5. Agreements register with an optional step schedule of the monthly amount.
CREATE TABLE IF NOT EXISTS company_agreements (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    agreement_type varchar(30) NOT NULL,
    counterparty_name varchar(200) NOT NULL,
    counterparty_person_id varchar(36) REFERENCES company_persons(id),
    title varchar(200),
    premises varchar(400),
    start_date date NOT NULL,
    term_months integer,
    end_date date,
    monthly_amount numeric(14, 2),
    security_deposit numeric(14, 2),
    escalation_pct numeric(7, 3),
    escalation_interval_months integer,
    auto_renew boolean NOT NULL DEFAULT false,
    notice_period_days integer,
    status varchar(20) NOT NULL DEFAULT 'active',
    notes text,
    archived_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_company_agreements_key UNIQUE (legal_entity_id, agreement_type, counterparty_name, start_date),
    CONSTRAINT ck_company_agreements_type CHECK (agreement_type IN
        ('office_rent', 'warehouse_rent', 'transport', 'loan', 'vendor', 'customer', 'other')),
    CONSTRAINT ck_company_agreements_status CHECK (status IN ('draft', 'active', 'expired', 'terminated', 'renewed')),
    CONSTRAINT ck_company_agreements_values CHECK (
        (term_months IS NULL OR term_months > 0) AND (monthly_amount IS NULL OR monthly_amount >= 0)
        AND (security_deposit IS NULL OR security_deposit >= 0) AND (escalation_pct IS NULL OR escalation_pct >= 0)
        AND (escalation_interval_months IS NULL OR escalation_interval_months > 0) AND (notice_period_days IS NULL OR notice_period_days >= 0)
    )
);
CREATE INDEX IF NOT EXISTS ix_company_agreements_list ON company_agreements (organisation_id, legal_entity_id, agreement_type);

CREATE TABLE IF NOT EXISTS company_agreement_rent_steps (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    agreement_id varchar(36) NOT NULL REFERENCES company_agreements(id) ON DELETE CASCADE,
    from_month integer NOT NULL,
    monthly_amount numeric(14, 2) NOT NULL,
    note varchar(300),
    CONSTRAINT uq_company_agreement_rent_steps UNIQUE (agreement_id, from_month),
    CONSTRAINT ck_company_agreement_rent_steps CHECK (from_month >= 1 AND monthly_amount >= 0)
);
CREATE INDEX IF NOT EXISTS ix_company_agreement_rent_steps_agreement ON company_agreement_rent_steps (agreement_id);

-- 6. Generic links from any company-master row to a stored document (the shared `documents` table).
CREATE TABLE IF NOT EXISTS company_document_links (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    owner_type varchar(30) NOT NULL,
    owner_id varchar(36) NOT NULL,
    document_id varchar(36) NOT NULL REFERENCES documents(id),
    doc_category varchar(40) NOT NULL,
    sensitive boolean NOT NULL DEFAULT false,
    title varchar(200),
    notes text,
    created_by_user_id varchar(36) REFERENCES security_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_company_document_links_key UNIQUE (owner_type, owner_id, document_id, doc_category),
    CONSTRAINT ck_company_document_links_owner CHECK (owner_type IN
        ('company', 'registration', 'person', 'person_role', 'share_class', 'share_event', 'agreement'))
);
CREATE INDEX IF NOT EXISTS ix_company_document_links_owner ON company_document_links (organisation_id, legal_entity_id, owner_type, owner_id);
CREATE INDEX IF NOT EXISTS ix_company_document_links_document ON company_document_links (document_id);

-- 7. Permissions. company.view / company.manage guard the module; company.pii.view shows a person's full PAN and
--    company.kyc.download serves documents flagged sensitive (KYC, anything attached to a person).
INSERT INTO security_permissions (id, code, name) VALUES
    (gen_random_uuid()::text, 'company.view', 'View the Company Master (profile, registrations, people, share capital, agreements)'),
    (gen_random_uuid()::text, 'company.manage', 'Create, change and archive Company Master records and upload their documents'),
    (gen_random_uuid()::text, 'company.pii.view', 'See the full PAN of directors and shareholders in the Company Master'),
    (gen_random_uuid()::text, 'company.kyc.download', 'Download sensitive Company Master documents (KYC and personal documents)')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name;

-- Roles that administer setup also administer the Company Master; roles that only view setup may view it.
INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code IN ('company.view', 'company.manage', 'company.pii.view', 'company.kyc.download')
WHERE source.code = 'setup.manage'
ON CONFLICT (role_id, permission_id) DO NOTHING;

INSERT INTO role_permissions (id, role_id, permission_id)
SELECT substr(md5(rp.role_id || ':' || target.code), 1, 32), rp.role_id, target.id
FROM role_permissions rp
JOIN security_permissions source ON source.id = rp.permission_id
JOIN security_permissions target ON target.code = 'company.view'
WHERE source.code = 'setup.view'
ON CONFLICT (role_id, permission_id) DO NOTHING;

COMMIT;
