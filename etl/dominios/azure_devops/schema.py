"""DDL de las tablas `devops.*` (crea lo que falte).

Las tablas viven en el esquema `devops`.
"""
from etl.dominios.azure_devops.constants import (
    BRANCHES_TABLE,
    COMMITS_TABLE,
    ITERACION_TABLE,
    PR_TABLE,
    REPOS_TABLE,
    WORKITEM_TABLE,
)


def ensure_tables(cursor, conn):
    cursor.execute("IF SCHEMA_ID('devops') IS NULL EXEC('CREATE SCHEMA devops')")

    ddl = {
        REPOS_TABLE: """
            Id            VARCHAR(64)  NOT NULL PRIMARY KEY,
            Nombre        VARCHAR(100) NOT NULL,
            RemoteUrl     NVARCHAR(300) NULL,
            RamaPrincipal VARCHAR(100) NULL,
            ImportadoEn   DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME()
        """,
        COMMITS_TABLE: """
            Id            VARCHAR(64) NOT NULL PRIMARY KEY,
            RepositorioId VARCHAR(64) NOT NULL
                          CONSTRAINT FK_devops_Confirmacion_Repositorio
                          REFERENCES devops.Repositorio(Id),
            Autor         NVARCHAR(120) NULL,
            AutorCorreo   VARCHAR(200)  NULL,
            FechaAutor    DATETIME2(3)  NULL,
            Comentario    NVARCHAR(MAX) NULL,
            ImportadoEn   DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
        """,
        PR_TABLE: """
            Id             INT NOT NULL PRIMARY KEY,
            RepositorioId  VARCHAR(64) NOT NULL
                           CONSTRAINT FK_devops_SolicitudCambio_Repositorio
                           REFERENCES devops.Repositorio(Id),
            Titulo         NVARCHAR(400) NULL,
            Estado         VARCHAR(20)   NULL,
            CreadoPor      NVARCHAR(200) NULL,
            FechaCreacion  DATETIME2(3)  NULL,
            FechaCierre    DATETIME2(3)  NULL,
            EstadoFusion   VARCHAR(40)   NULL,
            RamaOrigen     VARCHAR(200)  NULL,
            RamaDestino    VARCHAR(200)  NULL,
            CommitFusionId VARCHAR(64)   NULL,
            Url            NVARCHAR(400) NULL,
            ImportadoEn    DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
        """,
        BRANCHES_TABLE: """
            Id             INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
            RepositorioId  VARCHAR(64)  NOT NULL
                           CONSTRAINT FK_devops_Rama_Repositorio
                           REFERENCES devops.Repositorio(Id),
            Nombre         VARCHAR(200) NOT NULL,
            CommitId       VARCHAR(64)  NOT NULL,
            UltimoCommitEn DATETIME2(3) NULL,
            ImportadoEn    DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
            CONSTRAINT UQ_devops_Rama_Tip UNIQUE (RepositorioId, Nombre, CommitId)
        """,
        WORKITEM_TABLE: """
            Id              INT NOT NULL PRIMARY KEY,
            Titulo          NVARCHAR(400) NOT NULL,
            Tipo            VARCHAR(40)   NOT NULL,
            Estado          VARCHAR(40)   NOT NULL,
            Motivo          VARCHAR(100)  NULL,
            RutaArea        NVARCHAR(200) NOT NULL,
            RutaIteracion   NVARCHAR(200) NOT NULL,
            Descripcion     NVARCHAR(MAX) NULL,
            CreadoPor       NVARCHAR(120) NOT NULL,
            FechaCreacion   DATETIME2(3)  NOT NULL,
            CambiadoPor     NVARCHAR(120) NOT NULL,
            FechaCambio     DATETIME2(3)  NOT NULL,
            Relaciones      NVARCHAR(MAX) NULL,
            TicketFreshdesk BIGINT        NULL,
            ImportadoEn     DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
        """,
        ITERACION_TABLE: """
            Id           INT NOT NULL PRIMARY KEY,
            Ruta         NVARCHAR(200) NOT NULL,
            Nombre       NVARCHAR(120) NOT NULL,
            Version      VARCHAR(30)   NULL,
            VersionClave VARCHAR(30)   NULL,
            FechaInicio  DATE          NULL,
            FechaFin     DATE          NULL,
            ImportadoEn  DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
        """,
    }

    for tabla, cuerpo in ddl.items():
        cursor.execute(
            f"IF OBJECT_ID('{tabla}', 'U') IS NULL CREATE TABLE {tabla} ({cuerpo})"
        )

    indices = [
        ("IX_devops_Rama_Commit", BRANCHES_TABLE, "(CommitId)"),
        ("IX_devops_Confirmacion_RepoFecha", COMMITS_TABLE, "(RepositorioId, FechaAutor)"),
        ("IX_devops_ElementoTrabajo_Ticket", WORKITEM_TABLE, "(TicketFreshdesk)"),
        ("IX_devops_ElementoTrabajo_Estado", WORKITEM_TABLE, "(Tipo, Estado)"),
        ("IX_devops_Iteracion_VersionClave", ITERACION_TABLE, "(VersionClave)"),
    ]
    for nombre, tabla, columnas in indices:
        cursor.execute(
            f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = '{nombre}' "
            f"AND object_id = OBJECT_ID('{tabla}')) "
            f"CREATE INDEX {nombre} ON {tabla}{columnas}"
        )

    cursor.execute(
        "IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UQ_devops_Iteracion_Ruta' "
        "AND object_id = OBJECT_ID('devops.Iteracion')) "
        "CREATE UNIQUE INDEX UQ_devops_Iteracion_Ruta ON devops.Iteracion(Ruta)"
    )

    conn.commit()
