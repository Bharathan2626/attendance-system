import os
from datetime import datetime
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, jsonify, flash
)
from werkzeug.utils import secure_filename
import numpy as np
from database import (
    init_db, verify_user, get_user_by_id, add_user,
    add_student, get_all_students, mark_attendance_db,
    get_attendance_by_student, get_all_attendance
)
from face_recog import save_face_image, train_model, predict_face
from config import DATASET_DIR

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Change in production

# Initialize database
init_db()

# Ensure dataset directory exists
os.makedirs(DATASET_DIR, exist_ok=True)

# ------------------- Routes -------------------

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = verify_user(username, password)
        if user:
            session['user_id'] = user['id']
            session['role'] = user['role']
            session['name'] = user['name']
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('student_dashboard'))
        else:
            flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ------------------- Admin Routes -------------------

@app.route('/admin/dashboard')
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    return render_template('admin/dashboard.html', name=session['name'])

@app.route('/admin/students')
def admin_students():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    students = get_all_students()
    return render_template('admin/students.html', students=students)

@app.route('/admin/attendance')
def admin_attendance():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    records = get_all_attendance()
    return render_template('admin/attendance.html', records=records)

@app.route('/admin/add_student', methods=['GET', 'POST'])
def admin_add_student():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        # Get form data
        name = request.form['name']
        username = request.form['username']
        password = request.form['password']
        email = request.form.get('email', '')
        enrollment = request.form['enrollment']
        course = request.form['course']
        year = request.form['year']
        
        # Create user (role=student)
        user_id = add_user(username, password, 'student', name, email)
        if not user_id:
            flash('Username already exists', 'danger')
            return redirect(url_for('admin_add_student'))
        
        # Add student details
        add_student(user_id, enrollment, course, year)
        
        # Now capture images: they will be sent via AJAX from the frontend
        # We'll handle that in a separate API endpoint /api/capture
        # For now, just redirect to a page where camera capture happens
        session['new_student_id'] = user_id
        return redirect(url_for('capture_faces', student_id=user_id))
    
    return render_template('admin/add_student.html')

@app.route('/capture_faces/<int:student_id>')
def capture_faces(student_id):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    return render_template('admin/capture_faces.html', student_id=student_id)

# ------------------- Student Routes -------------------

@app.route('/student/dashboard')
def student_dashboard():
    if session.get('role') != 'student':
        return redirect(url_for('login'))
    return render_template('student/dashboard.html', name=session['name'])

@app.route('/student/mark_attendance')
def mark_attendance():
    if session.get('role') != 'student':
        return redirect(url_for('login'))
    return render_template('student/mark_attendance.html')

@app.route('/student/attendance')
def student_attendance():
    if session.get('role') != 'student':
        return redirect(url_for('login'))
    student_id = session['user_id']
    records = get_attendance_by_student(student_id)
    return render_template('student/attendance.html', records=records)

# ------------------- API Endpoints -------------------

@app.route('/api/capture', methods=['POST'])
def api_capture():
    """Receive an image from webcam and save it for the student."""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    # Expect JSON with image data (base64 or raw) and student_id
    data = request.get_json()
    if not data or 'image' not in data or 'student_id' not in data:
        return jsonify({'error': 'Invalid data'}), 400
    
    student_id = data['student_id']
    image_data = data['image']  # base64 encoded image
    
    # Decode base64 to bytes
    import base64
    header, encoded = image_data.split(',', 1)
    image_bytes = base64.b64decode(encoded)
    
    # Save image
    try:
        filepath = save_face_image(student_id, image_bytes)
        return jsonify({'success': True, 'path': filepath})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/train', methods=['POST'])
def api_train():
    if session.get('role') != 'admin':
        return jsonify({'error': 'Unauthorized'}), 401
    
    success = train_model()
    if success:
        return jsonify({'success': True, 'message': 'Model trained successfully'})
    else:
        return jsonify({'success': False, 'message': 'No face data found'}), 400
    
@app.route('/api/mark_attendance', methods=['POST'])
def api_mark_attendance():
    """Receive an image, recognize the face, and mark attendance."""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json()
    if not data or 'image' not in data:
        return jsonify({'error': 'No image provided'}), 400
    
    # Decode image
    import base64
    header, encoded = data['image'].split(',', 1)
    image_bytes = base64.b64decode(encoded)
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    # Predict
    student_id, confidence = predict_face(img)
    if not student_id:
        return jsonify({'success': False, 'message': 'Face not recognized or confidence too low'})
    
    # Check if the recognized student is the logged-in student? For security, we could enforce that
    # the recognized face must belong to the logged-in user. But if we want to allow any student to mark
    # attendance for themselves, we should verify that student_id == session['user_id'].
    # However, in a real scenario, the student would be logged in, so we can just use session id.
    # But the face recognition might recognize someone else; we need to match.
    # Let's check if recognized student matches logged-in user.
    if int(student_id) != session['user_id']:
        return jsonify({'success': False, 'message': 'Recognized face does not match logged-in user'})
    
    # Mark attendance
    now = datetime.now()
    date_str = now.strftime('%Y-%m-%d')
    time_str = now.strftime('%H:%M:%S')
    mark_attendance_db(student_id, date_str, time_str)
    
    return jsonify({'success': True, 'message': 'Attendance marked successfully'})

# For image decoding we need cv2, so import at top
import cv2

if __name__ == '__main__':
    app.run(debug=True)