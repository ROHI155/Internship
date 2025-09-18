package org.example.drools.config;

import org.kie.api.KieServices;
import org.kie.api.runtime.KieContainer;
import org.kie.api.runtime.KieSession;

public class DroolsConfig {

    public static KieSession getKieSession() {
        KieServices kieServices = KieServices.Factory.get();
        KieContainer kieContainer = kieServices.getKieClasspathContainer();
        // Must match the ksession name in kmodule.xml
        return kieContainer.newKieSession("rulesSession");
    }
}
