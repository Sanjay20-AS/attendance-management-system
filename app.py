from flask import Flask, request, jsonify, send_file, send_from_directory, redirect, url_for, session
import cv2
import numpy as np
from deepface import DeepFace
from ultralytics import YOLO
import os
import datetime
from flask_cors import CORS
import logging
import signal
import time
import sys
import pandas as pd
from pathlib import Path
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import secrets
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from werkzeug.security import generate_password_hash, check_password_hash
import pymysql
from datetime import time as dt_time

# Register PyMySQL as the MySQL driver
pymysql.install_as_MySQLdb()

app = Flask(__name__)

# Configure CORS
CORS(app, 
     resources={r"/*": {
         "origins": ["http://localhost:3000"],
         "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
         "allow_headers": ["Content-Type", "Authorization"],
         "expose_headers": ["Content-Type", "Authorization"],
         "supports_credentials": True,
         "max_age": 3600
     }},
     supports_credentials=True)

# MySQL configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:2006@localhost/attendance_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.urandom(24)

db = SQLAlchemy(app)
migrate = Migrate(app, db)

# Models
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.Text, nullable=False)
    role = db.Column(db.String(20), nullable=False, default='user')
    register_number = db.Column(db.String(20), unique=True, nullable=False)
    registered_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)

class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    register_number = db.Column(db.String(20), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    face_embedding = db.Column(db.LargeBinary)

class Attendance(db.Model):
    __tablename__ = 'attendance'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    in_time = db.Column(db.Time)
    out_time = db.Column(db.Time)
    status = db.Column(db.String(20), nullable=False)
    user = db.relationship('User', backref=db.backref('attendance', lazy=True))

def init_db():
    try:
        with app.app_context():
            db.create_all()
            admin = User.query.filter_by(username='admin').first()
            if not admin:
                admin = User(
                    username='admin',
                    password=generate_password_hash('admin123'),
                    role='admin',
                    register_number='admin'
                )
                db.session.add(admin)
                user = User(
                    username='user',
                    password=generate_password_hash('user123'),
                    role='user',
                    register_number='user'
                )
                db.session.add(user)
                try:
                    db.session.commit()
                    logger.info("Default users created successfully")
                except Exception as e:
                    db.session.rollback()
                    logger.error(f"Error creating default users: {str(e)}")
                    raise
    except Exception as e:
        logger.error(f"Error initializing database: {str(e)}")
        raise

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

init_db()

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["3000 per day", "600 per hour"]
)

FACE_DETECTOR = YOLO('models/yolov8/yolov8s-face.pt')
FACE_DETECTOR.conf = 0.4
FACE_DETECTOR.iou = 0.5
FACE_DETECTOR.overrides['agnostic_nms'] = True
FACE_DETECTOR.overrides['max_det'] = 1
FACE_DETECTOR.overrides['classes'] = [0]

FACE_RECOGNITION_THRESHOLD = 0.15  # Lowered threshold
SECONDARY_VERIFICATION_THRESHOLD = 0.2  # Lowered threshold
MIN_CONFIDENCE = 80  # Lowered confidence
MAX_FACE_DISTANCE = 0.5  # Increased distance
MIN_COSINE_SIMILARITY = 0.6  # Lowered similarity

FACE_MODEL_NAME = 'ArcFace'
FACE_MODEL_PATH = None
DETECTOR_BACKEND = 'yolov8'
ENFORCE_DETECTION = True
TEMP_DIR = 'temp_images'
DOWNLOADS_DIR = 'downloads'

ATTENDANCE_COSINE_THRESHOLD = 0.7  # Lowered threshold for attendance

for directory in [TEMP_DIR, DOWNLOADS_DIR]:
    if not os.path.exists(directory):
        os.makedirs(directory)

recent_attempts = {}

app.secret_key = secrets.token_hex(16)

def signal_handler(sig, frame):
    logger.info("Shutting down gracefully...")
    cleanup_old_temp_files()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

def get_temp_path():
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    return os.path.join(TEMP_DIR, f'temp_{timestamp}.jpg')

def cleanup_old_temp_files():
    try:
        now = datetime.datetime.now()
        for file_path in Path(TEMP_DIR).glob('temp_*.jpg'):
            try:
                file_time = datetime.datetime.fromtimestamp(file_path.stat().st_ctime)
                if now - file_time > datetime.timedelta(minutes=3):
                    file_path.unlink()
                    logger.info(f"Removed old temp file: {file_path}")
            except Exception as e:
                logger.error(f"Error removing temp file {file_path}: {str(e)}")
    except Exception as e:
        logger.error(f"Error in cleanup_old_temp_files: {str(e)}")

def detect_faces(image_path):
    """Enhanced face detection with multiple verifications"""
    try:
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError("Could not read image")
        
        # Convert to RGB
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        
        # Enhance image quality
        img = cv2.fastNlMeansDenoisingColored(img, None, 10, 10, 7, 21)
        
        # Adjust brightness and contrast
        alpha = 1.2  # Contrast control
        beta = 10    # Brightness control
        img = cv2.convertScaleAbs(img, alpha=alpha, beta=beta)
        
        # Detect faces using YOLO
        results = FACE_DETECTOR(img)
        
        if len(results) == 0 or len(results[0].boxes) == 0:
            return None
        
        # Get the first detected face
        box = results[0].boxes[0]
        confidence = float(box.conf[0])
        
        # Verify detection confidence
        if confidence < 0.5:  # Minimum confidence threshold
            return None
            
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        
        # Add padding to face region
        padding = 20
        x1 = max(0, x1 - padding)
        y1 = max(0, y1 - padding)
        x2 = min(img.shape[1], x2 + padding)
        y2 = min(img.shape[0], y2 + padding)
        
        # Extract face region
        face_img = img[y1:y2, x1:x2]
        
        # Resize face image to standard size
        face_img = cv2.resize(face_img, (224, 224))
        
        # Save the face image to a temporary file
        temp_face_path = get_temp_path()
        cv2.imwrite(temp_face_path, cv2.cvtColor(face_img, cv2.COLOR_RGB2BGR))
        
        return temp_face_path
    except Exception as e:
        logger.error(f"Error in detect_faces: {str(e)}")
        return None

def get_face_embedding(image_path):
    """Get face embedding using DeepFace's default model loading"""
    try:
        import tensorflow as tf
        tf.keras.backend.clear_session()
        logger.info(f'get_face_embedding: Loading image from {image_path}')
        img = cv2.imread(image_path)
        if img is None:
            logger.error(f'get_face_embedding: Could not read image at {image_path}')
            return None
        logger.info(f'get_face_embedding: Image shape: {img.shape}')
        # Use DeepFace's default model loading with relaxed settings
        embedding = DeepFace.represent(
            img_path=image_path,
            model_name=FACE_MODEL_NAME,
            detector_backend=DETECTOR_BACKEND,
            enforce_detection=False,  # Relaxed detection
            align=True,
            normalization='base'
        )[0]['embedding']
        tf.keras.backend.clear_session()
        
        # Convert embedding to numpy array and ensure it's float32
        embedding = np.array(embedding, dtype=np.float32)
        
        # Check if embedding is valid
        embedding_norm = float(np.linalg.norm(embedding))
        logger.info(f'get_face_embedding: Embedding norm: {embedding_norm:.4f}')
        
        if embedding_norm < 1e-3:
            logger.error('get_face_embedding: Invalid embedding (norm too small)')
            return None
            
        if np.allclose(embedding, 0):
            logger.error('get_face_embedding: Invalid embedding (all zeros)')
            return None
            
        logger.info(f'get_face_embedding: Embedding (first 10): {embedding[:10]}... (len={len(embedding)})')
        return embedding
        
    except Exception as e:
        logger.error(f'get_face_embedding: Exception: {str(e)}', exc_info=True)
        try:
            import tensorflow as tf
            tf.keras.backend.clear_session()
        except:
            pass
        return None

def calculate_secondary_metrics(embedding1, embedding2):
    """Calculate additional verification metrics"""
    # Euclidean distance
    euclidean = np.linalg.norm(embedding1 - embedding2)
    
    # Manhattan distance
    manhattan = np.sum(np.abs(embedding1 - embedding2))
    
    # Return weighted combination
    return 0.6 * euclidean + 0.4 * manhattan

def is_too_soon(student_id):
    """Check if the student has attempted attendance too recently"""
    now = time.time()
    if student_id in recent_attempts:
        last_attempt = recent_attempts[student_id]
        if now - last_attempt < 15:  # Increased cooldown to 15 seconds
            return True
    recent_attempts[student_id] = now
    return False

def cleanup_recent_attempts():
    """Clean up old entries from recent_attempts cache"""
    now = time.time()
    global recent_attempts
    recent_attempts = {k: v for k, v in recent_attempts.items() if now - v < 300}  # Keep only last 5 minutes

# Schedule cleanup of temp files every 5 minutes
@app.before_request
def before_request():
    cleanup_old_temp_files()
    cleanup_recent_attempts()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    if session['role'] == 'admin':
        return render_template('admin.html')
    return render_template('user.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    
    if request.method == 'POST':
        data = request.get_json()
        user = User.query.filter_by(username=data['username']).first()
        
        if user and check_password_hash(user.password, data['password']):
            session['user_id'] = user.id
            return jsonify({
                'message': 'Login successful',
                'role': user.role
            })
        return jsonify({'error': 'Invalid credentials'}), 401

@app.route('/register', methods=['POST'])
@limiter.limit("10 per minute")
def register_student():
    temp_path = None
    try:
        if 'image' not in request.files:
            return jsonify({'error': 'No image provided'}), 400
        
        file = request.files['image']
        name = request.form.get('name')
        
        if not name:
            return jsonify({'error': 'Name is required'}), 400
        
        # Save image temporarily
        temp_path = get_temp_path()
        file.save(temp_path)
        

        try:
            # Detect face using local YOLO model
            face_path = detect_faces(temp_path)
            if not face_path:
                return jsonify({
                    'error': 'No face detected',
                    'details': 'Please ensure your face is clearly visible and well-lit'
                }), 400

            # Get face embedding using local VGG-Face model
            new_embedding = get_face_embedding(face_path)
            if new_embedding is None:
                return jsonify({
                    'error': 'Face embedding failed',
                    'details': 'Could not process the face image'
                }), 400

            # Check for duplicate name (case-insensitive) and register_number (exact)
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()

            # Check for duplicate name
            c.execute('SELECT COUNT(*) FROM students WHERE LOWER(name) = LOWER(?)', (name,))
            name_count = c.fetchone()[0]
            if name_count > 0:
                return jsonify({
                    'error': 'Name already exists',
                    'details': {
                        'message': f'The name "{name}" is already registered. Please use a different name.',
                        'suggestion': 'Try using a different name or adding a unique identifier.'
                    }
                }), 400

            # Check for duplicate register_number
            register_number = request.form.get('register_number')
            if not register_number:
                return jsonify({'error': 'Register number is required'}), 400
            c.execute('SELECT COUNT(*) FROM students WHERE register_number = ?', (register_number,))
            reg_count = c.fetchone()[0]
            if reg_count > 0:
                return jsonify({
                    'error': 'Register number already exists',
                    'details': {
                        'message': f'The register number "{register_number}" is already registered. Please use a different register number.',
                        'suggestion': 'Each student must have a unique register number.'
                    }
                }), 400

            # Then check for face similarity with more lenient threshold
            c.execute('SELECT id, name, face_embedding FROM students')
            students = c.fetchall()

            # Find the most similar face
            most_similar = None
            highest_similarity = 0

            for student in students:
                try:
                    db_embedding = np.frombuffer(student[2], dtype=np.float32)
                    distance = np.linalg.norm(new_embedding - db_embedding)

                    # Check for exact embedding match
                    if np.array_equal(new_embedding, db_embedding):
                        logger.info(f"Exact embedding match found with {student[1]}")
                        return jsonify({
                            'error': 'Face already registered',
                            'details': {
                                'existing_name': student[1],
                                'similarity': '100%',
                                'message': f'This face is already registered under the name "{student[1]}" (Exact match).',
                                'suggestion': 'Each face can only be registered once.'
                            }
                        }), 400

                    # Calculate cosine similarity for more accurate comparison
                    cosine_similarity = 1 - (distance / (np.linalg.norm(new_embedding) * np.linalg.norm(db_embedding)))
                    similarity_percentage = (cosine_similarity + 1) * 50  # Convert to percentage (0-100)

                    # Log all similarity scores for debugging
                    with open("similarity_log.txt", 'a') as f:
                        f.write(f"Compared to {student[1]}: Cosine={cosine_similarity:.4f}, Similarity%={similarity_percentage:.2f}, Distance={distance:.4f}\n")

                    if similarity_percentage > highest_similarity:
                        highest_similarity = similarity_percentage
                        most_similar = {
                            'name': student[1],
                            'similarity': similarity_percentage,
                            'distance': distance
                        }

                    # If similarity is above 85% (much higher threshold), reject registration
                    if similarity_percentage > 85:
                        logger.warning(f"Suspicious registration attempt: {highest_similarity:.1f}% similarity with {most_similar['name']}")
                        return jsonify({
                            'error': 'Possible duplicate face detected',
                            'details': {
                                'existing_name': most_similar['name'],
                                'similarity': f'{highest_similarity:.1f}%',
                                'message': f'This face appears very similar to existing user "{most_similar["name"]}" (Similarity: {highest_similarity:.1f}%)',
                                'suggestion': 'If you are a different person, please try again with better lighting and a different angle.'
                            }
                        }), 400

                except Exception as e:
                    logger.error(f"Error comparing faces: {str(e)}")
                    continue

            # Log the highest similarity found
            if most_similar:
                logger.info(f"Highest similarity found: {most_similar['similarity']:.1f}% with {most_similar['name']} (Distance: {most_similar['distance']:.4f})")

            # Additional check for very similar faces with a higher threshold
            if highest_similarity > 85:  # Only block if extremely similar
                logger.warning(f"Suspicious registration attempt: {highest_similarity:.1f}% similarity with {most_similar['name']} (Distance: {most_similar['distance']:.4f})")
                return jsonify({
                    'error': 'Possible duplicate face detected',
                    'details': {
                        'existing_name': most_similar['name'],
                        'similarity': f'{highest_similarity:.1f}%',
                        'message': f'This face appears very similar to existing user "{most_similar["name"]}" (Similarity: {highest_similarity:.1f}%)',
                        'suggestion': 'If you are a different person, please try again with better lighting and a different angle.'
                    }
                }), 400

            # If we get here, the face is sufficiently different
            c.execute('INSERT INTO students (name, register_number, face_embedding) VALUES (?, ?, ?)',
                    (name, register_number, new_embedding.tobytes()))
            conn.commit()

            # Get the registration time
            c.execute('''SELECT strftime('%Y-%m-%d %H:%M:%S', created_at) 
                         FROM students WHERE id = last_insert_rowid()''')
            registration_time = c.fetchone()[0]

            logger.info(f"New student registered successfully: {name}")
            return jsonify({
                'message': 'Registration successful',
                'details': {
                    'name': name,
                    'status': 'New user registered successfully',
                    'registered_at': registration_time
                }
            })

        except Exception as e:
            logger.error(f"Face detection failed: {str(e)}")
            return jsonify({
                'error': 'Face detection failed',
                'details': str(e),
                'suggestion': 'Please ensure good lighting, face the camera directly, and make sure your face is clearly visible'
            }), 400
            
    except Exception as e:
        logger.error(f"Registration error: {str(e)}")
        return jsonify({'error': str(e)}), 500
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
                logger.info(f"Removed temp file: {temp_path}")
            except Exception as e:
                logger.error(f"Error removing temp file {temp_path}: {str(e)}")
        if 'conn' in locals():
            conn.close()

@app.route('/check_face', methods=['POST'])
@limiter.limit("60 per minute")
def check_face():
    temp_path = None
    try:
        if 'image' not in request.files:
            return jsonify({'error': 'No image provided'}), 400
        
        file = request.files['image']
        temp_path = get_temp_path()
        file.save(temp_path)
        
        # Detect face using local YOLO model
        face_path = detect_faces(temp_path)
        if not face_path:
            return jsonify({
                'error': 'No face detected',
                'details': 'Please ensure your face is clearly visible and well-lit'
            }), 400
        
        # Read the image to get dimensions
        img = cv2.imread(temp_path)
        if img is None:
            return jsonify({'error': 'Could not read image'}), 400
        
        # Get face box coordinates
        results = FACE_DETECTOR(img)
        if len(results) == 0 or len(results[0].boxes) == 0:
            return jsonify({
                'error': 'No face detected',
                'details': 'Please ensure your face is clearly visible and well-lit'
            }), 400
        
        # Get the first detected face
        box = results[0].boxes[0]
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        
        return jsonify({
            'face_detected': True,
            'face_box': [x1, y1, x2 - x1, y2 - y1]  # [x, y, width, height]
        })
        
    except Exception as e:
        logger.error(f"Face detection error: {str(e)}")
        return jsonify({'error': str(e)}), 500
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
                logger.info(f"Removed temp file: {temp_path}")
            except Exception as e:
                logger.error(f"Error removing temp file {temp_path}: {str(e)}")

def preprocess_image(image_path):
    img = cv2.imread(image_path)
    if img is None:
        return None
    
    # Convert to RGB
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    
    # Increase brightness and contrast
    alpha = 1.5  # Contrast control (increased)
    beta = 40    # Brightness control (increased)
    img = cv2.convertScaleAbs(img, alpha=alpha, beta=beta)
    
    # Apply Gaussian blur to reduce noise
    img = cv2.GaussianBlur(img, (3, 3), 0)
    
    # Save the preprocessed image
    cv2.imwrite(image_path, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    return image_path

def verify_face_match(embedding1, embedding2):
    """Verify if two face embeddings match"""
    try:
        # Ensure embeddings are numpy arrays
        embedding1 = np.array(embedding1, dtype=np.float32)
        embedding2 = np.array(embedding2, dtype=np.float32)
        
        # Calculate cosine similarity
        dot_product = float(np.dot(embedding1, embedding2))
        norm1 = float(np.linalg.norm(embedding1))
        norm2 = float(np.linalg.norm(embedding2))
        
        if norm1 == 0 or norm2 == 0:
            logger.error("verify_face_match: Zero norm detected")
            return False, 0.0
            
        similarity = dot_product / (norm1 * norm2)
        logger.info(f"verify_face_match: Cosine Similarity = {similarity:.4f}")
        
        # Check if similarity meets the threshold
        if similarity >= MIN_COSINE_SIMILARITY:
            logger.info(f"verify_face_match: Cosine similarity {similarity:.4f} above threshold {MIN_COSINE_SIMILARITY}")
            return True, similarity
        
        # If not, try secondary verification
        if similarity >= SECONDARY_VERIFICATION_THRESHOLD:
            # Calculate Euclidean distance
            distance = float(np.linalg.norm(embedding1 - embedding2))
            if distance <= MAX_FACE_DISTANCE:
                logger.info(f"verify_face_match: Secondary verification passed with distance {distance:.4f}")
                return True, similarity
        
        logger.info(f"verify_face_match: Cosine similarity {similarity:.4f} below threshold {MIN_COSINE_SIMILARITY}")
        return False, similarity
    except Exception as e:
        logger.error(f"Error in verify_face_match: {str(e)}")
        return False, 0.0

@app.route('/mark_attendance', methods=['POST'])
@limiter.limit("40 per minute")
def mark_attendance():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    data = request.get_json()
    user = User.query.get(session['user_id'])
    
    if not user:
        return jsonify({'error': 'User not found'}), 404

    existing_record = Attendance.query.filter_by(
        user_id=user.id,
        date=datetime.datetime.strptime(data['date'], '%Y-%m-%d').date()
    ).first()

    if existing_record:
        existing_record.status = data['status']
    else:
        new_record = Attendance(
            user_id=user.id,
            date=datetime.datetime.strptime(data['date'], '%Y-%m-%d').date(),
            status=data['status']
        )
        db.session.add(new_record)

    db.session.commit()
    return jsonify({'message': 'Attendance marked successfully'})

@app.route('/cleanup_registrations', methods=['POST'])
def cleanup_registrations():
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Delete all records
        c.execute('DELETE FROM attendance')
        c.execute('DELETE FROM students')
        conn.commit()
        conn.close()
        
        return jsonify({'message': 'Database cleaned up successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/get_attendance', methods=['GET'])
def get_attendance():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    user = User.query.get(session['user_id'])
    if not user:
        return jsonify({'error': 'User not found'}), 404

    if user.role == 'admin':
        # Admin: get all attendance records, join with users table
        records = db.session.query(
            Attendance,
            User
        ).join(User, Attendance.user_id == User.id).order_by(Attendance.date.desc(), Attendance.in_time.desc()).all()
    else:
        # Regular user: only their own records
        records = db.session.query(
            Attendance,
            User
        ).join(User, Attendance.user_id == User.id).filter(User.id == user.id).order_by(Attendance.date.desc(), Attendance.in_time.desc()).all()

    attendance_list = []
    for attendance, user_obj in records:
        # Convert times to 12-hour format for display
        # Also ensure time objects are correct for duration calculation
        in_time_obj = attendance.in_time
        out_time_obj = attendance.out_time

        # Explicitly convert to time objects if they are strings
        if isinstance(in_time_obj, str):
            try:
                in_time_obj = datetime.datetime.strptime(in_time_obj, '%H:%M:%S').time()
            except ValueError:
                in_time_obj = None # Handle invalid string format

        if isinstance(out_time_obj, str):
            try:
                out_time_obj = datetime.datetime.strptime(out_time_obj, '%H:%M:%S').time()
            except ValueError:
                out_time_obj = None # Handle invalid string format

        in_time_display = in_time_obj.strftime('%I:%M:%S %p') if in_time_obj else None
        out_time_display = out_time_obj.strftime('%I:%M:%S %p') if out_time_obj else None
        
        # Calculate duration using the potentially converted time objects
        logger.debug(f'/get_attendance (after conversion): Calling calculate_duration with in_time type={type(in_time_obj)}, out_time type={type(out_time_obj)}')
        duration = calculate_duration(in_time_obj, out_time_obj)

        attendance_list.append({
            'id': attendance.id,
            'date': attendance.date.strftime('%Y-%m-%d'),
            'in_time': in_time_display, # Send formatted time for display
            'out_time': out_time_display, # Send formatted time for display
            'status': attendance.status,
            'username': user_obj.username,
            'register_number': user_obj.register_number,
            'duration': duration # Send calculated duration
        })

    return jsonify({'attendance': attendance_list})

@app.route('/get_students', methods=['GET'])
def get_students():
    try:
        students = Student.query.order_by(Student.created_at.desc()).all()
        result = []
        for student in students:
            formatted_date = student.created_at.strftime('%B %d, %Y at %I:%M:%S %p') if student.created_at else 'N/A'
            result.append({
                'id': student.id,
                'name': student.name,
                'register_number': student.register_number,
                'registered_at': formatted_date
            })
        return jsonify({'students': result})
    except Exception as e:
        logger.error(f"Error getting students: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/delete_student/<int:student_id>', methods=['DELETE'])
def delete_student(student_id):
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Delete attendance records first (due to foreign key constraint)
        c.execute('DELETE FROM attendance WHERE student_id = ?', (student_id,))
        # Then delete the student
        c.execute('DELETE FROM students WHERE id = ?', (student_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'message': 'Student deleted successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/cleanup_temp', methods=['POST'])
def cleanup_temp():
    try:
        cleanup_old_temp_files()
        return jsonify({'message': 'Temporary files cleaned up successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/download_attendance', methods=['GET'])
def download_attendance():
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        
        # Get all attendance records
        c.execute('''
            SELECT 
                students.name,
                attendance.date,
                attendance.in_time,
                attendance.out_time
            FROM attendance
            JOIN students ON attendance.student_id = students.id
            ORDER BY attendance.date DESC, attendance.in_time DESC
        ''')
        
        # Create a DataFrame
        df = pd.DataFrame(c.fetchall(), columns=['Name', 'Date', 'In Time', 'Out Time'])
        
        # Convert time columns to datetime.time objects
        df['In Time'] = pd.to_datetime(df['In Time'], format='%H:%M:%S').dt.time
        df['Out Time'] = pd.to_datetime(df['Out Time'], format='%H:%M:%S').dt.time
        
        # Calculate duration
        df['Duration'] = df.apply(lambda row: calculate_duration(row['In Time'], row['Out Time']), axis=1)
        
        # Generate unique filename with timestamp
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        excel_path = os.path.join(DOWNLOADS_DIR, f'attendance_records_{timestamp}.xlsx')
        
        # Save to Excel
        df.to_excel(excel_path, index=False)
        
        conn.close()
        
        # Send the file
        return send_file(
            excel_path,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=f'attendance_records_{timestamp}.xlsx'
        )
    except Exception as e:
        logger.error(f"Error downloading attendance: {str(e)}")
        return jsonify({'error': str(e)}), 500

def calculate_duration(in_time, out_time):
    """Calculate duration between in and out times"""
    try:
        if not in_time:
            return '-'
        if not out_time:
            return 'Still In'
    
        # Convert to datetime.time if needed
        if isinstance(in_time, str):
            try:
                in_time = datetime.datetime.strptime(in_time, '%H:%M:%S').time()
            except ValueError:
                logger.error(f'Invalid in_time format: {in_time}')
                return 'Error'
        elif not isinstance(in_time, dt_time):
            logger.error(f'Invalid in_time type: {type(in_time)}')
            return 'Error'

        if isinstance(out_time, str):
            try:
                out_time = datetime.datetime.strptime(out_time, '%H:%M:%S').time()
            except ValueError:
                logger.error(f'Invalid out_time format: {out_time}')
                return 'Error'
        elif not isinstance(out_time, dt_time):
            logger.error(f'Invalid out_time type: {type(out_time)}')
            return 'Error'

        # Convert to datetime objects
        today = datetime.datetime.now().date()
        in_dt = datetime.datetime.combine(today, in_time)
        out_dt = datetime.datetime.combine(today, out_time)

        # Handle overnight cases
        if out_dt < in_dt:
            out_dt += datetime.timedelta(days=1)

        # Calculate duration
        duration = out_dt - in_dt
        total_seconds = int(duration.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60

        # Format duration as Hh Mm Ss
        return f"{hours}h {minutes}m {seconds}s"

    except Exception as e:
        logger.error(f"Error calculating duration: {str(e)}", exc_info=True)
        return 'Error'

@app.route('/models/<path:filename>')
def serve_models(filename):
    return send_from_directory('static/models', filename)

@app.route('/logout', methods=['GET'])
def logout():
    session.clear()
    return jsonify({'message': 'Logged out successfully'}), 200

@app.route('/check_session')
def check_session():
    # Return user_id and role if logged in
    user_id = session.get('user_id')
    if user_id:
        user = User.query.get(user_id)
        if user:
            return jsonify({
                'logged_in': True,
                'user_id': user.id,
                'role': user.role
            })
        # If user_id is in session but user not found in DB (shouldn't happen often)
        session.clear()
        return jsonify({'logged_in': False})
    return jsonify({'logged_in': False})

@app.route('/get_users', methods=['GET'])
@limiter.limit("120 per minute")
def get_users():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    admin = User.query.get(session['user_id'])
    if not admin or admin.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403

    users = User.query.all()
    return jsonify({
        'users': [{
            'id': user.id,
            'username': user.username,
            'role': user.role,
            'register_number': user.register_number,
            'registered_at': user.registered_at.strftime('%Y-%m-%d %H:%M:%S')
        } for user in users]
    })

@app.route('/register_user', methods=['POST'])
@limiter.limit("10 per minute")
def register_user():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    admin = User.query.get(session['user_id'])
    if not admin or admin.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403

    data = request.get_json()
    
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 400
    
    if User.query.filter_by(register_number=data['register_number']).first():
        return jsonify({'error': 'Register number already exists'}), 400

    hashed_password = generate_password_hash(data['password'])
    new_user = User(
        username=data['username'],
        password=hashed_password,
        role=data['role'],
        register_number=data['register_number']
    )
    
    db.session.add(new_user)
    db.session.commit()
    
    return jsonify({'message': 'User registered successfully'})

@app.route('/delete_user/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    # Ensure we have a valid session
    if 'user_id' not in session:
        logger.error('Delete user attempt without authentication')
        return jsonify({'error': 'Not authenticated'}), 401

    # Verify admin permissions
    admin = User.query.get(session['user_id'])
    if not admin or admin.role != 'admin':
        logger.error(f'Unauthorized delete attempt by user {session["user_id"]}')
        return jsonify({'error': 'Unauthorized'}), 403

    # Start a transaction
    try:
        # Find the user to delete
        user = User.query.get(user_id)
        if not user:
            logger.error(f'Attempted to delete non-existent user with ID {user_id}')
            return jsonify({'error': 'User not found'}), 404

        if user.id == admin.id:
            logger.error(f'Admin {admin.id} attempted to delete themselves')
            return jsonify({'error': 'Cannot delete yourself'}), 400

        # Store user info for logging
        user_info = {'id': user.id, 'username': user.username, 'register_number': user.register_number}

        # Delete in correct order to maintain referential integrity
        # 1. Delete attendance records
        attendance_count = Attendance.query.filter_by(user_id=user.id).delete()
        
        # 2. Delete face embedding if exists
        student = Student.query.filter_by(register_number=user.register_number).first()
        if student:
            db.session.delete(student)

        # 3. Delete the user
        db.session.delete(user)
        
        # Commit the transaction
        db.session.commit()

        logger.info(
            f"Successfully deleted user {user_info['username']} (ID: {user_info['id']}) "
            f"with {attendance_count} attendance records"
        )
        
        return jsonify({
            'message': 'User and associated records deleted successfully',
            'details': {
                'deleted_user': user_info['username'],
                'attendance_records_deleted': attendance_count
            }
        })

    except Exception as e:
        db.session.rollback()
        error_msg = f"Error deleting user {user_id}: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return jsonify({'error': 'Failed to delete user due to database error'}), 500

@app.route('/check_face_registration', methods=['GET'])
def check_face_registration():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    user = User.query.get(session['user_id'])
    if not user:
        return jsonify({'error': 'User not found'}), 404
    student = Student.query.filter_by(register_number=user.register_number).first()
    is_registered = bool(student and student.face_embedding)
    return jsonify({'is_registered': is_registered})

@app.route('/register_face', methods=['POST'])
def register_face():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    user = User.query.get(session['user_id'])
    if not user:
        return jsonify({'error': 'User not found'}), 404
    if 'image' not in request.files:
        return jsonify({'error': 'No image provided'}), 400
    file = request.files['image']
    temp_path = f'temp_{user.register_number}.jpg'
    file.save(temp_path)
    try:
        face_path = detect_faces(temp_path)
        if not face_path:
            return jsonify({'error': 'No face detected'}), 400
        embedding = get_face_embedding(face_path)
        if embedding is None:
            logger.error('Face embedding failed: embedding is None')
            return jsonify({'error': 'Face embedding failed'}), 400
        logger.info(f'Registration embedding for {user.username}: {embedding[:10]}... (len={len(embedding)}) norm={np.linalg.norm(embedding):.4f}')
        if np.linalg.norm(embedding) < 1e-3 or np.allclose(embedding, 0):
            logger.error('Invalid face embedding: all zeros or too small')
            return jsonify({'error': 'Invalid face embedding. Please try again with better lighting and face clearly visible.'}), 400
        # Check for duplicate faces across all students (except self)
        log_lines = []
        for student in Student.query.all():
            if student.face_embedding and student.register_number != user.register_number:
                db_embedding = np.frombuffer(student.face_embedding, dtype=np.float32)
                score, cosine_sim = verify_face_match(embedding, db_embedding)
                log_lines.append(f"Compared to {student.name}: Cosine={cosine_sim:.4f}, Score={score:.4f}")
                # Only block if extremely similar (cosine > 0.95)
                if cosine_sim > 0.95:
                    logger.warning(f'Duplicate face detected: {user.username} trying to register face already registered to {student.name} (cosine={cosine_sim:.4f})')
                    return jsonify({
                        'error': 'This face is already registered to another account',
                        'details': f'Face already registered to user: {student.name}'
                    }), 400
        for line in log_lines:
            logger.info(line)
        # Save or update in students table
        student = Student.query.filter_by(register_number=user.register_number).first()
        if not student:
            student = Student(
                name=user.username,
                register_number=user.register_number,
                face_embedding=embedding.tobytes()
            )
            db.session.add(student)
        else:
            student.face_embedding = embedding.tobytes()
        db.session.commit()
        logger.info(f'Face registered successfully for {user.username} ({user.register_number})')
        return jsonify({'message': 'Face registered successfully'})
    except Exception as e:
        logger.error(f'Error in register_face: {str(e)}')
        return jsonify({'error': str(e)}), 500
    finally:
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except Exception as e:
            logger.error(f'Error deleting temp file {temp_path}: {str(e)}')

@app.route('/mark_attendance_face', methods=['POST'])
def mark_attendance_face():
    if 'image' not in request.files:
        logger.info('No image provided for mark_attendance_face')
        return jsonify({'error': 'No image provided'}), 400
    file = request.files['image']
    temp_path = get_temp_path()
    file.save(temp_path)
    try:
        face_path = detect_faces(temp_path)
        if not face_path:
            logger.info('No face detected for attendance')
            return jsonify({'error': 'No face detected. Please ensure your face is clearly visible.'}), 400
        embedding = get_face_embedding(face_path)
        if embedding is None:
            logger.error('Face embedding failed for attendance: embedding is None')
            return jsonify({'error': 'Face embedding failed. Please try again.'}), 400
            
        # Ensure embedding is a numpy array
        embedding = np.array(embedding, dtype=np.float32)
        embedding_norm = float(np.linalg.norm(embedding))
        logger.info(f'Attendance embedding norm: {embedding_norm:.4f}')
        
        if embedding_norm < 1e-3:
            logger.error('Invalid face embedding for attendance: norm too small')
            return jsonify({'error': 'Invalid face embedding. Please try again with better lighting and face clearly visible.'}), 400
            
        if np.allclose(embedding, 0):
            logger.error('Invalid face embedding for attendance: all zeros')
            return jsonify({'error': 'Invalid face embedding. Please try again with better lighting and face clearly visible.'}), 400
            
        # Find the best matching student with stricter thresholds
        best_match = None
        best_cosine = 0.0
        second_best_cosine = 0.0  # Track second best match
        all_similarities = []  # Track all similarities for analysis
        
        for student in Student.query.all():
            if not student.face_embedding:
                continue
            db_embedding = np.frombuffer(student.face_embedding, dtype=np.float32)
            score, cosine_sim = verify_face_match(embedding, db_embedding)
            logger.info(f"Attendance compare: {student.name} cosine={cosine_sim:.4f} score={score:.4f}")
            all_similarities.append((student.name, cosine_sim))
            
            # Update best and second best matches
            if cosine_sim > best_cosine:
                second_best_cosine = best_cosine
                best_cosine = float(cosine_sim)
                best_match = student
            elif cosine_sim > second_best_cosine:
                second_best_cosine = float(cosine_sim)
                
        logger.info(f'Best face match: {best_match.name if best_match else None}, cosine_sim={best_cosine:.4f}')
        logger.info(f'Second best match cosine_sim={second_best_cosine:.4f}')
        
        # Additional verification checks
        if not best_match:
            logger.info('No matching face found')
            return jsonify({'error': 'Face not recognized. Please try again.'}), 400
            
        # Check if the best match is significantly better than second best
        if best_cosine - second_best_cosine < 0.1:  # More lenient difference
            logger.warning(f'Ambiguous match: Best={best_cosine:.4f}, Second={second_best_cosine:.4f}')
            return jsonify({'error': 'Multiple faces detected. Please try again with a clearer view.'}), 400
        
        # Use more lenient threshold for attendance
        if best_cosine <= ATTENDANCE_COSINE_THRESHOLD:
            logger.info(f'Face not recognized for attendance: Best match cosine sim {best_cosine:.4f} below threshold {ATTENDANCE_COSINE_THRESHOLD}')
            return jsonify({'error': 'Face not recognized. Please try again.'}), 400
        
        # Additional verification: Check if the best match is significantly better than average
        # This check is only meaningful if there is more than one student registered
        if len(all_similarities) > 1:
            avg_similarity = sum(sim for _, sim in all_similarities) / len(all_similarities)
            if best_cosine - avg_similarity < 0.15:  # More lenient difference
                logger.warning(f'Best match not significantly better than average: Best={best_cosine:.4f}, Avg={avg_similarity:.4f}')
                return jsonify({'error': 'Face recognition uncertain. Please try again.'}), 400
            
        # Find the user by register_number
        user = User.query.filter_by(register_number=best_match.register_number).first()
        if not user:
            return jsonify({'error': 'User not found for matched face.'}), 400
            
        today = datetime.datetime.now().date()
        now_time = datetime.datetime.now().time()
        attendance = Attendance.query.filter_by(user_id=user.id, date=today).first()
        
        if attendance:
            if not attendance.out_time:
                attendance.out_time = now_time
                attendance.status = 'present'
                db.session.commit()
                logger.info(f'Attendance out time marked for {user.username} at {now_time}')
                return jsonify({'message': f'Attendance out time marked for {user.username}', 'username': user.username})
            else:
                logger.info(f'Attendance already marked for today for {user.username}')
                return jsonify({'message': f'Attendance already marked for today for {user.username}', 'username': user.username})
        else:
            new_attendance = Attendance(
                user_id=user.id,
                date=today,
                in_time=now_time,
                status='present'
            )
            db.session.add(new_attendance)
            db.session.commit()
            logger.info(f'Attendance marked successfully for {user.username} at {now_time}')
            return jsonify({'message': f'Attendance marked successfully for {user.username}', 'username': user.username})
            
    except Exception as e:
        logger.error(f'Error in mark_attendance_face: {str(e)}')
        return jsonify({'error': str(e)}), 500
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception as e:
                logger.error(f'Error deleting temp file {temp_path}: {str(e)}')

@app.route('/cleanup_students', methods=['POST'])
def cleanup_students():
    try:
        # Delete all records from the students table
        num_deleted = db.session.query(Student).delete()
        db.session.commit()
        logger.info(f'Cleaned up students table: {num_deleted} records deleted.')
        return jsonify({'message': f'Cleaned up {num_deleted} student records successfully.'})
    except Exception as e:
        db.session.rollback()
        logger.error(f'Error cleaning up students table: {str(e)}')
        return jsonify({'error': f'Failed to clean up student records: {str(e)}'}), 500

if __name__ == '__main__':
    # Clean up temp files before starting
    cleanup_old_temp_files()
    try:
        app.run(debug=True, use_reloader=False, port=5000)
    except KeyboardInterrupt:
        logger.info("Shutting down gracefully...")
        cleanup_old_temp_files()
        sys.exit(0)