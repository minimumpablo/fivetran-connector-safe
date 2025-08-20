# Fivetran Connector Deployment Guide

This guide explains how to programmatically deploy the Outreach connector to Fivetran using the web interface.

## 🚀 Quick Start (Web Interface - Recommended)

### 1. Setup Environment
```bash
# Create virtual environment (Required for Python 3.9-3.12)
python3 -m venv venv
source venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment file
cp .env.example .env
# Edit .env with your credentials
```

### 2. Configure .env File
```bash
FIVETRAN_API_KEY="your_base64_encoded_api_key"
OUTREACH_CLIENT_ID="your_outreach_client_id" 
OUTREACH_CLIENT_SECRET="your_outreach_client_secret"
```

### 3. Start Web Interface
```bash
# Use venv Python to avoid shell alias issues
venv/bin/python simple_deploy.py
# Opens http://localhost:8000 automatically
```

### 4. Deploy Through Web Interface
1. **Fill in the form** with connection details and refresh token
2. **Test first** using "🔍 Test (Dry Run)" button  
3. **Deploy** using "🚀 Deploy Connector" button
4. **Monitor progress** in the terminal console

## 📋 Configuration Requirements

### Environment Variables (.env file)
- `FIVETRAN_API_KEY`: Base64 encoded Fivetran API key (required)
- `OUTREACH_CLIENT_ID`: Outreach OAuth client ID (required)
- `OUTREACH_CLIENT_SECRET`: Outreach OAuth client secret (required)

### Connection-Specific Configuration (Web Form)
- **Connection Name**: Must follow naming rules: start with `_` or `a-z`, then only `_`, `a-z`, or `0-9`
- **Destination Name**: Use the destination **name** from Fivetran (not the ID)
- **Refresh Token**: Obtained from external Outreach OAuth flow
- **Sync Configuration**: Fixed 14-table sync (always syncs all Outreach data)

### Requirements.txt Restrictions
**Required by Fivetran:**
```
flask==3.1.2
flask_cors==4.0.0
urllib3==2.5.0
```

**Forbidden in Production:**
- `fivetran-connector-sdk` (provided by runtime)
- `python-dotenv` (provided by runtime)

### Generated Configuration Structure
The web interface automatically generates this configuration from your .env file and form inputs:

```json
{
  "client_id": "your_outreach_client_id",
  "client_secret": "your_outreach_client_secret", 
  "outreach_api_base_url": "https://api.outreach.io/api/v2",
  "page_size": "100",
  "rate_limit_requests_per_minute": "60",
  "sync_start_date": "2025-07-21",
  "refresh_token": "provided_via_form_input",
  
  // Fixed sync configuration - always syncs all 14 tables:
  "sync_all_tables": "true"
  // Tables: account, call, call_disposition, phone_number, prospect, 
  //         sequence, sequence_state, sequence_step, sequence_template,
  //         task, task_priority, team, template, users
}
```

**Key Points:**
- Static credentials come from `.env` file
- Refresh token provided via web form (connection-specific)
- Sync start date automatically set to last 30 days for testing
- No access token needed (generated automatically by connector)
- Configuration follows official Fivetran SDK OAuth2 pattern
- Always syncs all 14 Outreach tables (no configuration needed)

## 🎯 Deployment Methods

### 1. Web Interface (Recommended)
**Advantages:**
- Visual form validation
- Real-time connection name validation  
- Built-in dry run testing
- Console logging for debugging
- No CLI complexity

**Process:**
1. Start web server: `venv/bin/python simple_deploy.py`
2. Fill form at http://localhost:8000
3. Test configuration with dry run
4. Deploy and monitor console output

### 2. Command Line (Alternative)
```bash
# Basic deployment
python deploy.py --connection "testing_sdk_8001" --destination "master_db"

# Dry run (test without deploying)
python deploy.py --connection "test_conn" --destination "test_dest" --dry-run
```

### 3. Programmatic Deployment
```python
# Example: Automate multiple deployments
import subprocess
import json

# Configuration for testing
config = {
    "client_id": os.getenv("OUTREACH_CLIENT_ID"),
    "client_secret": os.getenv("OUTREACH_CLIENT_SECRET"),
    "refresh_token": "obtained_from_oauth_flow",
    "sync_start_date": "2025-07-21",  # Last 30 days for testing
    "sync_prospects": "true",
    "sync_accounts": "true"
}

# Deploy via CLI with explicit API key
cmd = [
    "venv/bin/fivetran", "deploy",
    "--connection", "testing_sdk_8001", 
    "--destination", "master_db",
    "--configuration", "config.json",
    "--api-key", os.getenv("FIVETRAN_API_KEY"),
    "--force"
]

result = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL)
```

## 🔧 Troubleshooting

### Common Issues & Solutions

**"Address already in use (port 8000)"**
```bash
# Kill process using port 8000
lsof -ti:8000 | xargs kill -9
```

**"Connection name is invalid"**
- Use only lowercase letters, underscores, and digits
- Must start with `_` or `a-z`
- ❌ Bad: `testing-sdk-8001` (hyphens not allowed)
- ✅ Good: `testing_sdk_8001`

**"We couldn't find the specified destination"**
- Use destination **name** (e.g., "master_db"), not ID (e.g., "keg_barrack")
- Check available destinations: `curl -H "Authorization: Basic $FIVETRAN_API_KEY" https://api.fivetran.com/v1/groups`

**"Include the following dependency libraries in requirements.txt"**
- Add required Flask dependencies: `flask==3.1.2`, `flask_cors==4.0.0`
- Remove forbidden packages: `fivetran-connector-sdk`, `python-dotenv`

**"Web interface loads forever / hangs"**
- Monitor terminal console for deployment progress
- Check for interactive CLI prompts blocking execution
- Ensure API key is passed explicitly with `--api-key` parameter
- Use `stdin=subprocess.DEVNULL` to prevent interactive prompts

**"python-dotenv not installed"**
- Use venv Python directly: `venv/bin/python simple_deploy.py`
- Avoid shell aliases that override venv Python

**Python Version Compatibility**
- Use Python 3.9-3.12 (3.13 has compatibility issues)
- Recreate virtual environment if needed:
```bash
rm -rf venv
python3.12 -m venv venv
```

### Debugging Commands

**Test API Key:**
```bash
curl -H "Authorization: Basic $FIVETRAN_API_KEY" https://api.fivetran.com/v1/groups
```

**Check Fivetran CLI:**
```bash
venv/bin/fivetran --help
```

**Monitor Deployment:**
```bash
# Watch terminal output during deployment for real-time progress
venv/bin/python simple_deploy.py
# Look for: 📨 🔗 ⚙️ 🚀 📄 🔑 🏃 ⏳ ✅ 📤
```

## 🔒 Security Best Practices

1. **Never commit credentials** to version control
2. **Use .env files** for static credentials (client ID/secret, API key)
3. **Use form input** for connection-specific tokens (refresh tokens)
4. **Rotate API keys** regularly
5. **Use separate destinations** for dev/staging/production
6. **Monitor deployment logs** for sensitive data exposure

## 📁 File Structure
```
├── simple_deploy.py           # Web deployment interface (recommended)
├── deploy.py                  # CLI deployment script (alternative)
├── connector.py               # Main connector implementation
├── requirements.txt           # Dependencies (with Flask requirements)
├── .env.example              # Environment template
├── .env                      # Your credentials (never commit)
└── DEPLOYMENT.md             # This documentation
```

## 🎯 Success Indicators

**Successful Deployment Shows:**
```
📨 Received POST request
🔗 Connection: 'testing_sdk_8001', Destination: 'master_db', Action: 'deploy'
⚙️ Creating configuration for fixed 14-table sync
🚀 Starting deployment: connection='testing_sdk_8001', destination='master_db', dry_run=False
📄 Created temporary config file: /var/folders/.../tmp123.json
🔑 API key found: dml4ZTRi...
🏃 Executing command: venv/bin/fivetran deploy --connection testing_sdk_8001 --destination master_db...
⏳ This may take a few minutes...
✅ Command completed with return code: 0
📤 Sending response: success=True, message='Deployment completed successfully'
```

**Failed Deployment Shows:**
- Return code: 1 (failure)
- Specific error messages in Fivetran logs
- Clear troubleshooting guidance in web interface