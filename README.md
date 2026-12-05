# VK Classroom Bot

A VK classroom bot for organizing groups, subjects, assignments, and student
submissions. The classroom services are separate from the VK transport so they
can also be reused by another messaging-platform adapter.

## Run

Install `requirements.txt`, then set:

- `VK_TOKEN`: VK community access token (`key` is accepted for older deployments).
- `VK_GROUP_ID`: numeric VK community ID or its VK short name (`group_id` is
  accepted for older deployments). Short names are resolved through the VK API
  at startup.
- `DATABASE_URL`: SQLAlchemy database URL. `CLEARDB_DATABASE_URL` is also
  accepted, including the legacy `mysql://` format. Defaults to a local SQLite
  database.
- `ADMIN_IDS`: optional comma-separated VK user IDs; defaults to the existing
  administrator IDs.

Run locally with `python -m math_bot.main`. The included Procfile runs the same
entry point as a worker.

## Install on a server with Docker Compose

Use a Linux server with Docker Engine and the Docker Compose plugin installed.
See the [Docker installation guide](https://docs.docker.com/engine/install/)
for your server's operating system. This bot uses VK long polling, so it needs
outbound internet access but no public IP, domain, or open inbound port.

1. In your VK community settings, enable messages and Long Poll, then create a
   community access token with permission to send messages.
2. Connect to the server and clone the project:

   ```sh
   git clone https://github.com/quanuhs/math-bot.git
   cd math-bot
   ```

3. Create and edit the environment file:

   ```sh
   cp .env.example .env
   nano .env
   ```

   Set `VK_TOKEN` to the community access token and `VK_GROUP_ID` to the
   numeric community ID or its VK short name from the community URL.
   `ADMIN_IDS` is optional. Protect the file:

   ```sh
   chmod 600 .env
   ```

4. Build and start the bot:

   ```sh
   sudo docker compose up --build -d
   ```

5. Check startup logs:

   ```sh
   sudo docker compose logs -f math-bot
   ```

   Press Ctrl+C to stop following logs; the bot keeps running in the
   background and Docker restarts it if it exits.

Compose stores the default SQLite database in the persistent `classroom-data`
volume. To use another SQLAlchemy-supported database, set `DATABASE_URL` in
`.env`. Run only one bot instance for this VK community.

To deploy updates after pushing them to GitHub:

```sh
git pull
sudo docker compose up --build -d
```

To stop the bot without deleting its database:

```sh
sudo docker compose down
```

Do not run `docker compose down -v` unless you intend to delete the database
volume and its data.

The application creates its new tables on startup and leaves legacy tables
untouched. Existing users and classroom records are not automatically migrated.
Group passwords are stored as salted PBKDF2 hashes.

## Features

- Group registration with a group code and password.
- Subject and assignment creation, group enrollment, and due-date assignment.
- Student assignment materials and VK-message-based submissions.
- Administrator review and acceptance/rejection of submissions.
- Persistent conversation state for multi-step admin and student actions.

The package separates settings, persistence/models, classroom services, command
handling, and VK-specific event/keyboard transport.

Classroom records are stored in the configured SQLAlchemy database. VK materials
and submissions remain in VK; the database stores references to their VK message
IDs, not copies of their content. A future Telegram adapter can use the same
classroom database, with Telegram-native message references handled by that
platform's transport.
