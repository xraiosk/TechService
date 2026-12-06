import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import 'bootstrap/dist/css/bootstrap.min.css'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <main className="container py-5">
      <h1>TechService</h1>
    </main>
  </StrictMode>,
)
