# Fivetran SDK Connector for Outreach

A lightweight Fivetran connector that syncs data from Outreach (sales engagement platform) to your data warehouse.

## Features

- 🔐 **OAuth 2.0 Authentication** - Secure authentication with Outreach API
- 📊 **Multiple Data Types** - Sync prospects, accounts, opportunities, activities, and sequences
- 🔄 **Incremental Sync** - Cursor-based pagination for efficient updates
- ⚡ **Rate Limiting** - Respects Outreach API limits
- 🛡️ **Error Handling** - Robust error handling and retry logic
- 📝 **Configurable** - Flexible configuration options

## Prerequisites

- Python 3.9-3.12 (Fivetran SDK not compatible with Python 3.13+)
- Outreach account with API access
- OAuth client credentials from Outreach

## Quick Start

### 1. Environment Setup

```bash
# Clone the repository
git clone <repository-url>
cd fivetran-sdk-connector-outreach

# Create virtual environment (use Python 3.9-3.12)
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Outreach API Setup

1. Go to your Outreach account settings
2. Navigate to **Settings → Integrations → Installed Apps**
3. Click on your app → **Set-up → API access**
4. Generate OAuth client ID and client secret
5. Note the redirect URI (use `urn:ietf:wg:oauth:2.0:oob` for server-side)

### 3. Configuration

Create a configuration file or set environment variables:

```bash
export OUTREACH_CLIENT_ID="your_client_id"
export OUTREACH_CLIENT_SECRET="your_client_secret"
```

### 4. Authentication

Run the OAuth helper to get access tokens:

```bash
python oauth_handler.py
```

Follow the prompts to complete the OAuth flow and save your tokens.

### 5. Test the Connector

```bash
python connector.py
```

This will generate the schema and test basic connectivity.

## Configuration Options

Edit `configuration.json` to customize the connector:

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `outreach_client_id` | string | - | OAuth client ID (required) |
| `outreach_client_secret` | string | - | OAuth client secret (required) |
| `outreach_access_token` | string | - | OAuth access token |
| `outreach_refresh_token` | string | - | OAuth refresh token |
| `sync_prospects` | boolean | true | Sync prospects/contacts |
| `sync_accounts` | boolean | true | Sync accounts/companies |
| `sync_opportunities` | boolean | true | Sync opportunities/deals |
| `sync_activities` | boolean | true | Sync activities (emails, calls, tasks) |
| `sync_sequences` | boolean | true | Sync sequences/cadences |
| `page_size` | integer | 100 | Records per API request |
| `rate_limit_requests_per_minute` | integer | 60 | API rate limit |

## Data Schema

The connector syncs the following data types:

### Prospects (Contacts)
- Basic contact information (name, email, phone)
- Company association
- Custom fields
- Creation/modification timestamps

### Accounts (Companies)
- Company details (name, domain, industry)
- Location information
- Custom fields

### Opportunities (Deals)
- Deal information (name, amount, stage)
- Associated account and prospect
- Close dates and pipeline data

### Activities
- **Emails**: Email interactions and content
- **Calls**: Call logs and outcomes  
- **Tasks**: Task assignments and completion

### Sequences (Cadences)
- Sales sequence definitions
- Step configurations
- Performance metrics

## Deployment with Fivetran

Once you have Python 3.9-3.12 and the Fivetran SDK installed:

```bash
# Install Fivetran SDK
pip install fivetran-connector-sdk

# Deploy to Fivetran
fivetran deploy --api-key <BASE64_API_KEY> \
                --destination <DESTINATION_NAME> \
                --connection <CONNECTION_NAME>
```

## Development

### Project Structure

```
fivetran-sdk-connector-outreach/
├── connector.py          # Main connector implementation
├── oauth_handler.py      # OAuth 2.0 authentication
├── configuration.json    # Fivetran configuration schema
├── requirements.txt      # Python dependencies
├── .gitignore           # Git ignore patterns
├── CLAUDE.md            # Development guidelines
└── README.md            # This file
```

### Testing

```bash
# Test OAuth flow
python oauth_handler.py

# Test connector
python connector.py

# Debug with Fivetran SDK (when available)
fivetran debug
```

### Adding New Data Types

1. Add sync method to `OutreachConnector` class
2. Update `get_schema()` method with table definition
3. Add configuration options in `configuration.json`
4. Update the main `update()` function integration

## Troubleshooting

### Python Version Issues
- Ensure you're using Python 3.9-3.12
- Use `pyenv` to install a compatible version if needed
- Recreate the virtual environment with the correct Python version

### Authentication Errors
- Verify OAuth credentials are correct
- Check if tokens have expired
- Ensure proper OAuth scopes are requested

### API Rate Limiting
- Reduce `rate_limit_requests_per_minute` setting  
- Monitor your Outreach API usage
- The connector includes built-in rate limiting

### Data Sync Issues
- Check the logs for specific error messages
- Verify your Outreach permissions for each data type
- Test with a smaller `page_size` if experiencing timeouts

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License.

## Support

For issues and questions:
- Check the [Troubleshooting](#troubleshooting) section
- Review logs for error details
- Open an issue in the repository