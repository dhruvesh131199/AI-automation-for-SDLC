# In kickstart/jira_connector.py
import os
import requests
import base64
import json

# --- Configuration ---
JIRA_SERVER = os.environ.get("JIRA_SERVER")
JIRA_API_TOKEN = os.environ.get("JIRA_API_TOKEN")
REVIEWER_EMAIL = os.environ.get("REVIEWER_EMAIL")

def _get_auth_headers():
    """Helper to create the authentication headers."""
    auth_string = f"{REVIEWER_EMAIL}:{JIRA_API_TOKEN}"
    base64_auth_string = base64.b64encode(auth_string.encode()).decode()
    return {
        "Authorization": f"Basic {base64_auth_string}",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

def get_ticket_details(ticket_id: str) -> dict:
    """Fetches details for a Jira ticket using the direct REST API."""
    if not all([JIRA_SERVER, JIRA_API_TOKEN, REVIEWER_EMAIL]):
        return {"error": "Jira environment variables are not fully configured."}
    
    api_url = f"{JIRA_SERVER}/rest/api/3/issue/{ticket_id}"
    headers = _get_auth_headers()

    try:
        response = requests.get(api_url, headers=headers, timeout=10)
        response.raise_for_status()
        issue_data = response.json()
        
        description = ""
        if "fields" in issue_data and "description" in issue_data["fields"] and issue_data["fields"]["description"]:
             try:
                description_content = issue_data["fields"]["description"]["content"]
                description = "\n".join([p["content"][0]["text"] for p in description_content if p.get("content")])
             except (TypeError, IndexError, KeyError):
                description = str(issue_data["fields"]["description"])

        return {
            "id": issue_data.get("key"),
            "summary": issue_data.get("fields", {}).get("summary"),
            "description": description,
            "status": issue_data.get("fields", {}).get("status", {}).get("name")
        }
    except Exception as e:
        return {"error": f"Could not fetch ticket {ticket_id}. Details: {e}"}

# --- Function to Add a Comment ---
def add_comment(ticket_id: str, comment_text: str) -> bool:
    """Adds a comment to a Jira ticket."""
    if not all([JIRA_SERVER, JIRA_API_TOKEN, REVIEWER_EMAIL]):
        print("Error: Jira environment variables not configured. Cannot add comment.")
        return False
    
    api_url = f"{JIRA_SERVER}/rest/api/3/issue/{ticket_id}/comment"
    headers = _get_auth_headers()
    
    # Jira comments use Atlassian Document Format
    payload = {
        "body": {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {
                            "type": "text",
                            "text": comment_text
                        }
                    ]
                }
            ]
        }
    }
    
    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
        print(f"Successfully added comment to {ticket_id}.")
        return True
    except Exception as e:
        print(f"Error adding comment to {ticket_id}: {e}")
        return False
