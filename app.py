#app.py
#3 py files for student, faculty and admin + 1 main file
#prevent direct log in/log out
#save login details

from flask import Flask, make_response, render_template, request, redirect, url_for, session
import db_utils
import threading
import time
import os
# import google.generativeai as genai
from db_utils import get_connection
from openai import OpenAI
from functools import wraps
from datetime import datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)

# def send_fee_reminders():
#     conn = get_connection()
#     cursor = conn.cursor()
#
#     while True:
#         now=datetime.now()
#         print("CHECKING")
#
#         try:
#         # today = datetime.today().date()
#             today=datetime.now()
#             due_date = datetime(2025, 8, 5,17,49,00)
#
#             if (datetime(2025, 8,5,17,55,30)<=today < datetime(2025, 8, 5, 17, 56,50)):
#                 title = "Fee Payment Reminder – Due Soon"
#                 message_template = "Dear {name}, this is a reminder to pay your semester fee by 10th August to avoid penalties."
#             elif today == due_date:
#                 title = "Final Reminder – Fee Due Today"
#                 message_template = "Dear {name}, today is the last day to pay your semester fee. Kindly clear the dues immediately."
#             else:
#                 print(f"[INFO] No reminders to send today ({today}).")
#                 return
#
#         # Fetch students who haven't paid fees after 1st July
#             cursor.execute("""
#             SELECT unique_id, name
#             FROM fee_status
#             WHERE due_amount>0
#         """)
#
#             defaulters = cursor.fetchall()
#             print(defaulters)
#
#             if not defaulters:
#                 print("[INFO] No defaulters found.")
#                 return
#
#             for unique_id, name in defaulters:
#                 message = message_template.format(name=name)
#
#                 cursor.execute("""
#                 INSERT INTO notifications (
#                     title, message, recipient_type, branch, year, roll_number,
#                     created_by_id, created_by_name, created_at
#                 )
#                 VALUES (
#                     :title, :message, 'custom', NULL, NULL, :roll_number,
#                     :created_by_id, :created_by_name, CURRENT_TIMESTAMP
#                 )
#             """, {
#                 'title': title,
#                 'message': message,
#                 'roll_number': unique_id,
#                 'created_by_id': 'system',
#                 'created_by_name': 'system'
#             })
#
#             conn.commit()
#             print(f"[SUCCESS] Reminders sent to {len(defaulters)} students on {today}.")
#
#         except Exception as e:
#             conn.rollback()
#             print(f"[ERROR] Failed to send reminders: {e}")
#             time.sleep(10)
#         finally:
#             cursor.close()
#             conn.close()

# genai.configure(api_key = "AIzaSyAWdccX9J87fG1GgAjPHITnaUjfbLdyTf4")
#
# def gemini_check_marks(name, subject, marks, threshold=40):
#     try:
#         model = genai.GenerativeModel('google/gemma-7b')#gemini-pro')
#
#         prompt = f"""
#         Student {name} has scored {marks} marks in {subject}.
#         The threshold to pass is {threshold}.
#         Should we alert the student about poor performance?
#
#         If yes, generate a message like a concerned teacher.
#         If no alert is needed, just respond with: "No action needed".
#         """
#         print(prompt)
#         response = model.generate_content(prompt)
#         return response.text.strip()
#
#     except Exception as e:
#         return f"[Gemini AI Error] {str(e)}"
def generate_marks_alerts(roll_number, subject):
    conn = get_connection()
    cursor = conn.cursor()

    # Set up local Ollama API (Gemma)
    client = OpenAI(
        base_url='http://localhost:11434/v1/',
        api_key='ollama'
    )

    try:
        print("🔍 Running AI alert logic for low marks...")

        # Get students with low marks
        cursor.execute("""
            SELECT unique_id, subject, total 
            FROM exam_results 
            WHERE unique_id=:roll_number AND subject=:subject AND total < 30
            """,{'roll_number': roll_number, 'subject': subject})
        students = cursor.fetchall()
        print(f"📊 Found {len(students)} students below threshold.")


        if not students:
            print("✅ All students are above the threshold. No alerts.")
            return
        else:
            for roll, subject, total in students:
                print(f"\n🔔 Generating alert for {roll} - {subject}: {total} marks")

                messages = [
                    {"role": "system", "content": (
                        "You are a professional academic assistant that writes short, crisp and direct message to encourage students who have scored less marks so far in the subject."
                        "for students who have scored less in marks, your message should be short, under 40 words and well formatted."
                        "Do not give options or explainations, you are at a status of authority and are helping your students."
                    )
                     },
                    {"role": "user",
                     "content": f"Student with roll number {roll} has scored less marks in {subject}. Draft a short alert message, under 40 words, to motivate them to improve and reach out to their faculty for assistance. It should be the final message without any options. Do not include a subject seperately."}
                ]

                response = client.chat.completions.create(
                    model="gemma3:1b",
                    messages=messages
                )

                ai_message= response.choices[0].message.content

                insert_query = """
                                INSERT INTO notifications (
                                    title, message, recipient_type,
                                    roll_number, created_by_id, created_by_name, created_at
                                ) VALUES (
                                    :title, :message, :recipient_type,
                                    :roll_number, :created_by_id, :created_by_name, :created_at
                                )
                            """

                cursor.execute(insert_query, {
                    'title': f"Low Marks Alert: {subject}",
                    'message': ai_message,
                    'recipient_type': 'custom',
                    'roll_number': roll,
                    'created_by_id': 'system',
                    'created_by_name': 'system',
                    'created_at': datetime.now()
                })
                conn.commit()
                print("All alerts generated and saved to notifications table.")

                # alert_msg = response.choices[0].message.content
                # print(f"📩 AI Alert for {roll}:\n{alert_msg}")

    except Exception as e:
        print(f"❌ Error generating alerts: {e}")

def generate_attendance_alerts(roll_number, subject):
    conn = get_connection()
    cursor = conn.cursor()
    print("Reached the gen_att_alert function")

    # Set up local Ollama API (Gemma)
    client = OpenAI(
        base_url='http://localhost:11434/v1/',
        api_key='ollama'
    )

    try:
        print("🔍 Running AI alert logic for low attendance...")

        # Get students with low attendance
        cursor.execute("""
            SELECT total_present 
            FROM attendance  
            WHERE unique_id=:roll_number AND subject=:subject AND total_present <15
            """,{'roll_number': roll_number, 'subject': subject})
        result = cursor.fetchall()

        print(f"📊 Found {len(result)} students below threshold.")

        if not result:
            print("✅ Attendance is sufficient or no record found. No alert sent.")
            return

        total_present = result[0]
        print(f"\n🔔 Generating alert for {roll_number} - {subject}: {total_present} days present")

        messages = [
                    {"role": "system", "content": (
                        "You are a professional academic assistant that writes short, crisp and direct message to encourage students who have less attendance so far in the subject."
                        "for students who have poor attendance, your message should be short, under 40 words and well formatted."
                        "Do not give options or explainations, you are at a status of authority and are helping your students."
                    )
                     },
                    {"role": "user",
                     "content": f"Student with roll number {roll_number} has poor attendance in {subject}. Draft a short alert message, under 40 words, informing them that maintaining 75% attendance is mandatory and students may get detained for having poor attendance. It should be the final message without any options. Do not include a subject seperately."}
        ]

        response = client.chat.completions.create(
                    model="gemma3:1b",
                    messages=messages
        )

        ai_message= response.choices[0].message.content

        insert_query = """
            INSERT INTO notifications (
                title, message, recipient_type,
                roll_number, created_by_id, created_by_name, created_at
                ) VALUES (
                    :title, :message, :recipient_type,
                    :roll_number, :created_by_id, :created_by_name, :created_at
                )
            """

        cursor.execute(insert_query, {
                    'title': f"Low Attendance Alert: {subject}",
                    'message': ai_message,
                    'recipient_type': 'custom',
                    'roll_number': roll_number,
                    'created_by_id': 'system',
                    'created_by_name': 'system',
                    'created_at': datetime.now()
                })
        conn.commit()
        print("All alerts generated and saved to notifications table.")

                # alert_msg = response.choices[0].message.content
                # print(f"📩 AI Alert for {roll}:\n{alert_msg}")

    except Exception as e:
        print(f"❌ Error generating alerts: {e}")


UPLOAD_FOLDER= 'static/uploads'
ALLOWED_EXTENSIONS = set(['png', 'jpg', 'jpeg'])
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
@app.route('/')

@app.route('/signin', methods=['GET', 'POST'])
def signin():
    # user_type_cookie = request.cookies.get('user_type')
    # roll_or_emp_cookie = request.cookies.get('roll_or_emp')
    # password_cookie = request.cookies.get('password')
    #
    # if user_type_cookie and roll_or_emp_cookie and password_cookie:
    #     try:
    #         conn = get_connection()
    #         cursor = conn.cursor()
    #         cursor.execute("""
    #                     SELECT * FROM users WHERE user_type = :user_type
    #                     AND unique_id = :user_id AND password = :user_password
    #                 """, {
    #             'user_type': user_type_cookie,
    #             'user_id': roll_or_emp_cookie,
    #             'user_password': password_cookie
    #         })
    #         result = cursor.fetchone()
    #
    #         if result:
    #             if user_type_cookie == 'student':
    #                 return redirect(url_for('student_dashboard', roll_number=roll_or_emp_cookie))
    #             elif user_type_cookie == 'faculty':
    #                 return redirect(url_for('faculty_dashboard', employee_id=roll_or_emp_cookie))
    #             elif user_type_cookie == 'admin':
    #                 return redirect(url_for('admin_dashboard', employee_id=roll_or_emp_cookie))
    #     except Exception as e:
    #         print(f"Auto-login failed: {e}")
    #     finally:
    #         cursor.close()
    #         conn.close()


    if request.method == 'POST':
        user_type = request.form['user_type']
        roll_or_emp = request.form.get('roll_number')
        password = request.form.get('password')

        try:
            conn = get_connection()
            cursor = conn.cursor()

            query = """SELECT * FROM users WHERE user_type = :user_type
                      AND unique_id = :user_id
                      AND password = :user_password 
                    """

            cursor.execute(query, {
                'user_type': user_type.strip(),
                'user_id': roll_or_emp.strip(),
                'user_password': password.strip()
            })

            result = cursor.fetchone()
            print("Trying login with:", user_type, roll_or_emp, password)
            print("DB result:", result)


            if result:
                name= result[1]
                roll_or_emp = result[2]

                log_query = """
                    INSERT INTO login_logs (user_type, name, unique_id)
                    VALUES (:user_type, :name, :unique_id)
                """
                cursor.execute(log_query, {
                    'user_type': user_type,
                    'name': result[1],  # Assuming name is the 2nd column (adjust index if needed)
                    'unique_id': roll_or_emp
                })
                conn.commit()
                response= None

                if user_type == 'student':
                    return redirect(url_for('student_dashboard', roll_number=roll_or_emp))
                elif user_type == 'faculty':
                    return redirect(url_for('faculty_dashboard', employee_id=roll_or_emp))
                elif user_type == 'admin':
                    return redirect(url_for('admin_dashboard', employee_id=roll_or_emp))

                # if remember_me and response:
                #     max_age= 7*24*60*60
                #     response.set_cookie('user_type', user_type, max_age=max_age)
                #     response.set_cookie('roll_or_emp', roll_or_emp, max_age=max_age)
                #     response.set_cookie('password', password, max_age=max_age)
                #
                # return response
            else:
                return "Incorrect ID or Password"

        except Exception as e:
            return f"Database Error: {e}"

        finally:
            cursor.close()
            conn.close()

    else:
        # saved_user_type = request.cookies.get('user_type', '')
        # saved_roll = request.cookies.get('roll_or_emp', '')
        # saved_password = request.cookies.get('password', '')
        # return render_template('signin.html',
        #                        saved_user_type=saved_user_type,
        #                        saved_roll=saved_roll,
        #                        saved_password=saved_password,
        #                        error=None)
        return render_template('signin.html')

# @app.route('/logout')
# def logout():
#     response = make_response(redirect(url_for('signin')))
#
#     # Clear the cookies by setting them to expire immediately
#     response.set_cookie('user_type', '', expires=0)
#     response.set_cookie('roll_or_emp', '', expires=0)
#     response.set_cookie('password', '', expires=0)
#
#     return response
@app.route('/signup', methods=['GET', 'POST'])
def signup():

    # if 'user_type' in session and 'user_id' in session:
    #     if session['user_type'] == 'student':
    #         return redirect(url_for('student_dashboard', roll_number=session['user_id']))
    #     elif session['user_type'] == 'faculty':
    #         return redirect(url_for('faculty_dashboard', employee_id=session['user_id']))
    #     elif session['user_type'] == 'admin':
    #         return redirect(url_for('admin_dashboard', employee_id=session['user_id']))

    if request.method == 'POST':
        user_type= request.form.get('user_type')
        name= request.form.get('name')
        roll_or_emp = request.form.get('roll_number')
        dob= request.form.get('dob')
        dob_formatted=datetime.strptime(dob, '%Y-%m-%d').strftime('%d/%m/%Y')
        phone = request.form.get('phone')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('conpassword')

        try:
            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute("SELECT * FROM users WHERE user_type=user_type AND unique_id = :1", (roll_or_emp,))
            existing_user = cursor.fetchone()

            if existing_user:
                return render_template("signup.html", error="User already exists. Please sign in.")

            if user_type == 'student':
                roll_number=roll_or_emp
                employee_id= None
            else:
                roll_number= None
                employee_id= roll_or_emp


            if user_type=='student':
                branch= request.form.get('branch')
                year= request.form.get('year')
                semester = request.form.get('semester')

                insert_query = """
                               INSERT INTO users (user_type, name, unique_id, phone, email, password, dob, branch, year, semester)
                               VALUES (:1, :2, :3, :4, :5, :6, TO_DATE(:7, 'DD-MM-YYYY'), :8, :9, :10) 
                               """
                cursor.execute(insert_query,
                               (user_type, name, roll_or_emp, phone, email, password, dob_formatted, branch, year, semester))
                #
                # insert_query = """
                #                INSERT INTO users (user_type, name, unique_id, phone, email, password, dob, branch, year, semester)
                #            VALUES (:1, :2, :3, :4, :5, :6, TO_DATE(:7, 'DD-MM-YYYY'), :8, :9, :10)
                #            """
                # cursor.execute(insert_query, (user_type, name, roll_or_emp, phone, email, password, dob, branch, year, semester))

                conn.commit()
                cursor.close()
                conn.close()

                if user_type == 'student':
                    # session['logged_in'] = True
                    # session['role'] = 'student'
                    # session['user_id'] = roll_number
                    return redirect(url_for('student_dashboard', roll_number=roll_number))
                elif user_type == 'faculty':
                    # session['logged_in'] = True
                    # session['role'] = 'faculty'
                    # session['user_id'] = employee_id
                    return redirect(url_for('faculty_dashboard', employee_id=employee_id))
                elif user_type == 'admin':
                    # session['logged_in'] = True
                    # session['role'] = 'admin'
                    # session['user_id'] = employee_id
                    return redirect(url_for('admin_dashboard', employee_id=employee_id))

        except Exception as e:
            return f"Error: {str(e)}"

    else:
        return render_template('signup.html')

@app.route('/student_dashboard/<roll_number>')
def student_dashboard(roll_number):
    profile_photo_filename= 'default.jpg'

    for file in os.listdir(app.config['UPLOAD_FOLDER']):
        if file.startswith(roll_number+ '.'):
            profile_photo_filename = file
            break

    return render_template('student_dashboard.html', roll_number= roll_number, profile_photo_filename=profile_photo_filename)

@app.route('/student_uploads/<roll_number>', methods=['POST'])
def student_uploads(roll_number):

    file=request.files['photo']

    if file.filename == '':
        return "No selected file", 400

    if file and allowed_file(file.filename):
        ext= file.filename.rsplit('.', 1)[1].lower()
        filename= f"{roll_number}.{ext}"
        filepath=os.path.join(app.config['UPLOAD_FOLDER'], filename)

        file.save(filepath)

        return redirect(url_for('student_dashboard', roll_number=roll_number))

    return "Invalid File", 400

@app.route('/uploads/<employee_id>', methods=['POST'])
def uploads(employee_id):

    file=request.files['photo']

    if file.filename == '':
        return "No selected file", 400

    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"{employee_id}.{ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

        file.save(filepath)

        return redirect(url_for('faculty_dashboard', employee_id=employee_id))

    return "Invalid File", 400

@app.route('/faculty_dashboard/<employee_id>')
def faculty_dashboard(employee_id):
    profile_photo_filename= 'default.jpg'

    for file in os.listdir(app.config['UPLOAD_FOLDER']):
        if file.startswith(employee_id+ '.'):
            profile_photo_filename= file
            break

    return render_template('faculty_dashboard.html', employee_id=employee_id, profile_photo_filename=profile_photo_filename)
@app.route('/admin_uploads/<employee_id>', methods=['POST'])
def admin_uploads(employee_id):
    file=request.files['photo']

    if file.filename == '':
        return "No selected file", 400

    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"{employee_id}.{ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

        file.save(filepath)

        return redirect(url_for('admin_dashboard', employee_id=employee_id))

    return "Invalid File", 400

@app.route('/admin_dashboard/<employee_id>')
def admin_dashboard(employee_id):
    profile_photo_filename= 'default.jpg'

    for file in os.listdir(app.config['UPLOAD_FOLDER']):
        if file.startswith(employee_id+ '.'):
            profile_photo_filename= file
            break

    return render_template('admin_dashboard.html', employee_id=employee_id, profile_photo_filename= profile_photo_filename)

@app.route('/student_dashboard/<roll_number>/profile')
def profile(roll_number):
    conn = db_utils.get_connection()
    cursor = conn.cursor()

    cursor.execute("""SELECT name, dob, phone, email, branch, year, semester 
                    FROM users 
                    WHERE unique_id = :id""",
                   {'id': roll_number})
    student_data = cursor.fetchone()

    cursor.execute("""SELECT due_amount 
                    FROM fee_status 
                    WHERE unique_id = :id""",
                   {'id': roll_number})
    fee_data = cursor.fetchone()

    if student_data:
        name, dob, phone, email, branch, year, semester = student_data
        due_amount= fee_data[0] if fee_data else 0

        return render_template('myprofile.html', roll_number=roll_number, name=name, dob=dob, phone=phone, email=email,
                               branch=branch, semester=semester, year=year, due_amount=due_amount)
    else:
        return "Student not found"

@app.route('/student_dashboard/<roll_number>/fee_records')
def fee_records(roll_number):
    conn = db_utils.get_connection()
    cursor = conn.cursor()

    cursor.execute("""SELECT name, semester 
                        FROM users 
                        WHERE unique_id = :id""",
                   {'id': roll_number})
    student_data = cursor.fetchone()

    try:
        cursor.execute("""
            SELECT AMT_PAID, TO_CHAR(PAY_DATE, 'DD Mon YYYY'), PAY_MODE
            FROM paid_fees
            WHERE UNIQUE_ID = :id
            ORDER BY PAY_DATE DESC
        """, {'id': roll_number})

        fees = cursor.fetchall()  # list of (amount, date, mode)

    except Exception as e:
        return f"<h3>Error fetching fee records: {e}</h3>"

    finally:
        cursor.close()
        conn.close()

    student_name, semester= student_data if student_data else ("N/A","N/A")

    return render_template(
        'fee_records.html',
        roll_number=roll_number,
        student_name=student_name,
        semester=semester,
        fees=fees
    )

@app.route('/student_dashboard/<roll_number>/notifications')
def notifications(roll_number):
    conn = db_utils.get_connection()
    cursor = conn.cursor()

    cursor.execute("""SELECT branch, year 
                    FROM users 
                    WHERE unique_id = :id""",
                   {'id': roll_number})
    student_data = cursor.fetchone()

    if not student_data:
        return render_template("notifications.html", roll_number=roll_number)


    student_branch, student_year = student_data

    cursor.execute("""
            SELECT title, message, recipient_type, branch, year, roll_number, created_by_name, created_at
            FROM notifications
            WHERE 
                recipient_type = 'all'
                OR (recipient_type = 'custom' AND branch IS NULL AND year = :year AND roll_number IS NULL)
                OR (recipient_type = 'custom' AND branch = :branch AND year IS NULL AND roll_number IS NULL)
                OR (recipient_type = 'custom' AND branch = :branch AND year = :year AND roll_number IS NULL)
                OR (recipient_type = 'custom' AND roll_number = :roll_number)
            ORDER BY created_at DESC
        """, {
        "branch": student_branch,
        "year": student_year,
        "roll_number": roll_number
    })

    notifications=cursor.fetchall()

    # Format notifications
    formatted = []
    for title, message, recipient_type, branch, year, roll_number, created_by_name, created_at in notifications:
        if recipient_type == 'all':
            target = "All Students"
        elif roll_number:
            target = f"Student ({roll_number})"
        elif branch and year:
            target = f"{branch} Branch, Year {year}"
        elif branch:
            target = f"{branch} Branch"
        elif year:
            target = f"Year {year}"
        else:
            target = "Custom Target"

        formatted.append({
            "title": title,
            "message": message,
            "target": target,
            "created_by_name": created_by_name,
            "created_at": created_at.strftime("%d %b %Y, %I:%M %p")
        })

    return render_template("notifications.html", notifications=formatted, roll_number=roll_number)

@app.route('/student_dashboard/<roll_number>/attendance')
def attendance(roll_number):
    conn=get_connection()
    cursor=conn.cursor()

    cursor.execute(""" 
        SELECT subject, total_present, percentage ,semester
        FROM attendance
        WHERE unique_id= :1
    """,(roll_number,))
    result= cursor.fetchall()

    attendance=[]
    semester= None

    for row in result:
        attendance.append({
            'subject': row[0],
            'total_present': row[1],
            'percentage': row[2],
            'semester': str(row[3])
        })

        if semester is None and row[3] is not None:
            semester= str(row[3])

    if semester is None:
        semester= ("N/A")

    cursor.execute("""
                   SELECT name
                   FROM users
                   WHERE unique_id = :1
                   """, (roll_number,))
    row = cursor.fetchone()
    name= row[0] if row else "Unknown"

    cursor.close()
    conn.close()

    return render_template('attendance.html', attendance=attendance, roll_number=roll_number, name=name, semester=semester)

@app.route('/student_dashboard/<roll_number>/marks', methods=['GET','POST'])
def marks(roll_number):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT name, semester
        FROM users
        WHERE unique_id = :1
    """, (roll_number,))
    row = cursor.fetchone()

    name = row[0] if row else "Unknown"
    default_semester = row[1] if row else 1

    cursor.execute("""
        SELECT DISTINCT semester 
        FROM exam_results
        WHERE unique_id = :1
    """, (roll_number,))
    sem_results = cursor.fetchall()
    semesters= [str(row[0]) for row in sem_results]

    selected_semester= int(request.form.get("semester")) if request.method=='POST' else default_semester


    cursor.execute("""
        SELECT subject, semester, mid_term, end_term, sessional, grade, total
        FROM exam_results
        WHERE unique_id = :1 AND semester= :2
    """, (roll_number, selected_semester))
    result = cursor.fetchall()

    marks=[]
    for row in result:
        marks.append({
            'subject': row[0],
            'semester': row[1],
            'mid_term': row[2],
            'end_term': row[3],
            'sessional': row[4],
            'grade': row[5],
            'total': row[6]
        })

    cursor.close()
    conn.close()

    return render_template('marks.html', roll_number=roll_number, marks=marks, name=name, semester=selected_semester, semesters=semesters, student_semester= default_semester)

@app.route('/faculty_dashboard/<employee_id>/profile')
def faculty_profile(employee_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        query = "SELECT name, dob, phone, email, dept FROM users WHERE unique_id = :id AND user_type = 'faculty'"
        cursor.execute(query, {"id": employee_id})
        row = cursor.fetchone()
        if row:
            name, dob, phone, email, dept = row
            return render_template(
                'facultyprofile.html',
                employee_id=employee_id,
                name=name,
                dob=dob,
                phone=phone,
                email=email,
                dept=dept
            )
        else:
            return "Faculty not found"
    except Exception as e:
        return f"Database Error: {str(e)}"
    finally:
        cursor.close()
        conn.close()

@app.route('/faculty_dashboard/<employee_id>/add_marks', methods=['GET', 'POST'])
def add_marks(employee_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT subject FROM faculty_subjects WHERE faculty_id = :1", (employee_id,))
    subject_rows = cursor.fetchall()

    if not subject_rows:
        cursor.close()
        conn.close()
        return "No subject assigned to this faculty."

    subjects = [row[0] for row in subject_rows]
    alert = None

    if request.method == 'POST':
        roll_number = request.form['roll_number']
        subject= request.form['subject']
        marks_type = request.form['marks_type'].lower().replace(" ", "_")  # handles Mid Term → mid_term
        marks = request.form['marks']

        cursor.execute("""
                        SELECT name
                        FROM users
                        WHERE unique_id = :1
                       """, (roll_number,))
        name_row = cursor.fetchone()
        name= name_row[0] if name_row else roll_number

        cursor.execute("""
                       SELECT semester
                       FROM exam_results
                       WHERE unique_id = :1 AND subject = :2
                       """, (roll_number, subject))
        sem_row = cursor.fetchone()
        semester = sem_row[0] if sem_row else 1

        # CHeck if exits
        cursor.execute("""
                       SELECT *
                       FROM exam_results
                       WHERE unique_id = :1 AND subject = :2
                       """, (roll_number, subject))
        existing = cursor.fetchone()


        if existing:
            #UPdating marks
            update_query = f"""
                    UPDATE exam_results 
                    SET {marks_type} = :1
                    WHERE unique_id = :2 AND subject = :3
                """
            cursor.execute(update_query, (marks, roll_number, subject))
            print("Update")
        else:
            # Add new
            cursor.execute("""
                           INSERT INTO exam_results 
                           (unique_id, subject, semester, mid_term, end_term, sessional, total, grade)
                           VALUES (:1, :2, :3, NULL, NULL, NULL, NULL, NULL)
                           """, (roll_number, subject, semester))
            update_query = f"""
                    UPDATE exam_results
                    SET {marks_type} = :1
                    WHERE unique_id = :2 AND subject = :3
                """
            cursor.execute(update_query, (marks, roll_number, subject))
            print("Added")

            alert = "Attendance marked successfully."

        conn.commit()
        generate_marks_alerts(roll_number, subject)

        # ai_message= gemini_check_marks(name, subject, marks)
        # print(f"[AI Alert for {roll_number}] {ai_message}")



        cursor.close()
        conn.close()

        return render_template('add_marks.html', employee_id=employee_id, subjects=subjects,
                               alert="Marks updated successfully.")

    return render_template('add_marks.html', employee_id=employee_id, subjects=subjects)


@app.route('/faculty_dashboard/<employee_id>/add_attendance', methods=['GET', 'POST'])
def add_attendance(employee_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT subject FROM faculty_subjects WHERE faculty_id=:1", (employee_id,))
    subject_rows = cursor.fetchall()

    if not subject_rows:
        cursor.close()
        conn.close()
        return "No subject assigned to this faculty."

    subjects= [row[0] for row in subject_rows]
    print(subjects)
    alert= None

    if request.method == 'POST':
        roll_number = request.form.get('roll_number')
        class_col = request.form.get('class_number')  # e.g., CLS1 to CLS30
        status = request.form.get('status')          # 'P' or 'A'
        selected_subject= request.form.get('subject')
        print ("got data")

        conn.commit()
        try:
            # Check if exits
            cursor.execute("""
                SELECT * FROM attendance 
                WHERE unique_id = :1 AND faculty_id = :2 AND subject = :3
            """, (roll_number, employee_id, selected_subject))
            row = cursor.fetchone()
            print("data exits")


            if row:
                # Update
                update_query = f"""
                    UPDATE attendance
                    SET {class_col} = :status
                    WHERE unique_id = :roll_number AND faculty_id = :faculty_id AND subject = :subject
                """
                cursor.execute(update_query,  {
                'status': status,
                'roll_number': roll_number,
                'faculty_id': employee_id,
                'subject': selected_subject
                })
                conn.commit()
            else:

                # Insert new row
                cursor.execute(f"""
                    INSERT INTO attendance (unique_id, faculty_id, subject, {class_col})
                    VALUES (:1, :2, :3, :4)
                """, (roll_number, employee_id, selected_subject, status))
                print("to be added new")
                conn.commit()



            alert = "Attendance marked successfully."

            print("All Done")
            if class_col.strip().upper() == 'CLS20':
                generate_attendance_alerts(roll_number, selected_subject)


        except Exception as e:
            conn.rollback()
            alert = f"Error: {e}"

        finally:
            cursor.close()
            conn.close()

        return render_template('add_attendance.html', alert=alert, employee_id=employee_id, subjects=subjects)

    return render_template('add_attendance.html', employee_id=employee_id, subjects=subjects)


@app.route('/admin_dashboard/<employee_id>/profile')
def admin_profile(employee_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        query = "SELECT name, dob, phone, email FROM users WHERE unique_id = :id AND user_type = 'admin'"
        cursor.execute(query, {"id": employee_id})
        row = cursor.fetchone()

        if row:
            name, dob, phone, email = row
            return render_template('adminprofile.html', employee_id=employee_id, name=name, dob=dob, phone=phone, email=email)
        else:
            return "Admin not found"
    except Exception as e:
        return f"Database Error: {str(e)}"
    finally:
        cursor.close()
        conn.close()


def get_employee_name(conn, employee_id):
    cursor = conn.cursor()
    query = "SELECT name FROM users WHERE unique_id = :id"
    cursor.execute(query, {'id': employee_id})
    result = cursor.fetchone()
    cursor.close()
    return result[0] if result else "Unknown"

@app.route('/admin_dashboard/<employee_id>/admin_notifications', methods=['GET','POST'])
def admin_notifications(employee_id):
    if request.method=='POST':
        conn = get_connection()
        cursor = conn.cursor()

        title= request.form.get('title')
        print("DEBUG: Title received from", title)
        message = request.form.get('message')
        recipient_type= request.form.get('recipient_type')
        branch = request.form.get('branch') or None
        year = request.form.get('year') or None
        roll_number = request.form.get('roll_number') or None
        created_at= datetime.now()
        print(message, recipient_type, year, branch, roll_number, created_at)


        created_by_id = employee_id
        created_by_name = get_employee_name(conn, employee_id)
        print("Created by: ", created_by_id, created_by_name)

        cursor.close()
        conn.close()

        try:
            conn = get_connection()
            cursor = conn.cursor()

            insert_query = """
                       INSERT INTO notifications (title, message, 
                       recipient_type, branch, year, roll_number, 
                       created_by_id, created_by_name, created_at)
                       VALUES (:title, :message, :recipient_type, 
                       :branch, :year, :roll_number, :created_by_id, 
                       :created_by_name, CURRENT_TIMESTAMP)
                   """
            cursor.execute(insert_query, {
                    'title': title,
                    'message': message,
                    'recipient_type': recipient_type,
                    'branch': branch,
                    'year': year,
                    'roll_number': roll_number,
                    'created_by_id': created_by_id,
                    'created_by_name': created_by_name
                    })
            conn.commit()
            print("SUCCESS")
        except Exception as e:
            print("Insert Error:", e)
            conn.rollback()
        finally:
            cursor.close()
            conn.close()

        return render_template('admin_notifications.html', employee_id=employee_id)

    return render_template('admin_notifications.html', employee_id=employee_id)

@app.route('/admin_dashboard/<employee_id>/faculty_notifications', methods=['GET','POST'])
def faculty_notifications(employee_id):
    if request.method=='POST':
        conn = get_connection()
        cursor = conn.cursor()

        title= request.form.get('title')
        print("DEBUG: Title received from", title)
        message = request.form.get('message')
        recipient_type= request.form.get('recipient_type')
        branch = request.form.get('branch') or None
        year = request.form.get('year') or None
        roll_number = request.form.get('roll_number') or None
        created_at= datetime.now()
        print(message, recipient_type, year, branch, roll_number, created_at)


        created_by_id = employee_id
        created_by_name = get_employee_name(conn, employee_id)
        print("Created by: ", created_by_id, created_by_name)

        cursor.close()
        conn.close()

        try:
            conn = get_connection()
            cursor = conn.cursor()

            insert_query = """
                       INSERT INTO notifications (title, message, 
                       recipient_type, branch, year, roll_number, 
                       created_by_id, created_by_name, created_at)
                       VALUES (:title, :message, :recipient_type, 
                       :branch, :year, :roll_number, :created_by_id, 
                       :created_by_name, CURRENT_TIMESTAMP)
                   """
            cursor.execute(insert_query, {
                    'title': title,
                    'message': message,
                    'recipient_type': recipient_type,
                    'branch': branch,
                    'year': year,
                    'roll_number': roll_number,
                    'created_by_id': created_by_id,
                    'created_by_name': created_by_name
                    })
            conn.commit()
            print("SUCCESS")
        except Exception as e:
            print("Insert Error:", e)
            conn.rollback()
        finally:
            cursor.close()
            conn.close()

        return render_template('faculty_notifications.html', employee_id=employee_id)

    return render_template('faculty_notifications.html', employee_id=employee_id)


@app.route('/admin_dashboard/<employee_id>/database', methods=['GET', 'POST'])
def database(employee_id):
    conn= get_connection()
    cursor= conn.cursor()

    selected_year= request.form.get('selected_year') if request.method=='POST' else ''
    selected_branch= request.form.get('selected_branch') if request.method=='POST' else ''

    if selected_year and selected_branch:
        cursor.execute("""
                    SELECT name, unique_id, phone, email, dept, branch, year, semester
                    FROM users
                    WHERE user_type='student' AND year= :1 AND branch= :2
                    ORDER BY year, semester, unique_id
                """,(selected_year,selected_branch))

    elif selected_year:
        cursor.execute("""
                    SELECT name, unique_id, phone, email, dept, branch, year, semester
                    FROM users
                    WHERE user_type='student' AND year= :1
                    ORDER BY year, semester, unique_id
                """,(selected_year,))

    elif selected_branch:
        cursor.execute("""
                    SELECT name, unique_id, phone, email, dept, branch, year, semester
                    FROM users
                    WHERE user_type='student' AND branch= :1
                    ORDER BY year, semester, unique_id
                """,(selected_branch,))

    else:
        cursor.execute("""
                    SELECT name, unique_id, phone, email, dept, branch, year, semester
                    FROM users
                    WHERE user_type='student'
                    ORDER BY year, semester, unique_id
                """)


    rows = cursor.fetchall()

    users = []
    for row in rows:
        users.append({
            'name': row[0],
            'roll_number': row[1],
            'phone': row[2],
            'email': row[3],
            'dept': row[4],
            'branch': row[5],
            'year': row[6],
            'semester': row[7],
        })

    cursor.execute("""
                    SELECT name
                    FROM users
                    WHERE unique_id = :1 and user_type = 'admin'
                    """, (employee_id,))
    row = cursor.fetchone()
    name = row[0] if row else "Unknown"

    cursor.close()
    conn.close()

    return render_template('database.html', users=users, employee_id=employee_id, name=name, selected_year= selected_year, selected_branch= selected_branch)

@app.route('/admin_dashboard/<employee_id>/feestatus', methods=['GET', 'POST'])
def feestatus(employee_id):
    conn= get_connection()
    cursor= conn.cursor()

    selected_year= request.form.get('selected_year') if request.method=='POST' else ''
    selected_branch= request.form.get('selected_branch') if request.method=='POST' else ''

    if selected_year and selected_branch:
        cursor.execute("""
                    SELECT year, unique_id, branch, fees_paid, due_amount
                    FROM fee_status
                    WHERE year= :1 AND branch= :2
                    ORDER BY year, unique_id
                """,(selected_year,selected_branch))

    elif selected_year:
        cursor.execute("""
                    SELECT year, unique_id, branch, fees_paid, due_amount
                    FROM fee_status
                    WHERE year= :1
                    ORDER BY year, unique_id
                """,(selected_year,))

    elif selected_branch:
        cursor.execute("""
                    SELECT year, unique_id, branch, fees_paid, due_amount
                    FROM fee_status
                    WHERE branch= :1
                    ORDER BY year, unique_id
                """,(selected_branch,))

    else:
        cursor.execute("""
                    SELECT year, unique_id, branch, fees_paid, due_amount
                    FROM fee_status
                    ORDER BY year, unique_id
                """)

    rows = cursor.fetchall()
    # print("Rows from DB: ", rows)
    fee_status = []
    for row in rows:
        fee_status.append({
            'year': row[0],
            'roll_number': row[1],
            'branch': row[2],
            'fees_paid': row[3],
            'due_amount': row[4],
        })

    cursor.execute("""
                    SELECT name
                    FROM users
                    WHERE unique_id = :1 and user_type = 'admin'
                    """, (employee_id,))
    row = cursor.fetchone()
    name = row[0] if row else "Unknown"

    cursor.close()
    conn.close()

    return render_template('feestatus.html', fee_status=fee_status, employee_id=employee_id, name=name, selected_year= selected_year, selected_branch= selected_branch)


@app.route('/admin_dashboard/<employee_id>/update_paid_fee', methods=['GET', 'POST'])
def update_paid_fee(employee_id):
    if request.method=='POST':
        pay_date = request.form['pay_date']
        pay_mode= request.form['pay_mode']
        roll_number = request.form['roll_number']
        # print(request.form)
        amt_paid= request.form['amt_paid']
        # amt_paid= request.form.get('amt_paid')
        print(roll_number, pay_date, pay_mode, amt_paid)
        print(request.form)

        conn= get_connection()
        cursor= conn.cursor()

        try:
            insert_query= """
                INSERT INTO paid_fees (id, unique_id, pay_date,pay_mode, amt_paid)
                VALUES (paid_fees_seq.NEXTVAL, :1, TO_DATE (:2, 'YYYY-MM-DD'), :3, :4)
            """
            cursor.execute(insert_query, (roll_number, pay_date, pay_mode, amt_paid))

            conn.commit()
        except Exception as e:
            print("Insert Error:", e)
            conn.rollback()
        finally:
            cursor.close()
            conn.close()

        return render_template('update_paid_fee.html', employee_id=employee_id, message= "Payment recorded sucessfully")
    return render_template('update_paid_fee.html', employee_id=employee_id)

if __name__ == '__main__':
    app.run(debug=True)