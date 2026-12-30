import time

from etl.conn.azure_devops_client import AzureDevOpsClient
from etl.conn.db import get_connection
from etl.dominios.azure_devops.constants import (
    SLEEP_BETWEEN_REQUESTS,
)
from etl.dominios.azure_devops.repository import AzureDevOpsRepository
from etl.dominios.azure_devops.schema import ensure_tables


def _parse_date(value: str | None) -> str | None:
    return value or None


class AzureDevOpsImporter:
    def __init__(self, org: str | None = None, pat: str | None = None, project: str | None = None):
        self.client = AzureDevOpsClient(org=org, pat=pat, project=project)
        self.org = self.client.org
        self.project = self.client.project
        self.stats = {}

    def run(self, repos: bool = True, commits: bool = True, prs: bool = True, branches: bool = True):
        print("=" * 60)
        print("IMPORTAR DATOS AZURE DEVOPS")
        print(f"ORGANIZACION: {self.org}")
        print(f"PROYECTO    : {self.project}")
        print("=" * 60)

        conn = get_connection()
        cursor = conn.cursor()

        try:
            print("\nCREANDO/VERIFICANDO TABLAS...")
            ensure_tables(cursor, conn)

            repo_sql = AzureDevOpsRepository(cursor)

            if repos:
                self._import_repos(cursor, conn, repo_sql)

            # Obtener repositorios del proyecto para iterar
            # Los deshabilitados y los vacíos no tienen ramas ni commits que leer.
            repos_data = [
                r for r in self.client.get_repos(project=self.project)
                if r.get("id") and not r.get("isDisabled") and r.get("defaultBranch")
            ]
            repo_ids = [r["id"] for r in repos_data]

            if branches:
                self._import_branches(cursor, conn, repo_sql, repos_data)

            if commits:
                self._import_commits(cursor, conn, repo_sql, repo_ids)

            if prs:
                self._import_prs(cursor, conn, repo_sql, repo_ids)

            self._print_summary()

        finally:
            cursor.close()
            conn.close()

    def _import_repos(self, cursor, conn, repo_sql: AzureDevOpsRepository):
        print("\n" + "-" * 40)
        print("REPOSITORIOS")
        print("-" * 40)

        repos = self.client.get_repos(project=self.project)
        print(f"ENCONTRADOS: {len(repos)}")

        procesados = 0
        errores = 0
        for r in repos:
            repo_data = {
                "Id": r.get("id"),
                "Name": r.get("name"),
                "RemoteUrl": r.get("remoteUrl"),
                "DefaultBranch": r.get("defaultBranch"),
            }
            try:
                repo_sql.upsert_repo(repo_data)
                procesados += 1
            except Exception as e:
                errores += 1
                print(f"  ERROR REPO {r.get('name')}: {e}")

        conn.commit()
        self.stats["repositorios"] = (procesados, errores)
        print(f"REPOSITORIOS OK: {procesados} procesados, {errores} errores")

    def _import_branches(self, cursor, conn, repo_sql: AzureDevOpsRepository, repos_data: list):
        print("\n" + "-" * 40)
        print("BRANCHES")
        print("-" * 40)

        procesados = 0
        errores = 0
        fallidos = 0
        for r in repos_data:
            repo_id = r.get("id")
            repo_name = r.get("name")
            print(f"  REPO: {repo_name}")

            try:
                fechas = self._get_branch_dates(repo_id)
                branches = self._get_branches(repo_id)
            except RuntimeError as e:
                errores += 1
                fallidos += 1
                print(f"    ERROR {e}")
                continue
            for b in branches:
                ref_name = b.get("name", "")
                if not ref_name.startswith("refs/heads/"):
                    continue
                clean_name = ref_name.replace("refs/heads/", "")
                branch_data = {
                    "ObjectId": b.get("objectId"),
                    "RepoId": repo_id,
                    "Name": clean_name,
                    "UltimoCommitEn": fechas.get(clean_name),
                }
                try:
                    repo_sql.upsert_branch(branch_data)
                    procesados += 1
                except Exception as e:
                    errores += 1
                    print(f"    ERROR BRANCH {clean_name}: {e}")

            time.sleep(SLEEP_BETWEEN_REQUESTS)

        conn.commit()
        self._exigir_alguno(repos_data, fallidos)
        self.stats["branches"] = (procesados, errores)
        print(f"BRANCHES OK: {procesados} procesados, {errores} errores")

    def _import_commits(self, cursor, conn, repo_sql: AzureDevOpsRepository, repo_ids: list):
        print("\n" + "-" * 40)
        print("COMMITS (ultimos 100 por repo)")
        print("-" * 40)

        procesados = 0
        errores = 0
        fallidos = 0
        for repo_id in repo_ids:
            print(f"  REPO: {repo_id}")
            try:
                commits = self._get_commits(repo_id, top=100)
            except RuntimeError as e:
                errores += 1
                fallidos += 1
                print(f"    ERROR {e}")
                continue
            for c in commits:
                author = c.get("author", {})
                commit_data = {
                    "CommitId": c.get("commitId"),
                    "RepoId": repo_id,
                    "AuthorName": author.get("name"),
                    "AuthorEmail": author.get("email"),
                    "AuthorDate": _parse_date(author.get("date")),
                    "Comment": c.get("comment"),
                }
                try:
                    repo_sql.upsert_commit(commit_data)
                    procesados += 1
                except Exception as e:
                    errores += 1
                    print(f"    ERROR COMMIT {c.get('commitId', '')[:8]}: {e}")

            time.sleep(SLEEP_BETWEEN_REQUESTS)

        conn.commit()
        self._exigir_alguno(repo_ids, fallidos)
        self.stats["commits"] = (procesados, errores)
        print(f"COMMITS OK: {procesados} procesados, {errores} errores")

    def _import_prs(self, cursor, conn, repo_sql: AzureDevOpsRepository, repo_ids: list):
        print("\n" + "-" * 40)
        print("PULL REQUESTS")
        print("-" * 40)

        procesados = 0
        errores = 0
        fallidos = 0
        for repo_id in repo_ids:
            print(f"  REPO: {repo_id}")
            try:
                prs = self._get_prs(repo_id)
            except RuntimeError as e:
                errores += 1
                fallidos += 1
                print(f"    ERROR {e}")
                continue
            for pr in prs:
                creator = pr.get("createdBy", {})
                source_ref = pr.get("sourceRefName", "")
                target_ref = pr.get("targetRefName", "")
                pr_data = {
                    "PullRequestId": pr.get("pullRequestId"),
                    "RepoId": repo_id,
                    "Title": pr.get("title"),
                    "Status": pr.get("status"),
                    "CreatedBy": creator.get("displayName"),
                    "CreationDate": _parse_date(pr.get("creationDate")),
                    "ClosedDate": _parse_date(pr.get("closedDate")),
                    "MergeStatus": pr.get("mergeStatus"),
                    "SourceBranch": source_ref.replace("refs/heads/", ""),
                    "TargetBranch": target_ref.replace("refs/heads/", ""),
                    "MergeCommitId": pr.get("mergeCommitId"),
                    "Url": pr.get("url"),
                }
                try:
                    repo_sql.upsert_pr(pr_data)
                    procesados += 1
                except Exception as e:
                    errores += 1
                    print(f"    ERROR PR {pr.get('pullRequestId')}: {e}")

            time.sleep(SLEEP_BETWEEN_REQUESTS)

        conn.commit()
        self._exigir_alguno(repo_ids, fallidos)
        self.stats["pull_requests"] = (procesados, errores)
        print(f"PR OK: {procesados} procesados, {errores} errores")

    @staticmethod
    def _exigir_alguno(repos: list, fallidos: int) -> None:
        if repos and fallidos == len(repos):
            raise RuntimeError("Azure DevOps falló en todos los repositorios")

    def _leer(self, path: str, params: dict) -> dict:
        response = self.client._get(path, params)
        if response.status_code != 200:
            raise RuntimeError(f"HTTP {response.status_code} en {path}")
        return response.json()

    def _get_branch_dates(self, repo_id: str) -> dict:
        """nombre -> fecha ISO de la punta (endpoint stats/branches)."""
        fechas: dict = {}
        token = None
        while True:
            params = {"api-version": "7.1", "$top": 100}
            if token:
                params["continuationToken"] = token
            datos = self._leer(f"/_apis/git/repositories/{repo_id}/stats/branches", params)
            for b in datos.get("value", []):
                c = b.get("commit") or {}
                fecha = (c.get("committer") or {}).get("date")
                if fecha:
                    fechas[b.get("name")] = fecha
            token = datos.get("continuationToken")
            if not token:
                break
        return fechas

    def _get_branches(self, repo_id: str) -> list:
        url = f"/_apis/git/repositories/{repo_id}/refs"
        return self._leer(url, {"filter": "heads", "api-version": "7.1"}).get("value", [])

    def _get_commits(self, repo_id: str, top: int = 100) -> list:
        url = f"/_apis/git/repositories/{repo_id}/commits"
        return self._leer(url, {"$top": top, "api-version": "7.1"}).get("value", [])

    def _get_prs(self, repo_id: str) -> list:
        url = f"/_apis/git/repositories/{repo_id}/pullrequests"
        return self._leer(url, {"statusFilter": "all", "api-version": "7.1"}).get("value", [])

    def _print_summary(self):
        print("\n" + "=" * 60)
        print("IMPORTACION FINALIZADA")
        print("=" * 60)
        for tabla, (ok, err) in self.stats.items():
            print(f"  {tabla:20s}: {ok:5d} OK, {err:3d} ERRORES")
        print("=" * 60)
