-- Create QuestionType Enum
CREATE TYPE question_type AS ENUM ('single', 'multiple', 'boolean', 'fill', 'essay');

-- Create Users table
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create Subjects table
CREATE TABLE IF NOT EXISTS subjects (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    icon VARCHAR(50) DEFAULT 'default',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create Questions table
CREATE TABLE IF NOT EXISTS questions (
    id SERIAL PRIMARY KEY,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    type question_type NOT NULL,
    content TEXT NOT NULL,
    options JSONB,
    answer JSONB NOT NULL,
    explanation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create Practice Records table
CREATE TABLE IF NOT EXISTS practice_records (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    total_count INTEGER NOT NULL,
    correct_count INTEGER NOT NULL,
    answers JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert Initial Admin User (password is 'admin123' hashed with something like bcrypt, for placeholder purpose)
-- Note: In a real app, you'd use a proper hash. This is a placeholder.
INSERT INTO users (username, password_hash) VALUES 
('admin', '$2b$12$LQv3c1yqBWVHxkd0L9X8.O9R8M/Y8y9Yy9Yy9Yy9Yy9Yy9Yy9Yy9'); -- admin123 placeholder

-- Insert Initial Subject
INSERT INTO subjects (user_id, name, description, icon) VALUES 
(1, '计算机基础', '包含操作系统、数据结构、网络等基础内容', 'computer');

-- Insert Sample Questions
INSERT INTO questions (subject_id, type, content, options, answer, explanation) VALUES 
(1, 'single', '下列哪个不是操作系统？', '["Windows", "Linux", "Python", "macOS"]', '"Python"', 'Python 是一种编程语言，不是操作系统。'),
(1, 'boolean', 'HTTP 协议是无状态的。', null, 'true', 'HTTP 协议本身是不保存状态的。'),
(1, 'multiple', '常用的前端框架有哪些？', '["React", "Vue", "Angular", "Django"]', '["React", "Vue", "Angular"]', 'Django 是后端框架。');
