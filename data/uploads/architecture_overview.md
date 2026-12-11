# Northstar Architecture Overview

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
