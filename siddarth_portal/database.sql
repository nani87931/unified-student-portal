CREATE DATABASE IF NOT EXISTS siddharth_portal;
USE siddharth_portal;

-- Students table
CREATE TABLE students (
    student_id VARCHAR(20) PRIMARY KEY,
    password VARCHAR(255) NOT NULL,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL,
    phone VARCHAR(15) NOT NULL,
    department VARCHAR(50) NOT NULL,
    year INT NOT NULL,
    section VARCHAR(10) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Exam Cell users
CREATE TABLE examcell_users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    name VARCHAR(100) NOT NULL
);

-- Admin users
CREATE TABLE admin_users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    name VARCHAR(100) NOT NULL
);

-- Applications table
CREATE TABLE applications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id VARCHAR(20),
    application_type VARCHAR(50) NOT NULL,
    details JSON,
    status ENUM('pending', 'examcell_approved', 'examcell_rejected', 'admin_approved', 'admin_rejected') DEFAULT 'pending',
    submitted_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    examcell_action_date TIMESTAMP NULL,
    admin_action_date TIMESTAMP NULL,
    FOREIGN KEY (student_id) REFERENCES students(student_id)
);

-- Insert sample data
INSERT INTO examcell_users (username, password, name) VALUES 
('examcell1', 'password123', 'Exam Cell Officer');

INSERT INTO admin_users (username, password, name) VALUES 
('admin1', 'admin123', 'Administrator');