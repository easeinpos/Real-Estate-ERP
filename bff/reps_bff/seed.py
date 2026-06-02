"""Demo data so the platform is usable the moment it boots.

Two tenants prove multi-tenancy + isolation and the two markets:
  * ``gfs``     — GFS Builders (Pakistan, PKR, Builders vertical)
  * ``skyline`` — Skyline Realty (UAE, AED, Agencies + Property)
Plus a platform super-admin. All demo passwords are ``demo1234``.
"""

from __future__ import annotations

from datetime import date

from reps.api.bookings import plan_from_payload
from reps.core.collection import Payment, PaymentMode, apply_payment
from reps.core.money import Money
from reps.core.payment_schedule import generate_schedule

from .auth import PLATFORM_TENANT, hash_password
from .backend.base import (
    Bank,
    Booking,
    Branding,
    Customer,
    Plan,
    Project,
    Tenant,
    Unit,
    User,
)
from .backend.memory import InMemoryBackend
from .rbac import (
    ACCOUNTS_OFFICER,
    COLLECTION_OFFICER,
    CUSTOMER,
    MANAGER,
    SALES_OFFICER,
    SUPER_ADMIN,
    TENANT_ADMIN,
)
from .services.bookings import _lines_to_stored, _normalize_plan

DEMO_PASSWORD = "demo1234"


def _u(tenant_id, username, name, roles, customer_id=None) -> User:
    return User(
        tenant_id=tenant_id,
        username=username,
        password_hash=hash_password(DEMO_PASSWORD),
        display_name=name,
        roles=roles,
        customer_id=customer_id,
    )


def _seed_booking(scope, *, booking_no, customer_id, project_id, unit_id, currency,
                  plan_payload, payments) -> Booking:
    plan = plan_from_payload(_normalize_plan(plan_payload))
    schedule = generate_schedule(plan)
    for p in payments:
        schedule = apply_payment(schedule, p).schedule
    booking = Booking(
        id=scope.next_id("BK"),
        tenant_id=scope.tenant_id,
        booking_no=booking_no,
        customer_id=customer_id,
        project_id=project_id,
        unit_id=unit_id,
        currency=currency,
        standard_minor=plan.standard_price.minor,
        discount_minor=plan.discount.minor,
        net_minor=schedule.total_due.minor,
        status="Active",
        plan=_normalize_plan(plan_payload),
        lines=_lines_to_stored(schedule),
        created_on=date.today().isoformat(),
        created_by="system",
    )
    scope.create_booking(booking)
    return booking


def seed_demo(backend: InMemoryBackend) -> None:
    # ---- billing plans (operator catalogue, priced in AED) ----
    backend.add_plan(Plan("starter", "Starter", ("builders",), 19900, "AED", 5))
    backend.add_plan(Plan("growth", "Growth", ("builders", "agencies"), 39900, "AED", 15))
    backend.add_plan(Plan("enterprise", "Enterprise", ("builders", "agencies", "property"), 79900, "AED", 50))

    # ---- platform super-admin ----
    backend.add_platform_user(
        User(PLATFORM_TENANT, "owner", hash_password(DEMO_PASSWORD), "Platform Operator", (SUPER_ADMIN,))
    )

    _seed_gfs(backend)
    _seed_skyline(backend)


def _seed_gfs(backend: InMemoryBackend) -> None:
    tenant = Tenant(
        id="gfs",
        name="GFS Builders",
        country="PK",
        currency="PKR",
        default_locale="en",
        verticals=("builders",),
        branding=Branding(
            company_name="GFS Builders & Developers",
            lockup="DEALS ABAAD · GFS Builders",
            tagline="کے آپ کے خوابوں کو آباد",
            primary_color="#0f766e",
            banks=[
                Bank("Meezan Bank", "GFS Builders", "PK36MEZN0001230112345678"),
                Bank("Bank Al Habib", "GFS Builders", "PK24BAHL0099001234567890"),
                Bank("Faysal Bank", "GFS Builders", "PK70FAYS0012345678901234"),
            ],
        ),
        plan_id="growth",
        seats=15,
        created_on="2026-01-10",
    )
    backend.add_tenant(tenant)
    scope = backend.scope("gfs")

    customer = Customer(
        id=scope.next_id("CUST"),
        tenant_id="gfs",
        name="Khalid Mehmood",
        father_name="Abdul Mehmood",
        cnic="42101-1234567-8",
        mobile="+923012345678",
        address="House 12, Block 7, Gulshan-e-Iqbal, Karachi",
        nationality="Pakistani",
        occupation="Business",
    )
    scope.create_customer(customer)

    for user in [
        _u("gfs", "admin", "Asad (Admin)", (TENANT_ADMIN,)),
        _u("gfs", "sara", "Sara (Sales)", (SALES_OFFICER,)),
        _u("gfs", "ali", "Ali (Accounts)", (ACCOUNTS_OFFICER,)),
        _u("gfs", "imran", "Imran (Manager)", (MANAGER,)),
        _u("gfs", "kamran", "Kamran (Collection)", (COLLECTION_OFFICER,)),
        _u("gfs", "khalid", "Khalid (Customer)", (CUSTOMER,), customer_id=customer.id),
    ]:
        scope.add_user(user)

    project = Project(
        id=scope.next_id("PRJ"),
        tenant_id="gfs",
        name="GFS Kapra Market — North Town Phase-I",
        location="North Town, Karachi",
        type="Mixed Use",
    )
    scope.create_project(project)

    units = [
        ("TEST-0001", "Commercial", "Ground", 1000, 1_000_000, "Available"),
        ("SHOP-12", "Shop", "Ground", 800, 800_000, "Available"),
        ("OFF-3", "Office", "3rd", 1200, 1_500_000, "Available"),
        ("APT-9", "Apartment", "9th", 1500, 4_500_000, "Available"),
    ]
    unit_ids = {}
    for unit_no, cat, floor, size, price, status in units:
        u = Unit(
            id=scope.next_id("UNIT"),
            tenant_id="gfs",
            project_id=project.id,
            unit_no=unit_no,
            category=cat,
            floor=floor,
            size=size,
            size_unit="sqft",
            rate_minor=Money.of(str(price // size), "PKR").minor,
            standard_price_minor=Money.of(str(price), "PKR").minor,
            status=status,
        )
        scope.create_unit(u)
        unit_ids[unit_no] = u.id

    # The reference booking test-0001, with booking money + first installment paid
    # and a back-dated start so later installments are overdue (drives Collection).
    plan_payload = {
        "booking_date": "2025-01-15",
        "currency": "PKR",
        "standard_price": "1000000",
        "discount": "100000",
        "booking_money": "20000",
        "installment_count": 29,
        "first_installment_date": "2025-02-10",
        "due_day": 10,
        "possession_amount": "10000",
        "possession_date": "2028-09-10",
    }
    _seed_booking(
        scope,
        booking_no="test-0001",
        customer_id=customer.id,
        project_id=project.id,
        unit_id=unit_ids["TEST-0001"],
        currency="PKR",
        plan_payload=plan_payload,
        payments=[
            Payment(Money.of("50000", "PKR"), date(2025, 2, 10), PaymentMode.CASH, reference="CASH-001"),
        ],
    )
    # Mark the booked unit accordingly.
    booked = scope.get_unit(unit_ids["TEST-0001"])
    booked.status = "Booked"
    scope.update_unit(booked)


def _seed_skyline(backend: InMemoryBackend) -> None:
    tenant = Tenant(
        id="skyline",
        name="Skyline Realty",
        country="AE",
        currency="AED",
        default_locale="en",
        verticals=("agencies", "property"),
        branding=Branding(
            company_name="Skyline Realty LLC",
            lockup="SKYLINE REALTY",
            tagline="Dubai — Property & Brokerage",
            primary_color="#1d4ed8",
            banks=[Bank("Emirates NBD", "Skyline Realty LLC", "AE070331234567890123456")],
        ),
        plan_id="enterprise",
        seats=50,
        created_on="2026-02-01",
    )
    backend.add_tenant(tenant)
    scope = backend.scope("skyline")

    customer = Customer(
        id=scope.next_id("CUST"),
        tenant_id="skyline",
        name="Aisha Al Mansoori",
        cnic="784-1990-1234567-1",  # Emirates ID
        mobile="+971501234567",
        address="Marina Walk, Dubai",
        nationality="Emirati",
    )
    scope.create_customer(customer)

    for user in [
        _u("skyline", "admin", "Omar (Admin)", (TENANT_ADMIN,)),
        _u("skyline", "agent", "Layla (Agent)", (SALES_OFFICER,)),
    ]:
        scope.add_user(user)

    project = Project(
        id=scope.next_id("PRJ"),
        tenant_id="skyline",
        name="Marina Heights",
        location="Dubai Marina",
        type="Residential",
    )
    scope.create_project(project)

    unit = Unit(
        id=scope.next_id("UNIT"),
        tenant_id="skyline",
        project_id=project.id,
        unit_no="MH-1801",
        category="Apartment",
        floor="18th",
        size=110,
        size_unit="sqm",
        rate_minor=Money.of("4545", "AED").minor,
        standard_price_minor=Money.of("500000", "AED").minor,
        status="Available",
    )
    scope.create_unit(unit)

    _seed_booking(
        scope,
        booking_no="SKY-0001",
        customer_id=customer.id,
        project_id=project.id,
        unit_id=unit.id,
        currency="AED",
        plan_payload={
            "booking_date": "2025-06-01",
            "currency": "AED",
            "standard_price": "500000",
            "booking_money": "50000",
            "installment_count": 9,
            "first_installment_date": "2025-07-05",
            "due_day": 5,
        },
        payments=[],
    )
    unit.status = "Booked"
    scope.update_unit(unit)
