# hyperscout

A simple Discord bot that notifies a text channel when people join voice channels.

Inspired by Dan Petrolito's brilliant article on how he [changed his friend group's social fabric](https://blog.danpetrolito.xyz/i-built-something-that-changed-my-friend-gro-social-fabric/).

## Getting Started

Run the bot and publish the dashboard on the Docker host’s loopback interface.

```bash
docker run -d \
  --name 'hyperscout' \
  -p 127.0.0.1:8080:8080 \
  -e HYPERSCOUT_WEB_HOST=0.0.0.0 \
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
| `HYPERSCOUT_WEB_HOST` | Dashboard bind address. | `127.0.0.1` | False |

## Management dashboard

The bot serves the dashboard at [http://127.0.0.1:8080](http://127.0.0.1:8080).
**The dashboard has no authentication.** Anyone who can reach it can manage every
server. Keep it private. The Docker example listens on all interfaces inside the
container and publishes only to the host’s loopback interface. Use a trusted
container network and an SSH tunnel for remote access.

If you use Traefik, you can forward the original `Host` header. Restrict access
at the proxy and keep port 8080 private. When Traefik runs in another container,
set `HYPERSCOUT_WEB_HOST=0.0.0.0` on Hyperscout and route to port 8080 over a
shared private Docker network. You can omit the host port mapping in this setup.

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
