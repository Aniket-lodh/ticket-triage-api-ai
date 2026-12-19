# Acme Cloud — Subscriptions & Payments Policy

**Document ID:** FIN-SUB-2025-02  
**Effective date:** 1 June 2025  
**Owner:** Revenue Operations  
**Applies to:** Paid subscriptions, seats, payment methods, and dunning for Acme Cloud Platform

This document defines plan lifecycle, payment methods, failed payment handling, upgrades/downgrades, and chargeback rules. Pair with **Billing, Invoices & Refunds** (`FIN-BIL-2025-02`) for refund and duplicate-charge procedures.

---

## 1. Plan catalog (first-party SaaS)

### 1.1 Self-serve plans

| Plan | Billing cadence | Typical use |
|------|-----------------|-------------|
| Starter | Monthly | Trials converting, &lt; 5 users |
| Growth | Monthly / Annual | Growing teams |
| **Pro** | Monthly / Annual | Production workloads, standard support |
| Business | Monthly / Annual | SSO, audit logs, phone support |
| Enterprise | Annual contract | MSA, custom true-up, net terms |

Prices are listed at checkout; historical price applies until plan change. **Pro monthly** is commonly **USD $49/seat/month** for the base tier (region-specific pricing may differ—use invoice line item as source of truth).

### 1.2 Seat metering

Seat-based plans bill active members on the **last day** of the billing period. Deactivated users do not count if removed before period end 23:59 UTC.

---

## 2. Subscription lifecycle

### 2.1 Activation and renewal

Monthly subscriptions renew on the **same calendar day** each month. Annual subscriptions renew at **00:00 UTC** on the anniversary date. Customers receive email **7 days** and **1 day** before annual renewal.

### 2.2 Upgrades and downgrades

**Upgrade** (e.g. Starter → **Pro**): prorated charge for remainder of period; may produce **two line items** on one invoice—this is not a duplicate if amounts differ and descriptions show proration.

**Downgrade**: takes effect next billing cycle unless Enterprise order form states otherwise. No cash refund for unused portion on monthly plans except billing errors.

### 2.3 Cancellation

Self-serve cancel stops **future** renewals; access continues through paid period end. Cancel does not auto-refund current period unless within **14-day** first-purchase window per billing refunds policy.

---

## 3. Payment methods

### 3.1 Supported instruments

Credit and debit cards (Visa, Mastercard, Amex), ACH debit (US Business+), and wire transfer (Enterprise only, by arrangement). PCI: never collect full card number in tickets—use billing portal **Update payment method**.

### 3.2 Failed charges and dunning

Failed authorization triggers **Smart Retries** on days **1, 3, 7, and 13** after failure. Customer emails send on day 1 and day 7.

After day **14** past due:

- Workspace enters **read-only** (view data, no writes).
- API returns **402 Payment Required** with header `X-Acme-Billing-State: past_due`.
- Data retained **30 days** in read-only, then scheduled deletion unless payment received or approved payment plan.

Agents may not extend past-due grace beyond **30 days** without Finance approval.

### 3.3 Updating payment method

Guide customer to **Settings → Billing → Payment method**. Successful update may trigger immediate retry of open invoice.

---

## 4. Enterprise and invoiced accounts

### 4.1 Net terms

Enterprise may use **NET-30** or **NET-45** on signed order form. Support does not renegotiate terms.

### 4.2 True-up and overage

Committed spend with quarterly true-up: overage invoiced separately. Disputes on true-up require Account Manager + Deal Desk, not standard refund matrix.

---

## 5. Chargebacks and fraud

### 5.1 Chargeback received

When issuer initiates chargeback, self-serve refunds on that payment are **blocked**. Route to `billing-fraud@acme.example`. Do not instruct customer to file chargeback while Acme refund is in progress.

### 5.2 Abuse

Accounts with refund/chargeback abuse pattern may be suspended per Trust & Safety. Support documents timeline only—no appeals in chat.

---

## 6. Support routing

| Topic | Queue | Notes |
|-------|-------|-------|
| Duplicate charge / wrong amount | Billing L1 | Requires `INV-` ID |
| Card declined / past due | Billing L1 | Portal payment update |
| Plan upgrade proration question | Billing L1 | Explain two line items |
| Enterprise true-up | Account Management | Warm transfer |
| Refund denial appeal | Billing Lead | 14-day appeal window |

---

## Revision history

| Version | Date | Summary |
|---------|------|---------|
| 2025-02 | 1 Jun 2025 | Pro plan pricing reference; dunning 402 header |