-- =============================================================================
-- 001_esquema_devops.sql
-- Esquema `devops`: espejo de Azure DevOps (repos, commits, PRs, ramas,
-- work items e iteraciones). Idempotente. Equivale a ensure_tables() del ETL.
-- =============================================================================

IF SCHEMA_ID('devops') IS NULL
    EXEC('CREATE SCHEMA devops');
GO

IF OBJECT_ID('devops.Repositorio', 'U') IS NULL
BEGIN
    CREATE TABLE devops.Repositorio
    (
        Id            VARCHAR(64)  NOT NULL PRIMARY KEY,
        Nombre        VARCHAR(100) NOT NULL,
        RemoteUrl     NVARCHAR(300) NULL,
        RamaPrincipal VARCHAR(100) NULL,
        ImportadoEn   DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME()
    );
END
GO

IF OBJECT_ID('devops.Confirmacion', 'U') IS NULL
BEGIN
    CREATE TABLE devops.Confirmacion
    (
        Id            VARCHAR(64) NOT NULL PRIMARY KEY,
        RepositorioId VARCHAR(64) NOT NULL
                      CONSTRAINT FK_devops_Confirmacion_Repositorio
                      REFERENCES devops.Repositorio(Id),
        Autor         NVARCHAR(120) NULL,
        AutorCorreo   VARCHAR(200)  NULL,
        FechaAutor    DATETIME2(3)  NULL,
        Comentario    NVARCHAR(MAX) NULL,
        ImportadoEn   DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
    );
END
GO

IF OBJECT_ID('devops.SolicitudCambio', 'U') IS NULL
BEGIN
    CREATE TABLE devops.SolicitudCambio
    (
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
    );
END
GO

IF OBJECT_ID('devops.Rama', 'U') IS NULL
BEGIN
    CREATE TABLE devops.Rama
    (
        Id             INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        RepositorioId  VARCHAR(64)  NOT NULL
                       CONSTRAINT FK_devops_Rama_Repositorio
                       REFERENCES devops.Repositorio(Id),
        Nombre         VARCHAR(200) NOT NULL,
        CommitId       VARCHAR(64)  NOT NULL,
        UltimoCommitEn DATETIME2(3) NULL,
        ImportadoEn    DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
        CONSTRAINT UQ_devops_Rama_Tip UNIQUE (RepositorioId, Nombre, CommitId)
    );
END
GO

IF OBJECT_ID('devops.ElementoTrabajo', 'U') IS NULL
BEGIN
    CREATE TABLE devops.ElementoTrabajo
    (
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
    );
END
GO

IF OBJECT_ID('devops.Iteracion', 'U') IS NULL
BEGIN
    CREATE TABLE devops.Iteracion
    (
        Id           INT NOT NULL PRIMARY KEY,
        Ruta         NVARCHAR(200) NOT NULL,
        Nombre       NVARCHAR(120) NOT NULL,
        Version      VARCHAR(30)   NULL,
        VersionClave VARCHAR(30)   NULL,
        FechaInicio  DATE          NULL,
        FechaFin     DATE          NULL,
        ImportadoEn  DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
    );
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_devops_Rama_Commit' AND object_id = OBJECT_ID('devops.Rama'))
    CREATE INDEX IX_devops_Rama_Commit ON devops.Rama(CommitId);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_devops_Confirmacion_RepoFecha' AND object_id = OBJECT_ID('devops.Confirmacion'))
    CREATE INDEX IX_devops_Confirmacion_RepoFecha ON devops.Confirmacion(RepositorioId, FechaAutor);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_devops_ElementoTrabajo_Ticket' AND object_id = OBJECT_ID('devops.ElementoTrabajo'))
    CREATE INDEX IX_devops_ElementoTrabajo_Ticket ON devops.ElementoTrabajo(TicketFreshdesk);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_devops_ElementoTrabajo_Estado' AND object_id = OBJECT_ID('devops.ElementoTrabajo'))
    CREATE INDEX IX_devops_ElementoTrabajo_Estado ON devops.ElementoTrabajo(Tipo, Estado);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_devops_Iteracion_VersionClave' AND object_id = OBJECT_ID('devops.Iteracion'))
    CREATE INDEX IX_devops_Iteracion_VersionClave ON devops.Iteracion(VersionClave);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UQ_devops_Iteracion_Ruta' AND object_id = OBJECT_ID('devops.Iteracion'))
    CREATE UNIQUE INDEX UQ_devops_Iteracion_Ruta ON devops.Iteracion(Ruta);
GO
