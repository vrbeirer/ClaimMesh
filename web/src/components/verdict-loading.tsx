import { useEffect, useState } from 'react'
import { VerdictLoader } from './verdict-loader'

const messages = [
  'The agents are investigating!',
  'Separating facts from fiction...',
  'Our agents are connecting the dots!',
  'Digging deeper into the claim...',
  'The truth hunt is on!',
  'Cross-checking trusted sources...',
  'The agents are debating the evidence!',
  'Almost there. The verdict is coming!',
  'Unmasking the viral truth...',
  'ClaimMesh is putting the pieces together!',
]

export function VerdictLoading() {
  const [message, setMessage] = useState(0)

  useEffect(() => {
    const timer = window.setInterval(() => setMessage(index => (index + 1) % messages.length), 2400)
    return () => window.clearInterval(timer)
  }, [])

  return (
    <div className="empty loading">
      <VerdictLoader />
      <h3>Checking the post</h3>
      <p aria-hidden="true">{messages[message]}</p>
    </div>
  )
}
