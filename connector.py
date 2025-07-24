#!/usr/bin/env python3
"""
Fivetran SDK Connector for Outreach

This connector syncs data from Outreach (sales engagement platform) to Fivetran.
Supports syncing prospects, accounts, opportunities, activities, and sequences.

Note: Requires Python 3.9-3.12 and fivetran-connector-sdk
"""

import os
import json
import time
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Iterator
from urllib.parse import urljoin

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Fivetran SDK imports
from fivetran_connector_sdk import Connector
from fivetran_connector_sdk import Operations as op
from fivetran_connector_sdk import Logging as log

class OutreachConnector:
    """
    Fivetran connector for Outreach API integration.
    
    Handles OAuth authentication, data fetching, and transformation
    for syncing Outreach data to Fivetran destinations.
    """
    
    def __init__(self, configuration: Dict[str, Any]):
        """Initialize the connector with configuration."""
        self.config = configuration
        self.session = self._create_session()
        self.logger = logging.getLogger(__name__)
        
        # API configuration
        self.base_url = configuration.get('outreach_api_base_url', 'https://api.outreach.io/api/v2')
        self.page_size = int(configuration.get('page_size', '100'))
        self.rate_limit = int(configuration.get('rate_limit_requests_per_minute', '60'))
        
        # OAuth configuration (following Fivetran standard naming)
        self.client_id = configuration.get('client_id')
        self.client_secret = configuration.get('client_secret')
        self.access_token = configuration.get('access_token')
        self.refresh_token = configuration.get('refresh_token')
        
        # OAuth endpoints
        self.token_endpoint = 'https://api.outreach.io/oauth/token'
        self.auth_endpoint = 'https://api.outreach.io/oauth/authorize'
        
        # Sync configuration (convert string to boolean)
        sync_prospects_str = configuration.get('sync_prospects', 'true')
        sync_accounts_str = configuration.get('sync_accounts', 'true') 
        sync_opportunities_str = configuration.get('sync_opportunities', 'true')
        sync_activities_str = configuration.get('sync_activities', 'true')
        sync_sequences_str = configuration.get('sync_sequences', 'true')
        
        self.enable_prospects = sync_prospects_str.lower() == 'true' if isinstance(sync_prospects_str, str) else bool(sync_prospects_str)
        self.enable_accounts = sync_accounts_str.lower() == 'true' if isinstance(sync_accounts_str, str) else bool(sync_accounts_str)
        self.enable_opportunities = sync_opportunities_str.lower() == 'true' if isinstance(sync_opportunities_str, str) else bool(sync_opportunities_str) 
        self.enable_activities = sync_activities_str.lower() == 'true' if isinstance(sync_activities_str, str) else bool(sync_activities_str)
        self.enable_sequences = sync_sequences_str.lower() == 'true' if isinstance(sync_sequences_str, str) else bool(sync_sequences_str)
        
        # Data filtering configuration
        self.sync_start_date = configuration.get('sync_start_date', '2024-01-01')
        self.sync_end_date = configuration.get('sync_end_date', '')
        self.max_records_per_table = int(configuration.get('max_records_per_table', '0'))
        self.include_custom_fields = configuration.get('include_custom_fields', 'true').lower() == 'true'
        
        # Activity-specific filtering
        self.sync_emails = configuration.get('sync_emails', 'true').lower() == 'true'
        self.sync_calls = configuration.get('sync_calls', 'true').lower() == 'true'
        self.sync_tasks = configuration.get('sync_tasks', 'true').lower() == 'true'
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 60.0 / self.rate_limit  # seconds between requests
    
    def _create_session(self) -> requests.Session:
        """Create a requests session with retry strategy."""
        session = requests.Session()
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=3,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"],
            backoff_factor=1
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    def _rate_limit(self):
        """Ensure we don't exceed rate limits."""
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < self.min_request_interval:
            sleep_time = self.min_request_interval - time_since_last_request
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()
    
    def _refresh_access_token(self) -> str:
        """Refresh the OAuth access token using refresh token."""
        if not self.refresh_token:
            raise ValueError("No refresh token available for token refresh")
        
        refresh_data = {
            'grant_type': 'refresh_token',
            'refresh_token': self.refresh_token,
            'client_id': self.client_id,
            'client_secret': self.client_secret
        }
        
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json'
        }
        
        try:
            response = self.session.post(
                self.token_endpoint,
                data=refresh_data,
                headers=headers,
                timeout=30
            )
            response.raise_for_status()
            
            token_data = response.json()
            new_access_token = token_data.get('access_token')
            
            if not new_access_token:
                raise ValueError("No access token in refresh response")
            
            # Update tokens
            self.access_token = new_access_token
            
            # Update refresh token if provided (some OAuth providers rotate them)
            new_refresh_token = token_data.get('refresh_token')
            if new_refresh_token:
                self.refresh_token = new_refresh_token
            
            print("Successfully refreshed OAuth access token")
            return new_access_token
            
        except requests.exceptions.RequestException as e:
            print(f"Failed to refresh access token: {e}")
            raise ValueError(f"Token refresh failed: {e}")
    
    def _get_valid_access_token(self) -> str:
        """Get a valid access token, refreshing if necessary."""
        if not self.access_token and self.refresh_token:
            # No access token but we have refresh token - refresh it
            return self._refresh_access_token()
        elif not self.access_token:
            raise ValueError("No access token or refresh token available")
        
        return self.access_token
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers for API requests with valid access token."""
        access_token = self._get_valid_access_token()
        
        return {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/vnd.api+json',
            'Accept': 'application/vnd.api+json'
        }
    
    def _make_request(self, endpoint: str, params: Optional[Dict] = None, retry_on_auth_error: bool = True) -> Dict[str, Any]:
        """Make a rate-limited request to the Outreach API with automatic token refresh."""
        self._rate_limit()
        
        # Fix URL construction - remove leading slash from endpoint for proper urljoin
        clean_endpoint = endpoint.lstrip('/')
        url = urljoin(self.base_url + '/', clean_endpoint)
        headers = self._get_headers()
        
        try:
            response = self.session.get(url, headers=headers, params=params)
            
            # Handle 401 Unauthorized - try token refresh once
            if response.status_code == 401 and retry_on_auth_error and self.refresh_token:
                print("Access token expired, attempting to refresh")
                try:
                    self._refresh_access_token()
                    # Retry with new token
                    headers = self._get_headers()
                    response = self.session.get(url, headers=headers, params=params)
                except Exception as refresh_error:
                    print(f"Token refresh failed: {refresh_error}")
                    response.raise_for_status()  # Raise the original 401 error
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"API request failed for {url}: {e}")
            raise
    
    def _apply_date_filters(self, params: Dict) -> Dict:
        """Apply start/end date filters to API parameters using Outreach API format."""
        if self.sync_start_date or self.sync_end_date:
            try:
                # Build date range filter using Outreach API format: start_date..end_date
                start_part = "neginf"  # negative infinity (no start limit)
                end_part = "inf"       # positive infinity (no end limit)
                
                if self.sync_start_date:
                    # Validate and format start date
                    start_date = datetime.strptime(self.sync_start_date, '%Y-%m-%d')
                    start_part = start_date.strftime('%Y-%m-%d')
                
                if self.sync_end_date:
                    # Validate and format end date
                    end_date = datetime.strptime(self.sync_end_date, '%Y-%m-%d')
                    end_part = end_date.strftime('%Y-%m-%d')
                
                # Create date range filter: start..end
                date_range = f"{start_part}..{end_part}"
                params['filter[createdAt]'] = date_range
                
                self.logger.info(f"Applied date filter: filter[createdAt]={date_range}")
                
            except ValueError as e:
                self.logger.warning(f"Invalid date format in sync_start_date or sync_end_date: {e}")
        
        return params
    
    def _should_include_custom_fields(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Filter out custom fields if not enabled."""
        if self.include_custom_fields:
            return record
        
        # Remove custom fields (typically start with 'custom')
        filtered_record = {}
        for key, value in record.items():
            if not key.startswith('custom'):
                filtered_record[key] = value
        
        return filtered_record
    
    def _apply_record_limit(self, records: Iterator[Dict[str, Any]], table_name: str) -> Iterator[Dict[str, Any]]:
        """Apply per-table record limits."""
        if self.max_records_per_table <= 0:
            yield from records
            return
        
        count = 0
        for record in records:
            if count >= self.max_records_per_table:
                self.logger.info(f"Reached record limit ({self.max_records_per_table}) for table {table_name}")
                break
            yield record
            count += 1

    def _paginate(self, endpoint: str, params: Optional[Dict] = None) -> Iterator[Dict[str, Any]]:
        """Paginate through API results."""
        if params is None:
            params = {}
        
        params['page[size]'] = self.page_size
        next_url = endpoint
        
        while next_url:
            response = self._make_request(next_url, params if next_url == endpoint else None)
            
            # Yield data records
            data = response.get('data', [])
            for record in data:
                yield record
            
            # Get next page URL
            links = response.get('links', {})
            next_url = links.get('next')
            if next_url:
                # Extract relative path from full URL
                next_url = next_url.replace(self.base_url, '')
                params = None  # Don't reuse params for next page URLs
    
    def _flatten_dict(self, d: Dict[str, Any], parent_key: str = '', sep: str = '_') -> Dict[str, Any]:
        """
        Flatten nested dictionaries following Fivetran best practices.
        Converts nested objects to flat key:value pairs.
        """
        items = []
        for k, v in d.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            
            if isinstance(v, dict) and v:  # Non-empty dict
                items.extend(self._flatten_dict(v, new_key, sep=sep).items())
            elif isinstance(v, list) and v:  # Non-empty list
                # For lists, create a JSON string or flatten if list of dicts
                if all(isinstance(item, dict) for item in v):
                    # If list of objects, create separate flattened entries
                    for i, item in enumerate(v):
                        if isinstance(item, dict):
                            items.extend(self._flatten_dict(item, f"{new_key}_{i}", sep=sep).items())
                else:
                    # Simple list - convert to JSON string
                    items.append((new_key, json.dumps(v)))
            else:
                items.append((new_key, v))
        
        return dict(items)
    
    def _ensure_no_lists(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Recursively ensure no list values remain in the data.
        Convert any lists to JSON strings for Fivetran compatibility.
        """
        cleaned = {}
        for key, value in data.items():
            if isinstance(value, list):
                # Convert list to JSON string
                cleaned[key] = json.dumps(value) if value else None
                self.logger.debug(f"Converted list to JSON for key '{key}': {type(value)} -> str")
            elif isinstance(value, dict):
                # Recursively clean nested dictionaries
                cleaned[key] = self._ensure_no_lists(value)
            else:
                cleaned[key] = value
        return cleaned

    def _transform_record(self, record: Dict[str, Any], table_name: str) -> Dict[str, Any]:
        """
        Transform raw API record following Fivetran best practices:
        - Flatten nested dictionaries 
        - Let Fivetran infer column types
        - Convert complex types appropriately
        """
        attributes = record.get('attributes', {})
        relationships = record.get('relationships', {})
        
        # Start with base fields
        transformed = {
            'id': record.get('id'),
            'type': record.get('type'),
            '_fivetran_synced': datetime.now(timezone.utc).isoformat()
        }
        
        # Flatten and add all attributes
        flattened_attributes = self._flatten_dict(attributes)
        for key, value in flattened_attributes.items():
            if value is None:
                transformed[key] = None
            elif isinstance(value, list):
                # Ensure lists are converted to JSON strings
                transformed[key] = json.dumps(value) if value else None
            elif isinstance(value, str) and ('T' in value or 'Z' in value):
                # Handle datetime strings
                try:
                    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
                    transformed[key] = dt.isoformat()
                except ValueError:
                    transformed[key] = value
            else:
                transformed[key] = value
        
        # Flatten and add relationship data  
        flattened_relationships = self._flatten_dict(relationships, 'rel')
        for key, value in flattened_relationships.items():
            if isinstance(value, dict) and 'id' in value:
                # Extract just the ID for foreign key references
                transformed[f"{key}_id"] = value['id']
            elif isinstance(value, list):
                # Convert any remaining lists to JSON strings
                transformed[key] = json.dumps(value) if value else None
            else:
                transformed[key] = value
        
        # Final safety check - ensure absolutely no lists remain
        transformed = self._ensure_no_lists(transformed)
        
        # Debug logging to see what we're returning
        for key, value in transformed.items():
            if isinstance(value, list):
                self.logger.error(f"ERROR: List found in final transformed data! Key: {key}, Value: {value}")
        
        return transformed
    
    def sync_prospects(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync prospects (contacts) from Outreach."""
        if not self.enable_prospects:
            return
        
        # Skip sync if no access token (for testing)
        if not self.access_token:
            self.logger.warning("No access token provided, skipping prospects sync")
            # Return empty generator instead of None
            return iter([])
        
        self.logger.info("Starting prospects sync")
        
        params = {}
        if state.get('prospects_cursor'):
            params['page[after]'] = state['prospects_cursor']
        else:
            # Apply date filters for initial sync only
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/prospects', params)
            limited_records = self._apply_record_limit(records, 'prospects')
            
            for record in limited_records:
                # Apply custom field filtering
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'prospects')
                yield {
                    'table': 'prospects',
                    'data': transformed,
                    'primary_key': ['id']
                }
                
                # Update cursor
                state['prospects_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync prospects: {e}")
            return
    
    def sync_accounts(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync accounts (companies) from Outreach."""
        if not self.enable_accounts:
            return
        
        # Skip sync if no access token (for testing)
        if not self.access_token:
            self.logger.warning("No access token provided, skipping accounts sync")
            return
        
        self.logger.info("Starting accounts sync")
        
        params = {}
        if state.get('accounts_cursor'):
            params['page[after]'] = state['accounts_cursor']
        else:
            # Apply date filters for initial sync only
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/accounts', params)
            limited_records = self._apply_record_limit(records, 'accounts')
            
            for record in limited_records:
                # Apply custom field filtering
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'accounts')
                yield {
                    'table': 'accounts',
                    'data': transformed,
                    'primary_key': ['id']
                }
                
                # Update cursor
                state['accounts_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync accounts: {e}")
            return
    
    def sync_opportunities(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync opportunities (deals) from Outreach."""
        if not self.enable_opportunities:
            return
        
        # Skip sync if no access token (for testing)
        if not self.access_token:
            self.logger.warning("No access token provided, skipping opportunities sync")
            return
        
        self.logger.info("Starting opportunities sync")
        
        params = {}
        if state.get('opportunities_cursor'):
            params['page[after]'] = state['opportunities_cursor']
        else:
            # Apply date filters for initial sync only
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/opportunities', params)
            limited_records = self._apply_record_limit(records, 'opportunities')
            
            for record in limited_records:
                # Apply custom field filtering
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'opportunities')
                yield {
                    'table': 'opportunities',
                    'data': transformed,
                    'primary_key': ['id']
                }
                
                # Update cursor
                state['opportunities_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync opportunities: {e}")
            return
    
    def sync_activities(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync activities (emails, calls, tasks) from Outreach."""
        if not self.enable_activities:
            return
        
        # Skip sync if no access token (for testing)
        if not self.access_token:
            self.logger.warning("No access token provided, skipping activities sync")
            return
        
        # Map activity types to their config flags
        activity_configs = {
            'calls': self.sync_calls,
            'emails': self.sync_emails, 
            'tasks': self.sync_tasks
        }
        
        for activity_type, is_enabled in activity_configs.items():
            if not is_enabled:
                self.logger.info(f"Skipping {activity_type} sync (disabled in config)")
                continue
            
            self.logger.info(f"Starting {activity_type} sync")
            
            params = {}
            cursor_key = f'{activity_type}_cursor'
            if state.get(cursor_key):
                params['page[after]'] = state[cursor_key]
            else:
                # Apply date filters for initial sync only
                params = self._apply_date_filters(params)
            
            try:
                records = self._paginate(f'/{activity_type}', params)
                limited_records = self._apply_record_limit(records, activity_type)
                
                for record in limited_records:
                    # Apply custom field filtering
                    filtered_record = self._should_include_custom_fields(record)
                    transformed = self._transform_record(filtered_record, activity_type)
                    yield {
                        'table': activity_type,
                        'data': transformed,
                        'primary_key': ['id']
                    }
                    
                    # Update cursor
                    state[cursor_key] = record.get('id')
            except Exception as e:
                self.logger.warning(f"Failed to sync {activity_type}: {e}")
                continue
    
    def sync_sequences(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync sequences (cadences) from Outreach."""
        if not self.enable_sequences:
            return
        
        # Skip sync if no access token (for testing)
        if not self.access_token:
            self.logger.warning("No access token provided, skipping sequences sync")
            return
        
        self.logger.info("Starting sequences sync")
        
        params = {}
        if state.get('sequences_cursor'):
            params['page[after]'] = state['sequences_cursor']
        else:
            # Apply date filters for initial sync only
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/sequences', params)
            limited_records = self._apply_record_limit(records, 'sequences')
            
            for record in limited_records:
                # Apply custom field filtering
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'sequences')
                yield {
                    'table': 'sequences',
                    'data': transformed,
                    'primary_key': ['id']
                }
                
                # Update cursor
                state['sequences_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync sequences: {e}")
            return
    
    def get_schema_tables(self) -> List[Dict[str, Any]]:
        """
        Return dynamic schema with only primary keys defined.
        Let Fivetran infer column types from actual data.
        """
        tables = []
        
        # Define minimal schemas - only primary keys, let Fivetran infer the rest
        if self.enable_prospects:
            tables.append({"table": "prospects", "primary_key": ["id"]})
        
        if self.enable_accounts:
            tables.append({"table": "accounts", "primary_key": ["id"]})
        
        if self.enable_opportunities: 
            tables.append({"table": "opportunities", "primary_key": ["id"]})
        
        if self.enable_activities:
            # Activity tables - each activity type gets its own table
            tables.extend([
                {"table": "calls", "primary_key": ["id"]},
                {"table": "emails", "primary_key": ["id"]}, 
                {"table": "tasks", "primary_key": ["id"]}
            ])
        
        if self.enable_sequences:
            tables.append({"table": "sequences", "primary_key": ["id"]})
        
        return tables


# Fivetran SDK Integration
def schema(configuration: Dict[str, Any]):
    '''Return schema for all tables.'''
    outreach_connector = OutreachConnector(configuration)
    return outreach_connector.get_schema_tables()

def update(configuration: Dict[str, Any], state: Dict[str, Any]):
    '''Main update function called by Fivetran.'''
    outreach_connector = OutreachConnector(configuration)
    
    try:
        # Use print for debugging instead of log to avoid SDK issues
        print("Starting Outreach data sync")
        
        # Sync prospects
        prospects_results = outreach_connector.sync_prospects(state)
        if prospects_results is not None:
            for result in prospects_results:
                yield op.upsert(result['table'], result['data'])
        
        # Sync accounts  
        accounts_results = outreach_connector.sync_accounts(state)
        if accounts_results is not None:
            for result in accounts_results:
                yield op.upsert(result['table'], result['data'])
        
        # Sync opportunities
        opportunities_results = outreach_connector.sync_opportunities(state)
        if opportunities_results is not None:
            for result in opportunities_results:
                yield op.upsert(result['table'], result['data'])
        
        # Sync activities
        activities_results = outreach_connector.sync_activities(state)
        if activities_results is not None:
            for result in activities_results:
                yield op.upsert(result['table'], result['data'])
        
        # Sync sequences
        sequences_results = outreach_connector.sync_sequences(state)
        if sequences_results is not None:
            for result in sequences_results:
                yield op.upsert(result['table'], result['data'])
        
        # Checkpoint at the end
        yield op.checkpoint(state)
        
        print("Outreach data sync completed successfully")
        
    except Exception as e:
        print(f"Sync failed: {e}")
        raise

# Create connector instance
connector = Connector(update=update, schema=schema)


if __name__ == "__main__":
    """Main entry point for local debugging."""
    try:
        # Try to load configuration from file
        with open("configuration.json", "r") as f:
            configuration = json.load(f)
    except FileNotFoundError:
        # Fallback to environment variables
        configuration = {
            'outreach_client_id': os.getenv('OUTREACH_CLIENT_ID', ''),
            'outreach_client_secret': os.getenv('OUTREACH_CLIENT_SECRET', ''),  
            'outreach_access_token': os.getenv('OUTREACH_ACCESS_TOKEN', ''),
            'outreach_refresh_token': os.getenv('OUTREACH_REFRESH_TOKEN', '')
        }
        
        # Create a sample configuration file for reference
        sample_config = {
            "outreach_client_id": "your_client_id_here",
            "outreach_client_secret": "your_client_secret_here", 
            "outreach_access_token": "your_access_token_here",
            "outreach_refresh_token": "your_refresh_token_here",
            "sync_prospects": True,
            "sync_accounts": True,
            "sync_opportunities": True,
            "sync_activities": True,
            "sync_sequences": True,
            "page_size": 100,
            "rate_limit_requests_per_minute": 60
        }
        
        with open("configuration.json", "w") as f:
            json.dump(sample_config, f, indent=2)
            
        print("Sample configuration.json created. Please update with your credentials.")
    
    # Debug the connector
    connector.debug(configuration=configuration)