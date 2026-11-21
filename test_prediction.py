from pathlib import Path

import pandas as pd

from src.utils.predict_activity import predict_activity

PROJECT_ROOT = Path(__file__).resolve().parent
TEST_FEATURES = PROJECT_ROOT / "dataset" / "UCI HAR" / "test" / "X_test.txt"
X_test = pd.read_csv(
    TEST_FEATURES,
    sep=r"\s+",
    header=None
)

sample = X_test.iloc[0].values

result = predict_activity(sample)

print("Detected Activity:", result["activity"])

print("Confidence:", result["confidence"])