# Acme Cloud Platform — Global Customer Support Policy Handbook

**Document ID:** SUP-HBK-2025-04  
**Effective date:** 1 April 2025  
**Owner:** Customer Experience Operations  
**Applies to:** All paid and trial workspaces unless a signed Enterprise Addendum states otherwise  

This handbook is the authoritative guide for frontline agents, tier-2 specialists, and on-call engineers when responding to customer inquiries across email, in-app chat, phone, and the developer portal. When policy conflicts with local law, **law prevails**; escalate to Legal before promising outcomes that differ from this document.

---

## 1. Scope, definitions, and customer tiers

### 1.1 Product scope

Acme Cloud Platform (“ACP”) includes the web console, REST and Graph APIs, event webhooks, SSO, audit logs, and optional physical edge kits sold as add-ons. Marketplace listings from third-party publishers are governed by publisher terms; Acme mediates billing disputes only when Acme is the merchant of record.

### 1.2 Support tiers

| Tier | Plans | Channels | Initial response SLA (business hours) | 24×7 paging |
|------|-------|----------|--------------------------------------|-------------|
| Standard | Free, Starter, Growth | Email, chat | 1 business day | No |
| Business | Business monthly/annual | Email, chat, phone queue | 8 business hours | Sev-1 only for production API |
| Enterprise | Contract + MSA | Named CSM, priority queue, phone | 4 business hours | Yes, per incident matrix |
| Reseller | Partner-sold seats | Partner first line; Acme L2 on escalation | Per partner agreement | Per contract |

“Business hours” means Monday–Friday 09:00–18:00 in the customer’s **billing country timezone**, excluding Acme-observed holidays published on the internal wiki.

### 1.3 Severity definitions (technical)

| Severity | Customer impact | Examples | Target update cadence |
|----------|-----------------|----------|------------------------|
| Sev-1 Critical | Production API or console unusable for many users; data loss suspected | >5% error rate on core endpoints for 15+ minutes; regional outage | Every 30 minutes until mitigated |
| Sev-2 Major | Important feature degraded; workaround exists | Webhook delivery delay >1 hour; SSO misconfiguration blocking login for one IdP | Every 4 business hours |
| Sev-3 Minor | Single-tenant issue; no broad outage | One workspace sync stuck; UI bug in reports | Next business day |
| Sev-4 Request | How-to, docs, feature ask | Rate limit questions; export format | Per tier SLA |

For production API errors affecting **more than 5% of requests over 15 minutes**, classify severity as **critical (Sev-1)** and page the on-call engineer immediately. Customers reporting `HTTP 500` on core endpoints should receive status page links and an ETA when known.

---

## 2. Billing, subscriptions, and refunds

### 2.1 Plans and renewal

Monthly plans renew on the calendar day of original purchase. Annual plans renew at 00:00 UTC on the anniversary date. Seat-based plans bill for **active users** as of the last day of each billing period, using the count in the admin console.

Customers on monthly plans may request a **full refund within 14 days** of the initial purchase. Renewal charges are non-refundable unless required by local law. Partial refunds for unused time are not offered on annual contracts except where statute mandates proration (EU/UK consumers: follow Legal macro `EU_CONSUMER_REFUND`).

### 2.2 Invoices, taxes, and disputes

All invoices are available in the billing portal within 24 hours of charge. Tax IDs (VAT, GST, ABN) must be on file **before** the charge date to appear on the PDF; retroactive invoice reissue is limited to **90 days**.

Charge disputes must include the invoice ID and the amount in question. Billing agents may issue a one-time courtesy credit up to **$50** without manager approval. Credits above $50 or any cash refund require billing lead approval; refunds above **$500** require director approval and fraud review if the account is younger than 30 days.

Duplicate charges on the same invoice line are treated as billing errors: verify in Stripe ledger, issue refund within **3 business days**, and document the root cause (double webhook, race on upgrade, etc.).

### 2.3 Failed payments and dunning

Failed card charges enter a 14-day dunning cycle: retry at days 1, 3, 7, and 13. After day 14, the workspace moves to **read-only** mode; API writes return `402 Payment Required` with header `X-Acme-Billing-State: past_due`. Data retention in read-only is **30 days**, then scheduled deletion per the data retention policy unless the customer pays or signs a payment plan.

Do not promise extension of read-only beyond 30 days without Finance approval.

### 2.4 Enterprise and custom contracts

Enterprise customers may have net-30 invoicing, committed spend, and custom true-up clauses. Never quote non-standard refund terms; refer to the signed order form. Expansion requests mid-term are handled by Account Management, not support—warm-transfer after collecting business contact.

---

## 3. Account access, identity, and security

### 3.1 Self-service account recovery

Password resets are self-serve via the account portal. Magic links expire after **15 minutes** and are single-use. If the customer no longer has access to their email on file, identity verification is required: government-issued photo ID plus **last four digits** of the payment method or last successful invoice amount (within $1 tolerance).

For accounts with SSO enforced, password reset is disabled; the customer must use their corporate IdP. If the IdP is misconfigured, treat as **Sev-2** when all users in the workspace are blocked.

### 3.2 Role changes and admin lockout

Workspace owners can promote members to admin. If all admins are locked out, L2 may restore a single owner after verification per section 3.1 **and** a live video call for Enterprise, or ticket from the domain-matching email on the contract for Business.

### 3.3 Account deletion and data export

Account deletion requests are processed within **30 days**. The customer receives a confirmation email with a cancellation link valid for **7 days**. Export of user data (JSON bundle of profile, audit metadata, and object manifests) is available for **7 days** after deletion is confirmed. Backups in cold storage are purged within **90 days**; litigation holds override deletion.

### 3.4 Security incidents affecting customers

Suspected credential stuffing, leaked API keys, or unauthorized workspace access must be routed to **Security Operations** within 15 minutes. Agents must not ask customers to paste secrets in tickets; instruct them to rotate keys in the console and use secure upload for one-time forensic bundles.

---

## 4. Technical support and developer experience

### 4.1 Supported environments

Officially supported client SDKs are listed on docs.acme.example/sdks. Community libraries are best-effort. API versions follow dated releases (`2024-11-01`); sunset notices post **12 months** before removal.

### 4.2 Rate limits and errors

Standard rate limits are 600 requests per minute per API key unless the workspace has a signed limit increase. Rate limit responses use `429 Too Many Requests` with `Retry-After`. Customers should implement exponential backoff with jitter.

Common HTTP status mapping for agents:

```text
200-299  Success
400      Validation or malformed JSON — ask for request id from response body
401      Invalid or revoked API key — rotation workflow in console
402      Billing past_due — route to billing after technical confirmation
403      Insufficient scope on key or SSO policy block
404      Resource not found or wrong workspace id
409      Idempotency conflict — safe to retry with same Idempotency-Key
429      Rate limited — backoff, consider limit increase ticket
500-599  Platform error — open incident if widespread; collect X-Request-Id
```

### 4.3 Beta and preview features

Beta features are provided **as-is**; bugs in beta may be fixed in the next release without hotfix SLA. Do not commit timelines for GA. Preview APIs may log payloads for quality review; inform Enterprise customers if their contract restricts telemetry.

### 4.4 Webhooks and integrations

Webhook delivery retries for **72 hours** with exponential backoff. Permanent failure after exhaustion surfaces in the console dead-letter queue. Customers must return `2xx` within **10 seconds**; longer processing should use async ack pattern documented in the integration guide.

---

## 5. Incident management and communications

### 5.1 Internal workflow

On-call receives pages via PagerDuty for Sev-1 and Sev-2 during nights and weekends for Business and Enterprise API entitlements. Support creates an internal incident record within **10 minutes** of confirmed customer impact linking affected regions, error budgets burned, and customer ticket IDs.

### 5.2 Customer-facing status

Public updates go to status.acme.example. Agents may link the active incident component; do not speculate on root cause until Engineering posts the preliminary summary.

### 5.3 Post-incident credits

Service credits for SLA breaches are calculated automatically for Enterprise from the contract SLA appendix. Standard and Business tiers receive goodwill credits only per Credit Matrix (internal); maximum **one month** of subscription fee unless Legal approves otherwise.

---

## 6. Shipping and hardware add-ons

Hardware add-ons (edge sensors, kiosk kits) ship within **5 business days** in the US after payment clears. International shipments may take **10–21 business days** excluding customs delays. Customers receive tracking via email when the carrier accepts the package.

Lost packages must be reported within **14 days** of the marked delivery date to qualify for reshipment. Damaged hardware requires photos of packaging and device serial within **7 days**. RMA labels are issued within 2 business days after approval.

Cross-border returns may incur duties; billing absorbs duties only when Acme shipped to the wrong address documented in the warehouse scan.

---

## 7. Prohibited conduct and escalations to Trust & Safety

Support may restrict or terminate service for abuse: harassment of staff, phishing using Acme branding, crypto mining on trial tiers, or circumvention of export controls. Two warnings are not required for zero-tolerance violations (threats, hate speech). Route to Trust & Safety with ticket tag `T&S` and do not continue argumentative exchanges.

Chargeback abuse (filing disputes after receiving refund) triggers automatic account suspension pending billing investigation.

---

## 8. Privacy, compliance, and data subject requests

GDPR/CCPA requests (access, delete, restrict) must be acknowledged within **72 hours** and completed within **30 days** unless extended by law. Verify requester identity using the same standards as section 3.1. Do not delete billing records required for tax retention.

Subprocessors are listed at trust.acme.example/subprocessors. Enterprise customers with DPAs may require subprocessors notification—use template `DPA_SUBPROCESSOR_NOTICE`.

HIPAA-aligned workspaces (BAA signed) must not have PHI pasted in tickets. Use the secure message channel in the compliance console.

---

## 9. Quality standards for agent responses

Every reply should: (1) acknowledge the customer’s goal, (2) cite applicable policy section by name when giving a decision, (3) state next steps and realistic timelines, (4) offer human escalation when automation or policy blocks the ask. Use plain language; avoid internal codenames.

For refund denials, include the appeal path: reply to the ticket within **14 days** for supervisor review.

---

## 10. Quick reference — routing cheatsheet

| Customer topic | Primary queue | Escalate when |
|----------------|---------------|---------------|
| Duplicate charge / refund | Billing | >$500, fraud flags, enterprise contract |
| Password / SSO | Account L2 | SSO outage, no admins left |
| API 5xx widespread | Incident + DevRel | Sev-1 criteria met |
| Webhook backlog | Integrations L2 | >10k dead letters |
| Hardware lost/damaged | Logistics | International customs hold >30 days |
| GDPR delete | Privacy ops | BAA workspace, legal hold |

---

## Revision history

| Version | Date | Summary |
|---------|------|---------|
| 2025-04 | 1 Apr 2025 | Annual refresh; neural-search pilot wording; EU refund macro reference |
| 2024-11 | 15 Nov 2024 | Webhook dead-letter console; Sev-1 threshold clarified |

*End of handbook.*
