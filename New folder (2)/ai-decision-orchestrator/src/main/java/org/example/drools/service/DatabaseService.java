package org.example.drools.service;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Service;

import java.sql.PreparedStatement;
import java.sql.Statement;
import java.sql.Timestamp;
import java.util.Map;

@Service
public class DatabaseService {

    @Autowired
    private JdbcTemplate jdbcTemplate;

    public Integer insertUserUpload(String fileName, String fileType, byte[] fileContent, String serviceType) {
        String sql = "INSERT INTO user_uploads (file_name, file_type, file_content, service_type, status) VALUES (?, ?, ?, ?, ?) RETURNING upload_id";

        KeyHolder keyHolder = new GeneratedKeyHolder();

        jdbcTemplate.update(connection -> {
            PreparedStatement ps = connection.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS);
            ps.setString(1, fileName);
            ps.setString(2, fileType);
            ps.setBytes(3, fileContent);
            ps.setString(4, serviceType);
            ps.setString(5, "uploaded");
            return ps;
        }, keyHolder);

        return keyHolder.getKey() != null ? keyHolder.getKey().intValue() : null;
    }

    public void updateProcessingStatus(Integer uploadId, String stage, String status, String errorMessage) {
        String sql = "INSERT INTO processing_audit_log (upload_id, process_stage, status, error_message) VALUES (?, ?, ?, ?)";
        jdbcTemplate.update(sql, uploadId, stage, status, errorMessage);
    }

    public Integer storePreprocessingOutput(Integer uploadId, byte[] csvContent, byte[] jsonContent, String metadata) {
        String sql = "INSERT INTO pre_processing_output (upload_id, output_csv, output_json, metadata, status) VALUES (?, ?, ?, ?, ?) RETURNING process_id";

        KeyHolder keyHolder = new GeneratedKeyHolder();

        jdbcTemplate.update(connection -> {
            PreparedStatement ps = connection.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS);
            ps.setInt(1, uploadId);
            ps.setBytes(2, csvContent);
            ps.setBytes(3, jsonContent);
            ps.setString(4, metadata);
            ps.setString(5, "processed");
            return ps;
        }, keyHolder);

        return keyHolder.getKey() != null ? keyHolder.getKey().intValue() : null;
    }

    public Integer storeModelSelectorOutput(Integer processId, String selectedModel, byte[] outputFile, String parameters, String metrics) {
        String sql = "INSERT INTO model_selector_output (process_id, selected_model, output_file, model_parameters, accuracy_metrics) VALUES (?, ?, ?, ?, ?) RETURNING model_id";

        KeyHolder keyHolder = new GeneratedKeyHolder();

        jdbcTemplate.update(connection -> {
            PreparedStatement ps = connection.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS);
            ps.setInt(1, processId);
            ps.setString(2, selectedModel);
            ps.setBytes(3, outputFile);
            ps.setString(4, parameters);
            ps.setString(5, metrics);
            return ps;
        }, keyHolder);

        return keyHolder.getKey() != null ? keyHolder.getKey().intValue() : null;
    }

    public Integer storeRuleEngineOutput(Integer modelId, byte[] finalOutput, String rulesApplied, String outputSummary) {
        String sql = "INSERT INTO rule_engine_output (model_id, final_output, rules_applied, output_summary, status) VALUES (?, ?, ?, ?, ?) RETURNING rule_id";

        KeyHolder keyHolder = new GeneratedKeyHolder();

        jdbcTemplate.update(connection -> {
            PreparedStatement ps = connection.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS);
            ps.setInt(1, modelId);
            ps.setBytes(2, finalOutput);
            ps.setString(3, rulesApplied);
            ps.setString(4, outputSummary);
            ps.setString(5, "completed");
            return ps;
        }, keyHolder);

        return keyHolder.getKey() != null ? keyHolder.getKey().intValue() : null;
    }

    public Map<String, Object> getUploadStatus(Integer uploadId) {
        String sql = "SELECT * FROM processing_pipeline_status WHERE upload_id = ?";
        return jdbcTemplate.queryForMap(sql, uploadId);
    }

    public Map<String, Object> getFinalOutput(Integer uploadId) {
        String sql = "SELECT * FROM final_outputs_for_ui WHERE upload_id = ?";
        return jdbcTemplate.queryForMap(sql, uploadId);
    }
}