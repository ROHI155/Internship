package org.example.drools.model;

public class DecisionPacket {

    private String problem_type;
    private String best_model_name;
    private String target_column;
    private String recommendedService; // This field will be SET by the Drools rule.

    // Getters and Setters are required for Drools to access the fields.
    public String getProblem_type() {
        return problem_type;
    }

    public void setProblem_type(String problem_type) {
        this.problem_type = problem_type;
    }

    public String getBest_model_name() {
        return best_model_name;
    }

    public void setBest_model_name(String best_model_name) {
        this.best_model_name = best_model_name;
    }

    public String getTarget_column() {
        return target_column;
    }

    public void setTarget_column(String target_column) {
        this.target_column = target_column;
    }

    public String getRecommendedService() {
        return recommendedService;
    }

    public void setRecommendedService(String recommendedService) {
        this.recommendedService = recommendedService;
    }
}