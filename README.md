# hyperscout

A simple Discord bot that notifies a text channel when people join voice channels.

Inspired by Dan Petrolito's brilliant article on how he [changed his friend group's social fabric](https://blog.danpetrolito.xyz/i-built-something-that-changed-my-friend-gro-social-fabric/).

## Getting Started

To run the bot, you can use the following docker command:

```bash
docker run -d \
  --name 'hyperscout' \
  -e HYPERSCOUT_BOT_TOKEN="your_bot_token" \
  -e HYPERSCOUT_DATABASE_PATH="/data/hyperscout.db" \
  -v './data:/data' \
  ghcr.io/adrianmace/hyperscout:latest
```

## Environment Variables

| Variable                          | Description                                          | Default Value         | Required |
| --------------------------------- | ---------------------------------------------------- | --------------------- | -------- |
| `HYPERSCOUT_BOT_TOKEN`            | The Discord bot token.                               | `None`                | True     |
| `HYPERSCOUT_DATABASE_PATH`        | The path on disk where the database will be stored.  | `/data/hyperscout.db` | False    |

## Onboarding Servers

1. Browse to [the installation page and add Hyperscout](https://discord.com/oauth2/authorize?client_id=1400445564264648796) to your server.
2. Ensure that Hyperscout has appropriate server permissions to post messages in your intended destination channel.
3. As the server owner, run the `/configure` slash command to configure the destination channel.

## Checking server activity

Run `uv run main.py status` with the same `HYPERSCOUT_DATABASE_PATH` used by the
running bot. The command reads SQLite and works without a Discord token. In Docker, run
`docker exec hyperscout python3 /app/main.py status`.

The report lists server names, IDs, and last post times in UTC. The server list
reflects the bot's most recent sync, which starts when it connects after the
update. Last post times are recorded for voice notifications sent after the
update and remain available after automatic message deletion. Servers with no
recorded post show `Unknown`.
