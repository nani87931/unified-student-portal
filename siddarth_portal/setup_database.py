import mysql.connector
from mysql.connector import Error

def create_database():
    try:
        # Connect to MySQL server (without specifying database)
        connection = mysql.connector.connect(
            host='localhost',
            user='root',
            password='Nani@999'  # Add your MySQL root password here
        )
        
        cursor = connection.cursor()
        
        # Create database
        cursor.execute("CREATE DATABASE IF NOT EXISTS siddharth_portal")
        print("Database 'siddharth_portal' created successfully!")
        
        # Use the database
        cursor.execute("USE siddharth_portal")
        
        # Create students table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(100) NOT NULL,
                phone VARCHAR(20),
                department VARCHAR(100),
                year VARCHAR(20),
                section VARCHAR(10),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("Table 'students' created successfully!")
        
        # Create applications table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id VARCHAR(50) NOT NULL,
                application_type VARCHAR(100) NOT NULL,
                details JSON,
                status VARCHAR(50) DEFAULT 'pending',
                submitted_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                examcell_action_date TIMESTAMP NULL,
                admin_action_date TIMESTAMP NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id)
            )
        """)
        print("Table 'applications' created successfully!")
        
        # Create examcell_users table (not needed since we're using hardcoded login)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS examcell_users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                name VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("Table 'examcell_users' created successfully!")
        
        # Create admin_users table (not needed since we're using hardcoded login)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admin_users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                name VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("Table 'admin_users' created successfully!")
        
        connection.commit()
        print("\nAll tables created successfully!")
        print("Database setup completed!")
        
    except Error as e:
        print(f"Error: {e}")
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

if __name__ == "__main__":
    create_database()