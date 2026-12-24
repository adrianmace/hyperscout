# hyperscout

A simple Discord bot that notifies a text channel when people join voice channels.

Inspired by Dan Petrolito's brilliant article on how he [changed his friend group's social fabric](https://blog.danpetrolito.xyz/i-built-something-that-changed-my-friend-gro-social-fabric/).

## Getting Started

Export a strong `HYPERSCOUT_WEB_PASSWORD` in your shell to enable the dashboard through Docker, then run the bot with the following command.

```bash
docker run -d \
  --name 'hyperscout' \
  -p 127.0.0.1:8080:8080 \
  -e HYPERSCOUT_WEB_PASSWORD \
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
| `HYPERSCOUT_WEB_PASSWORD` | Password for the dashboard user `admin`. Enables network binding. | Unset | Required for Docker access |

## Management dashboard

The bot serves the dashboard at [http://127.0.0.1:8080](http://127.0.0.1:8080).
Without a web password it listens only on IPv4 loopback and trusts local users.
With a password it listens on all IPv4 interfaces and requires HTTP Basic authentication.
The admin can manage every server. Keep the port private and use an SSH tunnel or
HTTPS reverse proxy for remote access. Never reuse the Discord token as the password.

To manage the database without starting Discord, run this instead of the bot:

```bash
HYPERSCOUT_DATABASE_PATH=./data/hyperscout.db uv run --locked main.py web
```

Use the same database path when starting the bot. The dashboard refreshes every
30 seconds. **Add server** saves settings by Discord ID. Invite the bot separately
using the link in the form. When connected, the bot checks that the text channel
belongs to the server. In standalone mode, verify the IDs yourself. Unsynced
servers have settings but no matching entry in the latest installation snapshot.
Removing settings stops notifications and leaves the bot in the server.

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
