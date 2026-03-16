import cv2
import numpy as np
import os
import pickle
from config import DATASET_DIR, MODEL_PATH, LABEL_MAP_PATH, THRESHOLD

# Ensure directories exist
os.makedirs(DATASET_DIR, exist_ok=True)
os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)

def detect_face(img):
    """Detect the largest face in the image and return cropped face and coordinates."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(100, 100))
    if len(faces) == 0:
        return None, None
    (x, y, w, h) = faces[0]
    return gray[y:y+h, x:x+w], (x, y, w, h)

def prepare_training_data():
    """Read dataset folder and return face images, labels, and label-to-student_id mapping."""
    faces = []
    labels = []
    label_map = {}
    current_label = 0
    
    # Get all student folders (assume folder name = student_id)
    student_ids = [d for d in os.listdir(DATASET_DIR) if os.path.isdir(os.path.join(DATASET_DIR, d))]
    student_ids.sort()  # ensure consistent ordering
    
    for student_id in student_ids:
        student_path = os.path.join(DATASET_DIR, student_id)
        label_map[current_label] = student_id
        for image_name in os.listdir(student_path):
            image_path = os.path.join(student_path, image_name)
            image = cv2.imread(image_path)
            if image is None:
                continue
            face, _ = detect_face(image)
            if face is not None:
                face_resized = cv2.resize(face, (200, 200))
                faces.append(face_resized)
                labels.append(current_label)
        current_label += 1
    
    return faces, labels, label_map

def train_model():
    """Train the LBPH model using images from dataset and save model + label map."""
    faces, labels, label_map = prepare_training_data()
    if len(faces) == 0:
        return False
    
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(faces, np.array(labels))
    recognizer.save(MODEL_PATH)
    
    with open(LABEL_MAP_PATH, 'wb') as f:
        pickle.dump(label_map, f)
    
    return True

def predict_face(img):
    """Predict the student ID from an image. Returns (student_id, confidence) or (None, None)."""
    if not os.path.exists(MODEL_PATH) or not os.path.exists(LABEL_MAP_PATH):
        return None, None
    
    # Load model and label map
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(MODEL_PATH)
    with open(LABEL_MAP_PATH, 'rb') as f:
        label_map = pickle.load(f)
    
    face, rect = detect_face(img)
    if face is None:
        return None, None
    
    face_resized = cv2.resize(face, (200, 200))
    label, confidence = recognizer.predict(face_resized)
    
    if confidence > THRESHOLD:
        return None, confidence  # unknown
    
    student_id = label_map.get(label)
    return student_id, confidence

def save_face_image(student_id, image_bytes):
    """Save an image from byte array into student's dataset folder."""
    student_dir = os.path.join(DATASET_DIR, str(student_id))
    os.makedirs(student_dir, exist_ok=True)
    
    # Count existing images to generate a new filename
    count = len([f for f in os.listdir(student_dir) if f.endswith('.jpg')])
    filename = f"{count+1}.jpg"
    filepath = os.path.join(student_dir, filename)
    
    # Convert bytes to numpy array and save
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    cv2.imwrite(filepath, img)
    return filepath