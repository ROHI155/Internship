package org.example.drools.model;

import java.util.List;

public class CreditScoreResult {
    private String customerId;
    private String decision; // approve / reject
    private double probabilityScore;
    private int prediction;
    private List<String> topFeatures;

    public CreditScoreResult() {}

    // Getters + Setters
    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) { this.customerId = customerId; }

    public String getDecision() { return decision; }
    public void setDecision(String decision) { this.decision = decision; }

    public double getProbabilityScore() { return probabilityScore; }
    public void setProbabilityScore(double probabilityScore) { this.probabilityScore = probabilityScore; }

    public int getPrediction() { return prediction; }
    public void setPrediction(int prediction) { this.prediction = prediction; }

    public List<String> getTopFeatures() { return topFeatures; }
    public void setTopFeatures(List<String> topFeatures) { this.topFeatures = topFeatures; }
}
