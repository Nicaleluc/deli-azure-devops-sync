import base64
import time

import requests

from config.settings import (
    AZURE_DEVOPS_ORG,
    AZURE_DEVOPS_PAT,
    AZURE_DEVOPS_PROJECT,
)
from etl.dominios.azure_devops.constants import (
    REQUEST_TIMEOUT,
    SLEEP_BETWEEN_REQUESTS,
)


class AzureDevOpsClient:
    """Cliente HTTP para la API REST de Azure DevOps (Git Repositories)."""

    def __init__(
        self,
        org: str | None = None,
        pat: str | None = None,
        project: str | None = None,
        timeout: int = REQUEST_TIMEOUT,
    ):
        self.org = (org or AZURE_DEVOPS_ORG).rstrip("/")
        self.pat = pat or AZURE_DEVOPS_PAT
        self.project = project or AZURE_DEVOPS_PROJECT
        self.timeout = timeout
        self._base_url = f"https://dev.azure.com/{self.org}"

    def _auth_header(self) -> dict:
        token = base64.b64encode(f":{self.pat}".encode()).decode()
        return {
            "Authorization": f"Basic {token}",
            "Content-Type": "application/json",
        }

    def _get(self, path: str, params: dict | None = None) -> requests.Response:
        url = f"{self._base_url}{path}"
        response = requests.get(
            url,
            headers=self._auth_header(),
            params=params or {},
            timeout=self.timeout,
        )
        return response

    def get_repos(self, project: str | None = None) -> list[dict]:
        """Obtiene todos los repositorios Git del proyecto."""
        proj = project or self.project
        path = f"/{proj}/_apis/git/repositories"
        params = {"api-version": "7.1"}
        response = self._get(path, params)

        if response.status_code != 200:
            raise RuntimeError(
                f"Azure DevOps no devolvió los repositorios: HTTP {response.status_code}"
            )

        data = response.json()
        return data.get("value", [])
