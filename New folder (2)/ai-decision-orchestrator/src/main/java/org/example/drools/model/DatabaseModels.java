package org.example.drools.model;

import java.sql.Timestamp;

public class DatabaseModels {

    public static class UploadStatus {
        private Integer uploadId;
        private String fileName;
        private String serviceType;
        private String uploadStatus;
        private String preprocessStatus;
        private String selectedModel;
        private String ruleEngineStatus;
        private Timestamp completionTime;

        // Getters and setters
        public Integer getUploadId() { return uploadId; }
        public void setUploadId(Integer uploadId) { this.uploadId = uploadId; }
        public String getFileName() { return fileName; }
        public void setFileName(String fileName) { this.fileName = fileName; }
        public String getServiceType() { return serviceType; }
        public void setServiceType(String serviceType) { this.serviceType = serviceType; }
        public String getUploadStatus() { return uploadStatus; }
        public void setUploadStatus(String uploadStatus) { this.uploadStatus = uploadStatus; }
        public String getPreprocessStatus() { return preprocessStatus; }
        public void setPreprocessStatus(String preprocessStatus) { this.preprocessStatus = preprocessStatus; }
        public String getSelectedModel() { return selectedModel; }
        public void setSelectedModel(String selectedModel) { this.selectedModel = selectedModel; }
        public String getRuleEngineStatus() { return ruleEngineStatus; }
        public void setRuleEngineStatus(String ruleEngineStatus) { this.ruleEngineStatus = ruleEngineStatus; }
        public Timestamp getCompletionTime() { return completionTime; }
        public void setCompletionTime(Timestamp completionTime) { this.completionTime = completionTime; }
    }
}