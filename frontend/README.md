# IP-SAKTI Sahayak — frontend (React + Vite)

```bash
npm install
npm run dev      # http://localhost:5180
npm run lint     # oxlint
npm run build
```

The page calls the FastAPI backend (`src/api.js`), by default at `http://127.0.0.1:8001`; to change it, copy
`.env.example` to `.env.local`. Start the backend first (from the project root):
`uvicorn backend.app.main:app --port 8001`.
Layout and states: `../docs/ui_wireframe.md`. API contract: `../docs/SRS.md` section 6.
