import { useRouter } from 'next/router'
import { useEffect, useState } from 'react'

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000'

export default function AuditPage() {
  const r = useRouter()
  const { audit_id } = r.query
  const [record, setRecord] = useState(null)

  useEffect(() => {
    if (!audit_id) return
    fetch(`${API_BASE}/audit/${audit_id}`).then((res) => res.json()).then(setRecord).catch(console.error)
  }, [audit_id])

  if (!audit_id) return <div>Loading...</div>

  return (
    <div style={{maxWidth:800, margin:'24px auto'}}>
      <h1>Audit {audit_id}</h1>
      <pre>{record ? JSON.stringify(record, null, 2) : 'Loading...'}</pre>
    </div>
  )
}
