from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash, make_response, send_file
import mysql.connector
from mysql.connector import Error
import json
from datetime import datetime, timedelta, date
from functools import wraps
import hashlib
from config import Config
import os
from werkzeug.utils import secure_filename
import qrcode
from io import BytesIO
import base64
import socket

app = Flask(__name__)
app.config.from_object(Config)

# File upload configuration
UPLOAD_FOLDER = os.path.join('static', 'uploads', 'profile_photos')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp', 'tiff', 'svg'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Create upload directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Configuration for QR code base URL
QR_CODE_BASE_URL = os.environ.get('QR_CODE_BASE_URL', None)

def get_network_ip():
    """Get the actual network IP address of the machine"""
    try:
        # Create a socket to determine the local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Connect to an external server (doesn't actually send data)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'

def get_qr_base_url(request):
    """Get the base URL for QR codes"""
    # If QR_CODE_BASE_URL is set in environment, use it
    if QR_CODE_BASE_URL:
        return QR_CODE_BASE_URL.rstrip('/')
    
    # If accessed from localhost, get network IP
    if '127.0.0.1' in request.host or 'localhost' in request.host:
        network_ip = get_network_ip()
        # Use the same port as the current request
        port = request.host.split(':')[1] if ':' in request.host else '5000'
        return f"http://{network_ip}:{port}"
    
    # Otherwise use the request's host URL
    return request.host_url.rstrip('/')

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def generate_qr_code(data):
    """Generate QR code and return as base64 string"""
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    img.save(buffer, 'PNG')
    buffer.seek(0)
    
    return base64.b64encode(buffer.getvalue()).decode()

def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host=app.config['MYSQL_HOST'],
            database=app.config['MYSQL_DB'],
            user=app.config['MYSQL_USER'],
            password=app.config['MYSQL_PASSWORD']
        )
        return connection
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        # Add more detailed error information
        if e.errno == 2003:
            print("Can't connect to MySQL server. Check if MySQL is running.")
        elif e.errno == 1045:
            print("Access denied. Check username and password.")
        elif e.errno == 1049:
            print("Unknown database. Check if database exists.")
        return None

# Login decorators
def student_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'student_id' not in session:
            return redirect(url_for('student_login'))
        return f(*args, **kwargs)
    return decorated_function

def examcell_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'examcell_user' not in session:
            return redirect(url_for('examcell_login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_user' not in session:
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
def index():
    return render_template('index.html')

# Student Routes
@app.route('/student/login', methods=['GET', 'POST'])
def student_login():
    if request.method == 'POST':
        student_id = request.form['student_id']
        password = request.form['password']
        
        conn = get_db_connection()
        if conn is None:
            flash('Database connection failed. Please try again later.', 'error')
            return render_template('student/login.html')
        
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT * FROM students WHERE student_id = %s AND password = %s", 
                          (student_id, password))
            student = cursor.fetchone()
            
            if student:
                session['student_id'] = student_id
                session['student_name'] = student['name']
                return redirect(url_for('student_dashboard'))
            else:
                flash('Invalid credentials', 'error')
        except Error as e:
            flash('Login failed. Please try again.', 'error')
            print(f"Login error: {e}")
        finally:
            cursor.close()
            conn.close()
    
    return render_template('student/login.html')

@app.route('/student/register', methods=['GET', 'POST'])
def student_register():
    if request.method == 'POST':
        data = request.form
        
        conn = get_db_connection()
        if conn is None:
            flash('Database connection failed. Please try again later.', 'error')
            return render_template('student/register.html')
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO students (student_id, password, name, email, phone, department, year, section)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (data['student_id'], data['password'], data['name'], data['email'], 
                  data['phone'], data['department'], data['year'], data['section']))
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('student_login'))
        except Error as e:
            flash('Registration failed. Student ID might already exist.', 'error')
            print(f"Registration error: {e}")
        finally:
            cursor.close()
            conn.close()
    
    return render_template('student/register.html')

@app.route('/student/dashboard')
@student_login_required
def student_dashboard():
    return render_template('student/dashboard.html', student_name=session['student_name'])

@app.route('/student/services')
@student_login_required
def student_services():
    return render_template('student/services.html')

@app.route('/student/bonafide', methods=['GET', 'POST'])
@student_login_required
def bonafide_certificate():
    if request.method == 'POST':
        data = request.form
        
        # Handle bonafide type and purpose
        bonafide_type = data['bonafide_type']
        if bonafide_type == 'other':
            purpose = data['purpose']
        else:
            # Use bonafide type as purpose if not 'other'
            purpose_map = {
                'general': 'General Purpose',
                'bank_loan': 'Bank Loan',
                'scholarship': 'Scholarship Application',
                'visa': 'Visa Application',
                'hostel': 'Hostel Admission',
                'internship': 'Internship'
            }
            purpose = purpose_map.get(bonafide_type, bonafide_type)
        
        details = {
            'student_name': data['student_name'],
            'roll_number': data['roll_number'],
            'email': data['email'],
            'year': data['year'],
            'branch': data['branch'],
            'bonafide_type': bonafide_type,
            'purpose': purpose
        }
        
        conn = get_db_connection()
        if conn is None:
            flash('Database connection failed. Please try again later.', 'error')
            return render_template('student/bonafide_form.html')
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO applications (student_id, application_type, details)
                VALUES (%s, %s, %s)
            """, (session['student_id'], 'Bonafide Certificate', json.dumps(details)))
            conn.commit()
            flash('Bonafide certificate request submitted successfully!', 'success')
            return redirect(url_for('student_services'))
        except Error as e:
            flash(f'Error submitting request: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
    
    return render_template('student/bonafide_form.html')

@app.route('/student/buspass')
@student_login_required
def buspass_dashboard():
    return render_template('student/buspass_dashboard.html')

@app.route('/student/buspass/register', methods=['GET', 'POST'])
@student_login_required
def buspass_register():
    if request.method == 'POST':
        data = request.form
        
        # Handle file upload
        profile_photo_path = None
        if 'profile_photo' in request.files:
            file = request.files['profile_photo']
            if file and file.filename != '' and allowed_file(file.filename):
                # Create unique filename
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{session['student_id']}_{timestamp}_{secure_filename(file.filename)}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                
                # Save the file
                file.save(filepath)
                # Store relative path for database
                profile_photo_path = f"uploads/profile_photos/{filename}"
        
        details = {
            'applicant_name': data['applicant_name'],
            'roll_number': data['roll_number'],
            'date_of_birth': data['date_of_birth'],
            'academic_year': data['academic_year'],
            'course': data['course'],
            'year': data['year'],
                        'address': data['address'],
            'boarding_point': data['boarding_point'],
            'route': data['route'],
            'duration': data['duration'],
            'profile_photo': profile_photo_path
        }
        
        conn = get_db_connection()
        if conn is None:
            flash('Database connection failed. Please try again later.', 'error')
            return render_template('student/buspass_register.html', date=date)
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO applications (student_id, application_type, details)
                VALUES (%s, %s, %s)
            """, (session['student_id'], 'Bus Pass Registration', json.dumps(details)))
            conn.commit()
            flash('Bus pass registration submitted successfully!', 'success')
            return redirect(url_for('buspass_dashboard'))
        except Error as e:
            flash(f'Error submitting registration: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
    
    return render_template('student/buspass_register.html', date=date)

@app.route('/student/buspass/renewal', methods=['GET', 'POST'])
@student_login_required
def buspass_renewal():
    if request.method == 'POST':
        data = request.form
        
        # Use get() with default values to avoid KeyError
        details = {
            'date': data.get('date', datetime.now().strftime('%Y-%m-%d')),
            'student_name': data.get('student_name', ''),
            'roll_number': data.get('roll_number', ''),
            'course_college': data.get('course_college', ''),
            'previous_pass_id': data.get('previous_pass_id', ''),
            'renewal_duration': data.get('renewal_duration', '1month'),
            'travel_from': data.get('travel_from', ''),
            'bus_number': data.get('bus_number', ''),
            'seat_number': data.get('seat_number', '')
        }
        
        # Validate required fields
        required_fields = ['student_name', 'roll_number', 'course_college', 'previous_pass_id']
        missing_fields = [field for field in required_fields if not details.get(field)]
        
        if missing_fields:
            flash(f'Missing required fields: {", ".join(missing_fields)}', 'error')
            return render_template('student/buspass_renewal.html', date=date)
        
        conn = get_db_connection()
        if conn is None:
            flash('Database connection failed. Please try again later.', 'error')
            return render_template('student/buspass_renewal.html', date=date)
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO applications (student_id, application_type, details)
                VALUES (%s, %s, %s)
            """, (session['student_id'], 'Bus Pass Renewal', json.dumps(details)))
            conn.commit()
            flash('Bus pass renewal submitted successfully!', 'success')
            return redirect(url_for('buspass_dashboard'))
        except Error as e:
            flash(f'Error submitting renewal: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
    
    return render_template('student/buspass_renewal.html', date=date)

@app.route('/student/exam-application', methods=['GET', 'POST'])
@student_login_required
def exam_application():
    if request.method == 'POST':
        data = request.form
        details = {
            'student_name': data['student_name'],
            'roll_number': data['roll_number'],
            'branch': data['branch'],
            'year_sem': data['year_sem'],
            'exam_type': data['exam_type'],
            'exam_fees': data['exam_fees'],
            'num_subjects': data['num_subjects'],
            'fine_amount': data['fine_amount'],
            'subjects': data.getlist('subjects')
        }
        
        conn = get_db_connection()
        if conn is None:
            flash('Database connection failed. Please try again later.', 'error')
            return render_template('student/exam_application.html')
        
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO applications (student_id, application_type, details)
                VALUES (%s, %s, %s)
            """, (session['student_id'], 'Exam Application', json.dumps(details)))
            conn.commit()
            flash('Exam application submitted successfully!', 'success')
            return redirect(url_for('student_services'))
        except Error as e:
            flash(f'Error submitting application: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
    
    return render_template('student/exam_application.html')

@app.route('/student/my-applications')
@student_login_required
def my_applications():
    conn = get_db_connection()
    if conn is None:
        flash('Database connection failed. Please try again later.', 'error')
        return render_template('student/my_applications.html', applications=[])
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT id, application_type, details, status, submitted_date
            FROM applications
            WHERE student_id = %s
            ORDER BY submitted_date DESC
        """, (session['student_id'],))
        applications = cursor.fetchall()
        
        # Parse JSON details
        for app in applications:
            app['details'] = json.loads(app['details'])
        
        return render_template('student/my_applications.html', applications=applications)
    except Error as e:
        flash('Error retrieving applications.', 'error')
        print(f"Error: {e}")
        return render_template('student/my_applications.html', applications=[])
    finally:
        cursor.close()
        conn.close()

@app.route('/student/profile')
@student_login_required
def student_profile():
    conn = get_db_connection()
    if conn is None:
        flash('Database connection failed. Please try again later.', 'error')
        return render_template('student/profile.html', student=None)
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM students WHERE student_id = %s", (session['student_id'],))
        student = cursor.fetchone()
        return render_template('student/profile.html', student=student)
    except Error as e:
        flash('Error retrieving profile.', 'error')
        print(f"Error: {e}")
        return render_template('student/profile.html', student=None)
    finally:
        cursor.close()
        conn.close()

@app.route('/student/logout')
def student_logout():
    session.pop('student_id', None)
    session.pop('student_name', None)
    return redirect(url_for('index'))

# Exam Cell Routes
# Exam Cell Login Route (Hardcoded Credentials Only)
@app.route('/examcell/login', methods=['GET', 'POST'])
def examcell_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Only allow hardcoded credentials
        if username == 'examcell' and password == 'examcell123':
            session['examcell_user'] = username
            return redirect(url_for('examcell_dashboard'))
        else:
            flash('Invalid credentials', 'error')
    
    return render_template('examcell/login.html')

# Exam Cell Dashboard
@app.route('/examcell/dashboard')
@examcell_login_required
def examcell_dashboard():
    conn = get_db_connection()
    if conn is None:
        flash('Database connection failed. Please try again later.', 'error')
        return render_template('examcell/dashboard.html', applications=[])
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT a.*, s.name as student_name
            FROM applications a
            JOIN students s ON a.student_id = s.student_id
            WHERE a.status = 'pending'
            ORDER BY a.submitted_date DESC
        """)
        applications = cursor.fetchall()
        
        # Parse JSON details
        for app in applications:
            app['details'] = json.loads(app['details'])
        
        return render_template('examcell/dashboard.html', applications=applications)
    except Error as e:
        flash('Error retrieving applications.', 'error')
        print(f"Error: {e}")
        return render_template('examcell/dashboard.html', applications=[])
    finally:
        cursor.close()
        conn.close()
@app.route('/examcell/get_student/<student_id>')
@examcell_login_required
def get_student_profile(student_id):
    conn = get_db_connection()
    if conn is None:
        return jsonify({'error': 'Database connection failed'}), 500

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM students WHERE student_id = %s", (student_id,))
        student = cursor.fetchone()

        if student is None:
            return jsonify({'error': 'Student not found'}), 404

        return jsonify({
            'student_id': student['student_id'],
            'name': student['name'],
            'email': student.get('email', 'N/A'),
            'phone': student.get('phone', 'N/A'),
            'department': student.get('department', 'N/A'),
            'year': student.get('year', 'N/A'),
            'section': student.get('section', 'N/A')
        })
    except Error as e:
        print(f"Error: {e}")
        return jsonify({'error': 'Internal server error'}), 500
    finally:
        cursor.close()
        conn.close()


@app.route('/examcell/action/<int:app_id>/<action>')
@examcell_login_required
def examcell_action(app_id, action):
    if action not in ['approve', 'reject']:
        return jsonify({'error': 'Invalid action'}), 400
    
    status = 'examcell_approved' if action == 'approve' else 'examcell_rejected'
    
    conn = get_db_connection()
    if conn is None:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE applications 
            SET status = %s, examcell_action_date = %s
            WHERE id = %s
        """, (status, datetime.now(), app_id))
        conn.commit()
        return jsonify({'success': True})
    except Error as e:
        print(f"Error: {e}")
        return jsonify({'error': 'Failed to update application'}), 500
    finally:
        cursor.close()
        conn.close()


@app.route('/examcell/logout')
def examcell_logout():
    session.pop('examcell_user', None)
    return redirect(url_for('index'))

# Admin Routes
# Admin Login Route (Hardcoded Credentials Only)
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Only allow hardcoded credentials
        if username == 'admin' and password == 'admin123':
            session['admin_user'] = username
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid credentials', 'error')
    
    return render_template('admin/login.html')

# Admin Dashboard
@app.route('/admin/dashboard')
@admin_login_required
def admin_dashboard():
    conn = get_db_connection()
    if conn is None:
        flash('Database connection failed. Please try again later.', 'error')
        return render_template('admin/dashboard.html', applications=[])
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT a.*, s.name as student_name
            FROM applications a
            JOIN students s ON a.student_id = s.student_id
            WHERE a.status = 'examcell_approved'
            ORDER BY a.submitted_date DESC
        """)
        applications = cursor.fetchall()
        
        # Parse JSON details
        for app in applications:
            app['details'] = json.loads(app['details'])
        
        return render_template('admin/dashboard.html', applications=applications)
    except Error as e:
        flash('Error retrieving applications.', 'error')
        print(f"Error: {e}")
        return render_template('admin/dashboard.html', applications=[])
    finally:
        cursor.close()
        conn.close()
@app.route('/admin/get_student/<student_id>')
@admin_login_required
def get_student_profile_admin(student_id):
    conn = get_db_connection()
    if conn is None:
        return jsonify({'error': 'Database connection failed'}), 500

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM students WHERE student_id = %s", (student_id,))
        student = cursor.fetchone()

        if student is None:
            return jsonify({'error': 'Student not found'}), 404

        return jsonify({
            'student_id': student['student_id'],
            'name': student['name'],
            'email': student.get('email', 'N/A'),
            'phone': student.get('phone', 'N/A'),
            'department': student.get('department', 'N/A'),
            'year': student.get('year', 'N/A'),
            'section': student.get('section', 'N/A')
        })
    except Error as e:
        print(f"Error: {e}")
        return jsonify({'error': 'Internal server error'}), 500
    finally:
        cursor.close()
        conn.close()


@app.route('/admin/action/<int:app_id>/<action>')
@admin_login_required
def admin_action(app_id, action):
    if action not in ['approve', 'reject']:
        return jsonify({'error': 'Invalid action'}), 400
    
    status = 'admin_approved' if action == 'approve' else 'admin_rejected'
    
    conn = get_db_connection()
    if conn is None:
        return jsonify({'error': 'Database connection failed'}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE applications 
            SET status = %s, admin_action_date = %s
            WHERE id = %s
        """, (status, datetime.now(), app_id))
        conn.commit()
        return jsonify({'success': True})
    except Error as e:
        print(f"Error: {e}")
        return jsonify({'error': 'Failed to update application'}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_user', None)
    return redirect(url_for('index'))

# Updated Certificate Download Function with proper QR code URL
@app.route('/download/<int:app_id>')
@student_login_required
def download_certificate(app_id):
    # Get application details
    conn = get_db_connection()
    if conn is None:
        flash('Database connection failed. Please try again later.', 'error')
        return redirect(url_for('my_applications'))
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT a.*, s.name, s.student_id, s.department, s.year
            FROM applications a
            JOIN students s ON a.student_id = s.student_id
            WHERE a.id = %s AND a.student_id = %s AND a.status = 'admin_approved'
        """, (app_id, session['student_id']))
        application = cursor.fetchone()
        
        if not application:
            flash('Certificate not found or not approved', 'error')
            return redirect(url_for('my_applications'))
        
        # Parse application details
        details = json.loads(application['details'])
        
        # Generate certificate based on application type
        if application['application_type'] == 'Bonafide Certificate':
            # Generate QR code with proper base URL
            base_url = get_qr_base_url(request)
            qr_data = f"{base_url}/bonafide-auto/{app_id}/{application['student_id']}"
            qr_code = generate_qr_code(qr_data)
            
            # Debug: Print the QR URL
            print(f"QR Code URL: {qr_data}")
            
            return render_template('certificates/bonafide.html', 
                                 application=application, 
                                 details=details,
                                 qr_code=qr_code,
                                 qr_url=qr_data,  # Pass URL for debugging
                                                                  date=datetime.now())
        elif application['application_type'] == 'Bus Pass Registration':
            validity_date = calculate_validity(details.get('duration', '1month'))
            return render_template('certificates/buspass.html', 
                                 application=application, 
                                 details=details,
                                 validity_date=validity_date,
                                 profile_photo=details.get('profile_photo'),
                                 date=datetime.now())
        elif application['application_type'] == 'Bus Pass Renewal':
            validity_date = calculate_validity(details.get('renewal_duration', '1month'))
            return render_template('certificates/buspass_renewal.html', 
                                 application=application, 
                                 details=details,
                                 validity_date=validity_date,
                                 date=datetime.now())
        elif application['application_type'] == 'Exam Application':
            return render_template('certificates/exam_admit.html', 
                                 application=application, 
                                 details=details,
                                 date=datetime.now())
        else:
            return render_template('certificates/generic.html', 
                                 application=application, 
                                 details=details,
                                 date=datetime.now())
    except Error as e:
        flash('Error retrieving certificate.', 'error')
        print(f"Error: {e}")
        return redirect(url_for('my_applications'))
    finally:
        cursor.close()
        conn.close()

# New route for automatic download when QR code is scanned
@app.route('/bonafide-auto/<int:app_id>/<student_id>')
def bonafide_auto_download(app_id, student_id):
    conn = get_db_connection()
    if conn is None:
        return "Database connection failed", 500
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT a.*, s.name, s.student_id, s.department, s.year
            FROM applications a
            JOIN students s ON a.student_id = s.student_id
            WHERE a.id = %s AND s.student_id = %s AND a.status = 'admin_approved' 
            AND a.application_type = 'Bonafide Certificate'
        """, (app_id, student_id))
        application = cursor.fetchone()
        
        if application:
            details = json.loads(application['details'])
            # Generate QR code with proper base URL
            base_url = get_qr_base_url(request)
            qr_data = f"{base_url}/bonafide-auto/{app_id}/{student_id}"
            qr_code = generate_qr_code(qr_data)
            
            # Render template with auto-download JavaScript
            return render_template('certificates/bonafide_auto.html', 
                                 application=application, 
                                 details=details,
                                 qr_code=qr_code,
                                 date=datetime.now())
        else:
            return "Invalid Certificate", 404
    except Error as e:
        print(f"Error: {e}")
        return "Error retrieving certificate", 500
    finally:
        cursor.close()
        conn.close()

# Backward compatibility - redirect old QR codes to new route
@app.route('/verify/bonafide/<int:app_id>/<student_id>')
def verify_bonafide(app_id, student_id):
    return redirect(url_for('bonafide_auto_download', app_id=app_id, student_id=student_id))

def calculate_validity(duration):
    """Calculate validity date based on duration"""
    validity_map = {
        '1month': 30,
        '3months': 90,
        '6months': 180,
        '1year': 365
    }
    
    days = validity_map.get(duration, 30)
    valid_until = datetime.now() + timedelta(days=days)
    return valid_until.strftime('%B %d, %Y')

# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

# Context processor to make session available in all templates
@app.context_processor
def inject_user():
    return dict(session=session, datetime=datetime)

# Add a route to show network info for debugging
@app.route('/network-info')
def network_info():
    network_ip = get_network_ip()
    return jsonify({
        'network_ip': network_ip,
        'host': request.host,
        'host_url': request.host_url,
        'qr_base_url': get_qr_base_url(request)
    })

# Test database connection route
@app.route('/test-db')
def test_db():
    conn = get_db_connection()
    if conn:
        conn.close()
        return jsonify({
            'status': 'success',
            'message': 'Database connection successful',
            'config': {
                'host': app.config['MYSQL_HOST'],
                'database': app.config['MYSQL_DB'],
                'user': app.config['MYSQL_USER']
            }
        })
    else:
        return jsonify({
            'status': 'error',
            'message': 'Database connection failed',
            'config': {
                'host': app.config['MYSQL_HOST'],
                'database': app.config['MYSQL_DB'],
                'user': app.config['MYSQL_USER']
            }
        }), 500

if __name__ == '__main__':
    # Get network IP for display
    network_ip = get_network_ip()
    print(f"\n{'='*50}")
    print(f"Server starting...")
    print(f"Local URL: http://127.0.0.1:5000")
    print(f"Network URL: http://{network_ip}:5000")
    print(f"{'='*50}")
    print(f"\nTo access from your phone:")
    print(f"1. Make sure your phone is on the same Wi-Fi network")
    print(f"2. Open browser and go to: http://{network_ip}:5000")
    print(f"{'='*50}\n")
    
    # Test database connection on startup
    print("Testing database connection...")
    test_conn = get_db_connection()
    if test_conn:
        print("✓ Database connection successful!")
        test_conn.close()
    else:
        print("✗ Database connection failed!")
        print("Please check your database configuration in config.py")
    print(f"{'='*50}\n")
    
    # For production, set host='0.0.0.0' to make it accessible from network
    app.run(debug=True, host='0.0.0.0', port=5000)