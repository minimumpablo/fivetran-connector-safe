# Outreach Connector

A streamlined connector that syncs data from Outreach to your data warehouse using the Fivetran SDK.

## ✨ Features

- OAuth 2.0 authentication with Outreach API
- Syncs all 14 Outreach tables with complete data (fixed configuration)
- **Excludes custom fields** (custom1-custom150) for cleaner data
- Incremental sync with cursor-based pagination
- **Simple web interface** for one-click deployment
- Built-in rate limiting and error handling

## 🚀 Quick Start

### 1. Install Dependencies
```bash
# Create virtual environment (Python 3.9-3.12 required)
python3 -m venv venv
source venv/bin/activate  # macOS/Linux

pip install -r requirements.txt
```

### 2. Configure Environment
```bash
# Copy example and edit with your credentials
cp .env.example .env
# Edit .env with your Fivetran API key and Outreach client credentials
```

**What goes in .env:**
```bash
FIVETRAN_API_KEY=your_base64_encoded_api_key
OUTREACH_CLIENT_ID=your_outreach_client_id
OUTREACH_CLIENT_SECRET=your_outreach_client_secret
```

**OAuth Tokens:**
- Only refresh token is required (provided via web form)
- Access tokens are generated automatically from refresh token
- Follows official Fivetran SDK OAuth2 pattern

### 3. Start Web Interface
```bash
# Use venv Python to avoid shell alias issues
venv/bin/python simple_deploy.py
# Opens http://localhost:8000 automatically
```

**That's it!** No exports needed - everything loads from `.env` automatically! 🎉

## 📊 Data Tables (Fixed 14 Tables)

This connector always syncs all 14 Outreach tables with complete data:

- **account**: Company/organization records
- **call**: Call activity records  
- **call_disposition**: Call outcome classifications
- **phone_number**: Phone number records
- **prospect**: Contact/lead records
- **sequence**: Sales cadence definitions
- **sequence_state**: Prospect sequence enrollment states
- **sequence_step**: Individual sequence step definitions
- **sequence_template**: Sequence email templates
- **task**: Task/activity records
- **task_priority**: Task priority classifications
- **team**: Sales team records
- **template**: Email template records
- **users**: User account records

No configuration needed - always syncs everything.

## 🚀 Alternative Deployment Methods

### Web Interface (Recommended)
```bash
venv/bin/python simple_deploy.py
```
Opens browser interface for easy deployment with real-time validation.

### Command Line
```bash
python deploy.py --connection "my-connection" --destination "my-warehouse"
```

### Direct CLI  
```bash
fivetran deploy --connection "my-connection" --destination "my-warehouse" --configuration deploy_config.json
```

## 🛠️ Development

### Simple Structure
```
├── simple_deploy.py          # Web deployment interface  
├── deploy.py                # CLI deployment tool
├── connector.py             # Main connector implementation
└── requirements.txt         # Dependencies
```

### Local Testing  
```bash
# Test connector logic
venv/bin/python connector.py

# Test web interface
venv/bin/python simple_deploy.py

# Test deployment (use actual destination name)
python deploy.py --connection "testing_sdk_8001" --destination "master_db" --dry-run
```

## 🔧 Troubleshooting

| Issue | Solution |
|-------|----------|
| Address already in use | `lsof -ti:8000 \| xargs kill -9` |
| Connection name invalid | Use only `_`, `a-z`, `0-9` (no hyphens) |
| Destination not found | Use destination name, not ID (e.g., "master_db") |
| Requirements validation | Add `flask==3.1.2`, `flask_cors==4.0.0` |
| Python-dotenv error | Use `venv/bin/python simple_deploy.py` |
| Python Version | Use Python 3.9-3.12 (3.13 has issues) |
| Web interface hangs | Monitor terminal console for progress |
| OAuth Issues | Check Outreach credentials in .env file |

**For detailed troubleshooting, see [DEPLOYMENT.md](DEPLOYMENT.md)**

## 📁 Archive

Complex React+Flask implementation moved to `archive/` folder for reference.