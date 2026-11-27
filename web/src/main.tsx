import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowDown, ArrowRight, ArrowUpRight, Aperture, ChevronDown, CircleCheck, CircleHelp, CircleX, Link2 } from 'lucide-react'
import Lenis from 'lenis'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import '@fontsource/spectral/latin-400.css'
import '@fontsource/spectral/latin-600.css'
import '@fontsource/qwigley/latin-400.css'
import '@fontsource/ibm-plex-mono/latin-400.css'
import 'lenis/dist/lenis.css'
import { Button } from './components/ui/button'
import { Textarea } from './components/ui/textarea'
import { Badge } from './components/ui/badge'
import { AnimatedThemeToggler } from './components/ui/animated-theme-toggler'
import { VerdictLoading } from './components/verdict-loading'
import { DemoVideo } from './components/demo-video'
import { CaseFolder } from './components/case-folder'
import './style.css'

type Platform = 'linkedin' | 'twitter'
type Claim = {
  claim: string
  verdict: 'verified' | 'false' | 'unverified'
  confidence: number
  sources: { title: string; url: string }[]
  retries_used: number
}

const labels = { verified: 'Verified', false: 'False', unverified: 'Unverified' }
const apiOrigin = (import.meta.env.VITE_API_ORIGIN ?? '').trim().replace(/\/+$/, '')
const examples = [
  ['Apollo 11', 'The first crewed Moon landing occurred in 1969.'],
  ['Tokyo 1964', 'Japan hosted the 1964 Summer Olympics.'],
  ['Planetary order', 'Venus is the second planet from the Sun.'],
  ['Earth and Moon', 'The Moon is larger than Earth.'],
  ['Ocean size', 'The Pacific Ocean is smaller than the Mediterranean Sea.'],
  ['Australian capital', 'Canberra is the capital of Australia.'],
  ['Carbon dioxide', 'Carbon dioxide contains three carbon atoms per molecule.'],
  ['Unpublished survey', 'An unpublished survey in my apartment yesterday found exactly 37 teaspoons.'],
  ['Sealed envelope', 'My sealed envelope currently contains exactly 17 green dots.'],
  ['Opinion-only post', 'I like quiet mornings more than busy evenings.'],
]
const steps = [
  ['Extract', 'Find the factual claims in the post.'],
  ['Research', 'Gather relevant evidence from public sources.'],
  ['Verify', 'Compare each claim with the evidence.'],
  ['Review', 'Check the verdict and revisit weak evidence.'],
]

async function post<T>(path: string, data: object): Promise<T> {
  const response = await fetch(`${apiOrigin}/api/${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
    signal: AbortSignal.timeout(180_000),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(typeof error?.detail === 'string' ? error.detail : 'The check couldn’t finish. Please try again.')
  }
  return response.json()
}

function App() {
  const [mode, setMode] = useState<'text' | 'link'>('text')
  const [text, setText] = useState('')
  const [link, setLink] = useState('')
  const [source, setSource] = useState<Platform>('linkedin')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [result, setResult] = useState<Claim[] | null>(null)
  const verdictPulse = result?.some(claim => claim.verdict === 'false') ? 'false'
    : result?.some(claim => claim.verdict === 'verified') ? 'verified' : undefined
  const process = useRef<HTMLElement>(null)
  const editor = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)')
    let dispose = () => {}
    function configure() {
      dispose()
      if (media.matches) return
      gsap.registerPlugin(ScrollTrigger)
      const lenis = new Lenis({ anchors: true })
      lenis.on('scroll', ScrollTrigger.update)
      const tick = (time: number) => lenis.raf(time * 1000)
      gsap.ticker.add(tick)
      const context = gsap.context(() => {
        gsap.utils.toArray<HTMLElement>('.step', process.current).forEach((step, index) => {
          const offset = () => (window.matchMedia('(max-width: 640px)').matches ? index % 2 : index) * 5
          gsap.fromTo(step, { opacity: 0, y: 32 }, { opacity: 1, y: 0, ease: 'none',
            scrollTrigger: {
              trigger: step,
              start: () => `top ${93 - offset()}%`,
              end: () => `top ${72 - offset()}%`,
              scrub: .35,
            },
          })
        })
      }, process)
      dispose = () => {
        context.revert()
        gsap.ticker.remove(tick)
        lenis.destroy()
      }
    }
    configure()
    media.addEventListener('change', configure)
    return () => { media.removeEventListener('change', configure); dispose() }
  }, [])

  async function check(event: FormEvent) {
    event.preventDefault()
    setPending(true)
    setError('')
    setNotice('')
    setResult(null)
    try {
      let input: { text: string; source: Platform; url?: string } = { text: text.trim(), source }
      if (mode === 'link') input = await post('resolve-post', { url: link.trim() })
      if (!input.text) throw new Error('Paste some post text to check.')
      const response = await post<{ claims: Claim[]; notice?: string }>('check', input)
      setNotice(response.notice ?? '')
      setResult(response.claims)
    } catch (failure) {
      setError(failure instanceof Error && failure.name !== 'TypeError' ? failure.message : 'Can’t reach ClaimMesh. Try again in a moment.')
    } finally {
      setPending(false)
    }
  }

  function switchMode(next: 'text' | 'link') {
    setMode(next)
    setError('')
    setNotice('')
    setResult(null)
  }

  function pickExample(post: string) {
    switchMode('text')
    setText(post)
    requestAnimationFrame(() => editor.current?.focus({ preventScroll: true }))
  }

  return <>
    <header className="page-header shell">
      <a href="#" className="signature"><Aperture size={21} aria-hidden="true" /> <span>CLAIMMESH</span></a>
      <nav className="header-nav" aria-label="Page">
        <a href="#process" className="nav-link">How it works <ArrowDown size={13} aria-hidden="true" /></a>
        <AnimatedThemeToggler />
      </nav>
    </header>
    <main className="shell">
      <section className="hero" aria-labelledby="title">
        <div className="hero-copy">
          <h1 id="title">ClaimMesh</h1>
          <p>Check before you share.</p>
          <div className="hero-description">Find the claims in a social post, see what the evidence says, and follow the sources yourself.</div>
        </div>
        <CaseFolder />
      </section>
      <div className="workspace" id="checker">
        <section className="input-pane" aria-labelledby="input-title">
          <div className="section-heading"><h2 id="input-title">Check a post</h2><Link2 size={21} aria-hidden="true" /></div>
          <form onSubmit={check}>
            <div className="input-modes" aria-label="Input type" role="group">
              <Button type="button" variant="link" aria-pressed={mode === 'text'} disabled={pending} onClick={() => switchMode('text')}>Post text</Button>
              <Button type="button" variant="link" aria-pressed={mode === 'link'} disabled={pending} onClick={() => switchMode('link')}>Post link</Button>
            </div>
            {mode === 'text' ? <>
              <label className="sr-only" htmlFor="post-text">Post text</label>
              <Textarea id="post-text" ref={editor} placeholder="Paste the post you want to check…" value={text}
                onChange={event => setText(event.target.value)} maxLength={12000} required disabled={pending} />
            </> : <>
              <label className="sr-only" htmlFor="post-link">Public LinkedIn or X post URL</label>
              <input id="post-link" className="url" placeholder="https://…" required type="url" value={link}
                onChange={event => setLink(event.target.value)} disabled={pending} aria-describedby="link-help" />
              <p className="input-help" id="link-help">Use a public LinkedIn or X post link.</p>
            </>}
            <div className="input-meta">
              {mode === 'text' && <>
                <label className="platform">Platform <span className="platform-select">
                  <select value={source} disabled={pending} onChange={event => setSource(event.target.value as Platform)}>
                    <option value="linkedin">LinkedIn</option><option value="twitter">X / Twitter</option>
                  </select>
                  <ChevronDown size={13} aria-hidden="true" />
                </span></label>
                <span>{text.length.toLocaleString()} / 12,000</span>
              </>}
            </div>
            <div className="actions">
              <Button variant="outline" className="check" disabled={pending || !(mode === 'text' ? text.trim() : link.trim())}>
                {pending ? 'Checking…' : 'Check claims'} <ArrowRight aria-hidden="true" />
              </Button>
              <span className="platform-select case-select">
                <select aria-label="Try a test case" value="" disabled={pending} onChange={event => {
                  if (event.target.value) pickExample(event.target.value)
                }}>
                  <option value="" disabled>Try a test case</option>
                  {examples.map(([label, post]) => <option key={label} value={post}>{label}</option>)}
                </select>
                <ChevronDown size={13} aria-hidden="true" />
              </span>
            </div>
          </form>
        </section>
        <section className="result-pane" data-verdict-pulse={verdictPulse} aria-labelledby="result-title">
          <div className="section-heading"><h2 id="result-title">Verdict</h2><span className="mono">{result ? `${result.length} CHECKED` : ''}</span></div>
          <div aria-live="polite" className="result-body">
            {notice && <p className="result-notice">{notice}</p>}
            {pending ? <VerdictLoading /> : !result?.length ? <div className="empty">
              <div className="result-mark"><Aperture size={28} strokeWidth={1.15} aria-hidden="true" /></div>
              <h3>{error ? 'Check unavailable' : result ? 'No factual claims found' : 'Ready to check'}</h3>
              <p>{error || (result ? 'Try a post with a specific assertion that can be checked.' : 'Verdicts, confidence, and sources appear here.')}</p>
            </div> : result.map((claim, index) => <article className="claim" key={index}>
              <div className="claim-meta"><Badge variant="outline" className={`verdict ${claim.verdict}`}>{labels[claim.verdict]}</Badge><span className="mono">{Math.round(claim.confidence * 100)}% CONFIDENCE</span></div>
              <h3>{claim.claim}</h3>
              <div className="sources">{claim.sources.length ? claim.sources.filter(item => /^https?:\/\//i.test(item.url)).map((item, i) =>
                <a href={item.url} key={i} target="_blank" rel="noopener noreferrer">{item.title}<ArrowUpRight size={14} aria-hidden="true" /></a>
              ) : <span>No sources cited.</span>}</div>
            </article>)}
          </div>
        </section>
      </div>
      <section className="process" id="process" ref={process}>
        <h2>How it works</h2>
        <ol>{steps.map(([name, details], index) => <li className="step" key={name}>
          <span className="mono" aria-hidden="true">0{index + 1}</span><h3>{name}</h3><p>{details}</p>
        </li>)}</ol>
      </section>
      <DemoVideo />
      <section className="evidence" aria-labelledby="evidence-title">
        <div className="editorial-heading">
          <h2 id="evidence-title">Read the evidence</h2>
          <p>Compare the sources with the post. Confidence can change with new evidence.</p>
        </div>
        <dl className="evidence-key">
          <div className="evidence-verified"><dt><span className="evidence-icon"><CircleCheck size={20} aria-hidden="true" /></span><span>Verified</span></dt><dd>The cited evidence supports the claim.</dd></div>
          <div><dt><span className="evidence-icon"><CircleHelp size={20} aria-hidden="true" /></span><span>Unverified</span></dt><dd>The available evidence could not establish whether the claim was true or false.</dd></div>
          <div className="evidence-false"><dt><span className="evidence-icon"><CircleX size={20} aria-hidden="true" /></span><span>False</span></dt><dd>The cited evidence contradicts the claim.</dd></div>
        </dl>
      </section>
      <section className="extension-contact" aria-labelledby="extension-contact-title">
        <h2 id="extension-contact-title">Want to try the ClaimMesh browser extension for free?</h2>
        <Button asChild variant="outline" className="extension-contact-link">
          <a href="mailto:pranavp4.work@gmail.com?subject=ClaimMesh%20extension%20access">Contact</a>
        </Button>
      </section>
    </main>
    <footer className="shell footer"><p>Designed and developed by Pranav Patil © 2026. All rights reserved.</p><a href="#checker">Back to checker <ArrowUpRight size={14} aria-hidden="true" /></a></footer>
  </>
}

createRoot(document.getElementById('root')!).render(<App />)
