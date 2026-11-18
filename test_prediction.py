import pandas as pd

from src.predict_activity import predict_activity

X_test = pd.read_csv(
    "dataset/UCI_HAR/test/X_test.txt",
    sep=r"\s+",
    header=None
)

sample = X_test.iloc[0].values

result = predict_activity(sample)

print("Detected Activity:", result["activity"])

print("Confidence:", result["confidence"])