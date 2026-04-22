from datetime import datetime, date, timedelta, UTC
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'pams-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///pams.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

ROLES = [
    'ADMIN', 'FRONT_DESK', 'MAINTENANCE_STAFF',
    'FINANCE_MANAGER', 'MANAGER', 'TENANT'
]
MAINTENANCE_STATUSES = ['REPORTED', 'SCHEDULED', 'IN_PROGRESS', 'RESOLVED']
PRIORITIES = ['LOW', 'MEDIUM', 'HIGH']
APARTMENT_STATUSES = ['AVAILABLE', 'OCCUPIED', 'UNDER_MAINTENANCE']


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False)
    tenant_id = db.Column(db.Integer, db.ForeignKey('tenant.id'))
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC).replace(tzinfo=None))

    tenant = db.relationship('Tenant', back_populates='user', uselist=False)


class Tenant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ni_number = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True)
    phone = db.Column(db.String(30))
    occupation = db.Column(db.String(100))
    reference = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC).replace(tzinfo=None))

    user = db.relationship('User', back_populates='tenant', uselist=False)
    leases = db.relationship('Lease', backref='tenant', lazy=True)
    maintenance_requests = db.relationship('MaintenanceRequest', backref='tenant', lazy=True)
    complaints = db.relationship('Complaint', backref='tenant', lazy=True)


class Property(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(255))

    apartments = db.relationship('Apartment', backref='property', lazy=True)


class Apartment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.Integer, db.ForeignKey('property.id'), nullable=False)
    apartment_number = db.Column(db.String(20), nullable=False)
    type = db.Column(db.String(50))
    rooms = db.Column(db.Integer)
    monthly_rent = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(30), default='AVAILABLE')

    leases = db.relationship('Lease', backref='apartment', lazy=True)
    maintenance_requests = db.relationship('MaintenanceRequest', backref='apartment', lazy=True)
    complaints = db.relationship('Complaint', backref='apartment', lazy=True)


class Lease(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey('tenant.id'), nullable=False)
    apartment_id = db.Column(db.Integer, db.ForeignKey('apartment.id'), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    monthly_rent = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(30), default='ACTIVE')

    invoices = db.relationship('Invoice', backref='lease', lazy=True)


class Invoice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    lease_id = db.Column(db.Integer, db.ForeignKey('lease.id'), nullable=False)
    period_start = db.Column(db.Date, nullable=False)
    period_end = db.Column(db.Date, nullable=False)
    amount_due = db.Column(db.Float, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default='PENDING')

    payments = db.relationship('Payment', backref='invoice', lazy=True)


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoice.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    payment_date = db.Column(db.DateTime, default=lambda: datetime.now(UTC).replace(tzinfo=None))
    payment_method = db.Column(db.String(50), default='CARD')
    card_last4 = db.Column(db.String(4))
    validated = db.Column(db.Boolean, default=True)


class MaintenanceRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey('tenant.id'), nullable=False)
    apartment_id = db.Column(db.Integer, db.ForeignKey('apartment.id'), nullable=False)
    issue_title = db.Column(db.String(120), nullable=False)
    priority = db.Column(db.String(20), default='LOW')
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='REPORTED')
    progress_note = db.Column(db.Text)
    scheduled_for = db.Column(db.Date)
    labour_hours = db.Column(db.Float, default=0)
    cost = db.Column(db.Float, default=0)
    reported_date = db.Column(db.DateTime, default=lambda: datetime.now(UTC).replace(tzinfo=None))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC).replace(tzinfo=None), onupdate=lambda: datetime.now(UTC).replace(tzinfo=None))
    assigned_staff_id = db.Column(db.Integer, db.ForeignKey('user.id'))

    assigned_staff = db.relationship('User', foreign_keys=[assigned_staff_id])


class Complaint(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey('tenant.id'), nullable=False)
    apartment_id = db.Column(db.Integer, db.ForeignKey('apartment.id'), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='SUBMITTED')
    created_date = db.Column(db.DateTime, default=lambda: datetime.now(UTC).replace(tzinfo=None))
    resolution_notes = db.Column(db.Text)


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper



def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if session.get('role') not in roles:
                flash('Access denied.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return wrapper
    return decorator


@app.context_processor
def inject_user():
    current_user = None
    if 'user_id' in session:
        current_user = db.session.get(User, session['user_id'])
    return dict(current_user=current_user)


def current_user_object():
    return db.session.get(User, session['user_id']) if 'user_id' in session else None


def active_tenant_apartments(tenant_id: int):
    leases = Lease.query.filter_by(tenant_id=tenant_id, status='ACTIVE').all()
    return [lease.apartment for lease in leases if lease.apartment]


def valid_text(value: str, minimum: int = 2):
    return value and len(value.strip()) >= minimum


def parse_future_date(date_text: str):
    if not date_text:
        return None
    try:
        return datetime.strptime(date_text, '%Y-%m-%d').date()
    except ValueError:
        return None


@app.route('/')
def home():
    return redirect(url_for('dashboard' if 'user_id' in session else 'login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        user = User.query.filter(func.lower(User.email) == email).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['role'] = user.role
            flash(f'Welcome, {user.name}.', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    counts = {
        'users': User.query.count(),
        'tenants': Tenant.query.count(),
        'properties': Property.query.count(),
        'apartments': Apartment.query.count(),
        'leases': Lease.query.count(),
        'maintenance': MaintenanceRequest.query.count(),
        'invoices': Invoice.query.count(),
        'payments': Payment.query.count(),
    }
    recent_requests = MaintenanceRequest.query.order_by(MaintenanceRequest.reported_date.desc()).limit(5).all()
    late_invoices = Invoice.query.filter_by(status='LATE').order_by(Invoice.due_date.desc()).all()
    return render_template('dashboard.html', counts=counts, recent_requests=recent_requests, late_invoices=late_invoices)


@app.route('/admin/staff', methods=['GET', 'POST'])
@login_required
@role_required('ADMIN')
def admin_staff():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        role = request.form.get('role', '')
        if not valid_text(name) or '@' not in email or len(password) < 3 or role not in ROLES or role == 'TENANT':
            flash('Please enter valid staff details.', 'danger')
        elif User.query.filter_by(email=email).first():
            flash('Email already exists.', 'danger')
        else:
            user = User(name=name, email=email, password_hash=generate_password_hash(password), role=role)
            db.session.add(user)
            db.session.commit()
            flash('Staff account created successfully.', 'success')
            return redirect(url_for('admin_staff'))
    staff = User.query.filter(User.role != 'TENANT').order_by(User.created_at.desc()).all()
    return render_template('admin_staff.html', staff=staff, roles=[r for r in ROLES if r != 'TENANT'])


@app.route('/frontdesk/tenants', methods=['GET', 'POST'])
@login_required
@role_required('FRONT_DESK', 'ADMIN')
def frontdesk_tenants():
    apartments = Apartment.query.order_by(Apartment.apartment_number).all()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        ni_number = request.form.get('ni_number', '').strip()
        occupation = request.form.get('occupation', '').strip()
        reference = request.form.get('reference', '').strip()
        apartment_id = request.form.get('apartment_id')
        password = request.form.get('password', '')
        if not all([name, email, ni_number, apartment_id, password]):
            flash('Please fill all required fields.', 'danger')
        elif Tenant.query.filter_by(email=email).first() or User.query.filter_by(email=email).first():
            flash('Email already exists.', 'danger')
        else:
            apartment = db.session.get(Apartment, int(apartment_id))
            if not apartment or apartment.status != 'AVAILABLE':
                flash('Please choose an available apartment.', 'danger')
            else:
                tenant = Tenant(
                    name=name,
                    email=email,
                    phone=phone,
                    ni_number=ni_number,
                    occupation=occupation,
                    reference=reference
                )
                db.session.add(tenant)
                db.session.flush()

                user = User(
                    name=name,
                    email=email,
                    password_hash=generate_password_hash(password),
                    role='TENANT',
                    tenant_id=tenant.id
                )
                db.session.add(user)

                apartment.status = 'OCCUPIED'
                start_date = date.today()
                end_date = start_date + timedelta(days=365)
                lease = Lease(
                    tenant_id=tenant.id,
                    apartment_id=apartment.id,
                    start_date=start_date,
                    end_date=end_date,
                    monthly_rent=apartment.monthly_rent,
                    status='ACTIVE'
                )
                db.session.add(lease)
                db.session.flush()

                invoice = Invoice(
                    lease_id=lease.id,
                    period_start=start_date.replace(day=1),
                    period_end=start_date.replace(day=28),
                    amount_due=apartment.monthly_rent,
                    due_date=start_date,
                    status='PENDING'
                )
                db.session.add(invoice)
                db.session.commit()
                flash('Tenant account created successfully.', 'success')
                return redirect(url_for('frontdesk_tenants'))

    tenants = Tenant.query.order_by(Tenant.created_at.desc()).all()
    return render_template('frontdesk_tenants.html', tenants=tenants, apartments=apartments)


@app.route('/apartments', methods=['GET', 'POST'])
@login_required
@role_required('ADMIN', 'MANAGER', 'FRONT_DESK')
def apartments_page():
    properties = Property.query.order_by(Property.name).all()
    if request.method == 'POST':
        property_id = request.form.get('property_id')
        apartment_number = request.form.get('apartment_number', '').strip()
        apartment_type = request.form.get('type', '').strip()
        rooms = request.form.get('rooms', '').strip()
        monthly_rent = request.form.get('monthly_rent', '').strip()
        status = request.form.get('status', 'AVAILABLE')
        if not property_id or not apartment_number or not monthly_rent or status not in APARTMENT_STATUSES:
            flash('Please complete the apartment details correctly.', 'danger')
        else:
            exists = Apartment.query.filter_by(property_id=int(property_id), apartment_number=apartment_number).first()
            if exists:
                flash('Apartment already exists for this property.', 'danger')
            else:
                apartment = Apartment(
                    property_id=int(property_id),
                    apartment_number=apartment_number,
                    type=apartment_type or 'Standard',
                    rooms=int(rooms) if rooms else 1,
                    monthly_rent=float(monthly_rent),
                    status=status
                )
                db.session.add(apartment)
                db.session.commit()
                flash('Apartment added successfully.', 'success')
                return redirect(url_for('apartments_page'))
    apartments = Apartment.query.order_by(Apartment.apartment_number).all()
    return render_template('apartments.html', apartments=apartments, properties=properties, statuses=APARTMENT_STATUSES)


@app.route('/maintenance', methods=['GET', 'POST'])
@login_required
@role_required('MAINTENANCE_STAFF', 'MANAGER', 'ADMIN', 'TENANT')
def maintenance():
    user = current_user_object()
    if request.method == 'POST':
        if user.role == 'TENANT':
            issue_title = request.form.get('issue_title', '').strip()
            description = request.form.get('description', '').strip()
            priority = request.form.get('priority', 'LOW')
            apartment_id = request.form.get('apartment_id')
            valid_apartment_ids = {apartment.id for apartment in active_tenant_apartments(user.tenant_id)}
            if not valid_text(issue_title, 3) or not valid_text(description, 8):
                flash('Please enter a valid issue title and a more detailed description.', 'danger')
            elif priority not in PRIORITIES:
                flash('Please select a valid priority.', 'danger')
            elif not apartment_id or int(apartment_id) not in valid_apartment_ids:
                flash('You can only submit a request for your active apartment.', 'danger')
            else:
                req = MaintenanceRequest(
                    tenant_id=user.tenant_id,
                    apartment_id=int(apartment_id),
                    issue_title=issue_title,
                    description=description,
                    priority=priority,
                    status='REPORTED',
                    progress_note='Request received and awaiting assignment.'
                )
                db.session.add(req)
                db.session.commit()
                flash('Maintenance request submitted successfully.', 'success')
                return redirect(url_for('maintenance'))
        else:
            request_id = request.form.get('request_id')
            status = request.form.get('status')
            progress_note = request.form.get('progress_note', '').strip()
            scheduled_for = parse_future_date(request.form.get('scheduled_for', '').strip())
            labour_hours = request.form.get('labour_hours', '').strip()
            cost = request.form.get('cost', '').strip()
            req_obj = db.session.get(MaintenanceRequest, int(request_id)) if request_id else None
            if not req_obj:
                flash('Maintenance request not found.', 'danger')
            elif status not in MAINTENANCE_STATUSES:
                flash('Invalid status selected.', 'danger')
            else:
                req_obj.status = status
                req_obj.progress_note = progress_note or req_obj.progress_note
                req_obj.scheduled_for = scheduled_for
                req_obj.labour_hours = float(labour_hours) if labour_hours else req_obj.labour_hours
                req_obj.cost = float(cost) if cost else req_obj.cost
                if user.role == 'MAINTENANCE_STAFF':
                    req_obj.assigned_staff_id = user.id
                if status == 'RESOLVED':
                    req_obj.progress_note = progress_note or 'Issue resolved and request closed.'
                db.session.commit()
                flash('Maintenance request updated successfully.', 'success')
                return redirect(url_for('maintenance'))

    if user.role == 'TENANT':
        requests_data = MaintenanceRequest.query.filter_by(tenant_id=user.tenant_id).order_by(MaintenanceRequest.reported_date.desc()).all()
        apartments = active_tenant_apartments(user.tenant_id)
    else:
        requests_data = MaintenanceRequest.query.order_by(MaintenanceRequest.reported_date.desc()).all()
        apartments = Apartment.query.order_by(Apartment.apartment_number).all()
    return render_template(
        'maintenance.html',
        requests_data=requests_data,
        apartments=apartments,
        priorities=PRIORITIES,
        statuses=MAINTENANCE_STATUSES
    )


@app.route('/finance', methods=['GET', 'POST'])
@login_required
@role_required('FINANCE_MANAGER', 'MANAGER', 'ADMIN')
def finance():
    if request.method == 'POST':
        invoice_id = request.form.get('invoice_id')
        status = request.form.get('status')
        invoice = db.session.get(Invoice, int(invoice_id)) if invoice_id else None
        if invoice and status in ['PENDING', 'PAID', 'LATE']:
            invoice.status = status
            existing_payment = Payment.query.filter_by(invoice_id=invoice.id).first()
            if status == 'PAID' and not existing_payment:
                payment = Payment(invoice_id=invoice.id, amount=invoice.amount_due, payment_method='CARD', card_last4='1234')
                db.session.add(payment)
            db.session.commit()
            flash('Invoice updated successfully.', 'success')
            return redirect(url_for('finance'))
    invoices = Invoice.query.order_by(Invoice.due_date.desc()).all()
    payments = Payment.query.order_by(Payment.payment_date.desc()).all()
    return render_template('finance.html', invoices=invoices, payments=payments)


@app.route('/manager')
@login_required
@role_required('MANAGER', 'ADMIN')
def manager():
    open_requests = MaintenanceRequest.query.filter(MaintenanceRequest.status != 'RESOLVED').count()
    occupied = Apartment.query.filter_by(status='OCCUPIED').count()
    available = Apartment.query.filter_by(status='AVAILABLE').count()
    late = Invoice.query.filter_by(status='LATE').count()
    total_cost = db.session.query(func.sum(MaintenanceRequest.cost)).scalar() or 0
    return render_template(
        'manager.html',
        open_requests=open_requests,
        occupied=occupied,
        available=available,
        late=late,
        total_cost=total_cost,
    )


@app.route('/tenant')
@login_required
@role_required('TENANT')
def tenant_portal():
    user = current_user_object()
    leases = Lease.query.filter_by(tenant_id=user.tenant_id).all()
    invoices = Invoice.query.join(Lease).filter(Lease.tenant_id == user.tenant_id).all()
    complaints = Complaint.query.filter_by(tenant_id=user.tenant_id).all()
    maintenance_requests = MaintenanceRequest.query.filter_by(tenant_id=user.tenant_id).order_by(MaintenanceRequest.reported_date.desc()).all()
    return render_template(
        'tenant.html',
        leases=leases,
        invoices=invoices,
        complaints=complaints,
        maintenance_requests=maintenance_requests
    )


@app.route('/tenant/complaints', methods=['POST'])
@login_required
@role_required('TENANT')
def tenant_complaints():
    user = current_user_object()
    apartment_id = request.form.get('apartment_id')
    description = request.form.get('description', '').strip()
    valid_apartment_ids = {apartment.id for apartment in active_tenant_apartments(user.tenant_id)}
    if apartment_id and description and int(apartment_id) in valid_apartment_ids:
        complaint = Complaint(tenant_id=user.tenant_id, apartment_id=int(apartment_id), description=description)
        db.session.add(complaint)
        db.session.commit()
        flash('Complaint submitted successfully.', 'success')
    else:
        flash('Please complete complaint details correctly.', 'danger')
    return redirect(url_for('tenant_portal'))


@app.route('/seed-info')
def seed_info():
    return {
        'default_password': '123',
        'accounts': {
            'admin': 'admin1@test.com',
            'front_desk': 'front1@test.com',
            'maintenance': 'maintenance1@test.com',
            'finance': 'finance1@test.com',
            'manager': 'manager1@test.com',
            'tenant_examples': ['will@test.com', 'smithy@test.com', 'sophie@test.com']
        }
    }


def seed_data():
    if User.query.first():
        return

    property1 = Property(name='Westminster Heights', address='100 Westminster Road, London')
    property2 = Property(name='Camden View', address='45 Camden Lane, London')
    property3 = Property(name='Bristol Central', address='18 Park Street, Bristol')
    db.session.add_all([property1, property2, property3])
    db.session.flush()

    apartments = [
        Apartment(property_id=property1.id, apartment_number='A101', type='1 Bedroom', rooms=1, monthly_rent=1200, status='OCCUPIED'),
        Apartment(property_id=property1.id, apartment_number='A102', type='2 Bedroom', rooms=2, monthly_rent=1600, status='OCCUPIED'),
        Apartment(property_id=property1.id, apartment_number='A103', type='Studio', rooms=1, monthly_rent=950, status='OCCUPIED'),
        Apartment(property_id=property2.id, apartment_number='B201', type='2 Bedroom', rooms=2, monthly_rent=1700, status='AVAILABLE'),
        Apartment(property_id=property2.id, apartment_number='B202', type='3 Bedroom', rooms=3, monthly_rent=2100, status='OCCUPIED'),
        Apartment(property_id=property3.id, apartment_number='C301', type='1 Bedroom', rooms=1, monthly_rent=1100, status='AVAILABLE'),
    ]
    db.session.add_all(apartments)
    db.session.flush()

    tenants_data = [
        ('Will Carter', 'will@test.com', 'NI874714', '23456789525', 'Brick Layer'),
        ('John Smith', 'smithy@test.com', 'NI123400', '111222333444', 'Window Cleaner'),
        ('Sophie Khan', 'sophie@test.com', 'NI858585', '12412341234', 'Doctor'),
        ('Bobby Dean', 'bobby@test.com', 'NI543210', '12345678765', 'Bus Driver'),
    ]
    tenants = []
    for name, email, ni, phone, occupation in tenants_data:
        tenant = Tenant(name=name, email=email, ni_number=ni, phone=phone, occupation=occupation, reference='Seeded tenant reference')
        db.session.add(tenant)
        tenants.append(tenant)
    db.session.flush()

    users = [
        User(name='Admin User', email='admin1@test.com', password_hash=generate_password_hash('123'), role='ADMIN'),
        User(name='Front Desk User', email='front1@test.com', password_hash=generate_password_hash('123'), role='FRONT_DESK'),
        User(name='Maintenance User', email='maintenance1@test.com', password_hash=generate_password_hash('123'), role='MAINTENANCE_STAFF'),
        User(name='Finance User', email='finance1@test.com', password_hash=generate_password_hash('123'), role='FINANCE_MANAGER'),
        User(name='Manager User', email='manager1@test.com', password_hash=generate_password_hash('123'), role='MANAGER'),
    ]
    for tenant in tenants:
        users.append(User(name=tenant.name, email=tenant.email, password_hash=generate_password_hash('123'), role='TENANT', tenant_id=tenant.id))
    db.session.add_all(users)
    db.session.flush()

    leases = [
        Lease(tenant_id=tenants[0].id, apartment_id=apartments[0].id, start_date=date(2026, 1, 1), end_date=date(2026, 12, 31), monthly_rent=1200, status='ACTIVE'),
        Lease(tenant_id=tenants[1].id, apartment_id=apartments[1].id, start_date=date(2026, 2, 1), end_date=date(2027, 1, 31), monthly_rent=1600, status='ACTIVE'),
        Lease(tenant_id=tenants[2].id, apartment_id=apartments[2].id, start_date=date(2026, 3, 1), end_date=date(2027, 2, 28), monthly_rent=950, status='ACTIVE'),
        Lease(tenant_id=tenants[3].id, apartment_id=apartments[4].id, start_date=date(2026, 3, 8), end_date=date(2027, 3, 7), monthly_rent=2100, status='ACTIVE'),
    ]
    db.session.add_all(leases)
    db.session.flush()

    invoices = [
        Invoice(lease_id=leases[0].id, period_start=date(2026, 1, 1), period_end=date(2026, 1, 31), amount_due=1200, due_date=date(2026, 1, 6), status='PAID'),
        Invoice(lease_id=leases[0].id, period_start=date(2026, 2, 1), period_end=date(2026, 2, 28), amount_due=1200, due_date=date(2026, 2, 6), status='LATE'),
        Invoice(lease_id=leases[1].id, period_start=date(2026, 2, 1), period_end=date(2026, 2, 28), amount_due=1600, due_date=date(2026, 2, 10), status='PENDING'),
        Invoice(lease_id=leases[2].id, period_start=date(2026, 3, 1), period_end=date(2026, 3, 31), amount_due=950, due_date=date(2026, 3, 8), status='PAID'),
        Invoice(lease_id=leases[3].id, period_start=date(2026, 3, 8), period_end=date(2026, 4, 7), amount_due=2100, due_date=date(2026, 3, 13), status='PAID'),
    ]
    db.session.add_all(invoices)
    db.session.flush()

    payments = [
        Payment(invoice_id=invoices[0].id, amount=1200, payment_method='CARD', card_last4='4343'),
        Payment(invoice_id=invoices[3].id, amount=950, payment_method='CARD', card_last4='5678'),
        Payment(invoice_id=invoices[4].id, amount=2100, payment_method='CARD', card_last4='6543'),
    ]
    db.session.add_all(payments)

    maintenance_staff = next(user for user in users if user.role == 'MAINTENANCE_STAFF')
    requests_data = [
        MaintenanceRequest(
            tenant_id=tenants[0].id,
            apartment_id=apartments[0].id,
            issue_title='Heating fault',
            description='Radiators are cold in the bedroom and living room.',
            priority='HIGH',
            status='IN_PROGRESS',
            progress_note='Engineer assigned and parts ordered.',
            assigned_staff_id=maintenance_staff.id,
            scheduled_for=date.today() + timedelta(days=1),
            labour_hours=1.5,
            cost=85
        ),
        MaintenanceRequest(
            tenant_id=tenants[1].id,
            apartment_id=apartments[1].id,
            issue_title='Window repair',
            description='Bedroom window handle is broken and the window does not close properly.',
            priority='MEDIUM',
            status='REPORTED',
            progress_note='Request received and awaiting assignment.'
        ),
        MaintenanceRequest(
            tenant_id=tenants[2].id,
            apartment_id=apartments[2].id,
            issue_title='Kitchen sink leakage',
            description='There is a continuous leak underneath the kitchen sink cabinet.',
            priority='HIGH',
            status='SCHEDULED',
            progress_note='Visit booked for tomorrow morning.',
            assigned_staff_id=maintenance_staff.id,
            scheduled_for=date.today() + timedelta(days=2),
            labour_hours=0,
            cost=0
        ),
    ]
    db.session.add_all(requests_data)
    db.session.commit()


with app.app_context():
    db.create_all()
    seed_data()


if __name__ == '__main__':
    app.run(debug=True)
