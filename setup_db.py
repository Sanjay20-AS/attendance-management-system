import os
import pymysql
from pathlib import Path
from app import app, db, User
from werkzeug.security import generate_password_hash

def init_db():
    with app.app_context():
        # Create all tables
        db.create_all()
        
        # Check if admin user exists
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                password=generate_password_hash('admin123'),
                role='admin'
            )
            db.session.add(admin)
        
        # Check if test user exists
        user = User.query.filter_by(username='user').first()
        if not user:
            user = User(
                username='user',
                password=generate_password_hash('user123'),
                role='user'
            )
            db.session.add(user)
        
        db.session.commit()
        print("Database initialized with admin and test user accounts!")

def setup_database():
    # Create data directory if it doesn't exist
    data_dir = Path('data')
    data_dir.mkdir(exist_ok=True)

    # Connect to MySQL without specifying a database
    connection = pymysql.connect(
        host='localhost',
        user='root',
        password='2006'
    )

    try:
        with connection.cursor() as cursor:
            # Drop database if exists
            cursor.execute('DROP DATABASE IF EXISTS attendance_db')
            
            # Create database
            cursor.execute('CREATE DATABASE attendance_db')
            
            # Use the database
            cursor.execute('USE attendance_db')
            
            # Create users table with TEXT type for password
            cursor.execute('''
                CREATE TABLE users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(80) UNIQUE NOT NULL,
                    password TEXT NOT NULL,
                    role VARCHAR(20) NOT NULL DEFAULT 'user',
                    register_number VARCHAR(20) UNIQUE NOT NULL,
                    registered_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create attendance table
            cursor.execute('''
                CREATE TABLE attendance (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    date DATE NOT NULL,
                    in_time TIME,
                    out_time TIME,
                    status VARCHAR(20) NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            ''')
            
            # Create students table
            cursor.execute('''
                CREATE TABLE students (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(80) NOT NULL,
                    register_number VARCHAR(20) UNIQUE NOT NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    face_embedding LONGBLOB
                )
            ''')
            
            # Insert default users
            admin_password = generate_password_hash('admin123')
            user_password = generate_password_hash('user123')
            
            cursor.execute('''
                INSERT INTO users (username, password, role, register_number)
                VALUES (%s, %s, %s, %s)
            ''', ('admin', admin_password, 'admin', 'admin'))
            
            cursor.execute('''
                INSERT INTO users (username, password, role, register_number)
                VALUES (%s, %s, %s, %s)
            ''', ('user', user_password, 'user', 'user'))
            
            # Create a file to indicate database setup
            with open(data_dir / 'database_setup.txt', 'w') as f:
                f.write('Database setup completed successfully\n')
                f.write('Database: attendance_db\n')
                f.write('Location: MySQL Server\n')
                f.write('Tables: users, attendance, students\n')
                f.write('Default users created:\n')
                f.write('- Admin: username=admin, password=admin123\n')
                f.write('- User: username=user, password=user123\n')
            
            print("Database setup completed successfully!")
            
    except Exception as e:
        print(f"Error setting up database: {str(e)}")
        raise
    finally:
        connection.close()

if __name__ == '__main__':
    init_db()
    setup_database() 