import os
import pandas as pd
from flask import Flask, request, jsonify, render_template_string, send_from_directory
from werkzeug.utils import secure_filename
import numpy as np
import json
import sys
import time
import io
from flask_cors import CORS # <--- 1. ADD THIS LINE

# Add parent directory to path to ensure 'database_connector' can be found
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from database_connector import db

# --- Flask App Initialization ---
app = Flask(__name__)
CORS(app) # <--- 2. ADD THIS LINE

# --- CONFIGURATION ---
ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'json'}

# --- BACK-END LOGIC ---
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def load_dataframe_from_memory(file_bytes, filename):
    if filename.endswith('.csv'):
        return pd.read_csv(io.BytesIO(file_bytes), low_memory=False)
    elif filename.endswith('.xlsx'):
        return pd.read_excel(io.BytesIO(file_bytes))
    elif filename.endswith('.json'):
        return pd.read_json(io.BytesIO(file_bytes))
    else:
        raise ValueError("Unsupported file type")

def preprocess_for_model_selector(df, target_column):
    metadata = { 'steps_taken': [], 'original_shape': list(df.shape), 'original_columns': df.columns.tolist() }
    initial_rows, initial_cols = df.shape
    df.dropna(axis=1, thresh=int(0.5 * initial_rows), inplace=True)
    df.dropna(axis=0, thresh=int(0.5 * df.shape[1]), inplace=True)
    if df.shape != (initial_rows, initial_cols):
        metadata['steps_taken'].append(f"Dropped sparse rows/columns. New shape: {list(df.shape)}")
    if target_column and target_column not in df.columns:
        raise ValueError(f"Target column '{target_column}' was dropped or not found.")
    numerical_cols = df.select_dtypes(include=np.number).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object', 'category', 'bool']).columns.tolist()
    if target_column in numerical_cols: numerical_cols.remove(target_column)
    if target_column in categorical_cols: categorical_cols.remove(target_column)
    imputed = {}
    for col in numerical_cols:
        if df[col].isnull().sum() > 0:
            fill_value = df[col].mean()
            df[col].fillna(fill_value, inplace=True)
            imputed[col] = f"imputed with mean ({fill_value:.2f})"
    for col in categorical_cols:
        if df[col].isnull().sum() > 0:
            fill_value = df[col].mode()[0]
            df[col].fillna(fill_value, inplace=True)
            imputed[col] = f"imputed with mode ('{fill_value}')"
    if imputed:
        metadata['steps_taken'].append("Imputed missing values")
        metadata['imputation_details'] = imputed
    engineered = []
    for col in df.columns.copy():
        if df[col].dtype == 'object':
            try:
                temp = pd.to_datetime(df[col], errors='coerce')
                if temp.notna().sum() / len(temp) > 0.5: 
                    df[f"{col}_year"], df[f"{col}_month"], df[f"{col}_day"] = temp.dt.year, temp.dt.month, temp.dt.day
                    df.drop(columns=[col], inplace=True)
                    engineered.append(col)
            except Exception: continue 
    if engineered:
        metadata['steps_taken'].append("Engineered date features")
        metadata['engineered_date_columns'] = engineered
    metadata['final_shape'], metadata['final_columns'] = list(df.shape), df.columns.tolist()
    return df, metadata

def store_preprocessing_output(upload_id, processed_df, metadata):
    try:
        cursor = db.get_cursor()
        csv_data_bytes = processed_df.to_csv(index=False).encode('utf-8')
        safe_metadata = json.loads(json.dumps(metadata, default=str))
        cursor.execute(
            """INSERT INTO pre_processing_output 
            (upload_id, output_csv, metadata, status) 
            VALUES (%s, %s, %s, %s) RETURNING process_id""",
            (upload_id, csv_data_bytes, json.dumps(safe_metadata), 'processed')
        )
        process_id = cursor.fetchone()[0]
        db.connection.commit()
        db.update_processing_status(upload_id, 'pre_processing', 'completed')
        print(f"✅ Preprocessing output stored with process_id: {process_id}")
        return process_id
    except Exception as e:
        print(f"❌ Error storing preprocessing output: {e}")
        db.update_processing_status(upload_id, 'pre_processing', 'failed', str(e))
        return None

# --- ROUTES ---
@app.route('/preprocess', methods=['POST'])
def upload_and_preprocess_file():
    if 'file' not in request.files: return jsonify({"error": "No file uploaded"}), 400
    file = request.files['file']
    target_column = request.form.get('target_column')
    if not file or not file.filename: return jsonify({"error": "No file selected"}), 400
    if not target_column: return jsonify({"error": "Target column is required"}), 400
    if not allowed_file(file.filename): return jsonify({"error": "File type not allowed"}), 400

    upload_id = None
    try:
        filename = secure_filename(file.filename)
        file_content_bytes = file.read()
        
        upload_id = db.insert_user_upload(filename, filename.split('.')[-1], file_content_bytes, 'data_preprocessing')
        if not upload_id: raise Exception("Failed to store initial upload in database")
        
        db.update_processing_status(upload_id, 'pre_processing', 'processing')
        
        df = load_dataframe_from_memory(file_content_bytes, filename)
        processed_df, metadata = preprocess_for_model_selector(df, target_column)
        
        processed_csv_string = processed_df.to_csv(index=False)
        
        process_id = store_preprocessing_output(upload_id, processed_df, metadata)
        if not process_id: raise Exception("Failed to store preprocessing output in database.")

        return jsonify({
            "message": "Preprocessing successful!", 
            "metadata": metadata,
            "processed_data": processed_csv_string,
            "upload_id": upload_id, 
            "process_id": process_id
        })
    except Exception as e:
        print(f"❌ An error occurred in /preprocess: {e}")
        if upload_id: db.update_processing_status(upload_id, 'pre_processing', 'failed', str(e))
        return jsonify({"error": str(e)}), 500

@app.route('/health')
def health_check():
    return jsonify({"status": "healthy", "service": "preprocessor"})

# --- FRONT-END UI ---
@app.route('/')
def index():
    html = """
    <!doctype html>
    <html lang="en">
    <head>
        <meta charset="utf-8">
        <title>Data Preprocessor & Model Trainer</title>
        <style>
            :root {
                --bg-dark: #1f2937; --bg-medium: #374151; --accent-green: #6ee7b7;
                --text-light: #f9fafb; --text-medium: #d1d5db; --border-color: #4b5563; --accent-red: #ef4444;
            }
            body { 
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; 
                margin: 0; background-color: var(--bg-dark); color: var(--text-light);
                display: flex; justify-content: center; padding: 2rem;
            }
            .container { 
                background-color: var(--bg-medium); padding: 40px; border-radius: 12px; 
                box-shadow: 0 10px 25px rgba(0,0,0,0.3); width: 100%; max-width: 800px;
                border: 1px solid var(--border-color);
            }
            h1, h3 { color: var(--text-light); text-align: center; margin-top: 0; }
            h1 { border-bottom: 1px solid var(--border-color); padding-bottom: 20px; margin-bottom: 30px; }
            .form-group { margin-bottom: 20px; }
            label { display: block; margin-bottom: 8px; font-weight: bold; color: var(--text-medium); }
            input[type="text"], input[type="file"] { 
                width: 100%; padding: 12px; border: 1px solid var(--border-color); 
                border-radius: 6px; background-color: var(--bg-dark); color: var(--text-light);
                font-size: 1em; box-sizing: border-box;
            }
            input[type="file"] { padding: 8px; }
            .btn { 
                background: var(--accent-green); color: var(--bg-dark); border: none; padding: 15px;
                width: 100%; border-radius: 6px; cursor: pointer; font-size: 1.1em; font-weight: bold;
                transition: background-color 0.2s; margin-top: 1rem;
            }
            .btn:disabled { background: #555; color: #999; cursor: not-allowed; }
            .btn:hover:not(:disabled) { background-color: #5ce0a8; }
            pre { background: var(--bg-dark); padding: 1rem; border-radius: 6px; overflow-x: auto; border: 1px solid var(--border-color); color: var(--text-medium); }
            #response-container { margin-top: 1.5rem; border-top: 1px dashed var(--border-color); padding-top: 1.5rem; }
            .error-msg { color: var(--accent-red); font-weight: bold; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Create & Save AI Model Recipe</h1>
            <form id="upload-form">
                <div class="form-group">
                    <label for="file">1. Upload Raw Data File (CSV, XLSX, JSON):</label>
                    <input type="file" name="file" id="file" required>
                </div>
                <div class="form-group">
                    <label for="target_column">2. Target Column to Predict:</label>
                    <input type="text" name="target_column" id="target_column" placeholder="e.g., price or is_fraud" required>
                </div>
                <div class="form-group">
                    <label for="model_name">3. Name to Save Model As:</label>
                    <input type="text" name="model_name" id="model_name" placeholder="e.g., credit_risk_v1" required>
                </div>
                <button type="button" id="submit-btn" class="btn">Process, Select Model, and Save</button>
            </form>
            
            <div id="response-container" style="display:none;">
                <h3>JSON Response</h3>
                <pre id="response-pre"></pre>
            </div>
        </div>
        <script>
            document.getElementById('submit-btn').addEventListener('click', async function() {
                const fileInput = document.getElementById('file');
                const targetInput = document.getElementById('target_column');
                const modelNameInput = document.getElementById('model_name');
                const responseContainer = document.getElementById('response-container');
                const responsePre = document.getElementById('response-pre');
                const submitBtn = this;

                if (!fileInput.files[0] || !targetInput.value || !modelNameInput.value) {
                    responsePre.textContent = JSON.stringify({ error: "Please fill out all three fields." }, null, 2);
                    responseContainer.style.display = 'block';
                    return;
                }
                submitBtn.disabled = true;
                submitBtn.textContent = "Processing...";
                responseContainer.style.display = 'none';
                responsePre.textContent = '';

                try {
                    // Step 1: Preprocessing
                    const formData = new FormData();
                    formData.append('file', fileInput.files[0]);
                    formData.append('target_column', targetInput.value);
                    const response = await fetch('/preprocess', { method: 'POST', body: formData });
                    const result = await response.json();
                    if (!response.ok) throw new Error(result.error || "Server error");
                    if (!result.process_id) throw new Error("Preprocessing did not return a process_id.");
                    
                    submitBtn.textContent = "Selecting Model...";
                    
                    // Step 2: Model Selection
                    const processedFile = new File([result.processed_data], "processed_data.csv", { type: "text/csv" });
                    
                    const selectorFormData = new FormData();
                    selectorFormData.append('file', processedFile);
                    selectorFormData.append('target_column', targetInput.value);
                    selectorFormData.append('model_name', modelNameInput.value);
                    selectorFormData.append('process_id', result.process_id);
                    
                    const selectorResponse = await fetch('http://localhost:5002/select', { method: 'POST', body: selectorFormData });
                    const selectorResultData = await selectorResponse.json();
                    if (!selectorResponse.ok) throw new Error(selectorResultData.error);
                    
                    // Display the final raw JSON response
                    responsePre.textContent = JSON.stringify(selectorResultData, null, 2);
                    responseContainer.style.display = 'block';

                } catch (err) {
                    responsePre.textContent = JSON.stringify({ error: err.message }, null, 2);
                    responseContainer.style.display = 'block';
                } finally {
                    submitBtn.disabled = false;
                    submitBtn.textContent = "Process, Select Model, and Save";
                }
            });
        </script>
    </body>
    </html>
    """
    return render_template_string(html)

if __name__ == "__main__":
    app.run(debug=True, port=5001)