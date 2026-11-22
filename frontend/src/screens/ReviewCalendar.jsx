import CalendarPage from '../components/CalendarPage.jsx'

export default function ReviewCalendar() {
  return (
    <CalendarPage
      title="Editor"
      subtitle="Recheck what's already been recorded — open a day, then a fruit, to see its chosen photos and description."
      linkTo={(date) => `/editor/${date}`}
    />
  )
}
