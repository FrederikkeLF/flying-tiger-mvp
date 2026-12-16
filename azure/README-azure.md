# Testserver i Azure

Tilføjelserne er mapperne `azure/` og `ui/`:

- `docker-compose.azure.yml` – tilføjer Caddy, som giver HTTPS og sender trafik videre til API'et.
- `Caddyfile` – Caddys opsætning.
- `setup.sh` – opretter `.env` med nye tilfældige adgangskoder og starter alle seks containere.

- `ui/index.html` – medarbejdersiden. Den bruger kun det eksisterende API (GET /submissions, POST /submissions/{id}/approve og /reject, POST /submissions). "Rediger" sender de rettede data ind som en ny indsendelse og afviser den oprindelige, fordi API'et ikke har et redigeringsendpoint.

Alle andre filer er uændrede. `.env` med gruppens lokale adgangskoder er **ikke** med i kopien.

## Sådan kører det
- Server: Ubuntu (Standard_B2s_v2) i Azure, region Austria East, på Azure for Students.
- Adresse: https://flyingtiger-mvp-16778.austriaeast.cloudapp.azure.com/docs
- Testkunder åbner `https://<dns-navn>/docs` (Swagger).
- Medarbejdersiden: `https://<dns-navn>/medarbejder/` – liste over produkter til review med Godkend, Afvis og Rediger.
- Medarbejderfunktioner (godkend, afvis, review-kø) kræver login: brugernavn `reviewer`, password står i `.env` på serveren.
- Kun port 80/443 (web) og 22 (SSH med nøgle) er åbne. MySQL og mock-systemerne er ikke tilgængelige udefra.

## Begrænsninger
- Endpoints til indsendelse af produktdata kræver ikke login (som i den lokale version). Data er syntetiske.
- Sluk serveren, når den ikke bruges (se nedenfor).

## Nyttige kommandoer (i Azure Cloud Shell)
- Se login til medarbejderfunktioner:
  `az vm run-command invoke -g flying-tiger-rg -n flying-tiger-vm --command-id RunShellScript --scripts "grep REVIEW /home/azureuser/flying-tiger-mvp-azure/.env"`
- Sluk serveren (sparer kredit): `az vm deallocate -g flying-tiger-rg -n flying-tiger-vm`
- Tænd serveren igen: `az vm start -g flying-tiger-rg -n flying-tiger-vm` (containerne starter selv)
- Slet det hele: `az group delete -n flying-tiger-rg`
