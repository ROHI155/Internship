package org.example.drools.service;

import okhttp3.*;
import org.example.drools.model.CreditScoreResult;
import org.json.JSONObject;

import java.io.IOException;

public class CreditService {

    private static final String CREDIT_API_URL = "http://127.0.0.1:8000/decision/credit";
    private final OkHttpClient client = new OkHttpClient();

    public CreditScoreResult evaluateCredit(org.example.drools.model.Customer cust) throws IOException {
        // Prepare JSON payload
        JSONObject json = new JSONObject();
        json.put("age", cust.getAge());
        json.put("income", cust.getIncome());
        json.put("loan_amount", cust.getLoanAmount());
        json.put("credit_score", cust.getCreditScore());
        json.put("employment_years", cust.getEmploymentYears());
        json.put("num_of_defaults", cust.getNumOfDefaults());
        json.put("debt_to_income", cust.getDebtToIncome());

        MediaType JSON = MediaType.get("application/json; charset=utf-8");
        RequestBody body = RequestBody.create(json.toString(), JSON);

        Request request = new Request.Builder()
                .url(CREDIT_API_URL)
                .post(body)
                .build();

        // Call FastAPI
        try (Response response = client.newCall(request).execute()) {
            if (!response.isSuccessful()) {
                throw new IOException("Unexpected code " + response);
            }

            String resBody = response.body().string();
            JSONObject resJson = new JSONObject(resBody);

            CreditScoreResult result = new CreditScoreResult();
            result.setCustomerId(cust.getId());
            result.setDecision(resJson.optString("decision", "unknown"));
            result.setProbabilityScore(resJson.optDouble("score", 0.0));
            result.setPrediction(resJson.optInt("prediction", -1));

            return result;
        }
    }
}
