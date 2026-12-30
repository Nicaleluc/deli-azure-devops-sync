"""CLI para importar repositorios, ramas, commits y PRs a las tablas `devops.*`.

Uso:
    py -u -m cli.importar_azure_devops                        # todo
    py -u -m cli.importar_azure_devops --solo repositorios    # solo repos
    py -u -m cli.importar_azure_devops --solo commits         # solo commits
    py -u -m cli.importar_azure_devops --solo branches        # solo branches
    py -u -m cli.importar_azure_devops --solo prs             # solo PRs

Requiere en .env:
    AZURE_DEVOPS_ORG, AZURE_DEVOPS_PAT, AZURE_DEVOPS_PROJECT
"""
import argparse

from etl.dominios.azure_devops.importer import AzureDevOpsImporter


def run(
    org: str | None = None,
    pat: str | None = None,
    project: str | None = None,
    solo: str | None = None,
):
    importar = AzureDevOpsImporter(org=org, pat=pat, project=project)

    if solo == "repositorios":
        importar.run(repos=True, commits=False, prs=False, branches=False)
    elif solo == "commits":
        importar.run(repos=False, commits=True, prs=False, branches=False)
    elif solo == "branches":
        importar.run(repos=False, commits=False, prs=False, branches=True)
    elif solo == "prs":
        importar.run(repos=False, commits=False, prs=True, branches=False)
    else:
        importar.run()


def main():
    parser = argparse.ArgumentParser(description="Importar datos de Azure DevOps")
    parser.add_argument("--org", type=str, help="Organización de Azure DevOps")
    parser.add_argument("--pat", type=str, help="Personal Access Token")
    parser.add_argument("--project", type=str, help="Proyecto de Azure DevOps")
    parser.add_argument(
        "--solo",
        choices=["repositorios", "commits", "branches", "prs"],
        help="Importar solo una tabla específica",
    )
    args = parser.parse_args()

    run(org=args.org, pat=args.pat, project=args.project, solo=args.solo)


if __name__ == "__main__":
    main()
