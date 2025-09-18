package org.example.drools.model;

public class Transaction {
    private String id;
    private double txnAmount;
    private double txnTime;
    private double merchantRisk;
    private double prevTxns;
    private double avgTxn;

    public Transaction(String id, double txnAmount, double txnTime, double merchantRisk,
                       double prevTxns, double avgTxn) {
        this.id = id;
        this.txnAmount = txnAmount;
        this.txnTime = txnTime;
        this.merchantRisk = merchantRisk;
        this.prevTxns = prevTxns;
        this.avgTxn = avgTxn;
    }

    public String getId() { return id; }
    public double getTxnAmount() { return txnAmount; }
    public double getTxnTime() { return txnTime; }
    public double getMerchantRisk() { return merchantRisk; }
    public double getPrevTxns() { return prevTxns; }
    public double getAvgTxn() { return avgTxn; }

    public void setId(String id) { this.id = id; }
    public void setTxnAmount(double txnAmount) { this.txnAmount = txnAmount; }
    public void setTxnTime(double txnTime) { this.txnTime = txnTime; }
    public void setMerchantRisk(double merchantRisk) { this.merchantRisk = merchantRisk; }
    public void setPrevTxns(double prevTxns) { this.prevTxns = prevTxns; }
    public void setAvgTxn(double avgTxn) { this.avgTxn = avgTxn; }
}
