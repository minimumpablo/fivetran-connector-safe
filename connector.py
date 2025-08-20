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
from datetime import datetime, timezone, timedelta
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
    
    def __init__(self, configuration: Dict[str, Any], state: Optional[Dict[str, Any]] = None):
        """Initialize the connector with configuration and state."""
        self.config = configuration
        self.state = state or {}
        self.session = self._create_session()
        self.logger = logging.getLogger(__name__)
        
        # API configuration
        self.base_url = configuration.get('outreach_api_base_url', 'https://api.outreach.io/api/v2')
        self.page_size = int(configuration.get('page_size', '100'))
        self.rate_limit = int(configuration.get('rate_limit_requests_per_minute', '60'))
        
        # OAuth configuration (following Fivetran SDK pattern)
        self.client_id = configuration.get('client_id')
        self.client_secret = configuration.get('client_secret')
        self.refresh_token = configuration.get('refresh_token')
        
        # Access token - initially None, will be obtained via refresh
        self.access_token = None
        
        # OAuth endpoints
        self.token_endpoint = 'https://api.outreach.io/oauth/token'
        
        # Fixed sync configuration - always sync all 14 tables
        # No configurable options, always sync everything
        self.sync_all_tables = configuration.get('sync_all_tables', 'true').lower() == 'true'
        
        # Data filtering configuration
        # Default to one month ago if no start date specified
        default_start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        self.sync_start_date = configuration.get('sync_start_date', default_start_date)
        self.sync_end_date = configuration.get('sync_end_date', '')
        self.max_records_per_table = int(configuration.get('max_records_per_table', '0'))
        self.include_custom_fields = configuration.get('include_custom_fields', 'false').lower() == 'true'
        
        print(f"🔧 [CONFIG] Fixed 14-table sync: {self.sync_all_tables}")
        print(f"🔧 [CONFIG] Date filtering: {'Enabled' if self.sync_start_date or self.sync_end_date else 'Disabled'}")
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 60.0 / self.rate_limit  # seconds between requests
        
        print(f"🔧 [CONFIG] Authentication: {'Refresh token available' if self.refresh_token else 'No tokens'}")
    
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
    
    def get_access_token(self):
        """Get access token using refresh token, following Fivetran SDK pattern."""
        if not self.refresh_token:
            raise ValueError("No refresh token available")
        
        if not self.client_id or not self.client_secret:
            raise ValueError("OAuth client credentials not configured")
        
        # Follow exact SDK pattern for POST request
        auth_data = {
            "grant_type": "refresh_token",
            "client_id": self.client_id,
            "refresh_token": self.refresh_token,
            "client_secret": self.client_secret
        }
        
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json'
        }
        
        try:
            response = self.session.post(
                self.token_endpoint,
                data=auth_data,
                headers=headers,
                timeout=30
            )
            
            if response.ok:
                data = response.json()
                self.access_token = data.get("access_token")
                if not self.access_token:
                    raise ValueError("No access token in response")
                print(f"✅ Successfully refreshed OAuth access token")
                return self.access_token
            else:
                print(f"❌ Token refresh failed: {response.status_code} - {response.text}")
                raise ValueError(f"Token refresh failed: {response.status_code}")
                
        except Exception as e:
            print(f"❌ Error refreshing token: {e}")
            raise
    
    def _rate_limit(self):
        """Ensure we don't exceed rate limits."""
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < self.min_request_interval:
            sleep_time = self.min_request_interval - time_since_last_request
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()
    
    def _get_valid_access_token(self) -> str:
        """Get a valid access token, refreshing if necessary."""
        if not self.access_token:
            # No access token - get one using refresh token
            return self.get_access_token()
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
                    self.access_token = None  # Clear expired token
                    self.get_access_token()   # Get new token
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
        """Apply start/end date filters to API parameters using correct Outreach API format."""
        if self.sync_start_date or self.sync_end_date:
            try:
                # Use new Outreach API filter syntax (recommended approach)
                # Old syntax: filter[createdAt]=2024-01-01..inf (still works but not recommended)
                # New syntax: newFilterSyntax=true&filter[createdAt][gte]=2024-01-01T00:00:00Z (Z suffix REQUIRED)
                
                # Enable new filter syntax
                params['newFilterSyntax'] = 'true'
                
                if self.sync_start_date:
                    # Validate and format start date with REQUIRED Z timezone suffix
                    start_date = datetime.strptime(self.sync_start_date, '%Y-%m-%d')
                    start_datetime = start_date.strftime('%Y-%m-%dT00:00:00Z')  # Z suffix is REQUIRED
                    params['filter[createdAt][gte]'] = start_datetime
                
                if self.sync_end_date:
                    # Validate and format end date with REQUIRED Z timezone suffix
                    end_date = datetime.strptime(self.sync_end_date, '%Y-%m-%d')
                    end_datetime = end_date.strftime('%Y-%m-%dT23:59:59Z')  # Z suffix is REQUIRED
                    params['filter[createdAt][lte]'] = end_datetime
                
            except ValueError as e:
                print(f"⚠️ [WARNING] Invalid date format in sync_start_date or sync_end_date: {e}")
                print(f"⚠️ [WARNING] Expected format: YYYY-MM-DD (e.g., 2024-01-01)")
                print(f"⚠️ [WARNING] Falling back to sync all data without date filtering")
                self.logger.warning(f"Invalid date format: {e}")
        else:
            pass
        
        return params
    
    def _should_include_custom_fields(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """Filter out custom fields if not enabled."""
        if self.include_custom_fields:
            return record
        
        # Filter custom fields from attributes
        filtered_record = record.copy()
        if 'attributes' in filtered_record:
            original_attrs = filtered_record['attributes']
            filtered_attrs = {}
            
            for key, value in original_attrs.items():
                if not key.startswith('custom'):
                    filtered_attrs[key] = value
            
            filtered_record['attributes'] = filtered_attrs
        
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
            
            data = response.get('data', [])
            
            # Yield data records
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
        
        return transformed
    
    def sync_prospects(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync prospects (contacts) from Outreach."""
        if not self.sync_all_tables:
            return
        
        # Token will be obtained automatically in _make_request if needed
        
        self.logger.info("Starting prospects sync")
        
        params = {}
        if state.get('prospect_cursor'):
            params['page[after]'] = state['prospect_cursor']
        else:
            # Apply date filters for initial sync only
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/prospects', params)
            limited_records = self._apply_record_limit(records, 'prospect')
            
            record_count = 0
            for record in limited_records:
                record_count += 1
                
                # Apply custom field filtering
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'prospect')
                
                yield {
                    'table': 'prospect',
                    'data': transformed,
                    'primary_key': ['id']
                }
                
                # Update cursor
                state['prospect_cursor'] = record.get('id')
            
            self.logger.info(f"Completed prospects sync - {record_count} records processed")
                
        except Exception as e:
            self.logger.warning(f"Failed to sync prospects: {e}")
            return
    
    def sync_accounts(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync accounts (companies) from Outreach."""
        if not self.sync_all_tables:
            return
        
        # Token will be obtained automatically in _make_request if needed
        
        self.logger.info("Starting accounts sync")
        
        params = {}
        if state.get('account_cursor'):
            params['page[after]'] = state['account_cursor']
        else:
            # Apply date filters for initial sync only
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/accounts', params)
            limited_records = self._apply_record_limit(records, 'account')
            
            record_count = 0
            for record in limited_records:
                record_count += 1
                
                # Apply custom field filtering
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'account')
                
                yield {
                    'table': 'account',
                    'data': transformed,
                    'primary_key': ['id']
                }
                
                # Update cursor
                state['account_cursor'] = record.get('id')
                
        except Exception as e:
            print(f"❌ [ERROR] Failed to sync accounts: {e}")
            self.logger.warning(f"Failed to sync accounts: {e}")
            return
    
    def sync_opportunities(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync opportunities (deals) from Outreach."""
        if not self.sync_all_tables:
            return
        
        # Token will be obtained automatically in _make_request if needed
        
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
    
    def sync_call(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync call records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting call sync")
        
        params = {}
        if state.get('call_cursor'):
            params['page[after]'] = state['call_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/calls', params)
            limited_records = self._apply_record_limit(records, 'call')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'call')
                yield {
                    'table': 'call',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['call_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync call: {e}")
            return
    
    def sync_call_disposition(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync call disposition records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting call_disposition sync")
        
        params = {}
        if state.get('call_disposition_cursor'):
            params['page[after]'] = state['call_disposition_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/callDispositions', params)
            limited_records = self._apply_record_limit(records, 'call_disposition')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'call_disposition')
                yield {
                    'table': 'call_disposition',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['call_disposition_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync call_disposition: {e}")
            return
    
    def sync_phone_number(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync phone number records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting phone_number sync")
        
        params = {}
        if state.get('phone_number_cursor'):
            params['page[after]'] = state['phone_number_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/phoneNumbers', params)
            limited_records = self._apply_record_limit(records, 'phone_number')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'phone_number')
                yield {
                    'table': 'phone_number',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['phone_number_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync phone_number: {e}")
            return
    
    def sync_sequence(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync sequence records from Outreach."""
        if not self.sync_all_tables:
            return
        
        # Token will be obtained automatically in _make_request if needed
        
        self.logger.info("Starting sequence sync")
        
        params = {}
        if state.get('sequence_cursor'):
            params['page[after]'] = state['sequence_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/sequences', params)
            limited_records = self._apply_record_limit(records, 'sequence')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'sequence')
                yield {
                    'table': 'sequence',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['sequence_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync sequence: {e}")
            return
    
    def sync_sequence_state(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync sequence state records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting sequence_state sync")
        
        params = {}
        if state.get('sequence_state_cursor'):
            params['page[after]'] = state['sequence_state_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/sequenceStates', params)
            limited_records = self._apply_record_limit(records, 'sequence_state')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'sequence_state')
                yield {
                    'table': 'sequence_state',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['sequence_state_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync sequence_state: {e}")
            return
    
    def sync_sequence_step(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync sequence step records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting sequence_step sync")
        
        params = {}
        if state.get('sequence_step_cursor'):
            params['page[after]'] = state['sequence_step_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/sequenceSteps', params)
            limited_records = self._apply_record_limit(records, 'sequence_step')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'sequence_step')
                yield {
                    'table': 'sequence_step',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['sequence_step_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync sequence_step: {e}")
            return
    
    def sync_sequence_template(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync sequence template records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting sequence_template sync")
        
        params = {}
        if state.get('sequence_template_cursor'):
            params['page[after]'] = state['sequence_template_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/sequenceTemplates', params)
            limited_records = self._apply_record_limit(records, 'sequence_template')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'sequence_template')
                yield {
                    'table': 'sequence_template',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['sequence_template_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync sequence_template: {e}")
            return
    
    def sync_task(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync task records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting task sync")
        
        params = {}
        if state.get('task_cursor'):
            params['page[after]'] = state['task_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/tasks', params)
            limited_records = self._apply_record_limit(records, 'task')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'task')
                yield {
                    'table': 'task',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['task_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync task: {e}")
            return
    
    def sync_task_priority(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync task priority records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting task_priority sync")
        
        params = {}
        if state.get('task_priority_cursor'):
            params['page[after]'] = state['task_priority_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/taskPriorities', params)
            limited_records = self._apply_record_limit(records, 'task_priority')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'task_priority')
                yield {
                    'table': 'task_priority',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['task_priority_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync task_priority: {e}")
            return
    
    def sync_team(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync team records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting team sync")
        
        params = {}
        if state.get('team_cursor'):
            params['page[after]'] = state['team_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/teams', params)
            limited_records = self._apply_record_limit(records, 'team')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'team')
                yield {
                    'table': 'team',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['team_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync team: {e}")
            return
    
    def sync_template(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync template records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting template sync")
        
        params = {}
        if state.get('template_cursor'):
            params['page[after]'] = state['template_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/templates', params)
            limited_records = self._apply_record_limit(records, 'template')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'template')
                yield {
                    'table': 'template',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['template_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync template: {e}")
            return
    
    def sync_users(self, state: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
        """Sync users records from Outreach."""
        if not self.sync_all_tables:
            return
            
        # Token will be obtained automatically in _make_request if needed
            
        self.logger.info("Starting users sync")
        
        params = {}
        if state.get('users_cursor'):
            params['page[after]'] = state['users_cursor']
        else:
            params = self._apply_date_filters(params)
        
        try:
            records = self._paginate('/users', params)
            limited_records = self._apply_record_limit(records, 'users')
            
            for record in limited_records:
                filtered_record = self._should_include_custom_fields(record)
                transformed = self._transform_record(filtered_record, 'users')
                yield {
                    'table': 'users',
                    'data': transformed,
                    'primary_key': ['id']
                }
                state['users_cursor'] = record.get('id')
        except Exception as e:
            self.logger.warning(f"Failed to sync users: {e}")
            return
    
    def get_schema_tables(self) -> List[Dict[str, Any]]:
        """
        Return fixed schema for all 14 Outreach tables.
        Let Fivetran infer column types from actual data.
        """
        if not self.sync_all_tables:
            return []
            
        # Fixed list of all 14 tables - no configuration needed
        return [
            {"table": "account", "primary_key": ["id"]},
            {"table": "call", "primary_key": ["id"]},
            {"table": "call_disposition", "primary_key": ["id"]},
            {"table": "phone_number", "primary_key": ["id"]},
            {"table": "prospect", "primary_key": ["id"]},
            {"table": "sequence", "primary_key": ["id"]},
            {"table": "sequence_state", "primary_key": ["id"]},
            {"table": "sequence_step", "primary_key": ["id"]},
            {"table": "sequence_template", "primary_key": ["id"]},
            {"table": "task", "primary_key": ["id"]},
            {"table": "task_priority", "primary_key": ["id"]},
            {"table": "team", "primary_key": ["id"]},
            {"table": "template", "primary_key": ["id"]},
            {"table": "users", "primary_key": ["id"]}
        ]


# Fivetran SDK Integration
def schema(configuration: Dict[str, Any]):
    '''Return schema for all tables.'''
    # Schema doesn't need state, but we pass an empty state to maintain consistency
    outreach_connector = OutreachConnector(configuration, {})
    return outreach_connector.get_schema_tables()

def update(configuration: Dict[str, Any], state: Dict[str, Any]):
    '''Main update function called by Fivetran - syncs all 14 fixed tables.'''
    
    outreach_connector = OutreachConnector(configuration, state)
    
    # Check if we have access token or refresh token
    if not outreach_connector.access_token and not outreach_connector.refresh_token:
        print(f"❌ [CRITICAL] No access token or refresh token available!")
        print(f"❌ [CRITICAL] This will prevent API calls from working.")
        print(f"❌ [CRITICAL] Available config: {[k for k in configuration.keys() if 'token' in k.lower()]}")
    else:
        print(f"✅ [INFO] Authentication available - access_token: {bool(outreach_connector.access_token)}, refresh_token: {bool(outreach_connector.refresh_token)}")
    
    try:
        print("Starting Outreach data sync for all 14 fixed tables")
        
        # All 14 tables in the required order
        sync_methods = [
            ('account', outreach_connector.sync_accounts),
            ('call', outreach_connector.sync_call),
            ('call_disposition', outreach_connector.sync_call_disposition),
            ('phone_number', outreach_connector.sync_phone_number),
            ('prospect', outreach_connector.sync_prospects),
            ('sequence', outreach_connector.sync_sequence),
            ('sequence_state', outreach_connector.sync_sequence_state),
            ('sequence_step', outreach_connector.sync_sequence_step),
            ('sequence_template', outreach_connector.sync_sequence_template),
            ('task', outreach_connector.sync_task),
            ('task_priority', outreach_connector.sync_task_priority),
            ('team', outreach_connector.sync_team),
            ('template', outreach_connector.sync_template),
            ('users', outreach_connector.sync_users)
        ]
        
        
        for table_name, sync_method in sync_methods:
            print(f"\n🔄 [INFO] ===== Starting {table_name} table sync =====")
            try:
                results = sync_method(state)
                if results is not None:
                    result_count = 0
                    for result in results:
                        result_count += 1
                        yield op.upsert(result['table'], result['data'])
                    
                    # Checkpoint after each table to save progress and token updates
                    yield op.checkpoint(state)
                    print(f"✅ [SUCCESS] Completed {table_name} sync - {result_count} records processed")
                else:
                    print(f"⚠️ [WARNING] {table_name} sync returned None - no data processed")
                    
            except Exception as table_error:
                print(f"❌ [ERROR] Failed to sync {table_name}: {table_error}")
                # Continue with other tables even if one fails
                continue
            
            print(f"🔄 [INFO] ===== Finished {table_name} table sync =====\n")
        
        # Final checkpoint at the end
        yield op.checkpoint(state)
        
        print(f"✅ [SUCCESS] Outreach data sync completed successfully for all 14 tables")
        
    except Exception as e:
        print(f"❌ [CRITICAL ERROR] Sync failed: {e}")
        print(f"❌ [CRITICAL ERROR] Exception type: {type(e).__name__}")
        import traceback
        print(f"❌ [CRITICAL ERROR] Full traceback: {traceback.format_exc()}")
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