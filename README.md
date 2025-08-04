# Outreach Connector

A custom connector that syncs data from Outreach to your data warehouse using the Fivetran SDK.

## Features

- OAuth 2.0 authentication with Outreach API
- Syncs prospects, accounts, opportunities, activities, and sequences
- Incremental sync with cursor-based pagination
- Built-in rate limiting and error handling
- Configurable sync options

## Prerequisites

- Python 3.9-3.12 (SDK not compatible with Python 3.13+)
- Outreach account with API access
- OAuth client credentials from Outreach

## Setup

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure OAuth credentials**
   - Generate OAuth client ID and secret in Outreach (Settings → Integrations → Installed Apps)
   - Use redirect URI: `urn:ietf:wg:oauth:2.0:oob`

3. **Test locally**
   ```bash
   python connector.py
   ```

## Configuration

Copy `deploy_config_example.json` to create your deployment configuration:

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `client_id` | string | - | OAuth client ID (required) |
| `client_secret` | string | - | OAuth client secret (required) |
| `access_token` | string | - | OAuth access token |
| `refresh_token` | string | - | OAuth refresh token |
| `sync_prospects` | boolean | true | Sync prospects/contacts |
| `sync_accounts` | boolean | true | Sync accounts/companies |
| `sync_opportunities` | boolean | true | Sync opportunities/deals |
| `sync_activities` | boolean | false | Sync activities (emails, calls, tasks) |
| `sync_sequences` | boolean | false | Sync sequences/cadences |
| `page_size` | integer | 50 | Records per API request |
| `rate_limit_requests_per_minute` | integer | 60 | API rate limit |

## Data Tables

- **prospects**: Contact information, company association, custom fields
- **accounts**: Company details, location, custom fields  
- **opportunities**: Deal information, amounts, stages, close dates
- **activities**: Email interactions, call logs, tasks (optional)
- **sequences**: Sales cadence definitions and metrics (optional)

## Deployment

1. **Create configuration file**
   ```bash
   cp deploy_config_example.json deploy_config.json
   # Edit deploy_config.json with your OAuth credentials
   ```

2. **Deploy to Fivetran**
   ```bash
   fivetran deploy --api-key <BASE64_API_KEY> \
                   --destination <DESTINATION_NAME> \
                   --connection <CONNECTION_NAME> \
                   --configuration deploy_config.json
   ```

3. **Clean up**
   ```bash
   rm deploy_config.json  # Remove file with sensitive credentials
   ```

## Development

### Project Structure
```
├── connector.py              # Main connector implementation
├── configuration.json        # Schema configuration
├── deploy_config_example.json # Configuration template
├── requirements.txt          # Dependencies
└── .gitignore               # Excludes sensitive files
```

### Testing
```bash
python connector.py  # Test connector locally
fivetran debug      # Debug with SDK
```

## Troubleshooting

- **Python version**: Use Python 3.9-3.12 (SDK incompatible with 3.13+)
- **Authentication**: Verify OAuth credentials and token expiration
- **Rate limits**: Reduce `rate_limit_requests_per_minute` if needed
- **Permissions**: Ensure Outreach account has access to requested data types