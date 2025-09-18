package org.example.drools.service; // Or your service package

import org.example.drools.model.DecisionPacket;
import org.springframework.stereotype.Service;

@Service("RegressionService") // This name MUST match the one in your DRL file
public class RegressionService {

    public void execute(DecisionPacket packet) {
        // This is where you would put your business logic for regression.
        // For now, we'll just print a success message.
        System.out.println(">>> RegressionService successfully executed for target column: " + packet.getTarget_column());

        // TODO: Add your actual logic here, e.g., call another API, save to a different database, etc.
    }
}