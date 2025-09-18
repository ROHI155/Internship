from fastapi import FastAPI
from pydantic import BaseModel
import joblib
import numpy as np
import pandas as pd

app = FastAPI(title="Credit Risk Scoring Service")

# Load artifacts
model = joblib.load(r"E:\Intern_project\Intern_project\credit_risk\credit_model_rf.pkl")
scaler = joblib.load(r"E:\Intern_project\Intern_project\credit_risk\scaler.pkl")
FEATURES = ['age', 'income', 'loan_amount', 'credit_score', 'employment_years', 'num_of_defaults', 'debt_to_income']

class Features(BaseModel):
    age: float
    income: float
    loan_amount: float
    credit_score: float
    employment_years: float
    num_of_defaults: float
    debt_to_income: float

@app.post("/decision/credit")
def credit_decision(features: Features):
    x = np.array([[
        features.age,
        features.income,
        features.loan_amount,
        features.credit_score,
        features.employment_years,
        features.num_of_defaults,
        features.debt_to_income
    ]])
    x_scaled = scaler.transform(x)
    proba = model.predict_proba(x_scaled)[0,1]
    pred = int(model.predict(x_scaled)[0])
    # Basic explanation: feature importances (top 3) from model
    try:
        importances = model.feature_importances_
        top_idx = np.argsort(importances)[::-1][:3]
        top_feats = [FEATURES[i] for i in top_idx]
    except Exception as e:
        top_feats = []

    decision = "reject" if proba > 0.5 else "approve"
    return {
        "decision": decision,
        "score": float(proba),
        "prediction": pred,
        "top_features": top_feats
    }
#  python -m uvicorn credit_service:app --reload --host 0.0.0.0 --port 8000
# http://127.0.0.1:8000/docs