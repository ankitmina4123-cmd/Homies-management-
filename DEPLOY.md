# Homies bot: music + management in ONE repo, ONE container, ONE token

Everything runs from the same Dockerfile. Pick where to deploy:

## Railway
1. New Project > Deploy from GitHub repo (it reads railway.json and builds the Dockerfile).
2. Variables tab: TOKEN, API_ID, API_HASH, STRING1, MONGO_URI, OWNER_ID, LOGGER_ID
   (+ ENABLE_VPLAY=true, API_URL, API_KEY, COOKIES_URL, PROXY if used).
3. Add a Volume and mount it at /home/app/data (keeps the management bot database).
4. Deploy. Check Logs for "Bot started".
Railway is not free after the trial. Memory: 1 GB minimum, 2 GB for /vplay.

## Render
Use render.yaml (Blueprint). PORT is set by Render, so the built-in /health web server starts.
Needs a paid plan for the disk and for 2 GB RAM.

## Normal server / VPS
cp sample.env .env && nano .env
docker compose up -d --build
docker compose logs -f

## Notes
- Music commands renamed to avoid clashes with the management bot:
  /mstop (or /end), /msettings, /mstats, /mbroadcast, /mgcast, /vmute, /vunmute
- If YouTube blocks the host IP ("Failed to extract any player response"), set PROXY
  (residential) or run on a different host. The bot retries 3 times with different clients.
- Update yt-dlp: done automatically at start and every 6 hours.
