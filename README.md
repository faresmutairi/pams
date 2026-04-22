# PAMS - Property and Apartment Management System

This repository contains a working Flask-based PAMS prototype with seeded data for demo, testing, and viva preparation.

## Implemented features
- Role-based login and dashboard
- Staff account creation
- Tenant registration with lease and first invoice generation
- Apartment management page
- Maintenance request submission and progress tracking
- Maintenance staff update workflow with schedule, note, labour hours, and cost
- Finance invoice status updates and payment logging
- Tenant portal for leases, invoices, maintenance progress, and complaints
- SQLite database with automatic seeding

## Default login accounts
All seeded accounts use password: `123`

- Admin: `admin1@test.com`
- Front desk: `front1@test.com`
- Maintenance staff: `maintenance1@test.com`
- Finance manager: `finance1@test.com`
- Manager: `manager1@test.com`
- Tenant examples: `will@test.com`, `smithy@test.com`, `sophie@test.com`

## How to run
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open the local address shown in the terminal, usually `http://127.0.0.1:5000`.

## How to run the sample tests
```bash
python -m unittest discover -s tests
```

## Notes
- The app uses SQLite for easy setup.
- Database tables and seeded data are created automatically on first run.
- This code is suitable for the implementation and testing sections of the module portfolio.
