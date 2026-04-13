from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from datetime import datetime
import base64
import os
import db.dbhelper as db

app = Flask(__name__)
app.secret_key = 'your_super_secret_key_here'

PHOTO_FOLDER = os.path.join('static', 'images')
if not os.path.exists(PHOTO_FOLDER):
    os.makedirs(PHOTO_FOLDER)

# ----------------- Helpers -----------------
def is_logged_in():
    return 'user_id' in session

def get_user_by_id_simple(user_id):
    return db.get_user_by_id(user_id)

@app.context_processor
def inject_global_functions():
    return dict(get_user_by_id_simple=get_user_by_id_simple)

def get_current_user_type():
    if not is_logged_in():
        return None
    user = get_user_by_id_simple(session['user_id'])
    if user:
        return 'admin' if user['is_admin'] == 1 else 'system_user'
    return None

@app.before_request
def check_authentication():
    allowed = ['index', 'admin_login', 'static', 'check_qr']
    if request.endpoint not in allowed and not is_logged_in():
        return redirect(url_for('admin_login'))

# ----------------- Routes -----------------
@app.route('/')
def index():
    """Main QR Scanner page"""
    return render_template('index.html')

@app.route('/api/check_qr', methods=['POST'])
def check_qr():
    data = request.get_json(silent=True) or {}
    qr_data = data.get('qr_data')
    if not qr_data:
        return jsonify({'success': False, 'message': 'No QR data provided.'})

    student = db.get_student_by_idno(qr_data)
    if student:
        time_in = db.record_attendance(student['idno'])
        photo_filename = student.get('photo_filename')
        photo_path = os.path.join(PHOTO_FOLDER, photo_filename) if photo_filename else None
        photo_url = url_for('static', filename='images/' + photo_filename) \
                    if photo_filename and os.path.exists(photo_path) \
                    else 'https://via.placeholder.com/100x100?text=NO+PHOTO'
        try:
            time_str = datetime.strptime(time_in, '%Y-%m-%d %H:%M:%S').strftime('%I:%M:%S %p')
        except Exception:
            time_str = time_in
        return jsonify({
            'success': True,
            'student': student,
            'photo_url': photo_url,
            'message': f"Attendance recorded for {student.get('firstname')} {student.get('lastname')} at {time_str}"
        })
    return jsonify({'success': False, 'message': 'Student not found.'})

# ----------------- Authentication -----------------
@app.route('/adminlogin', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        user = db.get_user_by_email(email)
        if user and user.get('password') == password:
            session['user_id'] = user.get('id')
            return redirect(url_for('user_management')) if user.get('is_admin') == 1 else redirect(url_for('student_management'))
        return render_template('adminlogin.html', error='Invalid credentials.')
    return render_template('adminlogin.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ----------------- User Management -----------------
@app.route('/user_management', methods=['GET', 'POST'])
def user_management():
    user = get_user_by_id_simple(session.get('user_id'))
    if not user or user.get('is_admin') != 1:
        return redirect(url_for('student_management'))

    error = None
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        name = email.split('@')[0].title() if email else ''
        if not db.add_system_user(name, email, password):
            error = "User email already exists."
        else:
            return redirect(url_for('user_management'))

    all_users = db.get_all_users()
    return render_template('usermngt.html', users=all_users, error=error)

# ----------------- Student Management -----------------
@app.route('/student_management')
def student_management():
    students_list = db.get_all_students()
    return render_template('studentmngt.html', students=students_list)

# ----------------- Add/Edit Student -----------------
@app.route('/add_student', methods=['GET', 'POST'])
@app.route('/add_student/<idno>', methods=['GET', 'POST'])
def add_student(idno=None):
    courses = ['BSIT', 'BSCS', 'BSCPE', 'BSEE']
    levels = ['1', '2', '3', '4']
    student = db.get_student_by_idno(idno) if idno else None
    error = None

    if request.method == 'POST':
        new_idno = request.form.get('idno', '').strip()
        if not idno and db.get_student_by_idno(new_idno):
            error = "Student ID already exists."
            return render_template('student.html', courses=courses, levels=levels, current_student=student, is_edit_mode=idno is not None, error=error)

        lastname = request.form.get('lastname', '').strip()
        firstname = request.form.get('firstname', '').strip()
        course = request.form.get('course', '').strip()
        level = request.form.get('level', '').strip()
        image_data = request.form.get('image_data')
        photo_filename = student.get('photo_filename') if student else None

        if image_data:
            try:
                header, encoded = image_data.split(',', 1)
                decoded_data = base64.b64decode(encoded)
                photo_filename = f'{new_idno}.jpg'
                photo_path = os.path.join(PHOTO_FOLDER, photo_filename)
                if not os.path.exists(PHOTO_FOLDER):
                    os.makedirs(PHOTO_FOLDER)
                with open(photo_path, 'wb') as f:
                    f.write(decoded_data)
            except Exception as e:
                print(f"Error saving photo for {new_idno}: {e}")
                photo_filename = student.get('photo_filename') if student else None

        if idno:
            db.update_student(idno, lastname, firstname, course, level, photo_filename)
        else:
            db.add_student(new_idno, lastname, firstname, course, level, photo_filename)
        return redirect(url_for('student_management'))

    return render_template('student.html', courses=courses, levels=levels, current_student=student, is_edit_mode=idno is not None)

# ----------------- Attendance View -----------------
@app.route('/view_attendance')
def view_attendance():
    selected_date = request.args.get('date', datetime.today().strftime('%Y-%m-%d'))
    daily_attendance = db.get_attendance_by_date(selected_date)
    return render_template('viewattendance.html', attendance=daily_attendance, selected_date=selected_date)

# ----------------- Delete Student -----------------
@app.route('/delete_student/<idno>', methods=['POST'])
def delete_student_route(idno):
    student = db.get_student_by_idno(idno)
    if student:
        photo_filename = student.get('photo_filename')
        db.delete_student(idno, photo_filename)
        if photo_filename:
            photo_path = os.path.join(PHOTO_FOLDER, photo_filename)
            if os.path.exists(photo_path):
                try:
                    os.remove(photo_path)
                except Exception as e:
                    print(f"Error deleting file {photo_path}: {e}")
    return redirect(url_for('student_management'))

# ----------------- Run App -----------------
if __name__ == '__main__':
    db.setup_database()
    if not os.path.exists(PHOTO_FOLDER):
        os.makedirs(PHOTO_FOLDER)
    app.run(debug=True)
