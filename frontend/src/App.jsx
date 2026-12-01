import { useEffect, useState } from 'react'

function App() {
  const [message, setMessage] = useState('Connecting...')

  useEffect(() => {
    fetch('/api/health')
      .then((response) => response.json())
      .then((data) => setMessage(data.message))
      .catch(() => setMessage('Backend connection failed'))
  }, [])

  return <h1>{message}</h1>
}

export default App