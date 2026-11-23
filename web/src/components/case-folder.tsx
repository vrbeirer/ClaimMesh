import { useId, useState } from 'react'
import { Aperture } from 'lucide-react'

// Original VengeanceUI illustrations, arranged as in its Ravi folder preview.
const avatars = [3, 4, 2, 5, 1]

export function CaseFolder() {
  const [hovered, setHovered] = useState(false)
  const [pinned, setPinned] = useState(false)
  const messageId = useId()
  const open = hovered || pinned

  return (
    <div className="hero-folder" data-open={open}
      onPointerEnter={event => { if (event.pointerType === 'mouse') setHovered(true) }}
      onPointerLeave={() => setHovered(false)}
      onKeyDown={event => {
        if (event.key === 'Escape') {
          setHovered(false)
          setPinned(false)
        }
      }}>
      <button className="case-folder-trigger" type="button" aria-expanded={open}
        aria-controls={messageId} aria-label="Preview the ClaimMesh case file"
        onClick={() => {
          if (pinned) setHovered(false)
          setPinned(!pinned)
        }}>
        <span className="case-folder-back" aria-hidden="true" />
        {avatars.map(id => (
          <img className="case-folder-avatar" key={id} src={`/folder-avatars/user${id}.svg`}
            alt="" width={78} height={78} draggable={false} />
        ))}
        <span className="case-folder-front" aria-hidden="true">
          <Aperture size={16} strokeWidth={1.45} />
          <span className="mono">Case file</span>
        </span>
      </button>
      <p className="case-folder-caption" id={messageId}>Yay, ClaimMesh really works!</p>
    </div>
  )
}
