package org.example.drools.model;

public class Customer {
    private String id;
    private String name;
    private double age;
    private double income;
    private double loanAmount;
    private double creditScore;
    private double employmentYears;
    private double numOfDefaults;
    private double debtToIncome;

    public Customer() {}

    public Customer(String id, String name, double age, double income, double loanAmount,
                    double creditScore, double employmentYears, double numOfDefaults, double debtToIncome) {
        this.id = id;
        this.name = name;
        this.age = age;
        this.income = income;
        this.loanAmount = loanAmount;
        this.creditScore = creditScore;
        this.employmentYears = employmentYears;
        this.numOfDefaults = numOfDefaults;
        this.debtToIncome = debtToIncome;
    }

    // Getters + Setters
    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public double getAge() { return age; }
    public void setAge(double age) { this.age = age; }

    public double getIncome() { return income; }
    public void setIncome(double income) { this.income = income; }

    public double getLoanAmount() { return loanAmount; }
    public void setLoanAmount(double loanAmount) { this.loanAmount = loanAmount; }

    public double getCreditScore() { return creditScore; }
    public void setCreditScore(double creditScore) { this.creditScore = creditScore; }

    public double getEmploymentYears() { return employmentYears; }
    public void setEmploymentYears(double employmentYears) { this.employmentYears = employmentYears; }

    public double getNumOfDefaults() { return numOfDefaults; }
    public void setNumOfDefaults(double numOfDefaults) { this.numOfDefaults = numOfDefaults; }

    public double getDebtToIncome() { return debtToIncome; }
    public void setDebtToIncome(double debtToIncome) { this.debtToIncome = debtToIncome; }
}
