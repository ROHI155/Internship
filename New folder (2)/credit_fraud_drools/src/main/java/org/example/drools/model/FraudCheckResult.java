package org.example.drools.model;

public class FraudCheckResult {
    private boolean fraud; // true if anomaly
    private double anomalyScore;
    private int prediction; // 1 = normal, -1 = anomaly

    public FraudCheckResult() {}

    // Getters + Setters
    public boolean isFraud() { return fraud; }
    public void setFraud(boolean fraud) { this.fraud = fraud; }

    public double getAnomalyScore() { return anomalyScore; }
    public void setAnomalyScore(double anomalyScore) { this.anomalyScore = anomalyScore; }

    public int getPrediction() { return prediction; }
    public void setPrediction(int prediction) { this.prediction = prediction; }
}
