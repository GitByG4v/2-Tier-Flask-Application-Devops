from flask import Flask, render_template, request, jsonify
import mysql.connector
from datetime import datetime
import os
import time
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)

# MySQL Configuration from .env file
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),
    'database': os.getenv('DB_NAME', 'messages_db')
}

def get_db():
    """Get database connection and ensure schema exists"""
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    cursor.execute("CREATE DATABASE IF NOT EXISTS %s" % DB_CONFIG['database'])
    cursor.execute("USE %s" % DB_CONFIG['database'])
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    try:
        cursor.execute("CREATE INDEX idx_created_at ON messages(created_at DESC)")
    except mysql.connector.Error:
        # index may already exist
        pass
    conn.commit()
    cursor.close()
    return conn

def init_db():
    """Initialize database and wait for MySQL availability"""
    retries = 15
    for i in range(retries):
        try:
            conn = mysql.connector.connect(
                host=DB_CONFIG['host'],
                user=DB_CONFIG['user'],
                password=DB_CONFIG['password']
            )
            cursor = conn.cursor()
            cursor.execute("CREATE DATABASE IF NOT EXISTS %s" % DB_CONFIG['database'])
            cursor.execute("USE %s" % DB_CONFIG['database'])
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    message TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            try:
                cursor.execute("CREATE INDEX idx_created_at ON messages(created_at DESC)")
            except mysql.connector.Error:
                pass
            conn.commit()
            cursor.close()
            conn.close()
            return
        except mysql.connector.Error as err:
            print(f"DB init attempt {i+1}/{retries}, waiting: {err}")
            time.sleep(4)
    raise RuntimeError('Could not initialize database after retries')

@app.route('/')
def index():
    """Serve the main page"""
    return render_template('index.html')

@app.route('/health')
def health():
    """Health check endpoint for Docker"""
    return jsonify({'status': 'ok'}), 200

@app.route('/api/messages', methods=['GET'])
def get_messages():
    """Retrieve all messages"""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT id, message, created_at FROM messages ORDER BY id DESC')
    messages = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(messages)

@app.route('/api/messages', methods=['POST'])
def add_message():
    """Add a new message"""
    data = request.get_json()
    message = data.get('message', '').strip()
    
    if not message:
        return jsonify({'error': 'Message cannot be empty'}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO messages (message, created_at) VALUES (%s, %s)',
        (message, datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    )
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'status': 'success'}), 201

@app.route('/api/messages/<int:msg_id>', methods=['DELETE'])
def delete_message(msg_id):
    """Delete a message"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM messages WHERE id = %s', (msg_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({'status': 'success'}), 200

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)