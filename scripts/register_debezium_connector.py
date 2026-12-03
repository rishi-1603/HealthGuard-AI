#!/usr/bin/env python3
"""
Register Debezium PostgreSQL connector for HealthGuard EHR CDC.

Run after docker-compose is up and Debezium Connect is healthy.
"""

import json
import os
import sys
import time
import requests
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pipeline.config import PipelineConfig


def wait_for_debezium(base_url: str = "http://localhost:8083", timeout: int = 120) -> bool:
    """Wait for Debezium Connect to be ready."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            resp = requests.get(f"{base_url}/", timeout=5)
            if resp.status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(2)
    return False


def register_connector(config_path: str, base_url: str = "http://localhost:8083") -> bool:
    """Register Debezium connector from config file."""
    with open(config_path) as f:
        config = json.load(f)

    # Substitute environment variables
    config_str = json.dumps(config)
    for key, value in os.environ.items():
        config_str = config_str.replace(f"${{{key}}}", value)
    config = json.loads(config_str)

    connector_name = config["name"]
    url = f"{base_url}/connectors"

    # Check if connector already exists
    try:
        resp = requests.get(f"{base_url}/connectors/{connector_name}", timeout=10)
        if resp.status_code == 200:
            print(f"Connector '{connector_name}' already exists")
            # Check if config matches
            existing = resp.json()
            if existing.get("config") == config["config"]:
                print("Configuration matches, no update needed")
                return True
            else:
                print("Configuration differs, updating...")
                # Delete and recreate
                requests.delete(f"{base_url}/connectors/{connector_name}", timeout=10)
                time.sleep(2)
        elif resp.status_code != 404:
            print(f"Error checking connector: {resp.status_code} {resp.text}")
            return False
    except requests.RequestException as e:
        print(f"Error checking connector: {e}")
        return False

    # Create connector
    print(f"Creating connector '{connector_name}'...")
    resp = requests.post(url, json=config, timeout=30)
    if resp.status_code in (200, 201):
        print(f"Connector '{connector_name}' created successfully")
        return True
    else:
        print(f"Failed to create connector: {resp.status_code} {resp.text}")
        return False


def check_connector_status(base_url: str = "http://localhost:8083", connector_name: str = "healthguard-ehr-connector") -> bool:
    """Check connector status."""
    try:
        resp = requests.get(f"{base_url}/connectors/{connector_name}/status", timeout=10)
        if resp.status_code == 200:
            status = resp.json()
            print(f"Connector state: {status['connector']['state']}")
            print(f"Tasks: {len(status['tasks'])}")
            for task in status["tasks"]:
                print(f"  Task {task['id']}: {task['state']} - {task.get('trace', 'OK')}")
            return status["connector"]["state"] == "RUNNING"
    except requests.RequestException as e:
        print(f"Error checking status: {e}")
    return False


def main():
    config = PipelineConfig()
    config_path = Path(__file__).resolve().parent.parent / "config" / "debezium" / "connector-config.json"

    print("Waiting for Debezium Connect...")
    if not wait_for_debezium():
        print("ERROR: Debezium Connect not ready")
        return 1

    print("Registering Debezium connector...")
    if not register_connector(str(config_path)):
        print("ERROR: Failed to register connector")
        return 1

    print("Checking connector status...")
    time.sleep(5)  # Give it time to start
    if not check_connector_status():
        print("WARNING: Connector not in RUNNING state yet")
        # This is OK, it might still be starting

    print("Connector registration complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())