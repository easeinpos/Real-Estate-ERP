# Domain Model

The real-estate domain (brief §3) is modelled as Frappe DocTypes. Where ERPNext
already ships an equivalent, we **extend** it rather than reinvent it; net-new
concepts become custom DocTypes in the `reps` app under the modules
**Real Estate**, **Sales**, **Collection** and **Property**.

Legend: 🟢 implemented as a concrete DocType in this repo · 🟡 specified here,
scaffolding pending · 🔵 extends a stock ERPNext DocType.

## Customers, leads & people

| DocType | Base | Key fields |
| --- | --- | --- |
| Customer / Applicant 🔵 | ERPNext `Customer` | name, father/husband name, **CNIC**/Emirates ID, mobile, address, nationality, occupation, KYC docs, photo |
| Nominee 🟡 | child of Booking/Customer | name, relationship (S/O–D/O–W/O), CNIC, phone, address |
| Lead 🔵 | ERPNext `Lead` | source, score, assignment, pipeline stage |
| Opportunity 🔵 | ERPNext `Opportunity` | prospect → customer conversion |
| Dealer / Distributor / Agent 🟡 | new | commission terms, scoped pipeline, token allocation |
| Staff / Employee 🔵 | ERPNext `Employee` | for Agencies HR & commissions |

## Projects & inventory

| DocType | Base | Key fields |
| --- | --- | --- |
| Project 🟡 | new | name, location/coordinates, type, phases/blocks, towers/floors, status, linked company + bank accounts |
| Unit / Inventory Item 🔵 | ERPNext `Item` | unit no., floor, block, category (Commercial/Residential/Shop/Apartment/Office/ShowRoom/Villa/Parking), size (sqft/sqm), rate-per-size, standard price, **status** (Available / Token / Booked / Sold / Possession / Cancelled / Transferred), geo |

## Sales & collection (the Builders core)

| DocType | Base | Key fields |
| --- | --- | --- |
| Token 🟡 | new | unit, token money, expiry, conversion-to-booking |
| **Booking** 🟢 | new | customer + unit + project + currency + pricing (standard/discount/net) + **Payment Schedule** child table |
| **Payment Schedule Item** 🟢 | child of Booking | sequence, payment type, label, due date, **due amount, paid amount, paid date, reference, outstanding, status** |
| Payment Plan 🟡 | new / template | reusable installment-plan template per project |
| Receipt / Payment Voucher 🔵 | ERPNext `Payment Entry` | mode (Cash/Bank/Online/Cheque), bank account, reference, image, e-receipt |
| Journal / Clearing Voucher 🔵 | ERPNext `Journal Entry` | explicit DR/CR lines, project dimension |
| Notice 🟡 | new | level (Demand/Reminder/Final), outstanding breakdown, delivery log |

The two 🟢 DocTypes are included as concrete JSON in
`backend/apps/reps/reps/real_estate/doctype/` to make the persistence mapping
explicit; the engine in `reps.core` produces exactly the child-row shape the
`Payment Schedule Item` table stores.

## Property management (Phase 2)

| DocType | Base | Notes |
| --- | --- | --- |
| Rental Agreement / Lease 🟡 | new | tenant, unit, term, rent, deposit, escalation, renewal, Ejari/registration fields |
| Tenant (occupant) 🟡 | new | occupant profile + communications |
| Facility / Maintenance 🟡 | new | requests, work orders |

## Purchasing & stock (Property vertical)

| DocType | Base |
| --- | --- |
| Supplier 🔵 | ERPNext `Supplier` |
| Purchase Order 🔵 | ERPNext `Purchase Order` |
| Store / Inventory 🔵 | ERPNext `Stock` / `Warehouse` |
| Bill 🔵 | ERPNext `Purchase Invoice` |

## Field-level notes that matter

- **Money** is stored in major units on Frappe Currency fields, but every
  computation flows through `reps.core.money.Money` (integer minor units) so
  rounding is exact and reconciliation holds to the last paisa/fils.
- **CNIC** is stored normalized (13 digits) and rendered `xxxxx-xxxxxxx-x`;
  **Emirates ID** is Luhn-validated and rendered `784-YYYY-NNNNNNN-C`.
- **Status enums** for Unit and Payment Schedule Item mirror the reference UI
  exactly so list views and documents match the samples.
