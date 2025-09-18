# --- Standard Library Imports ---
import os
import sys
import json
import warnings

# --- Third-party Imports ---
import pandas as pd
import numpy as np
from flask import Flask, request, jsonify
from flask_cors import CORS
import lightgbm as lgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import f1_score, roc_auc_score, r2_score, mean_squared_error
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

# --- Local Application Imports ---
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from Management.database_connector import db

# --- Configuration ---
warnings.filterwarnings('ignore')
app = Flask(__name__)
CORS(app)
REGISTRY_FILE = 'model_registry.json'

# --- Model Evaluation Logic (No Changes) ---
def detect_problem_type(df, target):
    if target not in df.columns:
        raise ValueError('Target column not found in dataframe.')
    # ... (rest of the function is unchanged)
    target_series = df[target]
    if target_series.dtype == 'object' or target_series.nunique() < 30:
        return 'classification'
    elif pd.api.types.is_numeric_dtype(target_series):
        return 'regression'
    else:
        raise TypeError("Could not determine problem type for the target column.")

def get_candidate_models(problem_type):
    if problem_type == 'classification':
        return [
            ('LogisticRegression', LogisticRegression(max_iter=1000, random_state=42)),
            ('RandomForestClassifier', RandomForestClassifier(n_estimators=100, random_state=42)),
            ('LightGBMClassifier', lgb.LGBMClassifier(random_state=42))
        ]
    elif problem_type == 'regression':
        return [
            ('LinearRegression', LinearRegression()),
            ('RandomForestRegressor', RandomForestRegressor(n_estimators=100, random_state=42)),
            ('LightGBMRegressor', lgb.LGBMRegressor(random_state=42))
        ]
    return []

def evaluate_models(df, target_column):
    # ... (this entire function is unchanged)
    problem_type = detect_problem_type(df, target_column)
    X = df.drop(columns=[target_column])
    y = df[target_column]
    if problem_type == 'classification' and y.dtype == 'object':
        y = pd.factorize(y)[0]
    numeric_features = X.select_dtypes(include=np.number).columns.tolist()
    categorical_features = X.select_dtypes(include=['object', 'category', 'bool']).columns.tolist()
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', Pipeline(steps=[('scaler', StandardScaler())]), numeric_features),
            ('cat', Pipeline(steps=[('onehot', OneHotEncoder(handle_unknown='ignore', sparse=False))]), categorical_features)
        ], remainder='passthrough'
    )
    stratify_opt = y if problem_type == 'classification' and len(np.unique(y)) > 1 else None
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=stratify_opt
    )
    models = get_candidate_models(problem_type)
    results = []
    for name, model in models:
        try:
            pipeline = Pipeline(steps=[('preprocessor', preprocessor), ('model', model)])
            pipeline.fit(X_train, y_train)
            y_pred = pipeline.predict(X_test)
            if problem_type == 'classification':
                f1 = f1_score(y_test, y_pred, average='weighted')
                auc = 'N/A'
                try:
                    if len(np.unique(y_train)) > 1:
                        probas = pipeline.predict_proba(X_test)
                        if probas.shape[1] == 2:
                            auc = roc_auc_score(y_test, probas[:, 1])
                        else:
                            auc = roc_auc_score(y_test, probas, multi_class='ovr')
                except Exception: pass
                results.append({'model': name, 'f1_score': f1, 'roc_auc': auc})
            else:
                r2 = r2_score(y_test, y_pred)
                mse = mean_squared_error(y_test, y_pred)
                results.append({'model': name, 'r2_score': r2, 'mean_squared_error': mse})
        except Exception as e:
            results.append({'model': name, 'error': str(e)})
    
    sort_key = 'f1_score' if problem_type == 'classification' else 'r2_score'
    results.sort(key=lambda x: x.get(sort_key, -np.inf), reverse=True)
    best_model = results[0] if results and 'error' not in results[0] else None
    return results, best_model, problem_type


# --- Database & Registry Functions ---
def store_model_selection_output(process_id, selected_model, analysis_results, parameters):
    # ... (this function is unchanged)
    try:
        cursor = db.get_cursor()
        output_bytes = json.dumps(analysis_results).encode('utf-8')
        
        cursor.execute(
            """INSERT INTO model_selector_output 
            (process_id, selected_model, output_file, model_parameters, accuracy_metrics) 
            VALUES (%s, %s, %s, %s, %s) RETURNING model_id""",
            (process_id, selected_model, output_bytes, 
             json.dumps(parameters), json.dumps({"analysis": analysis_results}))
        )
        
        model_id = cursor.fetchone()[0]
        db.connection.commit()
        db.update_processing_status(process_id, 'model_selection', 'completed')
        
        print(f"✅ Model selection output stored with model_id: {model_id}")
        return model_id
    except Exception as e:
        print(f"❌ Error storing model selection output: {e}")
        db.update_processing_status(process_id, 'model_selection', 'failed', str(e))
        return None

def load_registry():
    """Helper function to load the model registry from the JSON file."""
    if not os.path.exists(REGISTRY_FILE):
        return {}
    try:
        with open(REGISTRY_FILE, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {}

def save_to_registry(model_name, packet, model_id):
    """Loads the registry, adds/updates the entry with packet and model_id, and saves it."""
    registry = load_registry()
    registry[model_name] = {
        "decision_packet": packet,
        "model_id": model_id
    }
    with open(REGISTRY_FILE, 'w') as f:
        json.dump(registry, f, indent=4)


# --- Flask Routes ---
@app.route('/select', methods=['POST'])
def select_model_endpoint():
    target_column = request.form.get('target_column')
    model_name = request.form.get('model_name')
    process_id = request.form.get('process_id')

    # --- SCENARIO 1: Prediction Run (just retrieve existing model info) ---
    if target_column == 'placeholder':
        try:
            registry = load_registry()
            if model_name not in registry:
                return jsonify({"error": f"Model '{model_name}' not found in registry"}), 404
            
            # Retrieve the saved packet and model_id
            model_info = registry[model_name]
            decision_packet = model_info.get("decision_packet")
            model_id = model_info.get("model_id")

            if not decision_packet or not model_id:
                return jsonify({"error": f"Incomplete data for model '{model_name}' in registry."}), 500

            return jsonify({
                "message": f"Packet for '{model_name}' retrieved successfully!",
                "decision_packet": decision_packet,
                "model_id": model_id,
                "analysis_results": [] # Analysis not run in this mode
            })
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    # --- SCENARIO 2: Training Run (evaluate and save a new model) ---
    if 'file' not in request.files:
        return jsonify({"error": "File is required for a training run"}), 400
    file = request.files['file']

    try:
        if process_id:
            db.update_processing_status(process_id, 'model_selection', 'processing')
        
        df = pd.read_csv(file)
        analysis_results, best_model_info, problem_type = evaluate_models(df, target_column)
        best_model_name = best_model_info.get('model') if best_model_info else "N/A"
        
        decision_packet = {
            "problem_type": problem_type,
            "target_column": target_column,
            "best_model_name": best_model_name
        }
        
        model_id = None
        if process_id:
            model_id = store_model_selection_output(
                process_id, 
                best_model_name,
                analysis_results,
                {"target_column": target_column, "problem_type": problem_type}
            )
            # Save the new model_id to the registry along with the packet
            if model_id:
                save_to_registry(model_name, decision_packet, model_id)
        
        return jsonify({
            "message": f"Packet successfully created and saved as '{model_name}'!",
            "analysis_results": analysis_results,
            "decision_packet": decision_packet,
            "model_id": model_id
        })
    except Exception as e:
        if process_id:
            db.update_processing_status(process_id, 'model_selection', 'failed', str(e))
        return jsonify({"error": str(e)}), 500

# Other endpoints (health, index, etc.) are unchanged
@app.route('/health')
def health_check():
    return jsonify({"status": "healthy", "service": "model_selector"})

@app.route('/')
def index():
    return "<h1>Model Selector Service</h1><p>This service is active.</p>"

if __name__ == '__main__':
    app.run(debug=True, port=5002, host='0.0.0.0')