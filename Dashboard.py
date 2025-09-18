import os
import json
import requests
from flask import Flask, jsonify, render_template_string, send_from_directory
from flask_cors import CORS

# --- CONFIGURATION ---
SERVICES = {
    "Preprocessor UI": "http://localhost:5001",
    "Model Selector": "http://localhost:5002",
    "Prediction Manager UI": "http://localhost:5003",
    "Orchestrator (Java)": "http://localhost:8080"
}

app = Flask(__name__)
CORS(app)

# --- STATIC FILE ROUTE ---
@app.route('/static/<path:filename>')
def serve_static(filename):
    try:
        return send_from_directory('static', filename)
    except Exception as e:
        return f"Error serving static file: {str(e)}", 404

# --- BACK-END API ENDPOINTS ---

@app.route("/status")
def get_services_status():
    """
    Checks the status of each microservice and returns its health and URL.
    """
    status_report = {}
    for name, base_url in SERVICES.items():
        status = "Failed (Not Running)"
        health_url = f"{base_url}/health" if "Orchestrator" in name else base_url
        
        try:
            response = requests.get(health_url, timeout=1.5)
            if response.status_code == 200:
                status = "Healthy"
            else:
                status = f"Unhealthy (Code: {response.status_code})"
        except requests.exceptions.ConnectionError:
            status = "Failed (Not Running)"
        except requests.exceptions.Timeout:
            status = "Failed (Timeout)"
        
        status_report[name] = {
            "status": status,
            "url": base_url
        }
    
    return jsonify(status_report)

# --- FRONT-END UI ---

@app.route("/")
def index():
    """Renders the main dashboard UI."""
    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>📊 AI Pipeline Portal</title>
        <style>
            body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; background-color: #1a252f; color: #ffffff; }
            .header { background-color: #2ecc71; padding: 20px 40px; box-shadow: 0 2px 4px rgba(0,0,0,0.3); display: flex; align-items: center; justify-content: space-between; }
            .logo { height: 50px; margin-right: 10px; }
            .header-title { text-align: center; flex-grow: 1; }
            .header h1 { margin: 0; color: #ffffff; }
            .container { max-width: 1200px; margin: 20px auto; padding: 20px; }
            .card { background-color: #ffffff; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); padding: 20px; color: #1a252f; }
            h2 { border-bottom: 2px solid #2ecc71; padding-bottom: 10px; margin-top: 0; color: #2ecc71; }
            .status-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 20px; }
            .status-item { padding: 20px; border-radius: 8px; text-align: center; font-weight: bold; text-decoration: none; color: inherit; display: block; transition: transform 0.2s, box-shadow 0.2s; }
            .status-item:hover { transform: translateY(-5px); box-shadow: 0 8px 15px rgba(0,0,0,0.2); }
            .status-healthy { background-color: #d4edda; color: #155724; border: 1px solid #c3e6cb; cursor: pointer; }
            .status-failed { background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; cursor: not-allowed; }
            .service-name { font-size: 1.2em; }
            .service-status { font-size: 0.9em; font-weight: normal; margin-top: 8px; }
        </style>
    </head>
    <body>
        <div class="header">
            <img src="/static/sparklogo.jpg" alt="SparkTan Logo" class="logo" onerror="this.src='https://via.placeholder.com/50?text=No+Logo';">
            <div class="header-title"><h1>📊 AI Pipeline Portal</h1></div>
        </div>
        <div class="container">
            <div class="card">
                <h2>Microservice Portal</h2>
                <p>Click on a healthy service to open its UI. Status refreshes every 5 seconds.</p>
                <div id="service-status-grid" class="status-grid"></div>
            </div>
        </div>

        <script>
            async function fetchServiceStatus() {
                const grid = document.getElementById('service-status-grid');
                try {
                    const response = await fetch('/status');
                    const services = await response.json();
                    grid.innerHTML = '';
                    
                    for (const serviceName in services) {
                        const service = services[serviceName];
                        const isHealthy = service.status === 'Healthy';
                        
                        const link = document.createElement('a');
                        link.href = isHealthy ? service.url : '#';
                        link.target = '_blank';
                        link.classList.add('status-item');
                        link.classList.add(isHealthy ? 'status-healthy' : 'status-failed');
                        
                        const nameDiv = document.createElement('div');
                        nameDiv.className = 'service-name';
                        nameDiv.textContent = serviceName;
                        
                        const statusDiv = document.createElement('div');
                        statusDiv.className = 'service-status';
                        statusDiv.textContent = service.status;
                        
                        link.appendChild(nameDiv);
                        link.appendChild(statusDiv);
                        grid.appendChild(link);
                    }
                } catch (error) {
                    grid.innerHTML = '<div class="status-item status-failed"><div class="service-name">Dashboard Error</div><div class="service-status">Could not fetch service statuses.</div></div>';
                }
            }
            
            document.addEventListener('DOMContentLoaded', () => {
                fetchServiceStatus();
                setInterval(fetchServiceStatus, 5000);
            });
        </script>
    </body>
    </html>
    """)

# --- MAIN EXECUTION BLOCK ---
if __name__ == '__main__':
    app.run(debug=True, port=5000)