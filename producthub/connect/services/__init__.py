"""
Service registry — all available connectors.

To add a new service, import it here and add to AVAILABLE_SERVICES.
"""

from producthub.connect.services.jira import JiraService
from producthub.connect.services.intercom import IntercomService
from producthub.connect.services.google_sheets import GoogleSheetsService

# Order matters — this is the order shown in the selection menu
AVAILABLE_SERVICES = [
    JiraService(),
    IntercomService(),
    GoogleSheetsService(),
]

SERVICE_MAP = {s.name: s for s in AVAILABLE_SERVICES}
