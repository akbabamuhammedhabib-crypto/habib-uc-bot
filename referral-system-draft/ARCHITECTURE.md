# HABIB COMMUNITY — Shared referral foundation

Status: draft branch only; not connected to production.

## Architecture
- One logical commission ledger is shared by the UC and Steam bot integrations.
- Each bot keeps its own product identifier (`uc` / `steam`) and external order ID.
- Referral attribution is stored per customer and product; the first valid attribution is retained.
- Both bots send order facts to the same future service/API. They must not calculate or directly edit balances independently.
- The website reads the same service and scopes a partner's cashbox to the authenticated Telegram account.

## Commission calculation
- Store amounts as integer minor units (USD cents), never floating-point values.
- Eligible net profit = verified sale amount minus verified acquisition cost and approved direct costs.
- Commission = max(0, eligible net profit) × the active product-specific rate.
- Rate is stored in basis points and is configurable by an authorized administrator.
- Create one ledger entry per order; refunds/reversals create auditable reversals rather than silently editing history.
- No minimum positive-profit threshold is assumed in this draft.

## Cashbox and payout details
- Partners may see only their own balance, orders and payout-request history.
- Admin access is role-checked and audited.
- IBAN/account-holder data is not stored in plaintext. The application must encrypt it before persistence; only ciphertext and a masked last-four display are stored.
- Never collect card numbers, CVV, bank passwords, login codes or one-time verification codes.
- Payout requests in this stage are demo records only; no bank transfer, Stars transfer or payment execution is implemented.

## Bot integration contract
Each bot supplies: product, immutable external order ID, customer Telegram ID, product label, currency, gross amount in minor units, verified cost in minor units, and order status. Referral participant/code are resolved server-side from the stored attribution, not trusted from a customer-submitted amount or arbitrary callback data.

## Rollout gates
1. Review schema and commission policy.
2. Implement and test shared API/database in isolated development.
3. Add UC adapter and Steam adapter in their own draft branches.
4. Add authenticated website views and admin audit controls.
5. Security/privacy review and adult/legal review before any real payout.
6. Production deployment only after explicit approval.

No live bot, website, payment provider or production database is modified by this draft.
