# ADR-0002: Multi-tenancy via Frappe multi-site

- **Status:** Accepted
- **Context:** Brief §2.2 requires many tenants on one platform with **strict
  data isolation**, and §12 makes "Tenant A cannot read Tenant B data through any
  endpoint" an acceptance criterion. Frappe supports both multi-site (one
  database/site per tenant) and single-site with company/row scoping.

## Decision

Adopt **Frappe multi-site: one site per tenant**. The BFF resolves the tenant
from the authenticated session and routes to that tenant's site; it is
structurally incapable of addressing another tenant's site.

## Alternatives considered

| Model | Isolation | Per-tenant cost | Blast radius |
| --- | --- | --- | --- |
| **Multi-site (chosen)** | Hard (separate DB + files) | Higher | One tenant |
| Single-site, company-scoped + tenant_id | Soft (filters/permissions) | Lower | Potentially all |

A single shared site is cheaper per tenant but makes isolation a property of
*every query being filtered correctly* — one missed filter leaks across tenants.
Multi-site makes isolation a property of the *infrastructure*, which is far
easier to prove and audit.

## Consequences

- Higher per-tenant overhead (site provisioning, migrations run per site,
  background workers shared across sites). Acceptable for an ERP where tenant
  count is moderate and data sensitivity (financial, PII) is high.
- Per-tenant branding, company/bank accounts, projects, users and document
  templates fall out naturally — they are simply that site's data.
- The super-admin console provisions/suspends sites and pushes app/template
  updates across them; migrations are orchestrated per site.
- Tenant-isolation tests assert that no BFF endpoint, given Tenant A's session,
  can read Tenant B's site — the first integration test we add with the BFF.
