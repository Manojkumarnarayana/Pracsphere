BEGIN;

-- PracBilling order-to-cash: customer master, pre-billing documents, fulfilment,
-- GST invoicing, receipts, collections, GSTR-1 and e-way bill registers.

-- ---------------------------------------------------------------- settings
CREATE TABLE billing_settings (
    legal_entity_id varchar(36) PRIMARY KEY REFERENCES legal_entities(id),
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_name varchar(200),
    address text,
    city varchar(120),
    state_code varchar(2),
    pincode varchar(6),
    gstin varchar(15),
    pan varchar(10),
    phone varchar(40),
    email varchar(254),
    website varchar(200),
    receivable_account_id varchar(36) REFERENCES accounts(id),
    revenue_account_id varchar(36) REFERENCES accounts(id),
    tax_payable_account_id varchar(36) REFERENCES accounts(id),
    cgst_account_id varchar(36) REFERENCES accounts(id),
    sgst_account_id varchar(36) REFERENCES accounts(id),
    igst_account_id varchar(36) REFERENCES accounts(id),
    tcs_payable_account_id varchar(36) REFERENCES accounts(id),
    advance_account_id varchar(36) REFERENCES accounts(id),
    default_settlement_account_id varchar(36) REFERENCES accounts(id),
    bank_name varchar(160),
    bank_account_number varchar(40),
    bank_ifsc varchar(11),
    bank_branch varchar(160),
    bank_account_type varchar(40),
    invoice_terms text,
    quotation_terms text,
    default_due_days integer NOT NULL DEFAULT 30,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (default_due_days >= 0)
);

CREATE TABLE billing_sequences (
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    document_type varchar(40) NOT NULL,
    prefix varchar(20) NOT NULL,
    year integer NOT NULL,
    next_value integer NOT NULL DEFAULT 1,
    PRIMARY KEY (legal_entity_id, document_type, year),
    CHECK (next_value > 0)
);

-- ---------------------------------------------------------------- customers
ALTER TABLE customers
    ADD COLUMN trade_name varchar(200),
    ADD COLUMN customer_type varchar(20) NOT NULL DEFAULT 'business',
    ADD COLUMN gstin varchar(15),
    ADD COLUMN pan varchar(10),
    ADD COLUMN gst_registration_type varchar(30) NOT NULL DEFAULT 'regular',
    ADD COLUMN billing_address text,
    ADD COLUMN city varchar(120),
    ADD COLUMN state_code varchar(2),
    ADD COLUMN pincode varchar(6),
    ADD COLUMN place_of_supply varchar(2),
    ADD COLUMN default_tax_treatment varchar(20) NOT NULL DEFAULT 'taxable',
    ADD COLUMN currency varchar(3) NOT NULL DEFAULT 'INR',
    ADD COLUMN credit_terms_days integer NOT NULL DEFAULT 30,
    ADD COLUMN credit_limit numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN default_price_list varchar(80) NOT NULL DEFAULT 'Standard Price List',
    ADD COLUMN category varchar(60),
    ADD COLUMN notes text,
    ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(),
    ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(),
    ADD CONSTRAINT ck_customers_type CHECK (customer_type IN ('business','individual','government','sez','export')),
    ADD CONSTRAINT ck_customers_gst_reg CHECK (gst_registration_type IN ('regular','composition','unregistered','consumer','sez','overseas')),
    ADD CONSTRAINT ck_customers_tax_treatment CHECK (default_tax_treatment IN ('taxable','exempt','nil_rated','zero_rated','non_gst')),
    ADD CONSTRAINT ck_customers_credit CHECK (credit_terms_days >= 0 AND credit_limit >= 0);
CREATE UNIQUE INDEX ux_customers_entity_gstin ON customers(legal_entity_id, gstin) WHERE gstin IS NOT NULL;

CREATE TABLE customer_addresses (
    id varchar(36) PRIMARY KEY,
    customer_id varchar(36) NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    label varchar(120) NOT NULL,
    address text NOT NULL,
    city varchar(120),
    state_code varchar(2),
    pincode varchar(6),
    is_default boolean NOT NULL DEFAULT false
);
CREATE INDEX ix_customer_addresses_customer_id ON customer_addresses(customer_id);

CREATE TABLE customer_contacts (
    id varchar(36) PRIMARY KEY,
    customer_id varchar(36) NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    name varchar(160) NOT NULL,
    designation varchar(120),
    email varchar(254),
    phone varchar(40),
    is_primary boolean NOT NULL DEFAULT false
);
CREATE INDEX ix_customer_contacts_customer_id ON customer_contacts(customer_id);

-- ---------------------------------------------------------------- shared document rows
CREATE TABLE billing_line_items (
    id varchar(36) PRIMARY KEY,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    document_type varchar(30) NOT NULL,
    document_id varchar(36) NOT NULL,
    line_no integer NOT NULL,
    item_name varchar(200) NOT NULL,
    description text,
    hsn_sac varchar(12),
    quantity numeric(20,6) NOT NULL,
    unit varchar(20) NOT NULL DEFAULT 'Nos',
    unit_price numeric(20,6) NOT NULL DEFAULT 0,
    discount_pct numeric(9,6) NOT NULL DEFAULT 0,
    tax_rate numeric(9,6) NOT NULL DEFAULT 0,
    gross_amount numeric(20,6) NOT NULL DEFAULT 0,
    discount_amount numeric(20,6) NOT NULL DEFAULT 0,
    taxable_amount numeric(20,6) NOT NULL DEFAULT 0,
    cgst_amount numeric(20,6) NOT NULL DEFAULT 0,
    sgst_amount numeric(20,6) NOT NULL DEFAULT 0,
    igst_amount numeric(20,6) NOT NULL DEFAULT 0,
    line_total numeric(20,6) NOT NULL DEFAULT 0,
    source_line_id varchar(36),
    delivery_date date,
    delivered_qty numeric(20,6) NOT NULL DEFAULT 0,
    invoiced_qty numeric(20,6) NOT NULL DEFAULT 0,
    remarks text,
    CHECK (document_type IN ('rfq','quotation','sales_order','delivery_challan','service_completion','credit_note','eway_bill')),
    CHECK (quantity >= 0 AND unit_price >= 0),
    CHECK (discount_pct >= 0 AND discount_pct <= 100),
    CHECK (tax_rate >= 0 AND tax_rate <= 100),
    CHECK (delivered_qty >= 0 AND invoiced_qty >= 0)
);
CREATE INDEX ix_billing_line_items_document ON billing_line_items(document_type, document_id);
CREATE INDEX ix_billing_line_items_source ON billing_line_items(source_line_id);

CREATE TABLE billing_activities (
    id varchar(36) PRIMARY KEY,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    document_type varchar(30) NOT NULL,
    document_id varchar(36) NOT NULL,
    customer_id varchar(36) REFERENCES customers(id),
    kind varchar(20) NOT NULL DEFAULT 'event',
    title varchar(200) NOT NULL,
    detail text,
    channel varchar(20),
    actor varchar(160),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (kind IN ('event','status','communication','comment','system'))
);
CREATE INDEX ix_billing_activities_document ON billing_activities(document_type, document_id);
CREATE INDEX ix_billing_activities_customer ON billing_activities(customer_id);

CREATE TABLE billing_attachments (
    id varchar(36) PRIMARY KEY,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    document_type varchar(30) NOT NULL,
    document_id varchar(36) NOT NULL,
    file_name varchar(255) NOT NULL,
    content_type varchar(120) NOT NULL,
    category varchar(60),
    size_bytes integer NOT NULL,
    sha256 varchar(64) NOT NULL,
    content bytea NOT NULL,
    uploaded_by varchar(160),
    uploaded_at timestamptz NOT NULL DEFAULT now(),
    CHECK (size_bytes > 0 AND size_bytes <= 10485760)
);
CREATE INDEX ix_billing_attachments_document ON billing_attachments(document_type, document_id);

-- ---------------------------------------------------------------- RFQs
CREATE TABLE rfqs (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    number varchar(80) NOT NULL,
    rfq_date date NOT NULL,
    response_due_date date NOT NULL,
    valid_till date,
    subject varchar(300) NOT NULL,
    description text,
    contact_name varchar(160),
    owner_name varchar(160),
    expected_value numeric(20,6) NOT NULL DEFAULT 0,
    probability integer NOT NULL DEFAULT 50,
    expected_delivery_date date,
    delivery_location varchar(200),
    delivery_instructions text,
    notes text,
    status varchar(24) NOT NULL DEFAULT 'draft',
    lost_reason text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id, number),
    CHECK (response_due_date >= rfq_date),
    CHECK (probability BETWEEN 0 AND 100),
    CHECK (status IN ('draft','open','under_review','responded','converted','lost','closed','cancelled'))
);
CREATE INDEX ix_rfqs_entity ON rfqs(legal_entity_id);
CREATE INDEX ix_rfqs_customer ON rfqs(customer_id);

-- ---------------------------------------------------------------- quotations
ALTER TABLE quotations DROP CONSTRAINT IF EXISTS quotations_status_check;
UPDATE quotations SET status = 'sent' WHERE status IN ('approved','posted','partially_paid','paid');
UPDATE quotations SET status = 'cancelled' WHERE status = 'void';
ALTER TABLE quotations
    ADD COLUMN rfq_id varchar(36) REFERENCES rfqs(id),
    ADD COLUMN place_of_supply varchar(2),
    ADD COLUMN subject varchar(300),
    ADD COLUMN gross_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN discount_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN cgst_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN sgst_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN igst_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN freight_charges numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN freight_basis varchar(40),
    ADD COLUMN freight_tax_rate numeric(9,6) NOT NULL DEFAULT 18,
    ADD COLUMN other_charges_tax_rate numeric(9,6) NOT NULL DEFAULT 18,
    ADD COLUMN other_charges numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN other_charges_label varchar(120),
    ADD COLUMN round_off numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN terms text,
    ADD COLUMN payment_terms varchar(120),
    ADD COLUMN delivery_terms varchar(120),
    ADD COLUMN delivery_timeline varchar(120),
    ADD COLUMN notes text,
    ADD COLUMN owner_name varchar(160),
    ADD COLUMN probability integer NOT NULL DEFAULT 50,
    ADD COLUMN revision integer NOT NULL DEFAULT 0,
    ADD COLUMN sent_at timestamptz,
    ADD COLUMN decided_at timestamptz,
    ADD COLUMN rejection_reason text,
    ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(),
    ADD CONSTRAINT ck_quotations_status CHECK (status IN ('draft','sent','under_negotiation','accepted','rejected','expired','converted','cancelled')),
    ADD CONSTRAINT ck_quotations_probability CHECK (probability BETWEEN 0 AND 100);
CREATE INDEX ix_quotations_entity ON quotations(legal_entity_id);
CREATE INDEX ix_quotations_customer ON quotations(customer_id);

-- ---------------------------------------------------------------- sales orders
CREATE TABLE sales_orders (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    quotation_id varchar(36) REFERENCES quotations(id),
    rfq_id varchar(36) REFERENCES rfqs(id),
    number varchar(80) NOT NULL,
    order_date date NOT NULL,
    expected_delivery_date date,
    customer_po_number varchar(80),
    customer_po_date date,
    place_of_supply varchar(2),
    currency varchar(3) NOT NULL DEFAULT 'INR',
    shipping_address text,
    delivery_priority varchar(20) NOT NULL DEFAULT 'normal',
    delivery_instructions text,
    billing_milestone varchar(60),
    invoice_frequency varchar(60),
    billing_notes text,
    payment_terms varchar(120),
    credit_days integer NOT NULL DEFAULT 0,
    additional_terms text,
    notes text,
    owner_name varchar(160),
    gross_total numeric(20,6) NOT NULL DEFAULT 0,
    discount_total numeric(20,6) NOT NULL DEFAULT 0,
    taxable_total numeric(20,6) NOT NULL DEFAULT 0,
    cgst_total numeric(20,6) NOT NULL DEFAULT 0,
    sgst_total numeric(20,6) NOT NULL DEFAULT 0,
    igst_total numeric(20,6) NOT NULL DEFAULT 0,
    other_charges numeric(20,6) NOT NULL DEFAULT 0,
    other_charges_tax_rate numeric(9,6) NOT NULL DEFAULT 18,
    round_off numeric(20,6) NOT NULL DEFAULT 0,
    total numeric(20,6) NOT NULL DEFAULT 0,
    status varchar(24) NOT NULL DEFAULT 'draft',
    hold_reason text,
    confirmed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id, number),
    CHECK (status IN ('draft','confirmed','on_hold','closed','cancelled')),
    CHECK (delivery_priority IN ('low','normal','high','urgent')),
    CHECK (credit_days >= 0)
);
CREATE INDEX ix_sales_orders_entity ON sales_orders(legal_entity_id);
CREATE INDEX ix_sales_orders_customer ON sales_orders(customer_id);
ALTER TABLE quotations ADD COLUMN sales_order_id varchar(36) REFERENCES sales_orders(id);

-- ---------------------------------------------------------------- delivery challans
CREATE TABLE delivery_challans (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    sales_order_id varchar(36) REFERENCES sales_orders(id),
    number varchar(80) NOT NULL,
    challan_date date NOT NULL,
    dispatch_date date,
    reason varchar(40) NOT NULL DEFAULT 'supply',
    place_of_supply varchar(2),
    dispatch_address text,
    delivery_address text,
    transporter_name varchar(160),
    transporter_id varchar(20),
    vehicle_number varchar(20),
    distance_km integer,
    lr_number varchar(60),
    lr_date date,
    driver_name varchar(120),
    driver_contact varchar(40),
    taxable_total numeric(20,6) NOT NULL DEFAULT 0,
    cgst_total numeric(20,6) NOT NULL DEFAULT 0,
    sgst_total numeric(20,6) NOT NULL DEFAULT 0,
    igst_total numeric(20,6) NOT NULL DEFAULT 0,
    total numeric(20,6) NOT NULL DEFAULT 0,
    status varchar(24) NOT NULL DEFAULT 'draft',
    delivered_at timestamptz,
    received_by varchar(160),
    return_note text,
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id, number),
    CHECK (status IN ('draft','issued','dispatched','in_transit','partially_delivered','delivered','returned','cancelled')),
    CHECK (reason IN ('supply','job_work','sales_return','exhibition','line_sales','approval','own_use','others')),
    CHECK (distance_km IS NULL OR distance_km >= 0)
);
CREATE INDEX ix_delivery_challans_entity ON delivery_challans(legal_entity_id);
CREATE INDEX ix_delivery_challans_order ON delivery_challans(sales_order_id);

-- ---------------------------------------------------------------- deliveries
CREATE TABLE deliveries (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    delivery_challan_id varchar(36) NOT NULL REFERENCES delivery_challans(id),
    number varchar(80) NOT NULL,
    shipment_type varchar(40) NOT NULL DEFAULT 'outward',
    dispatch_at timestamptz,
    expected_date date NOT NULL,
    delivered_at timestamptz,
    delivery_address text,
    transporter_name varchar(160),
    vehicle_number varchar(20),
    driver_name varchar(120),
    driver_contact varchar(40),
    recipient_name varchar(160),
    recipient_contact varchar(40),
    status varchar(24) NOT NULL DEFAULT 'scheduled',
    pod_status varchar(20) NOT NULL DEFAULT 'pending',
    pod_confirmation varchar(200),
    pod_uploaded_at timestamptz,
    pod_uploaded_by varchar(160),
    value numeric(20,6) NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id, number),
    CHECK (status IN ('scheduled','picked_up','in_transit','out_for_delivery','delivered','failed','cancelled')),
    CHECK (pod_status IN ('pending','received','not_required'))
);
CREATE INDEX ix_deliveries_entity ON deliveries(legal_entity_id);
CREATE INDEX ix_deliveries_challan ON deliveries(delivery_challan_id);

CREATE TABLE delivery_events (
    id varchar(36) PRIMARY KEY,
    delivery_id varchar(36) NOT NULL REFERENCES deliveries(id) ON DELETE CASCADE,
    status varchar(24) NOT NULL,
    location varchar(160),
    note text,
    actor varchar(160),
    occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_delivery_events_delivery ON delivery_events(delivery_id);

CREATE TABLE delivery_exceptions (
    id varchar(36) PRIMARY KEY,
    delivery_id varchar(36) NOT NULL REFERENCES deliveries(id) ON DELETE CASCADE,
    exception_type varchar(80) NOT NULL,
    severity varchar(10) NOT NULL DEFAULT 'medium',
    description text NOT NULL,
    status varchar(12) NOT NULL DEFAULT 'open',
    reported_by varchar(160),
    reported_at timestamptz NOT NULL DEFAULT now(),
    resolved_at timestamptz,
    CHECK (severity IN ('low','medium','high')),
    CHECK (status IN ('open','resolved'))
);
CREATE INDEX ix_delivery_exceptions_delivery ON delivery_exceptions(delivery_id);

-- ---------------------------------------------------------------- service completion
CREATE TABLE service_completions (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    sales_order_id varchar(36) REFERENCES sales_orders(id),
    number varchar(80) NOT NULL,
    service_name varchar(200) NOT NULL,
    scope text,
    assigned_team varchar(120),
    team_members jsonb NOT NULL DEFAULT '[]'::jsonb,
    start_date date,
    planned_completion_date date NOT NULL,
    actual_completion_date date,
    completion_pct integer NOT NULL DEFAULT 0,
    status varchar(20) NOT NULL DEFAULT 'pending',
    customer_acceptance varchar(20) NOT NULL DEFAULT 'pending',
    accepted_by varchar(160),
    accepted_at timestamptz,
    certificate_number varchar(80),
    certificate_issued_at timestamptz,
    taxable_total numeric(20,6) NOT NULL DEFAULT 0,
    cgst_total numeric(20,6) NOT NULL DEFAULT 0,
    sgst_total numeric(20,6) NOT NULL DEFAULT 0,
    igst_total numeric(20,6) NOT NULL DEFAULT 0,
    total numeric(20,6) NOT NULL DEFAULT 0,
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id, number),
    CHECK (completion_pct BETWEEN 0 AND 100),
    CHECK (status IN ('pending','in_progress','completed','cancelled')),
    CHECK (customer_acceptance IN ('pending','requested','accepted','rejected','not_required'))
);
CREATE INDEX ix_service_completions_entity ON service_completions(legal_entity_id);

CREATE TABLE service_milestones (
    id varchar(36) PRIMARY KEY,
    service_completion_id varchar(36) NOT NULL REFERENCES service_completions(id) ON DELETE CASCADE,
    seq integer NOT NULL,
    name varchar(200) NOT NULL,
    planned_date date,
    actual_date date,
    status varchar(20) NOT NULL DEFAULT 'pending',
    billing_amount numeric(20,6) NOT NULL DEFAULT 0,
    CHECK (status IN ('pending','in_progress','completed'))
);
CREATE INDEX ix_service_milestones_sc ON service_milestones(service_completion_id);

CREATE TABLE service_work_logs (
    id varchar(36) PRIMARY KEY,
    service_completion_id varchar(36) NOT NULL REFERENCES service_completions(id) ON DELETE CASCADE,
    work_date date NOT NULL,
    description text NOT NULL,
    performed_by varchar(160),
    hours numeric(9,2)
);
CREATE INDEX ix_service_work_logs_sc ON service_work_logs(service_completion_id);

-- ---------------------------------------------------------------- invoices
ALTER TABLE invoices
    ADD COLUMN source_type varchar(24) NOT NULL DEFAULT 'direct',
    ADD COLUMN sales_order_id varchar(36) REFERENCES sales_orders(id),
    ADD COLUMN delivery_challan_id varchar(36) REFERENCES delivery_challans(id),
    ADD COLUMN quotation_id varchar(36) REFERENCES quotations(id),
    ADD COLUMN service_completion_id varchar(36) REFERENCES service_completions(id),
    ADD COLUMN place_of_supply varchar(2),
    ADD COLUMN supply_type varchar(10) NOT NULL DEFAULT 'intra',
    ADD COLUMN billing_address text,
    ADD COLUMN shipping_address text,
    ADD COLUMN customer_po_number varchar(80),
    ADD COLUMN reference varchar(120),
    ADD COLUMN payment_terms varchar(120),
    ADD COLUMN sales_person varchar(160),
    ADD COLUMN gross_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN discount_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN taxable_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN cgst_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN sgst_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN igst_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN freight_charges numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN other_charges numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN freight_tax_rate numeric(9,6) NOT NULL DEFAULT 18,
    ADD COLUMN other_charges_tax_rate numeric(9,6) NOT NULL DEFAULT 18,
    ADD COLUMN round_off numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN tcs_rate numeric(9,6) NOT NULL DEFAULT 0,
    ADD COLUMN tcs_amount numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN settlement_bank_account_id varchar(36) REFERENCES bank_accounts(id),
    ADD COLUMN notes text,
    ADD COLUMN terms text,
    ADD COLUMN sent_at timestamptz,
    ADD COLUMN cancelled_at timestamptz,
    ADD COLUMN cancel_reason text,
    ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(),
    ADD CONSTRAINT ck_invoices_source CHECK (source_type IN ('direct','sales_order','delivery_challan','quotation','service_completion')),
    ADD CONSTRAINT ck_invoices_supply CHECK (supply_type IN ('intra','inter','export'));
CREATE INDEX ix_invoices_sales_order ON invoices(sales_order_id);
CREATE INDEX ix_invoices_due_date ON invoices(legal_entity_id, due_date);

ALTER TABLE invoice_lines
    ADD COLUMN line_no integer NOT NULL DEFAULT 1,
    ADD COLUMN item_name varchar(200),
    ADD COLUMN hsn_sac varchar(12),
    ADD COLUMN unit varchar(20) NOT NULL DEFAULT 'Nos',
    ADD COLUMN discount_pct numeric(9,6) NOT NULL DEFAULT 0,
    ADD COLUMN discount_amount numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN taxable_amount numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN cgst_amount numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN sgst_amount numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN igst_amount numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN source_line_id varchar(36);
UPDATE invoice_lines SET taxable_amount = line_subtotal, item_name = left(description, 200) WHERE taxable_amount = 0;

-- ---------------------------------------------------------------- credit notes
ALTER TABLE credit_notes
    ADD COLUMN reason_code varchar(30) NOT NULL DEFAULT 'other',
    ADD COLUMN place_of_supply varchar(2),
    ADD COLUMN taxable_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN cgst_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN sgst_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN igst_total numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN allocated_amount numeric(20,6) NOT NULL DEFAULT 0,
    ADD COLUMN allocation_mode varchar(12) NOT NULL DEFAULT 'allocate',
    ADD COLUMN planned_allocation numeric(20,6),
    ADD COLUMN receivable_account_id varchar(36) REFERENCES accounts(id),
    ADD COLUMN internal_notes text,
    ADD COLUMN print_notes text,
    ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(),
    ADD COLUMN issued_at timestamptz,
    ADD CONSTRAINT ck_credit_notes_reason CHECK (reason_code IN ('sales_return','price_adjustment','discount_adjustment','duplicate_invoice','order_cancellation','scheme_discount','quality_issue','other')),
    ADD CONSTRAINT ck_credit_notes_allocated CHECK (allocated_amount >= 0 AND allocated_amount <= amount);

CREATE TABLE credit_note_allocations (
    id varchar(36) PRIMARY KEY,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    credit_note_id varchar(36) NOT NULL REFERENCES credit_notes(id),
    invoice_id varchar(36) NOT NULL REFERENCES invoices(id),
    amount numeric(20,6) NOT NULL,
    journal_id varchar(36) REFERENCES journals(id),
    allocated_by varchar(160),
    allocated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (amount > 0)
);
CREATE INDEX ix_credit_note_allocations_cn ON credit_note_allocations(credit_note_id);
CREATE INDEX ix_credit_note_allocations_invoice ON credit_note_allocations(invoice_id);

-- ---------------------------------------------------------------- receipts
CREATE TABLE receipts (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    number varchar(80) NOT NULL,
    receipt_date date NOT NULL,
    currency varchar(3) NOT NULL,
    amount numeric(20,6) NOT NULL,
    payment_mode varchar(20) NOT NULL,
    settlement_account_id varchar(36) NOT NULL REFERENCES accounts(id),
    reference varchar(120),
    narration text,
    internal_notes text,
    customer_note text,
    planned_allocations jsonb NOT NULL DEFAULT '[]'::jsonb,
    advance_amount numeric(20,6) NOT NULL DEFAULT 0,
    allocated_amount numeric(20,6) NOT NULL DEFAULT 0,
    unapplied_account_id varchar(36) REFERENCES accounts(id),
    advance_account_id varchar(36) REFERENCES accounts(id),
    status varchar(20) NOT NULL DEFAULT 'draft',
    journal_id varchar(36) REFERENCES journals(id),
    created_by varchar(160),
    created_at timestamptz NOT NULL DEFAULT now(),
    posted_at timestamptz,
    UNIQUE (legal_entity_id, number),
    CHECK (amount > 0),
    CHECK (advance_amount >= 0 AND allocated_amount >= 0 AND allocated_amount + advance_amount <= amount),
    CHECK (payment_mode IN ('bank_transfer','neft','rtgs','imps','upi','cheque','cash','card','other')),
    CHECK (status IN ('draft','posted','void'))
);
CREATE INDEX ix_receipts_entity ON receipts(legal_entity_id);
CREATE INDEX ix_receipts_customer ON receipts(customer_id);

-- ---------------------------------------------------------------- collections
CREATE TABLE collection_follow_ups (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    invoice_ids jsonb NOT NULL DEFAULT '[]'::jsonb,
    scheduled_at timestamptz NOT NULL,
    channel varchar(12) NOT NULL,
    assigned_to varchar(160) NOT NULL,
    expected_collection numeric(20,6) NOT NULL DEFAULT 0,
    note text NOT NULL,
    status varchar(12) NOT NULL DEFAULT 'scheduled',
    outcome varchar(24),
    outcome_note text,
    next_action varchar(40),
    next_follow_up_at timestamptz,
    next_action_note text,
    completed_at timestamptz,
    created_by varchar(160),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (channel IN ('call','email','whatsapp','meeting','visit','other')),
    CHECK (status IN ('scheduled','completed','cancelled')),
    CHECK (outcome IS NULL OR outcome IN ('pending','replied','discussed','meeting_scheduled','no_response','follow_up','promise_to_pay','paid','disputed')),
    CHECK (expected_collection >= 0)
);
CREATE INDEX ix_follow_ups_entity ON collection_follow_ups(legal_entity_id, scheduled_at);
CREATE INDEX ix_follow_ups_customer ON collection_follow_ups(customer_id);

CREATE TABLE promises_to_pay (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    invoice_id varchar(36) REFERENCES invoices(id),
    follow_up_id varchar(36) REFERENCES collection_follow_ups(id),
    promise_date date NOT NULL,
    promised_amount numeric(20,6) NOT NULL,
    baseline_paid numeric(20,6) NOT NULL DEFAULT 0,
    owner_name varchar(160),
    notes text,
    cancelled boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (promised_amount > 0)
);
CREATE INDEX ix_promises_entity ON promises_to_pay(legal_entity_id, promise_date);

CREATE TABLE payment_reminders (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    invoice_id varchar(36) NOT NULL REFERENCES invoices(id),
    reminder_type varchar(24) NOT NULL,
    offset_days integer NOT NULL DEFAULT 0,
    channel varchar(12) NOT NULL,
    recipient varchar(254),
    subject varchar(200),
    message text,
    scheduled_at timestamptz NOT NULL,
    status varchar(12) NOT NULL DEFAULT 'scheduled',
    attempts integer NOT NULL DEFAULT 0,
    sent_at timestamptz,
    failure_reason text,
    escalated_at timestamptz,
    escalation_note text,
    created_by varchar(160),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (reminder_type IN ('before_due','on_due','overdue','repeated_overdue','final')),
    CHECK (channel IN ('email','whatsapp','sms')),
    CHECK (status IN ('scheduled','sent','failed','escalated','cancelled'))
);
CREATE INDEX ix_reminders_entity ON payment_reminders(legal_entity_id, scheduled_at);

CREATE TABLE customer_statements (
    id varchar(36) PRIMARY KEY,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    period_from date NOT NULL,
    period_to date NOT NULL,
    opening_balance numeric(20,6) NOT NULL,
    closing_balance numeric(20,6) NOT NULL,
    channel varchar(12) NOT NULL,
    status varchar(12) NOT NULL,
    recipient varchar(254),
    generated_by varchar(160),
    generated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (period_to >= period_from),
    CHECK (channel IN ('pdf','email','whatsapp','print')),
    CHECK (status IN ('generated','sent','failed'))
);
CREATE INDEX ix_customer_statements_customer ON customer_statements(customer_id);

-- ---------------------------------------------------------------- GST compliance
CREATE TABLE gstr1_returns (
    id varchar(36) PRIMARY KEY,
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    return_period varchar(7) NOT NULL,
    status varchar(12) NOT NULL DEFAULT 'not_filed',
    prepared_at timestamptz,
    validated_at timestamptz,
    exception_count integer NOT NULL DEFAULT 0,
    filed_on date,
    arn varchar(40),
    summary_json jsonb NOT NULL DEFAULT '{}'::jsonb,
    updated_by varchar(160),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (legal_entity_id, return_period),
    CHECK (return_period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
    CHECK (status IN ('not_filed','prepared','validated','filed'))
);

CREATE TABLE eway_bills (
    id varchar(36) PRIMARY KEY,
    organisation_id varchar(36) NOT NULL REFERENCES organisations(id),
    legal_entity_id varchar(36) NOT NULL REFERENCES legal_entities(id),
    customer_id varchar(36) NOT NULL REFERENCES customers(id),
    source_type varchar(20) NOT NULL,
    invoice_id varchar(36) REFERENCES invoices(id),
    delivery_challan_id varchar(36) REFERENCES delivery_challans(id),
    ewb_number varchar(12),
    document_type varchar(30) NOT NULL,
    document_number varchar(80) NOT NULL,
    document_date date NOT NULL,
    transaction_type varchar(30) NOT NULL DEFAULT 'outward',
    sub_type varchar(40) NOT NULL DEFAULT 'supply',
    distance_km integer NOT NULL,
    dispatch_from text NOT NULL,
    dispatch_state varchar(2),
    dispatch_place varchar(120),
    ship_to text NOT NULL,
    ship_to_state varchar(2),
    ship_to_place varchar(120),
    transporter_name varchar(160),
    transporter_id varchar(20),
    vehicle_number varchar(20),
    transport_doc_number varchar(60),
    transport_mode varchar(10) NOT NULL DEFAULT 'road',
    taxable_value numeric(20,6) NOT NULL DEFAULT 0,
    cgst_amount numeric(20,6) NOT NULL DEFAULT 0,
    sgst_amount numeric(20,6) NOT NULL DEFAULT 0,
    igst_amount numeric(20,6) NOT NULL DEFAULT 0,
    cess_amount numeric(20,6) NOT NULL DEFAULT 0,
    total_value numeric(20,6) NOT NULL DEFAULT 0,
    status varchar(12) NOT NULL DEFAULT 'draft',
    generated_at timestamptz,
    valid_until timestamptz,
    extension_count integer NOT NULL DEFAULT 0,
    cancelled_at timestamptz,
    cancel_reason text,
    created_by varchar(160),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (source_type IN ('invoice','delivery_challan','other')),
    CHECK (transport_mode IN ('road','rail','air','ship')),
    CHECK (distance_km > 0 AND distance_km <= 4000),
    CHECK (status IN ('draft','generated','cancelled'))
);
CREATE UNIQUE INDEX ux_eway_bills_number ON eway_bills(legal_entity_id, ewb_number) WHERE ewb_number IS NOT NULL;
CREATE INDEX ix_eway_bills_entity ON eway_bills(legal_entity_id);

CREATE TABLE eway_bill_events (
    id varchar(36) PRIMARY KEY,
    eway_bill_id varchar(36) NOT NULL REFERENCES eway_bills(id) ON DELETE CASCADE,
    event_type varchar(30) NOT NULL,
    location varchar(160),
    vehicle_number varchar(20),
    details text,
    actor varchar(160),
    occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_eway_bill_events_ewb ON eway_bill_events(eway_bill_id);

COMMIT;
