from flask import Flask, make_response, render_template, request, redirect, url_for, session
import db_utils
import os
# import google.generativeai as genai
from db_utils import get_connection
from openai import OpenAI
from functools import wraps
from datetime import datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)

def send_fee_reminders():
    conn = get_connection()
    cursor = conn.cursor()

    try:
        # today = datetime.today().date()
        today=datetime.now()
        due_date = datetime(2025, 8, 10,17,32,20)

        if today == datetime(2025, 8, 5, 17, 32,15):
            title = "Fee Payment Reminder – Due Soon"
            message_template = "Dear {name}, this is a reminder to pay your semester fee by 10th August to avoid penalties."
        elif today == due_date:
            title = "Final Reminder – Fee Due Today"
            message_template = "Dear {name}, today is the last day to pay your semester fee. Kindly clear the dues immediately."
        else:
            print(f"[INFO] No reminders to send today ({today}).")
            return

        # Fetch students who haven't paid fees after 1st July
        cursor.execute("""
            SELECT unique_id, name
            FROM fee_status
            WHERE due_amount>0
        """)

        defaulters = cursor.fetchall()
        print(defaulters)

        if not defaulters:
            print("[INFO] No defaulters found.")
            return

        for unique_id, name in defaulters:
            message = message_template.format(name=name)

            cursor.execute("""
                INSERT INTO notifications (
                    title, message, recipient_type, branch, year, roll_number,
                    created_by_id, created_by_name, created_at
                )
                VALUES (
                    :title, :message, 'custom', NULL, NULL, :roll_number,
                    :created_by_id, :created_by_name, CURRENT_TIMESTAMP
                )
            """, {
                'title': title,
                'message': message,
                'roll_number': unique_id,
                'created_by_id': 'system',
                'created_by_name': 'system'
            })

        conn.commit()
        print(f"[SUCCESS] Reminders sent to {len(defaulters)} students on {today}.")

    except Exception as e:
        conn.rollback()
        print(f"[ERROR] Failed to send reminders: {e}")

    finally:
        cursor.close()
        conn.close()

if __name__=='__main__':
    send_fee_reminders()