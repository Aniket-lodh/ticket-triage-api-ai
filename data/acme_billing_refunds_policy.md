# Acme Cloud — Billing, Invoices & Refunds Policy

**Document ID:** FIN-BIL-2025-02  
**Effective date:** 1 June 2025  
**Owner:** Revenue Operations  
**Applies to:** All workspaces billed by Acme as merchant of record (MOR)

This document governs how Customer Support and Billing Operations handle invoices, line-item charges, refunds, credits, and payment disputes. It supplements the Global Support Handbook; **where this document is more specific on billing, it prevails**.

---

## 1. Definitions

### 1.1 Invoice and charge identifiers

Every card charge and wire allocation posts an **invoice** in the billing console. Customers must cite **invoice ID** (format `INV-####`) and amount in dispute. Subscription charges appear as line items with plan name (e.g. **Pro**, **Business**, **Enterprise**).

### 1.2 Merchant of record

Acme is MOR for first-party SaaS plans and Acme-branded hardware invoices. Marketplace publisher charges are **not** covered here—route to Marketplace Ops unless the receipt shows Acme, Inc. as seller.

### 1.3 Billing error

A billing error is an incorrect duplicate post, wrong amount, wrong plan tier, or tax applied in error—not dissatisfaction with product fit.

---

## 2. Refund eligibility

### 2.1 First-time monthly subscription purchase

New customers on **monthly** plans (Starter, Growth, **Pro**, Business monthly) may request a **full refund within 14 calendar days** of the first successful charge on that plan. The refund window starts at charge timestamp (UTC). Add-ons purchased the same day count if bundled on the same invoice.

### 2.2 Renewals and annual contracts

**Renewal** charges are non-refundable except where law requires otherwise. **Annual** prepaid contracts are not prorated for early cancellation unless the order form or EU/UK consumer rules apply. Agents must not promise partial months on annual plans without Billing Lead approval.

### 2.3 EU and UK consumers

For B2C accounts in EU/UK, invoke Legal playbook `EU_CONSUMER_REFUND` before denying statutory rights. Support may not interpret statute—escalate when customer cites cooling-off or local consumer law.

---

## 3. Duplicate charges and double billing

### 3.1 Customer report requirements

For duplicate charge claims, collect: invoice ID (`INV-####`), date(s) shown on statement, amount per charge, last four digits of payment method, and whether customer upgraded or changed plan within 48 hours of the duplicate.

### 3.2 Investigation

Verify in **Stripe** (Ledger → Payment) for duplicate `payment_intent` or duplicate invoice finalize events. Common root causes: double webhook delivery, concurrent plan upgrade + proration, or customer retry after timeout.

### 3.3 Resolution SLA

Confirmed duplicate line items on the **same invoice** or two invoices for the **same service period** on the same payment method: issue full refund of the erroneous amount within **3 business days**. Send confirmation email with refund ID. No manager approval required if duplicate is verified in Stripe and amount ≤ **$500**.

### 3.4 Pro plan duplicate example

A **Pro** plan list price of **$49/month** appearing twice for one billing period on invoice **INV-8842** (or any `INV-` ID) after a single upgrade event is treated as a billing error; refund the duplicate **$49** once ledger confirms two captures for one period.

---

## 4. Refund approval matrix

| Scenario | Agent authority | SLA |
|----------|-----------------|-----|
| Courtesy credit (goodwill, no cash) | Up to **$50** without approval | Same business day |
| Cash refund ≤ **$500**, verified billing error | Billing agent | 3 business days |
| Cash refund **$500–$2,500** | Billing Lead + note in Salesforce | 5 business days |
| Cash refund **> $2,500** | Director, Revenue + Fraud if account < 30 days | 7 business days |
| Chargeback received | Freeze self-serve refund; Billing Ops only | Per chargeback workflow |

Refunds return to original payment method unless Compliance approves alternate payout.

---

## 5. Invoices, PDFs, and tax display

### 5.1 Invoice availability

PDF and line-item detail appear in **Billing → Invoices** within **24 hours** of successful charge. If missing after 24 hours, open ticket `BILL-INV-DELAY`.

### 5.2 Tax IDs

VAT, GST, QST, and ABN must be saved under **Billing → Tax profile** before the charge captures to print on invoice. Retroactive reissue with corrected tax ID limited to **90 days**; older requests need Finance.

### 5.3 Charge disputes (amount correct, customer disagrees with service)

When the invoice amount matches contracted price but customer disputes value: do **not** refund without approval. Offer credit per section 4 or escalate to Customer Success. Distinguish from billing errors in section 3.

---

## 6. Credits vs refunds

**Credits** apply to future invoices and expire **12 months** if unused. **Refunds** return funds to the payment method. Customers asking to “undo” a charge in the current period: prefer refund for true duplicates; use credit only when customer accepts wallet balance.

---

## 7. Communication templates (agents)

### 7.1 Duplicate confirmed

Acknowledge invoice ID, state duplicate verified, refund amount and **3 business day** timeline, and that the customer will receive email from `billing@acme.example`.

### 7.2 More information needed

Request invoice ID, duplicate amounts, and screenshots of statement if last four digits do not match account.

---

## Revision history

| Version | Date | Summary |
|---------|------|---------|
| 2025-02 | 1 Jun 2025 | Pro plan duplicate examples; INV-ID dispute requirements |