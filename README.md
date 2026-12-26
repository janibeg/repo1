# repo1

A minimal Node.js web app (no build step, no dependencies) used as the runnable
baseline for this repository's Cloud Agent environment.

## Requirements

- Node.js 22+ (the Windows Cloud Agent image ships Node 22)
- Windows PowerShell 5.1 (the environment's scripts run in it)

## Run

```powershell
npm install
npm start
```

The server listens on `http://localhost:3000` by default. Override with the
`PORT` and `HOST` environment variables.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Environment-check page (health + API round-trip) |
| `GET` | `/health` | JSON health probe |
| `POST` | `/api/echo` | Echoes a JSON body back with a server timestamp |

## Test

```powershell
npm test
```

## Cloud Agent environment

`.cursor/environment.json` configures a Windows environment:

- `install`: `npm install` — refreshes dependencies on every build.
- `start`: `node src/server.js` — launches the dev server on every boot.

The app has no runtime dependencies, so `npm install` is a no-op that keeps the
lockfile-less install fast and deterministic.
