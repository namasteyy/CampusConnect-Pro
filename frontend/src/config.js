// Base URL of the Flask API. Override with VITE_API_URL in frontend/.env (see .env.example).
export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:5001').replace(/\/$/, '')
