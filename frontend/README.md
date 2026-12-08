# Frontend (React + Vite)

UI of the SAÜ RAG platform. It talks only to the Spring Boot backend (`/api/*`).

```powershell
npm install
npm run dev     # http://localhost:5173 (proxies /api to Spring Boot on :8080)
npm run build   # outputs into ../backend/src/main/resources/static (served by Spring Boot)
```
