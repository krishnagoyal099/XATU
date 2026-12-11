"""Northstar Software Solutions fictional demo dataset.

Includes structured entity/relationship definitions and the five sample
markdown documents referenced in the specification (§9).
"""

from __future__ import annotations

# --- Canonical workspace identity -------------------------------------------

WORKSPACE_NAME = "Northstar Software Solutions"
DEMO_DISCLOSURE = (
    "Fictional demo data for hackathon demonstration. "
    "Not based on any real organization."
)

# --- Entities --------------------------------------------------------------

PEOPLE = [
    ("Rahul Sharma", "Senior Backend Engineer", "Platform"),
    ("Priya Mehta", "Engineering Manager", "Engineering"),
    ("Arjun Verma", "DevOps Engineer", "Platform"),
    ("Neha Singh", "Product Manager", "Product"),
    ("Karan Patel", "Backend Engineer", "Platform"),
]

PROJECTS = [
    ("Payment Migration", "ACTIVE",
     "Migration of Payment API to v2, serving Acme Retail."),
    ("Customer Portal", "ACTIVE",
     "Customer-facing portal for Bright Finance."),
    ("Analytics Platform", "ACTIVE",
     "Internal analytics and operational metrics."),
]

CLIENTS = [
    ("Acme Retail", "Major retail customer."),
    ("Bright Finance", "Financial services customer."),
]

SYSTEMS = [
    ("Payment API", "CRITICAL", "Core transaction processing service."),
    ("PostgreSQL Database", "HIGH", "Primary transactional store."),
    ("Authentication Service", "HIGH", "Identity and access management."),
    ("Deployment Pipeline", "CRITICAL", "CI/CD pipeline supporting all releases."),
]

PROCESSES = [
    ("Production Deployment", "CRITICAL", False),
    ("Payment Reconciliation", "CRITICAL", True),
    ("Database Backup", "HIGH", False),
    ("Incident Response", "HIGH", True),
]

DECISIONS = [
    ("Migrate Payment API to v2", "2025-06-15",
     "Approved migration of Payments to v2 architecture."),
]

VENDORS = [
    ("AWS", "Infrastructure and hosting provider."),
]

# --- Relationships ---------------------------------------------------------
# Tuple: (src_name, src_type, rel_type, tgt_name, tgt_type,
#         evidence_text, evidence_doc_filename, evidence_chunk_index)

RELATIONSHIPS = [
    # Ownership
    ("Rahul Sharma", "PERSON", "OWNS", "Payment Migration", "PROJECT",
     "Rahul Sharma owns the Payment Migration project.",
     "payment_migration_notes.md", 0),
    ("Priya Mehta", "PERSON", "OWNS", "Customer Portal", "PROJECT",
     "Priya Mehta owns the Customer Portal project.",
     "architecture_overview.md", 0),
    ("Neha Singh", "PERSON", "OWNS", "Analytics Platform", "PROJECT",
     "Neha Singh owns the Analytics Platform.",
     "architecture_overview.md", 0),

    # Knowledge → systems
    ("Rahul Sharma", "PERSON", "KNOWS", "Payment API", "SYSTEM",
     "Rahul Sharma maintains the Payment API and has been the driving "
     "engineer for the last 18 months.",
     "payment_migration_notes.md", 0),
    ("Karan Patel", "PERSON", "KNOWS", "Payment API", "SYSTEM",
     "Karan Patel has contributed to the Payment API under Rahul's guidance.",
     "architecture_overview.md", 0),
    ("Arjun Verma", "PERSON", "KNOWS", "Deployment Pipeline", "SYSTEM",
     "Arjun Verma is the primary contact for the Deployment Pipeline.",
     "deployment_runbook.md", 0),
    ("Arjun Verma", "PERSON", "KNOWS", "PostgreSQL Database", "SYSTEM",
     "Arjun Verma maintains backup automation for the PostgreSQL Database.",
     "architecture_overview.md", 0),
    ("Karan Patel", "PERSON", "KNOWS", "Authentication Service", "SYSTEM",
     "Karan Patel maintains the Authentication Service.",
     "architecture_overview.md", 0),

    # Knowledge → processes
    ("Rahul Sharma", "PERSON", "KNOWS", "Payment Reconciliation", "PROCESS",
     "Rahul Sharma performs payment reconciliation daily and maintains the "
     "discrepancy-detection scripts.",
     "payment_reconciliation.md", 0),
    ("Arjun Verma", "PERSON", "KNOWS", "Production Deployment", "PROCESS",
     "Arjun Verma executes the Production Deployment procedure for every release.",
     "deployment_runbook.md", 0),
    ("Arjun Verma", "PERSON", "KNOWS", "Database Backup", "PROCESS",
     "Arjun Verma runs the weekly Database Backup procedure and verifies restores.",
     "architecture_overview.md", 0),
    ("Priya Mehta", "PERSON", "KNOWS", "Incident Response", "PROCESS",
     "Priya Mehta manages the incident response process overall.",
     "incident_response.md", 0),
    ("Karan Patel", "PERSON", "KNOWS", "Incident Response", "PROCESS",
     "Karan Patel is a rotating on-call engineer for backend incidents.",
     "incident_response.md", 0),

    # Project dependencies
    ("Payment Migration", "PROJECT", "DEPENDS_ON", "Payment API", "SYSTEM",
     "The Payment Migration depends on the Payment API.",
     "payment_migration_notes.md", 0),
    ("Customer Portal", "PROJECT", "DEPENDS_ON", "Authentication Service", "SYSTEM",
     "The Customer Portal depends on the Authentication Service.",
     "architecture_overview.md", 0),
    ("Analytics Platform", "PROJECT", "DEPENDS_ON", "PostgreSQL Database", "SYSTEM",
     "The Analytics Platform depends on the PostgreSQL Database.",
     "architecture_overview.md", 0),

    # Project uses processes
    ("Payment Migration", "PROJECT", "USES", "Payment Reconciliation", "PROCESS",
     "Payment reconciliation is performed daily as part of migration verification.",
     "payment_migration_notes.md", 0),

    # Project serves clients
    ("Payment Migration", "PROJECT", "SERVES", "Acme Retail", "CLIENT",
     "The Payment Migration serves Acme Retail.",
     "payment_migration_notes.md", 0),
    ("Customer Portal", "PROJECT", "SERVES", "Bright Finance", "CLIENT",
     "The Customer Portal serves Bright Finance.",
     "architecture_overview.md", 0),
    ("Analytics Platform", "PROJECT", "SERVES", "Acme Retail", "CLIENT",
     "Analytics Platform primarily supports Acme Retail reporting.",
     "architecture_overview.md", 0),

    # Decision
    ("Priya Mehta", "PERSON", "DECIDED", "Migrate Payment API to v2", "DECISION",
     "Priya Mehta approved the decision to migrate the Payment API to v2.",
     "payment_migration_notes.md", 0),
    ("Migrate Payment API to v2", "DECISION", "AFFECTS", "Payment Migration", "PROJECT",
     "The migration decision affects the Payment Migration project.",
     "payment_migration_notes.md", 0),
]

# Processes whose documentation is explicitly linked to a DOCUMENT node.
DOCUMENTED_PROCESSES = {
    "Payment Reconciliation": "payment_reconciliation.md",
    "Incident Response": "incident_response.md",
}

# --- Sample documents ------------------------------------------------------

SAMPLE_DOCUMENTS: dict[str, str] = {
    "payment_migration_notes.md": """# Payment Migration Project Notes

Owner: Rahul Sharma (Senior Backend Engineer)

The Payment Migration project is our initiative to migrate the Payment API
to version 2 of the platform architecture. This is critical for our largest
client, Acme Retail.

Key dependencies:
- The migration depends on the Payment API.
- Payment reconciliation is performed daily as part of migration verification.

Rahul Sharma owns this project and is the primary contact for anything
payment-related. He has been the driving engineer on the Payment API for
the last 18 months and understands the reconciliation flow in detail.

Karan Patel has contributed to the Payment API under Rahul's guidance but
is not yet fully trained on the reconciliation process.

On 2025-06-15 Priya Mehta approved the decision to migrate the Payment API
to v2.
""",
    "deployment_runbook.md": """# Deployment Pipeline Runbook

Maintained by: Arjun Verma (DevOps Engineer)

This runbook covers the Deployment Pipeline configuration. It explains how
pipelines are structured, how artifacts are promoted between stages, and
how the pipeline integrates with our infrastructure provider.

The Deployment Pipeline is a critical system — a pipeline outage halts all
releases across projects.

Arjun Verma maintains the pipeline and is the primary contact for any
pipeline-related incidents. He has deep knowledge of the pipeline internals
and its interaction with AWS.

Arjun also executes the Production Deployment procedure manually for every
release. The step-by-step production deployment procedure is currently held
in Arjun's working notes and is not yet captured as an authoritative source
document.
""",
    "payment_reconciliation.md": """# Payment Reconciliation Procedure

Owner: Rahul Sharma

Payment reconciliation is the daily process of verifying that transactions
recorded by our Payment API match the settled amounts in our upstream
processor. This process runs at end of business day and must be completed
before settlement windows close.

Rahul Sharma performs the reconciliation and maintains the scripts used for
detection of discrepancies. Any anomalies are escalated to the platform
engineering team.

Any employee trained as a verified backup must be recorded by name in an
updated version of this procedure. As of this writing, no verified backup
has been recorded.
""",
    "architecture_overview.md": """# Northstar Architecture Overview

Our platform is built around three core systems:

1. **Payment API** — Primary transaction processing service. Written in
   Python, deployed via the Deployment Pipeline. Critical for
   customer-facing payments and accessed by the Payment Migration project.

2. **PostgreSQL Database** — Primary data store for all transactional data.
   Backed up weekly; backup automation lives in the Deployment Pipeline and
   is maintained by Arjun Verma.

3. **Authentication Service** — Identity and access management, maintained
   by Karan Patel and integrated with the Customer Portal.

## Additional context

- The Analytics Platform depends on the PostgreSQL Database.
- Karan Patel has recently contributed to the Payment API alongside
  Rahul Sharma.
- Priya Mehta owns the Customer Portal project.
- Neha Singh owns the Analytics Platform.
""",
    "incident_response.md": """# Incident Response SOP

Incident response is the process by which we triage, communicate, and resolve
production incidents.

## Severity Levels

- **P1**: Customer-facing outage. Page on-call immediately.
- **P2**: Degraded service. Respond within 30 minutes.
- **P3**: Internal-only impact. Handle during business hours.

## Current Owners

Priya Mehta manages the incident process overall. Karan Patel is a rotating
on-call engineer for backend services.

## Documentation

This document is the canonical reference for incident response procedures.
It is reviewed quarterly and updated after each major incident.
""",
}

BACKUP_EVIDENCE_DOCUMENT = {
    "filename": "payment_reconciliation_backup.md",
    "content": """# Payment Reconciliation — Backup Knowledge Holder

Effective date: 2025-11-20

Karan Patel has completed training on the payment reconciliation process and
is now a verified backup knowledge holder for Rahul Sharma.

Karan attended the reconciliation training sessions in November and has
independently run the reconciliation process for the past three weeks without
assistance. He is approved to serve as the primary backup whenever Rahul is
unavailable.

This training and verification is on record as of the effective date.
""",
    "primary_person": "Rahul Sharma",
    "backup_person": "Karan Patel",
    "process": "Payment Reconciliation",
    "evidence_text": (
        "Karan Patel has completed training on the payment reconciliation "
        "process and is now a verified backup knowledge holder for Rahul Sharma."
    ),
}