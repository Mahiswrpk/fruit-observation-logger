import CalendarPage from '../components/CalendarPage.jsx'

export default function Dashboard() {
  return (
    <CalendarPage
      title="Dashboard"
      subtitle="One card per study day — open a card to record fruits for that day."
      linkTo={(date) => `/day/${date}`}
    />
  )
}
