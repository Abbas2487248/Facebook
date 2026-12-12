# Facebook Live to Telegram

This repository contains a Telegram control bot and a manually started GitHub Actions workflow. The bot accepts a public Facebook video/live URL and uses yt-dlp plus FFmpeg to send it to a Telegram channel RTMP endpoint.

## Required GitHub Actions secrets

Add these in Settings > Secrets and variables > Actions:

- BOT_TOKEN: token from BotFather
- OWNER_ID: your numeric Telegram user ID
- TELEGRAM_RTMP_URL: Server URL shown by Telegram Stream With
- TELEGRAM_STREAM_KEY: Stream Key shown by Telegram

Never commit these values to the repository or send them in chat.

## Run

1. Add all four secrets.
2. Open Actions > Facebook to Telegram Live > Run workflow.
3. Send /start to your Telegram bot.
4. Send the public Facebook Live URL.
5. Press Start. If Telegram requires you to confirm Start Streaming inside the channel, confirm it there.
6. Press Stop in the bot to stop FFmpeg.

Only the Telegram account configured in OWNER_ID can control the bot.

## Limitations

- GitHub-hosted Actions jobs have a six-hour maximum; this workflow is configured for 350 minutes.
- Facebook Live extraction is not guaranteed. Facebook changes its streaming delivery, and some public live URLs cannot be extracted by yt-dlp. This prototype does not bypass login, privacy, DRM, or access controls.
- Telegram may require the channel owner/admin to start a Live Stream session and confirm streaming in Telegram. The bot cannot promise that this in-app confirmation can be skipped.
- The bot buttons work only while the Actions job is running. When the job ends, the bot is offline.
