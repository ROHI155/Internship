package org.example.drools.config;

import org.kie.api.KieServices;
import org.kie.api.builder.KieBuilder;
import org.kie.api.builder.KieFileSystem;
import org.kie.api.builder.KieModule;
import org.kie.api.runtime.KieContainer;
import org.kie.internal.io.ResourceFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DroolsConfig {

    private static final String RULES_FILE_PATH = "rules/decision_rules.drl";

    @Bean
    public KieContainer kieContainer() {
        KieServices kieServices = KieServices.Factory.get();

        KieFileSystem kieFileSystem = kieServices.newKieFileSystem();

        // This line manually loads your single rule file from src/main/resources
        kieFileSystem.write(ResourceFactory.newClassPathResource(RULES_FILE_PATH));

        KieBuilder kieBuilder = kieServices.newKieBuilder(kieFileSystem);
        kieBuilder.buildAll(); // This compiles the rule file

        KieModule kieModule = kieBuilder.getKieModule();

        // This creates the container bean that your controller needs
        return kieServices.newKieContainer(kieModule.getReleaseId());
    }
}