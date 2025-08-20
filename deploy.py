#!/usr/bin/env python3
"""
Fivetran Connector Deployment Script

This script provides programmatic deployment of the Outreach connector
to Fivetran using the fivetran CLI tool.

Usage:
    python deploy.py --connection "outreach-acme" --destination "my_warehouse"
    python deploy.py --config config/production.json
    python deploy.py --dry-run  # Test without deploying
"""

import subprocess
import os
import json
import tempfile
import argparse
import sys
from typing import Dict, Any, Tuple, Optional
from pathlib import Path

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()  # This loads .env into os.environ
except ImportError:
    pass  # Silently continue if python-dotenv is not installed


class FivetranDeployer:
    """Handles programmatic deployment of Fivetran connectors."""
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize deployer with API key."""
        self.api_key = api_key or os.getenv("FIVETRAN_API_KEY")
        if not self.api_key:
            raise ValueError("FIVETRAN_API_KEY environment variable must be set")
    
    def validate_config(self, config: Dict[str, Any]) -> bool:
        """Validate connector configuration."""
        required_fields = ["client_id", "client_secret"]
        
        for field in required_fields:
            if not config.get(field):
                print(f"❌ Missing required field: {field}")
                return False
        
        # Validate boolean fields
        boolean_fields = [
            "sync_prospects", "sync_accounts", "sync_opportunities", 
            "sync_activities", "sync_sequences", "include_custom_fields",
            "sync_emails", "sync_calls", "sync_tasks"
        ]
        
        for field in boolean_fields:
            if field in config and config[field] not in ["true", "false", True, False]:
                print(f"❌ Field {field} must be 'true' or 'false', got: {config[field]}")
                return False
        
        # Validate integer fields
        integer_fields = ["page_size", "rate_limit_requests_per_minute", "max_records_per_table"]
        for field in integer_fields:
            if field in config:
                try:
                    int(config[field])
                except ValueError:
                    print(f"❌ Field {field} must be an integer, got: {config[field]}")
                    return False
        
        print("✅ Configuration validation passed")
        return True
    
    def load_config_template(self, template_path: str = "deploy_config_example.json") -> Dict[str, Any]:
        """Load configuration template and merge with environment variables."""
        try:
            with open(template_path, 'r') as f:
                config = json.load(f)
        except FileNotFoundError:
            print(f"❌ Configuration template not found: {template_path}")
            sys.exit(1)
        
        # Override with environment variables if available
        env_mappings = {
            "OUTREACH_CLIENT_ID": "client_id",
            "OUTREACH_CLIENT_SECRET": "client_secret",
            "OUTREACH_ACCESS_TOKEN": "access_token",
            "OUTREACH_REFRESH_TOKEN": "refresh_token"
        }
        
        for env_var, config_key in env_mappings.items():
            if os.getenv(env_var):
                config[config_key] = os.getenv(env_var)
                print(f"✅ Using {config_key} from environment variable")
        
        return config
    
    def create_temp_config(self, config: Dict[str, Any]) -> str:
        """Create temporary configuration file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config, f, indent=2)
            return f.name
    
    def deploy(self, 
               connection_name: str, 
               destination: str, 
               config: Dict[str, Any],
               force: bool = True,
               dry_run: bool = False) -> Tuple[bool, str, str]:
        """Deploy connector to Fivetran."""
        
        if not self.validate_config(config):
            return False, "", "Configuration validation failed"
        
        temp_config = self.create_temp_config(config)
        
        try:
            cmd = [
                "fivetran", "deploy",
                "--connection", connection_name,
                "--destination", destination,
                "--configuration", temp_config
            ]
            
            if force:
                cmd.append("--force")
            
            print(f"🚀 Deploying connector: {connection_name}")
            print(f"📊 Destination: {destination}")
            print(f"⚙️  Configuration: {len(config)} parameters")
            
            if dry_run:
                print("🔍 DRY RUN - Command that would be executed:")
                print(" ".join(cmd))
                return True, "Dry run completed", ""
            
            env = os.environ.copy()
            env["FIVETRAN_API_KEY"] = self.api_key
            
            print("⏳ Executing deployment...")
            res = subprocess.run(
                cmd, 
                env=env, 
                capture_output=True, 
                text=True, 
                timeout=300
            )
            
            if res.returncode == 0:
                print("✅ Deployment successful!")
                if res.stdout:
                    print(f"📝 Output: {res.stdout}")
            else:
                print("❌ Deployment failed!")
                if res.stderr:
                    print(f"🔥 Error: {res.stderr}")
            
            return res.returncode == 0, res.stdout, res.stderr
            
        except subprocess.TimeoutExpired:
            return False, "", "Deployment timed out after 5 minutes"
        except FileNotFoundError:
            return False, "", "fivetran CLI not found. Please install: pip install fivetran-connector-sdk"
        except Exception as e:
            return False, "", f"Unexpected error: {str(e)}"
        finally:
            # Cleanup temporary config file
            try:
                os.unlink(temp_config)
            except OSError:
                pass


def main():
    """Main entry point for CLI usage."""
    parser = argparse.ArgumentParser(description="Deploy Fivetran Outreach Connector")
    parser.add_argument("--connection", required=True, help="Fivetran connection name")
    parser.add_argument("--destination", required=True, help="Fivetran destination name")
    parser.add_argument("--config", help="Path to configuration file (default: deploy_config_example.json)")
    parser.add_argument("--dry-run", action="store_true", help="Show command without executing")
    parser.add_argument("--no-force", action="store_true", help="Don't use --force flag")
    
    args = parser.parse_args()
    
    try:
        deployer = FivetranDeployer()
        
        # Load configuration
        config_path = args.config or "deploy_config_example.json"
        config = deployer.load_config_template(config_path)
        
        # Deploy
        success, stdout, stderr = deployer.deploy(
            connection_name=args.connection,
            destination=args.destination,
            config=config,
            force=not args.no_force,
            dry_run=args.dry_run
        )
        
        if not success and not args.dry_run:
            print(f"\n❌ Deployment failed!")
            if stderr:
                print(f"Error details: {stderr}")
            sys.exit(1)
        
        print("\n🎉 Script completed successfully!")
        
    except KeyboardInterrupt:
        print("\n⏹️  Deployment cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()