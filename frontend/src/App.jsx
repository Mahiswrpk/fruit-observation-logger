import { NavLink, Route, Routes } from 'react-router-dom'
import Dashboard from './screens/Dashboard.jsx'
import DaySession from './screens/DaySession.jsx'
import EntryScreen from './screens/EntryScreen.jsx'
import ReviewCalendar from './screens/ReviewCalendar.jsx'
import ReviewDay from './screens/ReviewDay.jsx'
import ReviewEntry from './screens/ReviewEntry.jsx'
import BrowseScreen from './screens/BrowseScreen.jsx'
import ExportScreen from './screens/ExportScreen.jsx'
import Settings from './screens/Settings.jsx'

const NAV = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/editor', label: 'Editor' },
  { to: '/browse', label: 'Browse' },
  { to: '/export', label: 'Export' },
  { to: '/settings', label: 'Settings' },
]

export default function App() {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <h1>Fruit Shelf-Life Study</h1>
        <nav>
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => (isActive ? 'active' : '')}>
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="main">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/day/:sessionDate" element={<DaySession />} />
          <Route path="/entry/:sessionDate/:fruitId" element={<EntryScreen />} />
          <Route path="/editor" element={<ReviewCalendar />} />
          <Route path="/editor/:sessionDate" element={<ReviewDay />} />
          <Route path="/editor/:sessionDate/:fruitId" element={<ReviewEntry />} />
          <Route path="/browse" element={<BrowseScreen />} />
          <Route path="/export" element={<ExportScreen />} />
          <Route path="/settings" element={<Settings />} />
        </Routes>
      </main>
    </div>
  )
}
