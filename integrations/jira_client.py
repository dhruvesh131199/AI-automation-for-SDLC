import os
import requests
from dotenv import load_dotenv

load_dotenv()

class JiraClient:
    """
    Minimal Jira client to fetch issue descriptions.
    """

    def __init__(self):
        self.base_url = os.getenv("JIRA_BASE_URL")
        self.email = os.getenv("JIRA_EMAIL")
        self.api_token = os.getenv("JIRA_API_TOKEN")

        if not all([self.base_url, self.email, self.api_token]):
            raise RuntimeError("Jira environment variables are not fully set")

        self.auth = (self.email, self.api_token)
        self.headers = {
            "Accept": "application/json"
        }

    def fetch_ticket_description(self, ticket_key: str) -> str:
        if not ticket_key:
            raise ValueError("ticket_key cannot be empty")

        url = f"{self.base_url}/rest/api/3/issue/{ticket_key}"

        resp = requests.get(url, headers=self.headers, auth=self.auth)

        if resp.status_code != 200:
            raise RuntimeError(
                f"Failed to fetch Jira ticket {ticket_key}: "
                f"{resp.status_code} - {resp.text}"
            )

        data = resp.json()

        # Jira description is nested (ADF format)
        description = self._extract_plain_text(data)

        print("######################################################")
        print(f"Fetched description for the ticket: {ticket_key}")
        print(description)

        if not description:
            raise RuntimeError("Ticket description is empty or unsupported format")

        return description

    @staticmethod
    def _extract_plain_text(issue_json: dict) -> str:
        """
        Extract plain text from Jira ADF description.
        """
        desc = issue_json.get("fields", {}).get("description")
        if not desc:
            return ""

        texts = []

        def walk(node):
            if isinstance(node, dict):
                if node.get("type") == "text":
                    texts.append(node.get("text", ""))
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for i in node:
                    walk(i)

        walk(desc)
        return "\n".join(texts).strip()
    

if __name__ == "__main__":
    # Simple test
    jira = JiraClient()
    ticket_key = "SUP-1"  # Replace with a valid ticket key
    description = jira.fetch_ticket_description(ticket_key)
    print("Ticket Description:")
    print(description)
