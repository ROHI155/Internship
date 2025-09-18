package org.example.drools;

import org.example.drools.config.DroolsConfig;
import org.example.drools.model.Customer;
import org.example.drools.model.CreditScoreResult;
import org.example.drools.model.FraudCheckResult;
import org.example.drools.service.CreditService;
import org.example.drools.service.FraudService;
import org.kie.api.runtime.KieSession;

public class App {
    public static void main(String[] args) {
        try {
            // --- Services ---
            CreditService creditService = new CreditService();
            FraudService fraudService = new FraudService();

            // --- Create a sample Customer (matches Customer constructor from the models I gave) ---
            Customer cust = new Customer(
                    "CUST123",      // id
                    "Roshan",       // name
                    50.0,           // age
                    10000.0,        // income
                    20000.0,        // loanAmount
                    700.0,          // creditScore
                    5.0,            // employmentYears
                    0.0,            // numOfDefaults
                    0.80            // debtToIncome
            );

            // --- Call Python Credit API via CreditService (maps response to CreditScoreResult) ---
            CreditScoreResult creditResult = null;
            try {
                creditResult = creditService.evaluateCredit(cust);
                System.out.println("Credit Service returned: decision=" + creditResult.getDecision()
                        + ", score=" + creditResult.getProbabilityScore()
                        + ", prediction=" + creditResult.getPrediction());
            } catch (Exception e) {
                System.err.println("CreditService call failed: " + e.getMessage());
                e.printStackTrace();
                // fallback empty result so rules can still run
                creditResult = new CreditScoreResult();
                creditResult.setCustomerId(cust.getId());
                creditResult.setDecision("unknown");
                creditResult.setProbabilityScore(0.0);
                creditResult.setPrediction(-1);
            }

            // --- Prepare sample fraud input (fraud API expects floats) ---
            double amount = 2000.0;
            double transactionTime = 10.0;
            double merchantRisk = 0.5;
            double prevTxns = 5.0;
            double avgTxn = 400.0;

            // --- Call Python Fraud API via FraudService ---
            FraudCheckResult fraudResult = null;
            try {
                fraudResult = fraudService.checkFraud(amount, transactionTime, merchantRisk, prevTxns, avgTxn);
                System.out.println("Fraud Service returned: fraud=" + fraudResult.isFraud()
                        + ", anomaly_score=" + fraudResult.getAnomalyScore()
                        + ", prediction=" + fraudResult.getPrediction());
            } catch (Exception e) {
                System.err.println("FraudService call failed: " + e.getMessage());
                e.printStackTrace();
                // fallback
                fraudResult = new FraudCheckResult();
                fraudResult.setFraud(false);
                fraudResult.setAnomalyScore(0.0);
                fraudResult.setPrediction(0);
            }

            // --- Load Drools session (DroolsConfig.getKieSession must return a valid session) ---
            KieSession kieSession = DroolsConfig.getKieSession();
            if (kieSession == null) {
                throw new RuntimeException("KieSession is null — check kmodule.xml and DroolsConfig.getKieSession()");
            }

            // --- Insert facts ---
            kieSession.insert(cust);
            kieSession.insert(creditResult);
            kieSession.insert(fraudResult);

            // --- Fire rules ---
            int fired = kieSession.fireAllRules();
            System.out.println("🔥 Rules fired: " + fired);

            // --- Print objects for debugging ---
            System.out.println("Customer: " + cust.getId() + " / " + cust.getName());
            System.out.println("CreditResult: decision=" + creditResult.getDecision() + ", score=" + creditResult.getProbabilityScore());
            System.out.println("FraudResult: fraud=" + fraudResult.isFraud() + ", anomaly=" + fraudResult.getAnomalyScore());

            // cleanup
            kieSession.dispose();

        } catch (Throwable t) {
            t.printStackTrace();
        }
    }
}
