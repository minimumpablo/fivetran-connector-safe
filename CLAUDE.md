# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository following Fivetran SDK best practices.

## Project Overview

This is a Fivetran SDK connector for Outreach, a sales engagement platform. The connector syncs data from Outreach to Fivetran destinations, supporting prospects, accounts, opportunities, activities, and sequences.

**Key Features:**
- OAuth 2.0 authentication with Outreach API
- Incremental data syncing with cursor-based pagination
- Rate limiting and error handling
- Fixed 14-table sync (no configuration needed)
- JSON API 1.0 specification compliance

## Development Environment

**Requirements:**
- Python 3.9.21 through 3.12.8 (Fivetran SDK compatible versions)
- Virtual environment (venv)
- Fivetran Connector SDK (pre-installed in runtime)
- Outreach API credentials (OAuth client ID/secret)

**Runtime Environment:**
- 1 GB RAM, 0.5 vCPUs
- Pre-installed packages: requests, fivetran_connector_sdk
- Additional dependencies via `requirements.txt`

**Setup:**
- VS Code workspace configured with Peacock theme extension (blue color scheme)
- Claude Code permissions configured in `.claude/settings.local.json`

## Fivetran SDK Architecture

### Required Structure

**Entry Point:**
```python
from fivetran_connector_sdk import Connector
from fivetran_connector_sdk import Operations as op  
from fivetran_connector_sdk import Logging as log

def update(configuration: dict, state: dict):
    """Main sync function - yields operations"""
    for data in fetch_data():
        yield op.upsert(table="table_name", data=data)
    yield op.checkpoint(state=updated_state)

def schema(configuration: dict):  
    """Optional - returns table definitions"""
    return [{"table": "table_name", "primary_key": ["id"]}]

connector = Connector(update=update, schema=schema)

if __name__ == "__main__":
    connector.debug()
```

### Main Components

- `connector.py` - Main connector implementation with OutreachConnector class
- `simple_deploy.py` - Web deployment interface for programmatic deployment
- `deploy.py` - Command-line deployment tool (alternative)
- `oauth_handler.py` - OAuth 2.0 authentication handler
- `configuration.json` - Configuration schema for Fivetran (credentials encrypted)
- `requirements.txt` - Python dependencies (with Fivetran-specific restrictions)

### Fivetran SDK Operations

**Core Operations:**
- `op.upsert(table="name", data=data_dict)`: Creates or updates rows
- `op.update(table="name", data=data_dict)`: Updates existing rows only
- `op.delete(table="name", keys=keys_dict)`: Marks rows as deleted
- `op.checkpoint(state=new_state)`: Saves state and processes data

**Supported Data Types:**
- BOOLEAN, INT, STRING, JSON, DECIMAL, FLOAT, UTC_DATETIME
- Lists must be converted to JSON strings
- UTC timestamps: '%Y-%m-%dT%H:%M:%SZ' format

### Data Flow

1. **Authentication**: OAuth 2.0 flow with token refresh
2. **Data Fetching**: Paginated API requests to Outreach endpoints
3. **Transformation**: Convert JSON API format to Fivetran-compatible records
4. **Sync**: Upsert data to Fivetran with cursor management
5. **State Management**: Track sync cursors for incremental updates
6. **Checkpointing**: Regular state saves for large datasets

### Key Classes

- `OutreachConnector`: Main connector class handling data sync
- `OutreachOAuthHandler`: OAuth authentication management

### Supported Data Types (Fixed 14 Tables)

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

## Common Commands

**Environment Setup:**
```bash
python3 -m venv venv
source venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

**Testing:**
```bash
# Debug connector locally
fivetran debug . --configuration secrets.json

# Reset state between debug runs
fivetran reset

# Test connector directly (fallback)
python connector.py

# Test OAuth flow
python oauth_handler.py
```

**Deployment:**
```bash
# Web interface (recommended for development team)
venv/bin/python simple_deploy.py

# CLI deployment with explicit API key (required)
venv/bin/fivetran deploy --api-key <API_KEY> --destination <DEST> --connection <CONN> --configuration config.json --force
```

## Configuration

The connector uses `configuration.json` for Fivetran configuration schema:

**Required:**
- `client_id`: OAuth client ID (Fivetran standard naming)
- `client_secret`: OAuth client secret (Fivetran standard naming)

**Optional:**
- `access_token`: OAuth access token (Fivetran standard naming)
- `refresh_token`: OAuth refresh token (Fivetran standard naming)
- `sync_all_tables`: Always "true" - syncs all 14 fixed tables
- `page_size`: API pagination size (default: 100)
- `rate_limit_requests_per_minute`: API rate limit (default: 60)
- `sync_start_date`: Start date for data sync (default: automatically set to 30 days ago)

## Fivetran SDK Development Guidelines

**Required Practices:**
- Define primary keys to prevent data duplication
- Use proper logging: `log.info()`, `log.warning()`, `log.severe()`
- Use checkpoints regularly with large datasets
- Handle errors with specific, descriptive exceptions
- Use Python type hints and detailed docstrings
- Convert lists to JSON strings (Fivetran requirement)
- Use UTC timestamps in ISO format
- Always sync all 14 tables (no configuration options)

**Code Style:**
- Follow Python PEP 8 conventions
- Use type hints for function parameters and returns
- Include comprehensive docstrings
- Handle errors gracefully with proper logging

**Data Transformation:**
- Flatten nested dictionaries following Fivetran best practices
- Let Fivetran dynamically infer column types
- Define minimal schemas with only primary keys
- Convert complex types (lists, nested objects) appropriately

**API Integration:**
- Use rate limiting to respect Outreach API limits
- Implement proper OAuth token refresh logic
- Handle pagination with cursor-based approach
- Transform data to match Fivetran expectations

**Testing:**
- Test with small data samples first
- Validate OAuth flow before full sync
- Ensure incremental sync works correctly
- Test error handling and recovery
- Use `fivetran reset` to clear state between debug runs

**Security:**
- Never commit OAuth credentials
- Use environment variables for sensitive data
- Store credentials in `configuration.json` (encrypted by Fivetran)
- Follow OAuth best practices

## Troubleshooting

**Python Version Issues:**
- Fivetran SDK requires Python 3.9.21 through 3.12.8
- Use pyenv to install compatible Python version
- Recreate virtual environment if needed

**Authentication Errors:**
- Check OAuth credentials in configuration
- Verify token expiration and refresh
- Ensure proper scopes are requested

**API Rate Limiting:**
- Adjust `rate_limit_requests_per_minute` setting
- Monitor API usage in Outreach
- Implement exponential backoff for retries

**Data Type Errors:**
- Convert all lists to JSON strings
- Ensure no unsupported data types
- Check datetime format (UTC ISO format required)
- Use Fivetran-supported data types only

**Data Sync Issues:**
- Check cursor state management
- Verify data transformation logic
- Test pagination implementation
- Review Fivetran logs for errors
- Use explicit error messages in logging

**Deployment & Debugging Tips:**
- Use `venv/bin/python` to avoid shell alias issues
- Pass `--api-key` explicitly to prevent interactive prompts
- Use destination names (not IDs) for deployment
- Connection names must follow `[a-z_][a-z0-9_]*` pattern
- Monitor console output during web interface deployment
- Use `fivetran reset` to clear state between debug runs
- Test with dry run before actual deployment
- Validate data transformation output format