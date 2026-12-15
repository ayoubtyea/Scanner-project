# Over 1.5 Scanner – setup

1. Create a free account at https://dashboard.api-football.com and copy your API key.
2. On GitHub, create a new public repository and upload ALL files from this folder (keep the folder structure, including the hidden `.github` folder).
3. Repo > Settings > Secrets and variables > Actions > New repository secret
   Name: `API_FOOTBALL_KEY`  Value: your key.
4. Repo > Settings > Actions > General > Workflow permissions > "Read and write permissions" > Save.
5. Repo > Actions > "Daily match scan" > Run workflow. Read the log to see how many matches passed.
6. Repo > Settings > Pages > Deploy from branch > `main` / root > Save.
7. Your site: https://YOUR-USERNAME.github.io/REPO-NAME/ . It refreshes every day at 06:00 UTC.

Change filters or leagues at the top of `scripts/update.py`.
