import oracledb

def get_connection():
    connection = oracledb.connect(
        user='Portal',
        password='Portal',
        dsn='localhost:1521/ORCL0PDB'
    )
    return connection


def get_subject_for_faculty(employee_id):
    try:
        print("Looking for subj assigned to ", employee_id)
        conn = get_connection()
        cursor = conn.cursor()

        query = "SELECT subject FROM faculty_subjects WHERE faculty_id = :fid"
        cursor.execute(query, {'fid': employee_id})
        result = cursor.fetchone()
        print("Query result: ", result)

        cursor.close()
        conn.close()

        return result[0] if result else None
    except Exception as e:
        print("Error fetching subject:", e)
        return None