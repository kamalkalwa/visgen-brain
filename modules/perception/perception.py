# perception.py
import cv2
import numpy as np
import tensorflow as tf
from transformers import pipeline

class PerceptionModule:
    def __init__(self):
        self.image_classifier = tf.keras.applications.MobileNetV2(weights='imagenet')
        self.object_detector = cv2.dnn.readNetFromCaffe("MobileNetSSD_deploy.prototxt.txt", "MobileNetSSD_deploy.caffemodel")
        self.face_recognizer = cv2.face.LBPHFaceRecognizer_create()
        self.text_classifier = pipeline('text-classification', model='bert-base-cased')
        self.ner = pipeline('ner', model='bert-base-cased')
        self.sentiment_analyzer = pipeline('sentiment-analysis', model='distilbert-base-uncased-finetuned-sst-2-english')

    def classify_image(self, image):
        input_image = cv2.resize(image, (224, 224))
        input_image = np.expand_dims(input_image, axis=0)
        input_image = tf.keras.applications.mobilenet_v2.preprocess_input(input_image)
        predictions = self.image_classifier.predict(input_image)
        decoded_predictions = tf.keras.applications.mobilenet_v2.decode_predictions(predictions, top=1)[0]
        return decoded_predictions[0][1], decoded_predictions[0][2]

    def detect_objects(self, image):
        blob = cv2.dnn.blobFromImage(cv2.resize(image, (300, 300)), 0.007843, (300, 300), 127.5)
        self.object_detector.setInput(blob)
        detections = self.object_detector.forward()
        objects = []
        for i in range(detections.shape[2]):
            confidence = detections[0, 0, i, 2]
            if confidence > 0.5:
                class_id = int(detections[0, 0, i, 1])
                xmin = int(detections[0, 0, i, 3] * image.shape[1])
                ymin = int(detections[0, 0, i, 4] * image.shape[0])
                xmax = int(detections[0, 0, i, 5] * image.shape[1])
                ymax = int(detections[0, 0, i, 6] * image.shape[0])
                objects.append((class_id, confidence, (xmin, ymin, xmax, ymax)))
        return objects

    def recognize_face(self, image):
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        faces = cv2.face.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(30, 30))
        if len(faces) > 0:
            (x, y, w, h) = faces[0]
            face_roi = gray[y:y+h, x:x+w]
            label, confidence = self.face_recognizer.predict(face_roi)
            return label, confidence
        else:
            return None, None

    def classify_text(self, text):
        result = self.text_classifier(text)[0]
        return result['label'], result['score']

    def extract_entities(self, text):
        result = self.ner(text)
        entities = [(entity['word'], entity['entity']) for entity in result]
        return entities

    def analyze_sentiment(self, text):
        result = self.sentiment_analyzer(text)[0]
        return result['label'], result['score']

    def perceive(self, input_data):
        if isinstance(input_data, np.ndarray):
            return {
                'image_classification': self.classify_image(input_data),
                'object_detection': self.detect_objects(input_data),
                'face_recognition': self.recognize_face(input_data)
            }
        elif isinstance(input_data, str):
            return {
                'text_classification': self.classify_text(input_data),
                'entity_extraction': self.extract_entities(input_data),
                'sentiment_analysis': self.analyze_sentiment(input_data)
            }
        else:
            raise ValueError("Invalid input type. Expected numpy array or string.")