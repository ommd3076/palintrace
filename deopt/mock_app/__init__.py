"""Mock patient-records application used as the benchmark target."""

from deopt.mock_app.app import create_app
from deopt.mock_app.db import seed_db
from deopt.mock_app.workspace import Workspace, WorkspaceRegistry

__all__ = ["Workspace", "WorkspaceRegistry", "create_app", "seed_db"]
