import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import f1_score, roc_auc_score, r2_score, mean_squared_error
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
import lightgbm as lgb
import warnings
from flask import Flask, request, jsonify
from flask_cors import CORS
import json
import os
from database_connector import db  # Import database connector

warnings.filterwarnings('ignore')

# --- Your evaluation logic (No Changes) ---
def detect_problem_type(df, target):
    if target not in df.columns:
        raise ValueError('Target column not found in dataframe.')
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
    problem_type = detect_problem_type(df, target_column)
    X = df.drop(columns=[target_column])
    y = df[target_column]
    if problem_type == 'classification' and y.dtype == 'object':
        y_labels, y_codes = pd.factorize(y)
        y = y_labels
    numeric_features = X.select_dtypes(include=np.number).columns.tolist()
    categorical_features = X.select_dtypes(include=['object', 'category', 'bool']).columns.tolist()
    numeric_transformer = Pipeline(steps=[('scaler', StandardScaler())])
    categorical_transformer = Pipeline(steps=[('onehot', OneHotEncoder(handle_unknown='ignore', sparse=False))])
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', numeric_transformer, numeric_features),
            ('cat', categorical_transformer, categorical_features)
        ], remainder='passthrough'
    )
    stratify_opt = None
    try:
        if problem_type == 'classification' and len(np.unique(y)) > 1:
            stratify_opt = y
    except Exception:
        pass 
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
                    unique_classes = len(np.unique(y_train))
                    if unique_classes == 2:
                        auc = roc_auc_score(y_test, pipeline.predict_proba(X_test)[:, 1])
                    elif unique_classes > 2:
                         auc = roc_auc_score(y_test, pipeline.predict_proba(X_test), multi_class='ovr')
                except Exception:
                     pass
                results.append({'model': name, 'f1_score': f1, 'roc_auc': auc})
            else:
                r2 = r2_score(y_test, y_pred)
                mse = mean_squared_error(y_test, y_pred)
                results.append({'model': name, 'r2_score': r2, 'mean_squared_error': mse})
        except Exception as e:
            results.append({'model': name, 'error': str(e)})
    if problem_type == 'classification':
        results.sort(key=lambda x: x.get('f1_score', 0), reverse=True)
    else:
        results.sort(key=lambda x: x.get('r2_score', -np.inf), reverse=True)
    best_model = results[0] if results and 'error' not in results[0] else None
    return results, best_model, problem_type

def store_model_selection_output(process_id, selected_model, analysis_results, parameters):
    """Store model selection output in database"""
    try:
        cursor = db.get_cursor()
        
        # Convert output to bytes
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
        
        # Log completion
        db.update_processing_status(process_id, 'model_selection', 'completed')
        
        print(f"✅ Model selection output stored with model_id: {model_id}")
        return model_id
        
    except Exception as e:
        print(f"❌ Error storing model selection output: {e}")
        db.update_processing_status(process_id, 'model_selection', 'failed', str(e))
        return None

# --- Flask App Initialization ---
app = Flask(__name__)
CORS(app)

# Model registry function
REGISTRY_FILE = 'model_registry.json'

def save_packet(model_name, packet):
    """Loads the registry, adds/updates the packet, and saves it."""
    registry = {}
    if os.path.exists(REGISTRY_FILE):
        try:
            with open(REGISTRY_FILE, 'r') as f:
                registry = json.load(f)
        except json.JSONDecodeError:
            registry = {}
    registry[model_name] = packet
    with open(REGISTRY_FILE, 'w') as f:
        json.dump(registry, f, indent=4)

@app.route('/select', methods=['POST'])
def select_model_endpoint():
    if 'file' not in request.files:
        return jsonify({"error": "File missing"}), 400
    if 'target_column' not in request.form:
        return jsonify({"error": "target_column missing"}), 400
    if 'model_name' not in request.form:
        return jsonify({"error": "model_name missing"}), 400

    file = request.files['file']
    target_column = request.form.get('target_column')
    model_name = request.form.get('model_name')
    process_id = request.form.get('process_id')  # Get process_id from preprocessor

    if not file.filename or not target_column or not model_name:
        return jsonify({"error": "File, target column, or model name is blank."}), 400
    if not file.filename.endswith('.csv'):
        return jsonify({"error": "Please upload a preprocessed CSV file."}), 400

    try:
        # Log model selection start
        if process_id:
            db.update_processing_status(process_id, 'model_selection', 'processing')
        
        df = pd.read_csv(file)
        analysis_results, best_model_info, problem_type = evaluate_models(df, target_column)
        
        # Create Decision Packet
        decision_packet = {
            "problem_type": problem_type,
            "target_column": target_column,
            "best_model_name": best_model_info.get('model') if best_model_info else "N/A"
        }
        
        # Save to model registry
        save_packet(model_name, decision_packet)
        
        # Store in database
        if process_id:
            model_id = store_model_selection_output(
                process_id, 
                best_model_info.get('model') if best_model_info else "N/A",
                analysis_results,
                {"target_column": target_column, "problem_type": problem_type}
            )
        
        return jsonify({
            "message": f"Packet successfully saved as '{model_name}'!",
            "analysis_results": analysis_results,
            "decision_packet": decision_packet,
            "model_id": model_id if process_id else None
        })
    except Exception as e:
        print("Error in /select:", e)
        if process_id:
            db.update_processing_status(process_id, 'model_selection', 'failed', str(e))
        return jsonify({"error": str(e)}), 500

@app.route('/')
def index():
    return "<h1>Model Selector Service</h1><p>This service is active. Use the Preprocessing UI on port 5001.</p>"

if __name__ == '__main__':
    app.run(debug=True, port=5002)