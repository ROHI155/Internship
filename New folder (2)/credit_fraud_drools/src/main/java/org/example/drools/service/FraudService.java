package org.example.drools.service;

import java.net.http.*;
import java.net.URI;
import org.json.JSONObject;
import org.example.drools.model.FraudCheckResult;

public class FraudService {
    private static final String URL = "http://localhost:8001/decision/fraudCheck";

    public FraudCheckResult checkFraud(double amount, double transactionTime, double merchantRisk,
                                       double prevTxns, double avgTxn) throws Exception {
        JSONObject json = new JSONObject();
        json.put("amount", amount);
        json.put("transaction_time", transactionTime);
        json.put("merchant_risk", merchantRisk);
        json.put("prev_txns", prevTxns);
        json.put("avg_txn", avgTxn);

        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(URL))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json.toString()))
                .build();

        HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
        JSONObject obj = new JSONObject(response.body());

        FraudCheckResult result = new FraudCheckResult();
        result.setFraud(obj.optBoolean("fraud", false));
        result.setAnomalyScore(obj.optDouble("anomaly_score", 0.0));
        // map fraud True/False → prediction 1/0
        result.setPrediction(obj.optBoolean("fraud", false) ? 1 : 0);

        return result;
    }
}
