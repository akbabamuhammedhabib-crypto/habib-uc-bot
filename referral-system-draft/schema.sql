-- HABIB COMMUNITY referral system draft schema
-- DEMO DESIGN ONLY. Do not run against production databases.

CREATE TABLE referral_participants (
  id INTEGER PRIMARY KEY,
  telegram_user_id TEXT NOT NULL UNIQUE,
  telegram_username TEXT,
  display_name TEXT,
  status TEXT NOT NULL CHECK (status IN ('pending','approved','rejected','paused','suspended')),
  created_at TEXT NOT NULL,
  approved_at TEXT,
  terms_version TEXT
);

CREATE TABLE referral_codes (
  id INTEGER PRIMARY KEY,
  participant_id INTEGER NOT NULL REFERENCES referral_participants(id),
  bot_product TEXT NOT NULL CHECK (bot_product IN ('uc','steam')),
  code TEXT NOT NULL UNIQUE,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  UNIQUE(participant_id, bot_product)
);

CREATE TABLE referral_attributions (
  id INTEGER PRIMARY KEY,
  customer_telegram_id TEXT NOT NULL,
  participant_id INTEGER NOT NULL REFERENCES referral_participants(id),
  bot_product TEXT NOT NULL CHECK (bot_product IN ('uc','steam')),
  referral_code_id INTEGER NOT NULL REFERENCES referral_codes(id),
  attributed_at TEXT NOT NULL,
  policy TEXT NOT NULL DEFAULT 'first_valid_touch',
  UNIQUE(customer_telegram_id, bot_product)
);

CREATE TABLE referral_orders (
  id INTEGER PRIMARY KEY,
  external_order_id TEXT NOT NULL UNIQUE,
  customer_telegram_id TEXT NOT NULL,
  participant_id INTEGER REFERENCES referral_participants(id),
  bot_product TEXT NOT NULL CHECK (bot_product IN ('uc','steam')),
  product_label TEXT NOT NULL,
  currency TEXT NOT NULL,
  gross_amount_minor INTEGER NOT NULL,
  verified_cost_minor INTEGER NOT NULL,
  realized_net_profit_minor INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending','verified','refunded','cancelled','reversed','rejected')),
  verified_at TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE commission_ledger (
  id INTEGER PRIMARY KEY,
  order_id INTEGER NOT NULL REFERENCES referral_orders(id),
  participant_id INTEGER NOT NULL REFERENCES referral_participants(id),
  rate_basis_points INTEGER NOT NULL,
  commission_amount_minor INTEGER NOT NULL,
  currency TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending','approved','paid_demo','reversed')),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(order_id)
);

CREATE TABLE payout_requests_demo (
  id INTEGER PRIMARY KEY,
  participant_id INTEGER NOT NULL REFERENCES referral_participants(id),
  claim_code_hash TEXT NOT NULL,
  amount_minor INTEGER NOT NULL,
  currency TEXT NOT NULL,
  method TEXT NOT NULL CHECK (method IN ('manual_demo','stars_info_only','automated_unavailable')),
  status TEXT NOT NULL CHECK (status IN ('requested','under_review','approved_demo','rejected','cancelled')),
  created_at TEXT NOT NULL
);

CREATE TABLE admin_audit_log (
  id INTEGER PRIMARY KEY,
  admin_telegram_user_id TEXT NOT NULL,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  reason TEXT NOT NULL,
  before_json TEXT,
  after_json TEXT,
  created_at TEXT NOT NULL
);
