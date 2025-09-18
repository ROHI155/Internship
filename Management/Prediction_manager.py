import os
import io
import json
import requests
import pandas as pd
from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS
import sys

# Add parent directory to path to ensure 'database_connector' can be found
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from database_connector import db

# ---------------- CONFIG ----------------
MODEL_SELECTOR_URL = "http://localhost:5002/select"
RULE_ENGINE_URL = "http://localhost:8080/orchestrateAndPredict"

# ---------------- FLASK APP ----------------
app = Flask(__name__)
CORS(app)

# ----------- BACK-END LOGIC (No Changes) ----------
def log_mapper_start(filename, service_type):
    try:
        upload_id = db.insert_user_upload(filename, 'csv', b'', service_type)
        if upload_id:
            db.update_processing_status(upload_id, 'mapper', 'processing')
            return upload_id
        return None
    except Exception as e:
        print(f"❌ Error logging mapper start: {e}")
        return None

def build_packet(df, decision_packet, mode="single", row_index=0):
    if mode == "single":
        if row_index >= len(df):
            raise ValueError(f"Row index {row_index} out of bounds (max {len(df)-1})")
        row = df.iloc[row_index].to_dict()
        return {
            "packet": decision_packet,
            "data": row
        }
    else:
        rows = df.to_dict(orient="records")
        return {
            "packet": decision_packet,
            "data": rows
        }

@app.route("/mapAndSend", methods=["POST"])
def map_and_send():
    upload_id = None
    try:
        if "file" not in request.files:
            return jsonify({"error": "CSV file required"}), 400

        file = request.files["file"]
        model_name = request.form.get("model_name")
        mode = request.form.get("mode", "single")
        row_index = int(request.form.get("row_index", 0))

        upload_id = log_mapper_start(file.filename, 'prediction_service')
        if not upload_id:
            raise Exception("Failed to log initial upload for prediction service.")
        
        df = pd.read_csv(io.BytesIO(file.read()))
        file.seek(0)

        selector_resp = requests.post(
            MODEL_SELECTOR_URL,
            files={"file": (file.filename, file, "text/csv")},
            data={
                "model_name": model_name,
                "target_column": "placeholder",
                "process_id": upload_id 
            }
        )

        if selector_resp.status_code != 200:
            raise Exception(f"Model Selector failed: {selector_resp.text}")

        selector_data = selector_resp.json()
        decision_packet = selector_data.get("decision_packet")
        model_id = selector_data.get("model_id")

        if not decision_packet or not model_id:
            raise Exception("No decision packet or model_id from model selector")

        payload = build_packet(df, decision_packet, mode=mode, row_index=row_index)

        rule_resp = requests.post(RULE_ENGINE_URL, json=payload)

        if rule_resp.status_code != 200:
            raise Exception(f"Rule Engine failed: {rule_resp.text}")

        rule_response = rule_resp.json()

        prediction_metadata = {"mode": mode, "row_index": row_index if mode == "single" else "all"}
        predictions_bytes = json.dumps(payload['data']).encode('utf-8')
        
        prediction_id, rule_id = db.insert_prediction_and_rule_output(
            model_id, predictions_bytes, prediction_metadata, rule_response
        )
        
        if not prediction_id:
            raise Exception("Failed to store prediction results in the database.")
            
        db.update_processing_status(upload_id, 'mapper', 'completed')

        return jsonify({
            "message": "Mapping and rule engine processing completed successfully",
            "upload_id": upload_id,
            "prediction_id": prediction_id,
            "rule_id": rule_id,
            "rule_engine_response": rule_response
        })

    except Exception as e:
        error_msg = str(e)
        print(f"❌ An error occurred: {error_msg}")
        if upload_id:
            db.update_processing_status(upload_id, 'mapper', 'failed', error_msg)
        return jsonify({"error": error_msg}), 500

@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "healthy", 
        "service": "prediction_manager"
    })

# ----------- UI FOR MAPPER (Redesigned) ----------
@app.route("/")
def index():
    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Prediction Manager</title>
        <style>
            :root {
                --bg-dark: #1f2937;
                --bg-medium: #374151;
                --accent-green: #6ee7b7;
                --text-light: #f9fafb;
                --text-medium: #d1d5db;
                --border-color: #4b5563;
            }
            body { 
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; 
                margin: 0; 
                background-color: var(--bg-dark);
                color: var(--text-light);
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
            }
            .container { 
                background-color: var(--bg-medium); 
                padding: 40px; 
                border-radius: 12px; 
                box-shadow: 0 10px 25px rgba(0,0,0,0.3);
                width: 100%;
                max-width: 500px;
                border: 1px solid var(--border-color);
            }
            h1 { 
                color: var(--text-light);
                text-align: center;
                margin-top: 0;
                margin-bottom: 10px;
                border-bottom: 1px solid var(--border-color);
                padding-bottom: 20px;
            }
            p {
                text-align: center;
                color: var(--text-medium);
                margin-bottom: 30px;
            }
            .form-group {
                margin-bottom: 20px;
            }
            label { 
                display: block; 
                margin-bottom: 8px; 
                font-weight: bold;
                color: var(--text-medium);
            }
            input, select { 
                width: 100%;
                padding: 12px; 
                border: 1px solid var(--border-color); 
                border-radius: 6px;
                background-color: var(--bg-dark);
                color: var(--text-light);
                font-size: 1em;
                box-sizing: border-box;
            }
            input[type="file"] {
                padding: 8px;
            }
            .btn { 
                background: var(--accent-green); 
                color: var(--bg-dark); 
                border: none; 
                padding: 15px;
                width: 100%;
                border-radius: 6px; 
                cursor: pointer;
                font-size: 1.1em;
                font-weight: bold;
                transition: background-color 0.2s;
            }
            .btn:hover { 
                background-color: #5ce0a8;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Prediction Runtime</h1>
            <p>Upload data and provide a saved Model Name to get a prediction.</p>
            <form action="/mapAndSend" method="post" enctype="multipart/form-data">
                <div class="form-group">
                    <label for="file">1. Upload CSV Data:</label>
                    <input type="file" name="file" id="file" required>
                </div>
                <div class="form-group">
                    <label for="model_name">2. Saved Model Name:</label>
                    <input type="text" name="model_name" id="model_name" placeholder="e.g., credit_risk_v1" required>
                </div>
                <div class="form-group">
                    <label for="mode">3. Prediction Mode:</label>
                    <select name="mode" id="mode">
                        <option value="single">Single Row</option>
                        <option value="batch">Batch (All Rows)</option>
                    </select>
                </div>
                <div class="form-group">
                    <label for="row_index">4. Row Index (for single mode):</label>
                    <input type="number" name="row_index" id="row_index" value="0">
                </div>
                <button type="submit" class="btn">Send to Rule Engine</button>
            </form>
        </div>
    </body>
    </html>
    """)

# ----------- Run App ----------
if __name__ == "__main__":
    app.run(debug=True, port=5003, host='0.0.0.0')