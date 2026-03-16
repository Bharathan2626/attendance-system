from face_recog import train_model

if __name__ == '__main__':
    success = train_model()
    if success:
        print("Model trained successfully.")
    else:
        print("No face data found. Please add students first.")