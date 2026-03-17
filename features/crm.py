# CRM integration module (stub)

import os
import requests


def sync_lead_to_crm(lead_data):
    # Example: HubSpot CRM integration
    hubspot_api_key = os.getenv("HUBSPOT_API_KEY")
    if not hubspot_api_key:
        print("No HubSpot API key set.")
        return False
    url = f"https://api.hubapi.com/crm/v3/objects/contacts?hapikey={hubspot_api_key}"
    data = {
        "properties": {
            "firstname": lead_data.get("name", ""),
            "phone": lead_data.get("phone", ""),
            "zip": lead_data.get("zip", ""),
            "status": lead_data.get("status", ""),
            "notes": lead_data.get("ai_notes", ""),
        }
    }
    try:
        resp = requests.post(url, json=data, timeout=10)
        return resp.status_code == 201
    except requests.RequestException as e:
        print(f"CRM sync error: {e}")
        return False
