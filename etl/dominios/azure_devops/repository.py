"""Persistencia idempotente (MERGE) de las tablas `devops.*`."""
from etl.dominios.azure_devops.constants import (
    BRANCHES_TABLE,
    COMMITS_TABLE,
    PR_TABLE,
    REPOS_TABLE,
    WORKITEM_TABLE,
)


class AzureDevOpsRepository:
    def __init__(self, cursor):
        self.cursor = cursor

    # ---------------------------------------------------------- repositorios
    def upsert_repo(self, repo: dict):
        repo_id = repo.get("Id")
        if not repo_id:
            return "skip"
        self.cursor.execute(
            f"""
            MERGE {REPOS_TABLE} AS dst
            USING (SELECT ? AS Id) AS src
            ON dst.Id = src.Id
            WHEN MATCHED THEN
                UPDATE SET Nombre = ?, RemoteUrl = ?, RamaPrincipal = ?,
                           ImportadoEn = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN
                INSERT (Id, Nombre, RemoteUrl, RamaPrincipal)
                VALUES (?, ?, ?, ?);
            """,
            repo_id,
            repo.get("Name"), repo.get("RemoteUrl"), repo.get("DefaultBranch"),
            repo_id,
            repo.get("Name"), repo.get("RemoteUrl"), repo.get("DefaultBranch"),
        )
        return "ok"

    # ------------------------------------------------------------- commits
    def upsert_commit(self, commit: dict):
        commit_id = commit.get("CommitId")
        if not commit_id:
            return "skip"
        self.cursor.execute(
            f"""
            MERGE {COMMITS_TABLE} AS dst
            USING (SELECT ? AS Id) AS src
            ON dst.Id = src.Id
            WHEN MATCHED THEN
                UPDATE SET RepositorioId = ?, Autor = ?, AutorCorreo = ?,
                           FechaAutor = ?, Comentario = ?,
                           ImportadoEn = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN
                INSERT (Id, RepositorioId, Autor, AutorCorreo, FechaAutor, Comentario)
                VALUES (?, ?, ?, ?, ?, ?);
            """,
            commit_id,
            commit.get("RepoId"), commit.get("AuthorName"),
            commit.get("AuthorEmail"), commit.get("AuthorDate"),
            commit.get("Comment"),
            commit_id,
            commit.get("RepoId"), commit.get("AuthorName"),
            commit.get("AuthorEmail"), commit.get("AuthorDate"),
            commit.get("Comment"),
        )
        return "ok"

    # ---------------------------------------------------- solicitudes de cambio
    def upsert_pr(self, pr: dict):
        pr_id = pr.get("PullRequestId")
        if not pr_id:
            return "skip"
        self.cursor.execute(
            f"""
            MERGE {PR_TABLE} AS dst
            USING (SELECT ? AS Id) AS src
            ON dst.Id = src.Id
            WHEN MATCHED THEN
                UPDATE SET RepositorioId = ?, Titulo = ?, Estado = ?,
                           CreadoPor = ?, FechaCreacion = ?, FechaCierre = ?,
                           EstadoFusion = ?, RamaOrigen = ?, RamaDestino = ?,
                           CommitFusionId = ?, Url = ?,
                           ImportadoEn = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN
                INSERT (Id, RepositorioId, Titulo, Estado, CreadoPor,
                        FechaCreacion, FechaCierre, EstadoFusion, RamaOrigen,
                        RamaDestino, CommitFusionId, Url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            pr_id,
            pr.get("RepoId"), pr.get("Title"), pr.get("Status"),
            pr.get("CreatedBy"), pr.get("CreationDate"), pr.get("ClosedDate"),
            pr.get("MergeStatus"), pr.get("SourceBranch"), pr.get("TargetBranch"),
            pr.get("MergeCommitId"), pr.get("Url"),
            pr_id,
            pr.get("RepoId"), pr.get("Title"), pr.get("Status"),
            pr.get("CreatedBy"), pr.get("CreationDate"), pr.get("ClosedDate"),
            pr.get("MergeStatus"), pr.get("SourceBranch"), pr.get("TargetBranch"),
            pr.get("MergeCommitId"), pr.get("Url"),
        )
        return "ok"

    # --------------------------------------------------------------- ramas
    def upsert_branch(self, branch: dict):
        repo_id = branch.get("RepoId")
        nombre = branch.get("Name")
        commit_id = branch.get("ObjectId")
        if not (repo_id and nombre and commit_id):
            return "skip"
        self.cursor.execute(
            f"""
            MERGE {BRANCHES_TABLE} AS dst
            USING (SELECT ? AS RepositorioId, ? AS Nombre, ? AS CommitId) AS src
            ON dst.RepositorioId = src.RepositorioId
               AND dst.Nombre = src.Nombre
               AND dst.CommitId = src.CommitId
            WHEN MATCHED THEN
                UPDATE SET UltimoCommitEn = COALESCE(?, UltimoCommitEn),
                           ImportadoEn = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN
                INSERT (RepositorioId, Nombre, CommitId, UltimoCommitEn)
                VALUES (?, ?, ?, ?);
            """,
            repo_id, nombre, commit_id,
            branch.get("UltimoCommitEn"),
            repo_id, nombre, commit_id, branch.get("UltimoCommitEn"),
        )
        return "ok"

    # ---------------------------------------------------- elementos de trabajo
    def upsert_workitem(self, wi: dict):
        wi_id = wi.get("Id")
        if not wi_id:
            return "skip"
        self.cursor.execute(
            f"""
            MERGE {WORKITEM_TABLE} AS dst
            USING (SELECT ? AS Id) AS src
            ON dst.Id = src.Id
            WHEN MATCHED THEN
                UPDATE SET Titulo = ?, Tipo = ?, Estado = ?, Motivo = ?,
                           RutaArea = ?, RutaIteracion = ?, Descripcion = ?,
                           CreadoPor = ?, FechaCreacion = ?, CambiadoPor = ?,
                           FechaCambio = ?, Relaciones = ?, TicketFreshdesk = ?,
                           ImportadoEn = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN
                INSERT (Id, Titulo, Tipo, Estado, Motivo, RutaArea, RutaIteracion,
                        Descripcion, CreadoPor, FechaCreacion, CambiadoPor,
                        FechaCambio, Relaciones, TicketFreshdesk)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            wi_id,
            wi.get("Title"), wi.get("WorkItemType"), wi.get("State"),
            wi.get("Reason"), wi.get("AreaPath"), wi.get("IterationPath"),
            wi.get("Description"), wi.get("CreatedBy"), wi.get("CreatedDate"),
            wi.get("ChangedBy"), wi.get("ChangedDate"), wi.get("Relations"),
            wi.get("TicketFreshdesk"),
            wi_id,
            wi.get("Title"), wi.get("WorkItemType"), wi.get("State"),
            wi.get("Reason"), wi.get("AreaPath"), wi.get("IterationPath"),
            wi.get("Description"), wi.get("CreatedBy"), wi.get("CreatedDate"),
            wi.get("ChangedBy"), wi.get("ChangedDate"), wi.get("Relations"),
            wi.get("TicketFreshdesk"),
        )
        return "ok"
