-- HABIB COMMUNITY shared referral / commission foundation
-- SQLite-compatible draft. DEMO / DEVELOPMENT ONLY.
-- Do not apply to production. Never store plaintext IBAN, card data, passwords or OTPs.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS referral_participants (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  telegram_user_id TEXT NOT NULL UNIQUE,
  telegram_username TEXT,
  display_name TEXT,
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending','approved','rejected','paused','suspended')),
  created_at TEXT NOT NULL,
  approved_at TEXT,
  terms_version TEXT
);

CREATE TABLE IF NOT EXISTS referral_codes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  participant_id INTEGER NOT NULL REFERENCES referral_participants(id),
  product TEXT NOT NULL CHECK (product IN ('uc','steam')),
  code TEXT NOT NULL UNIQUE COLLATE NOCASE,
  active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
  created_at TEXT NOT NULL,
  UNIQUE(participant_id, product)
);

-- First valid referral attribution is locked per customer and bot product.
CREATE TABLE IF NOT EXISTS referral_attributions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_telegram_id TEXT NOT NULL,
  participant_id INTEGER NOT NULL REFERENCES referral_participants(id),
  product TEXT NOT NULL CHECK (product IN ('uc','steam')),
  referral_code_id INTEGER NOT NULL REFERENCES referral_codes(id),
  attributed_at TEXT NOT NULL,
  attribution_policy TEXT NOT NULL DEFAULT 'first_valid_touch',
  UNIQUE(customer_telegram_id, product)
);

CREATE TABLE IF NOT EXISTS commission_rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product TEXT NOT NULL CHECK (product IN ('uc','steam')),
  rate_basis_points INTEGER NOT NULL CHECK (rate_basis_points BETWEEN 0 AND 10000),
  active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
  effective_from TEXT NOT NULL,
  created_by_admin_id TEXT NOT NULL
);

-- All money is stored as integer minor units (e.g. cents), never floating point.
CREATE TABLE IF NOT EXISTS referral_orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  external_order_id TEXT NOT NULL,
  customer_telegram_id TEXT NOT NULL,
  participant_id INTEGER REFERENCES referral_participants(id),
  product TEXT NOT NULL CHECK (product IN ('uc','steam')),
  product_label TEXT NOT NULL,
  currency TEXT NOT NULL DEFAULT 'USD',
  gross_amount_minor INTEGER NOT NULL CHECK (gross_amount_minor >= 0),
  verified_cost_minor INTEGER NOT NULL DEFAULT 0 CHECK (verified_cost_minor >= 0),
  realized_net_profit_minor INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'demo_pending'
    CHECK (status IN ('demo_pending','verified_demo','rejected','cancelled','refunded','reversed')),
  verified_at TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(product, external_order_id)
);

-- One commission entry per eligible order. Zero-profit orders earn zero.
CREATE TABLE IF NOT EXISTS commission_ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL UNIQUE REFERENCES referral_orders(id),
  participant_id INTEGER NOT NULL REFERENCES referral_participants(id),
  rate_basis_points INTEGER NOT NULL CHECK (rate_basis_points BETWEEN 0 AND 10000),
  commission_amount_minor INTEGER NOT NULL CHECK (commission_amount_minor >= 0),
  currency TEXT NOT NULL DEFAULT 'USD',
  status TEXT NOT NULL DEFAULT 'pending_demo'
    CHECK (status IN ('pending_demo','approved_demo','paid_demo','reversed_demo')),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

-- IBAN must be encrypted by the application before writing to iban_ciphertext.
-- Encryption key belongs in a secret manager / environment secret, never in this DB.
CREATE TABLE IF NOT EXISTS participant_payout_profiles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  participant_id INTEGER NOT NULL UNIQUE REFERENCES referral_participants(id),
  method TEXT NOT NULL DEFAULT 'bank_transfer_demo'
    CHECK (method IN ('bank_transfer_demo','stars_info_only')),
  bank_country TEXT,
  currency TEXT,
  account_holder_ciphertext TEXT,
  iban_ciphertext TEXT,
  iban_last4 TEXT,
  verified_status TEXT NOT NULL DEFAULT 'not_verified'
    CHECK (verified_status IN ('not_verified','review_required','verified_demo','rejected')),
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS payout_requests_demo (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  participant_id INTEGER NOT NULL REFERENCES referral_participants(id),
  claim_code_hash TEXT NOT NULL UNIQUE,
  amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
  currency TEXT NOT NULL DEFAULT 'USD',
  method TEXT NOT NULL CHECK (method IN ('bank_transfer_demo','stars_info_only')),
  status TEXT NOT NULL DEFAULT 'requested'
    CHECK (status IN ('requested','under_review','approved_demo','rejected','cancelled')),
  created_at TEXT NOT NULL,
  reviewed_at TEXT
);

CREATE TABLE IF NOT EXISTS admin_audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  admin_telegram_user_id TEXT NOT NULL,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  reason TEXT NOT NULL,
  before_json TEXT,
  after_json TEXT,
  created_at TEXT NOT NULL
);


-- Records each referral link sent by a partner to a customer.
-- Bot adapters must write an event when a UC package link is actually sent.
CREATE TABLE IF NOT EXISTS referral_link_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  participant_id INTEGER NOT NULL REFERENCES referral_participants(id),
  customer_telegram_id TEXT NOT NULL,
  customer_username TEXT,
  product TEXT NOT NULL CHECK (product IN ('uc','steam')),
  product_label TEXT NOT NULL,
  referral_code_id INTEGER NOT NULL REFERENCES referral_codes(id),
  referral_url TEXT NOT NULL,
  sent_at TEXT NOT NULL,
  delivery_status TEXT NOT NULL DEFAULT 'sent_demo'
    CHECK (delivery_status IN ('sent_demo','failed_demo','clicked_demo','ordered_demo')),
  related_order_id INTEGER,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_referral_link_events_partner_sent
  ON referral_link_events(participant_id, sent_at);
CREATE INDEX IF NOT EXISTS idx_referral_link_events_customer
  ON referral_link_events(customer_telegram_id, sent_at);

CREATE INDEX IF NOT EXISTS idx_referral_codes_code_active
  ON referral_codes(code, active);
CREATE INDEX IF NOT EXISTS idx_referral_orders_participant
  ON referral_orders(participant_id, created_at);
CREATE INDEX IF NOT EXISTS idx_commission_ledger_participant_status
  ON commission_ledger(participant_id, status);
CREATE INDEX IF NOT EXISTS idx_payout_requests_participant
  ON payout_requests_demo(participant_id, created_at);
