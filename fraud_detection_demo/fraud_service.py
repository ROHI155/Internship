from fastapi import FastAPI
from pydantic import BaseModel
import joblib, numpy as np

app = FastAPI(title="Fraud Detection Service")

model = joblib.load(r"E:\Intern_project\Intern_project\fraud_detection_demo\fraud_model_if.pkl")
scaler = joblib.load(r"E:\Intern_project\Intern_project\fraud_detection_demo\scaler.pkl")
FEATURES = ["amount", "transaction_time", "merchant_risk", "prev_txns", "avg_txn"]

class Transaction(BaseModel):
    amount: float
    transaction_time: float
    merchant_risk: float
    prev_txns: float
    avg_txn: float

@app.post("/decision/fraudCheck")
def fraud_check(txn: Transaction):
    x = np.array([[txn.amount, txn.transaction_time, txn.merchant_risk, txn.prev_txns, txn.avg_txn]])
    x_scaled = scaler.transform(x)
    pred = model.predict(x_scaled)[0]  # -1 anomaly, 1 normal
    score = model.decision_function(x_scaled)[0]
    fraud = True if pred == -1 else False
    return {"fraud": fraud, "anomaly_score": float(score), "features": {f: float(val) for f, val in zip(FEATURES, x[0])}}


#python -m uvicorn fraud_service:app --reload --host 0.0.0.0 --port 8001