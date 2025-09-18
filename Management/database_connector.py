import psycopg2
import psycopg2.extras
import json
import os
from datetime import datetime

class DatabaseConnector:
    def __init__(self):
        self.connection = None
        self.connect()
    
    def connect(self):
        try:
            self.connection = psycopg2.connect(
                host="localhost",
                database="data_processing_service",
                user="data_service_user",
                password="secure_password_123",
                port="5432"
            )
            print("✅ Connected to PostgreSQL database")
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
    
    def get_cursor(self):
        if not self.connection or self.connection.closed:
            self.connect()
        return self.connection.cursor(cursor_factory=psycopg2.extras.DictCursor)
    
    def close(self):
        if self.connection:
            self.connection.close()

    def insert_user_upload(self, filename, file_type, file_content, service_type):
        """Insert a new user upload and return upload_id"""
        try:
            cursor = self.get_cursor()
            cursor.execute(
                "INSERT INTO user_uploads (file_name, file_type, file_content, service_type, status) VALUES (%s, %s, %s, %s, %s) RETURNING upload_id",
                (filename, file_type, file_content, service_type, 'uploaded')
            )
            upload_id = cursor.fetchone()[0]
            self.connection.commit()
            
            cursor.execute(
                "INSERT INTO processing_audit_log (upload_id, process_stage, status) VALUES (%s, %s, %s)",
                (upload_id, 'upload', 'completed')
            )
            self.connection.commit()
            
            return upload_id
        except Exception as e:
            print(f"❌ Error inserting user upload: {e}")
            return None

    def update_processing_status(self, upload_id, stage, status, error_message=None):
        """Update processing status in audit log"""
        try:
            cursor = self.get_cursor()
            cursor.execute(
                "INSERT INTO processing_audit_log (upload_id, process_stage, status, error_message) VALUES (%s, %s, %s, %s)",
                (upload_id, stage, status, error_message)
            )
            self.connection.commit()
        except Exception as e:
            print(f"❌ Error updating processing status: {e}")

    def insert_prediction_and_rule_output(self, model_id, predictions_bytes, prediction_metadata, rule_engine_response):
        """
        Inserts records into both prediction_output and rule_engine_output,
        maintaining the foreign key relationship.
        """
        try:
            cursor = self.get_cursor()
            
            # Step 1: Insert into prediction_output
            cursor.execute(
                """INSERT INTO prediction_output (model_id, predictions, prediction_metadata)
                   VALUES (%s, %s, %s) RETURNING prediction_id""",
                (model_id, predictions_bytes, json.dumps(prediction_metadata))
            )
            prediction_id = cursor.fetchone()[0]
            
            # --- THIS IS THE FIX ---
            # The 'rule_engine_response' from the Java service is the final list of predictions.
            # We store this list directly as the final output.
            final_output_bytes = json.dumps(rule_engine_response).encode('utf-8')
            
            # The Java controller's final response doesn't contain 'rules_applied' or 'summary' metadata,
            # so we create a sensible summary and leave the other field as null.
            rules_applied = None
            output_summary = f"{len(rule_engine_response)} predictions processed successfully."
            # ----------------------
            
            # Step 2: Insert into rule_engine_output with the corrected data
            cursor.execute(
                """INSERT INTO rule_engine_output (prediction_id, final_output, rules_applied, output_summary, status)
                   VALUES (%s, %s, %s, %s, %s) RETURNING rule_id""",
                (prediction_id, final_output_bytes, json.dumps(rules_applied), output_summary, 'completed')
            )
            rule_id = cursor.fetchone()[0]
            
            self.connection.commit()
            print(f"✅ Prediction and Rule Engine output stored. prediction_id: {prediction_id}, rule_id: {rule_id}")
            return prediction_id, rule_id

        except Exception as e:
            print(f"❌ Error inserting prediction pipeline output: {e}")
            self.connection.rollback()
            return None, None

# Singleton instance
db = DatabaseConnector()