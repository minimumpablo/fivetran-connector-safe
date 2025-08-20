#!/usr/bin/env python3
"""
Simple Fivetran Connector Deployment Interface

Single-file replacement for React+Flask complexity.
Serves HTML form and handles deployment directly.
"""

import os
import subprocess
import json
import tempfile
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs
import webbrowser
import threading

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()  # This loads .env into os.environ
    print("✅ Environment variables loaded from .env file")
except ImportError:
    print("⚠️  python-dotenv not installed. Using system environment variables only.")
    print("💡 Install with: pip install python-dotenv")

# HTML template embedded in Python
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🚀 Fivetran Connector Deployment</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, sans-serif;
            max-width: 800px;
            margin: 40px auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .container {{
            background: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .header {{
            text-align: center;
            margin-bottom: 30px;
        }}
        .form-group {{
            margin-bottom: 20px;
        }}
        .form-group label {{
            display: block;
            margin-bottom: 5px;
            font-weight: 500;
        }}
        .form-group input, .form-group select {{
            width: 100%;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 4px;
            box-sizing: border-box;
        }}
        .form-group small {{
            display: block;
            margin-top: 5px;
            color: #666;
            font-size: 12px;
        }}
        .btn {{
            background: #007bff;
            color: white;
            padding: 12px 24px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: 16px;
            margin-right: 10px;
        }}
        .btn:hover {{
            background: #0056b3;
        }}
        .btn-secondary {{
            background: #6c757d;
        }}
        .btn-secondary:hover {{
            background: #545b62;
        }}
        .status {{
            margin-top: 20px;
            padding: 15px;
            border-radius: 4px;
            border-left: 4px solid #ddd;
        }}
        .status.success {{
            background: #d4edda;
            border-left-color: #28a745;
            color: #155724;
        }}
        .status.error {{
            background: #f8d7da;
            border-left-color: #dc3545;
            color: #721c24;
        }}
        .health-check {{
            font-size: 14px;
            color: #666;
            margin-top: 10px;
        }}
        .health-check .check {{
            display: inline-block;
            margin-right: 15px;
        }}
        pre {{
            background: #f8f9fa;
            padding: 10px;
            border-radius: 4px;
            overflow-x: auto;
            white-space: pre-wrap;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 Fivetran Connector Deployment</h1>
            <p>Deploy Outreach connectors to Fivetran with one click</p>
            
            <div style="margin: 20px 0; padding: 15px; background: #e7f3ff; border-left: 4px solid #007bff; border-radius: 4px; font-size: 14px; text-align: left;">
                <h3 style="margin: 0 0 10px 0; font-size: 16px; color: #0056b3;">🔧 Development Team - Technical Overview</h3>
                <p style="margin: 0 0 8px 0;"><strong>What this does:</strong> Programmatic deployment interface for Fivetran SDK connectors using REST API instead of manual CLI commands.</p>
                <p style="margin: 0 0 8px 0;"><strong>OAuth Flow:</strong> Refresh-token-only pattern following official Fivetran SDK examples - connector auto-generates access tokens.</p>
                <p style="margin: 0;"><strong>Deployment:</strong> Creates temporary config.json → calls <code>fivetran deploy</code> with your API key → returns deployment logs.</p>
            </div>
            
            <div class="health-check">
                <div class="check">API Key: {api_key_status}</div>
                <div class="check">Fivetran CLI: {cli_status} <small style="color: #888;">(CLI not required for web deployment)</small></div>
                <div class="check">.env file: {env_file_status}</div>
            </div>
        </div>
        
        {status_html}
        
        <form method="POST" action="/">
            <div class="form-group">
                <label for="connection_name">Connection Name *</label>
                <input type="text" id="connection_name" name="connection_name" 
                       value="testing_sdk_8001" placeholder="e.g., outreach_acme" required>
                <small style="color: #666; font-size: 12px;">
                    Must start with _ or a-z, then use only _, a-z, or 0-9. No hyphens or uppercase.
                </small>
            </div>
            
            <div class="form-group">
                <label for="destination">Destination *</label>
                <input type="text" id="destination" name="destination" 
                       value="master_db" placeholder="e.g., my_warehouse" required>
                <small style="color: #666; font-size: 12px;">
                    Use the destination name from your Fivetran account (not the ID)
                </small>
            </div>
            
            <div class="form-group">
                <label for="sync_info">Data Sync</label>
                <div style="padding: 10px; background: #f8f9fa; border-radius: 4px; border: 1px solid #ddd;">
                    <strong>Fixed Sync Configuration:</strong> Always syncs all 14 Outreach tables with complete data
                    <br><small style="color: #666;">Tables: account, call, call_disposition, phone_number, prospect, sequence, sequence_state, sequence_step, sequence_template, task, task_priority, team, template, users</small>
                </div>
            </div>
            
            <div class="form-group">
                <label for="refresh_token">Refresh Token *</label>
                <input type="password" id="refresh_token" name="refresh_token" 
                       placeholder="Enter Outreach refresh token" required>
                <small style="color: #666; font-size: 12px;">
                    💡 Obtained from Outreach OAuth flow - connector will generate access tokens automatically
                </small>
            </div>
            
            <button type="submit" name="action" value="test" class="btn btn-secondary">
                🔍 Test (Dry Run)
            </button>
            
            <button type="submit" name="action" value="deploy" class="btn">
                🚀 Deploy Connector
            </button>
            
            <div style="margin-top: 15px; padding: 15px; background: #f8f9fa; border-radius: 4px; font-size: 14px; color: #666;">
                <p style="margin: 0 0 8px 0;"><strong>🔍 Test (Dry Run):</strong> Validates your configuration and shows what would be deployed without actually creating the connector.</p>
                <p style="margin: 0;"><strong>🚀 Deploy Connector:</strong> Creates or updates the Fivetran connector with your configuration and starts data syncing.</p>
            </div>
        </form>
        
        <div style="margin-top: 40px; text-align: center; color: #666; font-size: 14px;">
            <p>💡 Configure your .env file with FIVETRAN_API_KEY and OUTREACH_* variables</p>
            <p>📄 Copy .env.example to .env and add your credentials</p>
        </div>
    </div>
    
    <script>
        // Add client-side validation for connection name
        document.getElementById('connection_name').addEventListener('input', function(e) {{
            const value = e.target.value;
            const valid = /^[a-z_][a-z0-9_]*$/.test(value);
            
            if (value && !valid) {{
                e.target.style.borderColor = '#dc3545';
                e.target.style.backgroundColor = '#f8d7da';
            }} else {{
                e.target.style.borderColor = '#ddd';
                e.target.style.backgroundColor = 'white';
            }}
        }});
    </script>
</body>
</html>
"""

class DeploymentHandler(BaseHTTPRequestHandler):
    """Simple HTTP handler for deployment interface."""
    
    def do_GET(self):
        """Serve the HTML form."""
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        
        # Check system status
        api_key_status = "✅ Set" if os.getenv('FIVETRAN_API_KEY') else "❌ Missing"
        cli_status = "✅ Available" if self.check_fivetran_cli() else "⚠️ Optional"
        env_file_status = "✅ Found" if os.path.exists('.env') else "❌ Missing"
        
        html = HTML_TEMPLATE.format(
            api_key_status=api_key_status,
            cli_status=cli_status,
            env_file_status=env_file_status,
            status_html=""
        )
        
        self.wfile.write(html.encode('utf-8'))
    
    def do_POST(self):
        """Handle form submission and deployment."""
        print("📨 Received POST request")
        try:
            # Parse form data
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length).decode('utf-8')
            form_data = parse_qs(post_data)
            print(f"📋 Form data received: {list(form_data.keys())}")
            
            connection_name = form_data.get('connection_name', [''])[0]
            destination = form_data.get('destination', [''])[0]
            action = form_data.get('action', ['deploy'])[0]
            
            print(f"🔗 Connection: '{connection_name}', Destination: '{destination}', Action: '{action}'")
            
            if not connection_name or not destination:
                print("❌ Missing required fields")
                self.send_error_response("Connection name and destination are required")
                return
            
            # Create configuration with fixed table sync
            print(f"⚙️ Creating configuration for fixed 14-table sync")
            config = self.create_config(form_data)
            
            # Validate configuration
            is_valid, validation_message = self.validate_config(config)
            if not is_valid:
                self.send_error_response(f"Configuration validation failed: {validation_message}")
                return
            
            # Execute deployment
            if action == 'test':
                success, output, error = self.run_deployment(connection_name, destination, config, dry_run=True)
                status_msg = "Dry run completed successfully" if success else "Dry run failed"
            else:
                success, output, error = self.run_deployment(connection_name, destination, config, dry_run=False)
                status_msg = "Deployment completed successfully" if success else "Deployment failed"
            
            print(f"📤 Sending response: success={success}, message='{status_msg}'")
            self.send_html_response(success, status_msg, output, error)
            
        except Exception as e:
            print(f"💥 Exception in POST handler: {e}")
            self.send_error_response(f"Error processing request: {str(e)}")
    
    def create_config(self, form_data):
        """Create configuration from environment variables and form data."""
        from datetime import datetime, timedelta
        
        # Calculate last month's start date for testing
        last_month = datetime.now() - timedelta(days=30)
        start_date = last_month.strftime('%Y-%m-%d')
        
        # Base configuration from environment (static credentials)
        config = {
            "client_id": os.getenv("OUTREACH_CLIENT_ID", ""),
            "client_secret": os.getenv("OUTREACH_CLIENT_SECRET", ""),
            "outreach_api_base_url": "https://api.outreach.io/api/v2",
            "page_size": "100",
            "rate_limit_requests_per_minute": "60",
            "sync_start_date": start_date
        }
        
        # Add refresh token from form (required)
        refresh_token = form_data.get('refresh_token', [''])[0].strip()
        
        if refresh_token:
            config["refresh_token"] = refresh_token
        
        # Fixed sync configuration - always sync all 14 tables
        config.update({
            "sync_all_tables": "true"  # Single flag - connector will sync all 14 tables
        })
        
        return config
    
    def validate_config(self, config):
        """Validate configuration following Fivetran OAuth2 pattern."""
        required_fields = ["client_id", "client_secret", "refresh_token"]
        
        for field in required_fields:
            if not config.get(field):
                return False, f"Missing required field: {field}"
        
        # Validate refresh token format (basic check)
        refresh_token = config.get("refresh_token", "")
        if len(refresh_token) < 10:  # Basic length check
            return False, "Refresh token appears to be invalid (too short)"
        
        return True, "Configuration valid"
    
    def run_deployment(self, connection_name, destination, config, dry_run=False):
        """Execute the Fivetran deployment."""
        print(f"🚀 Starting deployment: connection='{connection_name}', destination='{destination}', dry_run={dry_run}")
        
        # Create temporary config file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config, f, indent=2)
            config_file = f.name
            print(f"📄 Created temporary config file: {config_file}")
        
        try:
            # Set environment first
            env = os.environ.copy()
            if not env.get('FIVETRAN_API_KEY'):
                print("❌ FIVETRAN_API_KEY not found in environment")
                return False, "", "FIVETRAN_API_KEY environment variable not set"
            
            # Build command - use venv fivetran binary directly
            fivetran_executable = "venv/bin/fivetran"  # Use the venv fivetran directly
            cmd = [
                fivetran_executable, "deploy",
                "--connection", connection_name,
                "--destination", destination,
                "--configuration", config_file,
                "--api-key", env.get('FIVETRAN_API_KEY'),
                "--force"
            ]
            
            if dry_run:
                config_preview = {k: v for k, v in config.items() if k not in ['client_secret', 'refresh_token']}
                config_preview.update({
                    'client_secret': '***' if config.get('client_secret') else '',
                    'refresh_token': '***' if config.get('refresh_token') else ''
                })
                
                output = f"""Dry run successful

Command: {' '.join(cmd)}

Configuration preview:
{json.dumps(config_preview, indent=2)}

📅 Sync Period: Last 30 days (from {config.get('sync_start_date')})
📊 Tables: All 14 Outreach tables (account, call, call_disposition, phone_number, prospect, sequence, sequence_state, sequence_step, sequence_template, task, task_priority, team, template, users)
🔑 Refresh token provided: {bool(config.get('refresh_token'))}
⚡ Access tokens will be generated automatically from refresh token
"""
                return True, output, ""
            
            print(f"🔑 API key found: {env.get('FIVETRAN_API_KEY')[:10]}...")
            print(f"🏃 Executing command: {' '.join(cmd)}")
            print("⏳ This may take a few minutes...")
            
            # Execute command
            try:
                result = subprocess.run(
                    cmd, 
                    env=env,
                    stdin=subprocess.DEVNULL,  # Prevent interactive prompts
                    capture_output=True,
                    text=True,
                    timeout=120  # 2 minute timeout for faster feedback
                )
                print(f"✅ Command completed with return code: {result.returncode}")
            except subprocess.TimeoutExpired:
                print("⏰ Command timed out after 2 minutes")
                return False, "", "Deployment timed out after 2 minutes. Check your API key and network connection."
            except Exception as e:
                print(f"💥 Command failed with exception: {e}")
                return False, "", f"Deployment failed with exception: {e}"
            
            success = result.returncode == 0
            return success, result.stdout, result.stderr
            
        finally:
            # Cleanup temp file
            os.unlink(config_file)
    
    def check_fivetran_cli(self):
        """Check if Fivetran CLI is available."""
        try:
            # Check for fivetran binary in venv first
            subprocess.run(['venv/bin/fivetran', '--help'], capture_output=True, timeout=5)
            return True
        except:
            try:
                # Fallback to system fivetran
                subprocess.run(['fivetran', '--help'], capture_output=True, timeout=5)
                return True
            except:
                return False
    
    def send_html_response(self, success, message, output, error):
        """Send HTML response with deployment results."""
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        
        # Format status HTML
        status_class = "success" if success else "error"
        status_icon = "✅" if success else "❌"
        
        # Build status HTML parts
        output_html = f'<pre><strong>Output:</strong>\n{output}</pre>' if output else ''
        error_html = f'<pre><strong>Error:</strong>\n{error}</pre>' if error else ''
        
        status_html = f"""
        <div class="status {status_class}">
            <h3>{status_icon} {message}</h3>
            {output_html}
            {error_html}
        </div>
        """
        
        # Check system status again
        api_key_status = "✅ Set" if os.getenv('FIVETRAN_API_KEY') else "❌ Missing"
        cli_status = "✅ Available" if self.check_fivetran_cli() else "⚠️ Optional"
        env_file_status = "✅ Found" if os.path.exists('.env') else "❌ Missing"
        
        html = HTML_TEMPLATE.format(
            api_key_status=api_key_status,
            cli_status=cli_status,
            env_file_status=env_file_status,
            status_html=status_html
        )
        
        self.wfile.write(html.encode('utf-8'))
    
    def send_error_response(self, error_message):
        """Send error response."""
        self.send_html_response(False, "Error", "", error_message)
    
    def log_message(self, format, *args):
        """Override to reduce log noise."""
        pass

def main():
    """Start the simple deployment server."""
    port = 8000
    
    print("🚀 Starting Simple Fivetran Deployment Server")
    print("=" * 50)
    print(f"📡 Server: http://localhost:{port}")
    print("🔗 Opening in browser...")
    print("📝 Press Ctrl+C to stop")
    print()
    
    # Check environment
    if not os.getenv('FIVETRAN_API_KEY'):
        print("⚠️  Warning: FIVETRAN_API_KEY not set")
        print("💡 For actual deployment, set your API key:")
        print("   export FIVETRAN_API_KEY='your_api_key'")
        print()
    
    # Start server
    server = HTTPServer(('localhost', port), DeploymentHandler)
    
    # Open browser in a separate thread
    def open_browser():
        import time
        time.sleep(1)  # Wait for server to start
        webbrowser.open(f'http://localhost:{port}')
    
    browser_thread = threading.Thread(target=open_browser)
    browser_thread.daemon = True
    browser_thread.start()
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n🛑 Server stopped")
        server.shutdown()

if __name__ == "__main__":
    main()