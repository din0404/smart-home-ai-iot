from pathlib import Path

import joblib
import numpy as np

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "activity_model.pkl"
model = joblib.load(MODEL_PATH)

ACTIVITIES = {
    1: "WALKING",
    2: "WALKING_UPSTAIRS",
    3: "WALKING_DOWNSTAIRS",
    4: "SITTING",
    5: "STANDING",
    6: "LAYING"
}


def predict_activity(features):

    features = np.array(features).reshape(1, -1)

    prediction = model.predict(features)[0]

    probabilities = model.predict_proba(features)[0]

    confidence = float(max(probabilities))

    return {
        "activity": ACTIVITIES[int(prediction)],
        "confidence": confidence
    }