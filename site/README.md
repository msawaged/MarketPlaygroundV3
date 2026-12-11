# MuLabs company website

Plain static site (HTML/CSS, no build step), served by the Render static site `mulabs-site` (publish path `site`).
Owned by the HQ agent `web` (Website manager). Auto-deploy is OFF so site changes don't rebuild the app:
commit site changes with "[skip render]" and deploy only this site with Render trigger_deploy on its service id
(see docs/hq/agents.json, key `web`). Never redeploy or change the app's services from here.
