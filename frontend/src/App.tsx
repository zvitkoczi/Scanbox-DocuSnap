import { HashRouter, NavLink, Route, Routes } from 'react-router-dom'
import Capture from './pages/Capture'
import DocumentDetail from './pages/DocumentDetail'
import DocumentList from './pages/DocumentList'
import MeterHistory from './pages/MeterHistory'

const navItems = [
  { to: '/', label: 'Szkennelés', end: true },
  { to: '/documents', label: 'Dokumentumok' },
  { to: '/meters', label: 'Óraállás' },
]

export default function App() {
  return (
    <HashRouter>
      <div className="flex min-h-screen flex-col">
        <header className="sticky top-0 z-10 border-b border-stone-200 bg-white/90 px-4 py-3 backdrop-blur">
          <h1 className="text-lg font-semibold text-stone-800">Dokumentumkezelő</h1>
        </header>

        <main className="flex-1 px-4 py-4 pb-24">
          <Routes>
            <Route path="/" element={<Capture />} />
            <Route path="/documents" element={<DocumentList />} />
            <Route path="/documents/:id" element={<DocumentDetail />} />
            <Route path="/meters" element={<MeterHistory />} />
          </Routes>
        </main>

        <nav className="fixed inset-x-0 bottom-0 z-10 border-t border-stone-200 bg-white">
          <ul className="flex justify-around">
            {navItems.map((item) => (
              <li key={item.to} className="flex-1">
                <NavLink
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `flex flex-col items-center gap-0.5 py-2 text-sm ${
                      isActive ? 'text-sky-600 font-medium' : 'text-stone-500'
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </HashRouter>
  )
}
