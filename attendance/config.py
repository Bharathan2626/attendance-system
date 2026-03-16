import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATASET_DIR = os.path.join(BASE_DIR, 'dataset')
MODEL_DIR = os.path.join(BASE_DIR, 'models')
MODEL_PATH = os.path.join(MODEL_DIR, 'face_model.yml')
LABEL_MAP_PATH = os.path.join(MODEL_DIR, 'label_map.pkl')
THRESHOLD = 80  # Confidence threshold for face recognition (lower = stricter)