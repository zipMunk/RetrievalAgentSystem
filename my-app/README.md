# Retrieval Agent Frontend

This frontend is based on `langgenius/webapp-conversation` and is adapted for the local Retrieval Agent System project.

## Environment

Copy `.env.example` to `.env.local` and fill in values when you are ready to connect a real Dify application.

```bash
cp .env.example .env.local
```

Environment values that can stay empty during local bootstrap:

- `NEXT_PUBLIC_APP_ID`
- `NEXT_PUBLIC_APP_KEY`
- `NEXT_PUBLIC_API_URL`

## Local Development

Install dependencies:

```bash
npm install
```

Start the app:

```bash
npm run dev
```

The UI is available at `http://localhost:3000`.

## Notes

- The app can render locally before Dify credentials are supplied.
- API routes are already included by the upstream template.
- The backend retrieval service lives in `../Backend` and is integrated later through Dify or local proxy extensions.
