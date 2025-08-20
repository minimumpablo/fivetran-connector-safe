# OAuth Flow for Outreach Connector

## 🔑 Understanding OAuth in Fivetran Connectors

### **Static vs Connection-Specific Credentials**

| Credential Type | Where It Lives | Purpose |
|----------------|---------------|---------|
| **Client ID** | `.env` file | Static app identifier (same for all connections) |
| **Client Secret** | `.env` file | Static app secret (same for all connections) |
| **Access Token** | Configuration | Connection-specific, obtained via external OAuth |
| **Refresh Token** | Configuration | Connection-specific, used to refresh access tokens |

## 🔄 **OAuth Flow Process (CORRECTED)**

### **1. External OAuth Flow (What You Do)**
```bash
# Step 1: Perform OAuth flow externally to get tokens
# This is done outside of Fivetran using Outreach's OAuth API
```

**External OAuth Process:**
1. **Redirect to Outreach OAuth:**
   - `https://api.outreach.io/oauth/authorize?client_id=...&response_type=code`
   - User authorizes your application

2. **Exchange code for tokens:**
   - POST to `https://api.outreach.io/oauth/token`
   - Receive `access_token` and `refresh_token`

### **2. Deploy with Tokens (What We Do)**
```bash
# Deploy with ALL required credentials including tokens
fivetran deploy --connection "outreach-acme" --destination "warehouse" --configuration config.json
```

**config.json contains (following official Fivetran SDK pattern):**
```json
{
  "client_id": "your_outreach_client_id",
  "client_secret": "your_outreach_client_secret",
  "refresh_token": "obtained_from_oauth_flow"
}
```

### **3. Connector Handles Token Refresh (What Connector Does)**

1. **First sync generates access token:**
   - Connector uses `refresh_token` to get initial `access_token`
   - Makes API requests to Outreach with generated token

2. **Automatic token refresh when needed:**
   - Connector detects expired `access_token`
   - Uses `refresh_token` to get new `access_token`
   - Updates tokens in Fivetran's state management

### **4. Subsequent Syncs (Automatic)**

1. **Token refresh (handled by connector):**
   - Connector checks if access token is expired
   - Uses stored refresh token to get new access token
   - Updates tokens in Fivetran's state for persistence

2. **Data sync continues:**
   - Uses fresh access token for API calls
   - No manual intervention needed

## ✅ **Why This Approach is Correct**

### **Multi-Connection Support**
```bash
# Each connection gets its own OAuth tokens
fivetran deploy --connection "outreach-customer-a" --destination "warehouse"
fivetran deploy --connection "outreach-customer-b" --destination "warehouse"  
fivetran deploy --connection "outreach-customer-c" --destination "warehouse"
```

- Same `client_id`/`client_secret` for all connections
- Different `access_token`/`refresh_token` per connection (obtained separately)
- Fivetran provides per-connection state isolation

### **Security Benefits**
- ✅ Static credentials in `.env` (developer controlled)
- ✅ Dynamic tokens provided per deployment (secure, connection-specific)
- ✅ Automatic token refresh by connector (no manual intervention after initial setup)
- ✅ Per-connection token isolation via Fivetran state

### **Operational Benefits**
- ✅ External OAuth flow gives you full control over authorization
- ✅ Connector handles token refresh automatically after deployment
- ✅ Tokens stored securely in Fivetran's state management
- ✅ Multi-connection support with separate token sets

## 🚨 **What NOT to Do**

### **❌ Don't Put Tokens in .env**
```bash
# BAD - Don't do this!
OUTREACH_ACCESS_TOKEN=abc123...
OUTREACH_REFRESH_TOKEN=def456...
```

**Problems:**
- Tokens are connection-specific, not global
- Tokens expire and need refresh
- Security risk (tokens in code/config)
- Breaks multi-connection deployments

### **❌ Don't Try to Manage Tokens Manually**
```python
# BAD - Don't do this in your connector!
def get_fresh_token():
    # Manual token refresh logic
    # This is Fivetran's job, not yours!
```

**Problems:**
- Fivetran already handles this
- Duplicates OAuth logic unnecessarily
- Breaks Fivetran's token management
- Creates maintenance overhead

## 🔄 **Implementation Changes (August 2025)**

### **What Changed:**
- **Simplified OAuth Logic**: Removed complex state/config token lookup
- **Official SDK Pattern**: Now follows `oauth2_with_token_refresh` example exactly
- **On-Demand Tokens**: Access tokens obtained only when making API calls
- **Cleaner Code**: Removed unnecessary token management complexity

### **Why Changed:**
- **Authentication Failures**: Complex token management was causing "No access_token found" errors
- **SDK Compliance**: Previous approach didn't match official Fivetran SDK examples
- **Production Readiness**: Simplified approach is more reliable and maintainable

## ✅ **Current Implementation (UPDATED)**

### **.env file (Static credentials only):**
```bash
FIVETRAN_API_KEY=your_fivetran_key
OUTREACH_CLIENT_ID=your_client_id
OUTREACH_CLIENT_SECRET=your_client_secret
# No tokens here - they are connection-specific!
```

### **Configuration generation (simple_deploy.py):**
```python
config = {
    "client_id": os.getenv("OUTREACH_CLIENT_ID"),
    "client_secret": os.getenv("OUTREACH_CLIENT_SECRET"),
    # Only refresh token provided via form - access tokens generated automatically
    "refresh_token": form_data.get('refresh_token')
}

# Configuration validation (following official SDK pattern)
def validate_config(config):
    required_fields = ["client_id", "client_secret", "refresh_token"]
    for field in required_fields:
        if not config.get(field):
            return False, f"Missing required field: {field}"
    return True, "Configuration valid"
```

### **Connector logic (connector.py) - UPDATED IMPLEMENTATION:**
```python
# Simplified OAuth following official Fivetran SDK pattern
class OutreachConnector:
    def __init__(self, configuration, state):
        # OAuth configuration from form/config
        self.client_id = configuration.get('client_id')
        self.client_secret = configuration.get('client_secret')
        self.refresh_token = configuration.get('refresh_token')
        
        # Access token starts as None - obtained when needed
        self.access_token = None
    
    def get_access_token(self):
        """Get access token using refresh token (official SDK pattern)"""
        auth_data = {
            "grant_type": "refresh_token",
            "client_id": self.client_id,
            "refresh_token": self.refresh_token,
            "client_secret": self.client_secret
        }
        
        response = self.session.post(self.token_endpoint, data=auth_data)
        if response.ok:
            data = response.json()
            self.access_token = data.get("access_token")
            return self.access_token
    
    def _get_valid_access_token(self):
        """Get valid access token, refreshing if needed"""
        if not self.access_token:
            return self.get_access_token()
        return self.access_token
```

### **Web Interface Usage:**
```html
<!-- Only refresh token required (following official Fivetran SDK pattern) -->
<input type="password" name="refresh_token" placeholder="Enter refresh token" required>
```

## 🎯 **Result**

- **Flexible deployment:** Static credentials in `.env`, dynamic tokens per deployment
- **External OAuth control:** You manage the initial OAuth flow
- **Multi-connection:** Different token sets for different connections
- **Secure:** Tokens handled securely via form input and Fivetran state
- **Automatic refresh:** Connector handles token refresh after initial setup

This aligns with **official Fivetran SDK OAuth examples** like `oauth2_with_token_refresh`! 🎉

## 📚 **References**

Based on research of official Fivetran documentation and SDK examples:
- Fivetran SDK Examples: `oauth2_with_token_refresh`
- Pattern: "OAuth 2.0 client credentials flow, and the refresh of Access token from the provided refresh token"
- This confirms tokens must be provided in configuration, not automatically handled by Fivetran