#intended for local testing of jira integration, outside of main app (streamlit)

from dotenv import load_dotenv
load_dotenv()

from integrations.jira_client import create_workflow_ticket
import os

proj = os.getenv('JIRA_PROJECT_KEY') or 'KAN'

try:
    res = create_workflow_ticket(
        project_key=proj,
        intent='Test ticket from DevAug integration run',
        tasks=['Verify JIRA integration', 'No-op'],
        workflow_id='devaug-test'
    )
    print('create_workflow_ticket returned ->', res)
except Exception as e:
    print('Exception while creating ticket:', e)
