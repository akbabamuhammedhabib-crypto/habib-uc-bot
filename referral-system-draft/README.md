# HABIB COMMUNITY Referral System — Draft Only

> STATUS: DESIGN / DEMO ONLY. This branch is isolated from production. Nothing here is connected to either Telegram bot, the live website, payment providers, bank accounts, or real payouts.

## Scope
A shared referral system for the HABIB UC bot and HABIB Steam Code bot, with one commission account per Telegram user.

## Core flow
1. Admin reviews a referral-program application.
2. Approved participant receives a unique referral code and share URL for each bot (same participant identity, bot-specific tracking).
3. A customer opens a referral deep link. The bot records the referral attribution before showing the product catalogue.
4. The customer selects a product. The bot opens the matching product/checkout screen with the referral attribution preserved; the customer must review and confirm the exact product and price.
5. The order is marked eligible only after payment/order completion is independently verified and refund/chargeback checks pass.
6. The commission ledger calculates the participant's share from realized net profit, not gross sale price.
7. Participant sees only their own referral and commission records. Admin can review all records.

## Commission rules (configurable; not final commercial terms)
- No minimum net-profit threshold per order: any positive realized net profit may qualify.
- No commission when realized net profit is zero or negative.
- Rate is an admin-configurable percentage of realized net profit. Initial demo examples may use 10%, but this is not a final rate.
- Commission is pending until order verification and refund checks complete.
- One order can be attributed to only one participant. Duplicate/replayed order IDs are rejected.
- Self-referrals, test orders, cancelled/refunded orders, suspicious duplicates and manual adjustments require review and do not automatically earn commission.
- The attribution policy (first-touch vs last-touch) must be disclosed and fixed before launch. Draft default: first valid referral recorded for a customer.
- Partner/Turan and owner profit splits must be configured separately and must never be deducted twice.

## Application and proof
- Telegram numeric user ID is the stable account identifier; username may change.
- Profile photo is not required. Avoid collecting unnecessary personal data.
- A screenshot/video can support an application but is not proof of a completed purchase. The authoritative evidence is the order/referral record.
- Any screenshot must hide unrelated users' messages and personal information.
- Admin statuses: pending, approved, rejected, paused, suspended.
- Participant labels: 🤑 active/earning; 💔 paused or inactive; 🟢 new approved activity. Labels must have text alternatives for accessibility.

## Participant dashboard
- Personal code and copyable share links for UC and Steam bots.
- Clicks/starts, referred customers, eligible completed orders.
- Pending, approved, paid and reversed commission totals.
- Order history with masked customer identifiers.
- Payout request status and published payout schedule (demo only until legal/payment review).

## Admin dashboard
- Application review queue.
- Search by Telegram ID, referral code, order ID and bot.
- Referral attribution and order verification.
- Net-profit inputs with auditable cost breakdown.
- Configurable commission rate and effective date.
- Pending/approved/reversed ledger entries.
- Admin audit log; every adjustment records actor, reason, timestamp and before/after values.
- Exportable reports without exposing bank credentials.

## Private "cashbox" area
- Each participant can view only their own balance and ledger.
- Admin can view all participants.
- A generated one-time claim/reference code may be used to identify a payout request. It is NOT a bank-card PIN, account password, or payment credential.
- Never store card PINs, CVVs, online-banking passwords, SMS codes, Telegram login codes, or full card data.
- Do not ask users to upload bank-card photos.
- Real payout providers, eligibility, age/guardian requirements, tax and cross-border transfer rules require review before activation.

## Payment methods
- Demo UI may display "Manual payout" and "Automated payout — unavailable in demo".
- Telegram Stars can only be used where Telegram's official Stars/affiliate rules support the exact purchase flow; do not represent Stars as a universal cash-out method.
- No real transfers or automatic payment execution in this draft.

## Security requirements
- Referral codes must be random/unique and not expose Telegram IDs.
- Validate order IDs server-side; never trust client-submitted profit or commission values.
- Use idempotency keys for order events.
- Apply role-based access control to admin and participant views.
- Store only necessary data; protect Telegram IDs and order metadata.
- Rate-limit code creation and application submissions.
- Record consent to campaign terms and their version.
- Provide an appeal/contact route for rejected or adjusted commissions.

## Launch checklist
- [ ] Confirm commission percentage and partner/owner split.
- [ ] Confirm eligible products and minimum customer purchase (current proposal: 300 UC; Steam minimum to be defined).
- [ ] Confirm attribution window and first-touch/last-touch policy.
- [ ] Confirm refund/chargeback hold period.
- [ ] Review local law, consumer disclosures, taxes, payment provider terms and guardian involvement.
- [ ] Security review and tests for duplicate/self-referrals.
- [ ] Separate staging environment and test bot tokens.
- [ ] Explicit owner approval before any production integration.
