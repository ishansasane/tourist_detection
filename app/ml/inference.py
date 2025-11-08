# app/ml/inference.py
import os
import numpy as np

# Prefer tflite-runtime if available; fallback to TF
try:
    import tflite_runtime.interpreter as tflite
except Exception:
    import tensorflow as tf
    tflite = None

import cv2

ROOT = os.path.dirname(os.path.dirname(__file__))
MODEL_DIR = os.path.join(ROOT, "ml_models")

YOLO_PATH = os.path.join(MODEL_DIR, "yolo.tflite")
EMO_PATH  = os.path.join(MODEL_DIR, "emotion.tflite")


# ------------------------------------------------------
# TEMP DEBUG — print YOLO output format
# ------------------------------------------------------
def debug_yolo_output(model):
    print("==== YOLO OUTPUT INFO ====")
    for o in model.output_details:
        print("shape:", o["shape"], ", dtype:", o["dtype"])
    print("==========================")
# ------------------------------------------------------


class TFLiteModel:
    def __init__(self, model_path: str):
        if tflite is not None:
            self.interpreter = tflite.Interpreter(model_path=model_path)
        else:
            self.interpreter = tf.lite.Interpreter(model_path=model_path)
        self.interpreter.allocate_tensors()
        self.input_details = self.interpreter.get_input_details()
        self.output_details = self.interpreter.get_output_details()

    def infer(self, input_tensor: np.ndarray):
        idx = self.input_details[0]["index"]
        self.interpreter.set_tensor(idx, input_tensor)
        self.interpreter.invoke()
        out_idx = self.output_details[0]["index"]
        return self.interpreter.get_tensor(out_idx)


# Lazy load
_yolo = None
_emo  = None


def get_yolo():
    global _yolo
    if _yolo is None:
        _yolo = TFLiteModel(YOLO_PATH)
        debug_yolo_output(_yolo)   # ✅ print only once
    return _yolo


def get_emotion():
    global _emo
    if _emo is None:
        _emo = TFLiteModel(EMO_PATH)
    return _emo


# --- preprocessing ---
def preprocess_image_for(model, img_bgr: np.ndarray):
    ishape = model.input_details[0]["shape"]
    H, W = int(ishape[1]), int(ishape[2])
    img = cv2.resize(img_bgr, (W, H))
    img = img.astype(np.float32) / 255.0
    img = np.expand_dims(img, axis=0)
    return img


# ------------------------------------------------------
# YOLO
# ------------------------------------------------------
def run_yolo(image_bgr: np.ndarray, conf_thres=0.30):
    model = get_yolo()
    tin = preprocess_image_for(model, image_bgr)

    raw = model.infer(tin)       # (1,6300,85)
    raw = raw[0]                 # (6300,85)

    obj_conf = raw[:, 4]         # object score
    cls_scores = raw[:, 5:]      # class score vector

    cls_ids = np.argmax(cls_scores, axis=1)
    cls_conf = np.max(cls_scores, axis=1)

    final_conf = obj_conf * cls_conf

    # class 0 = person
    mask = (cls_ids == 0) & (final_conf > conf_thres)

    person_count = int(np.sum(mask))
    return person_count



# ------------------------------------------------------
# Emotion
# ------------------------------------------------------
def run_emotion(face_bgr: np.ndarray):
    model = get_emotion()
    tin = preprocess_image_for(model, face_bgr)

    raw = model.infer(tin)
    probs = raw[0]

    classes = ["angry","disgust","fear","happy","sad","surprise","neutral"]
    pred_idx = int(np.argmax(probs))
    return {"label": classes[pred_idx], "probs": probs.tolist()}
