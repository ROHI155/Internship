package org.example.drools.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.http.client.config.RequestConfig;
import org.apache.http.client.methods.CloseableHttpResponse;
import org.apache.http.client.methods.HttpPost;
import org.apache.http.entity.StringEntity;
import org.apache.http.impl.client.CloseableHttpClient;
import org.apache.http.impl.client.HttpClients;
import org.apache.http.impl.conn.PoolingHttpClientConnectionManager;
import org.apache.http.util.EntityUtils;
import org.example.drools.model.DecisionPacket;
import org.example.drools.service.DatabaseService;
import org.kie.api.runtime.KieContainer;
import org.kie.api.runtime.KieSession;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import javax.annotation.PreDestroy;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;

@RestController
public class OrchestrationController {

    @Autowired
    private KieContainer kieContainer;

    @Autowired
    private DatabaseService databaseService;

    // A single, thread-safe, reusable HTTP client and thread pool for the entire controller.
    private final CloseableHttpClient httpClient;
    private final ExecutorService executor;

    public OrchestrationController() {
        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectTimeout(5000)
                .setSocketTimeout(15000)
                .setConnectionRequestTimeout(5000)
                .build();

        PoolingHttpClientConnectionManager cm = new PoolingHttpClientConnectionManager();
        cm.setMaxTotal(100);
        cm.setDefaultMaxPerRoute(25);

        this.httpClient = HttpClients.custom()
                .setConnectionManager(cm)
                .setDefaultRequestConfig(requestConfig)
                .build();

        this.executor = Executors.newFixedThreadPool(10);
    }

    @PreDestroy
    public void shutdownExecutor() {
        if (executor != null && !executor.isShutdown()) {
            System.out.println("Shutting down executor service...");
            executor.shutdown();
        }
    }

    public static class OrchestrationRequest {
        public DecisionPacket packet;
        public Object data;
    }

    private Integer logUploadToDatabase(String fileName, String serviceType, String jsonData) {
        try {
            return databaseService.insertUserUpload(
                    fileName, "json", jsonData.getBytes(), serviceType);
        } catch (Exception e) {
            System.err.println("Failed to log upload to database: " + e.getMessage());
            return null;
        }
    }

    private void logProcessingStage(Integer uploadId, String stage, String status) {
        if (uploadId != null) {
            try {
                databaseService.updateProcessingStatus(uploadId, stage, status, null);
            } catch (Exception e) {
                System.err.println("Failed to log processing stage: " + e.getMessage());
            }
        }
    }


    private void logRuleEngineResult(Integer uploadId, String modelName, String result) {
        if (uploadId != null) {
            try {
                databaseService.updateProcessingStatus(uploadId, "rule_engine", "completed",
                        "Model: " + modelName + ", Result: " + result);
            } catch (Exception e) {
                System.err.println("Failed to log rule engine result: " + e.getMessage());
            }
        }
    }

    @GetMapping("/health")
    public ResponseEntity<String> healthCheck() {
        return new ResponseEntity<>("Orchestrator is running!", HttpStatus.OK);
    }

    @PostMapping("/orchestrateAndPredict")
    public ResponseEntity<?> orchestrateAndPredict(@RequestBody String rawJsonRequest) {

        ObjectMapper mapper = new ObjectMapper();
        OrchestrationRequest request;
        List<Map<String, Object>> dataList;

        try {
            request = mapper.readValue(rawJsonRequest, OrchestrationRequest.class);
            if (request.data instanceof Map) {
                dataList = Collections.singletonList((Map<String, Object>) request.data);
            } else if (request.data instanceof List) {
                dataList = (List<Map<String, Object>>) request.data;
            } else {
                return new ResponseEntity<>("The 'data' field must be a JSON object or a list of objects.", HttpStatus.BAD_REQUEST);
            }
        } catch (Exception e) {
            return new ResponseEntity<>("Error parsing JSON request: " + e.getMessage(), HttpStatus.BAD_REQUEST);
        }

        DecisionPacket packet = request.packet;
        if (packet == null || dataList == null || dataList.isEmpty()) {
            return new ResponseEntity<>("Parsed JSON must include a 'packet' and a non-empty 'data' array/object.", HttpStatus.BAD_REQUEST);
        }

        Integer uploadId = logUploadToDatabase("orchestration_request.json", packet.getProblem_type(), rawJsonRequest);
        logProcessingStage(uploadId, "upload", "completed");

        logProcessingStage(uploadId, "rule_engine", "processing");
        KieSession kieSession = kieContainer.newKieSession();
        kieSession.insert(packet);
        kieSession.fireAllRules();
        kieSession.dispose();
        logProcessingStage(uploadId, "rule_engine", "completed");
        logRuleEngineResult(uploadId, packet.getBest_model_name(), packet.getRecommendedService());

        String serviceToCall = packet.getRecommendedService();
        if (serviceToCall == null || serviceToCall.isEmpty()) {
            return new ResponseEntity<>("No service recommended for the provided data type.", HttpStatus.NOT_FOUND);
        }

        String targetUrl;
        if ("CreditRiskService".equals(serviceToCall)) {
            targetUrl = "http://localhost:8000/decision/credit";
        } else if ("FraudDetectionService".equals(serviceToCall)) {
            targetUrl = "http://localhost:8001/decision/fraudCheck";
        } else if ("ChurnPredictionService".equals(serviceToCall)) {
            targetUrl = "http://localhost:8002/decision/churn";
        } else if ("RegressionService".equals(serviceToCall)) {
            // --- THIS IS THE ADDED BLOCK ---
            // It maps the "RegressionService" name from your DRL file to a specific URL.
            targetUrl = "http://localhost:8003/decision/predict";
        } else {
            return new ResponseEntity<>("Recommended service '" + serviceToCall + "' is not configured.", HttpStatus.BAD_REQUEST);
        }

        logProcessingStage(uploadId, "prediction_service", "processing");
        try {
            List<CompletableFuture<Object>> futures = dataList.stream()
                    .map(dataItem -> CompletableFuture.supplyAsync(() -> {
                        try {
                            HttpPost httpPost = new HttpPost(targetUrl);
                            String jsonPayload = mapper.writeValueAsString(dataItem);
                            StringEntity entity = new StringEntity(jsonPayload);
                            httpPost.setEntity(entity);
                            httpPost.setHeader("Accept", "application/json");
                            httpPost.setHeader("Content-type", "application/json");

                            CloseableHttpResponse response = httpClient.execute(httpPost);
                            String responseBody = EntityUtils.toString(response.getEntity());

                            if (response.getStatusLine().getStatusCode() >= 400) {
                                throw new RuntimeException("Downstream service returned an error: " + responseBody);
                            }
                            return mapper.readValue(responseBody, Object.class);
                        } catch (Exception e) {
                            throw new RuntimeException("Failed to call downstream service: " + targetUrl + ", Error: " + e.getMessage(), e);
                        }
                    }, this.executor))
                    .collect(Collectors.toList());

            CompletableFuture.allOf(futures.toArray(new CompletableFuture[0])).join();

            List<Object> allPredictions = futures.stream()
                    .map(CompletableFuture::join)
                    .collect(Collectors.toList());

            logProcessingStage(uploadId, "prediction_service", "completed");
            return new ResponseEntity<>(allPredictions, HttpStatus.OK);

        } catch (Exception e) {
            logProcessingStage(uploadId, "prediction_service", "failed");
            return new ResponseEntity<>("Failed to process batch prediction: " + e.getMessage(), HttpStatus.INTERNAL_SERVER_ERROR);
        }
    }
}