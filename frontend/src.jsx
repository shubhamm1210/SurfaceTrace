import React, {useEffect, useState} from 'react'
import {createRoot} from 'react-dom/client'
import './style.css'

const base = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

function useResource(path, version) {
  const [result, set] = useState({})
  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 8000)
    let live = true
    set({})
    fetch(base + path, {signal: controller.signal})
      .then(res => {
        if (!res.ok) throw Error()
        return res.json()
      })
      .then(data => live && set({data}))
      .catch(() => live && set({error: true}))
      .finally(() => clearTimeout(timer))
    return () => { live = false; clearTimeout(timer); controller.abort() }
  }, [path, version])
  return result
}

function Status({label, result}) {
  return <span role="status" className={result.error ? 'offline' : result.data ? 'online' : ''}>
    {label} · {result.error ? 'Unavailable' : result.data ? 'Connected' : 'Checking…'}
  </span>
}

function App() {
  const [version, refresh] = useState(0)
  const api = useResource('/health', version)
  const db = useResource('/health/db', version)
  const {data, error} = useResource('/assets', version)
  return <>
    <header><nav><strong>Surface<b>Trace</b></strong>
      <Status label="API" result={api}/><Status label="Database" result={db}/>
    </nav></header>
    <main>
      <small>LOCAL WORKSPACE</small>
      <section><h1>Asset inventory</h1><button onClick={() => refresh(version+1)}>Refresh</button></section>
      <p>Active assessments are disabled. Ownership does not grant testing permission.</p>
      <article aria-live="polite">
        {error ? <p>Inventory unavailable. Check the API and refresh.</p> :
         !data ? <p>Loading inventory…</p> :
         !data.length ? <p>No assets yet. Load the synthetic fixtures to get started.</p> :
         <table><thead><tr>{['Hostname','Environment','Owner','Tracking','Data'].map(h =>
           <th key={h}>{h}</th>)}</tr></thead>
           <tbody>{data.map(a => <tr key={a.id}>
             <td>{a.hostname}</td><td>{a.environment}</td><td>{a.owner ?? 'Unknown'}</td>
             <td>{a.tracked ? 'Tracked' : 'Untracked'}</td>
             <td><em>{a.synthetic ? 'Synthetic' : 'Real'}</em></td>
           </tr>)}</tbody></table>}
      </article>
    </main>
  </>
}
createRoot(document.getElementById('root')).render(<App/>)
