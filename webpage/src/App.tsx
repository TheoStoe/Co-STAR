import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { ArrowDown, ArrowRight, ArrowUpRight, Check, ChevronLeft, ChevronRight, Headphones, Menu, MessageCircle, ScanLine, Users, X, ZoomIn } from 'lucide-react'
import type { ReactNode } from 'react'

const asset = (file: string) => `${import.meta.env.BASE_URL}images/${file}`
const sourceUrl = 'https://github.com/TheoStoe/Co-STAR'

const screens = [
  {
    name: 'Your progress',
    image: 'overview.webp',
    alt: 'Co-Star Overview screen with a practice heatmap, last score, category improvements, and recent sessions.',
    label: 'A LITTLE BETTER, EVERY TIME',
    title: <>See how far<br />you’ve come.</>,
    description: 'One conversation is a start. A habit is where things change. Keep your practice, your feedback, and your next step in one place.',
    features: ['Practice history and daily activity', 'Scores across history and communication', 'Two-week and six-month progress views'],
    note: 'Your next conversation starts here.',
  },
  {
    name: 'The patient’s role',
    image: 'role-brief.webp',
    alt: 'Co-Star patient role briefing for Thomas, 58, including his symptoms, background, and guidance on how to act.',
    label: 'STEP INTO SOMEONE ELSE’S SHOES',
    title: <>A person.<br />Not just a case.</>,
    description: 'Get to know the patient you’re playing: their story, their symptoms, and how they might respond. Bring a little more humanity to the role.',
    features: ['A clear patient story and background', 'Personality and acting guidance', 'Optional answer cues through AirPods'],
    note: 'Prepared enough to stay present.',
  },
  {
    name: 'Practise together',
    image: 'pairing.webp',
    alt: 'Co-Star pairing screen showing a QR code and a six-digit code for a partner to join the practice session.',
    label: 'TWO ROLES. ONE CONVERSATION.',
    title: <>Find your<br />practice partner.</>,
    description: 'One of you plays the doctor, the other the patient. Connect your phones with a scan or a code, then give the conversation your full attention.',
    features: ['QR code or six-digit pairing', 'A different view for each role', 'Live cues for the patient, without breaking character'],
    note: 'No partner? Practise with an AI patient instead.',
  },
  {
    name: 'Meaningful feedback',
    image: 'feedback.webp',
    alt: 'Co-Star Feedback screen showing a session score, strengths, advice for next time, and communication categories.',
    label: 'REFLECT. THEN TRY AGAIN.',
    title: <>Know what worked.<br />Know what’s next.</>,
    description: 'Finish with a shared debrief and feedback on both history taking and communication. Take one clear improvement into your next conversation.',
    features: ['History-taking checklist and communication scores', 'Strengths and a concrete next step', 'Session transcript to revisit the conversation'],
    note: 'Progress you can put into practice.',
  },
]

function Reveal({ children, className = '' }: { children: ReactNode; className?: string }) {
  const reducedMotion = useReducedMotion()
  return (
    <motion.div
      className={className}
      initial={reducedMotion ? false : { opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.12 }}
      transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  )
}

function Brand({ footer = false }: { footer?: boolean }) {
  return (
    <a href="#top" className={`brand ${footer ? 'brand-footer' : ''}`} aria-label="Co-Star home">
      <img src={asset('logo.svg')} width="44" height="44" alt="" />
      <span>Co-Star<span className="brand-period">.</span></span>
    </a>
  )
}

function Phone({ image, alt, className = '', eager = false }: { image: string; alt: string; className?: string; eager?: boolean }) {
  return (
    <div className={`phone ${className}`}>
      <img src={asset(image)} alt={alt} width="804" height="1748" loading={eager ? 'eager' : 'lazy'} />
      <span className="phone-island" aria-hidden="true" />
    </div>
  )
}

function ScreenshotViewer({ index, onClose, onChange }: { index: number | null; onClose: () => void; onChange: (next: number) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    const element = dialog.current
    if (!element) return
    if (index !== null && !element.open) {
      element.showModal()
      closeButton.current?.focus()
    } else if (index === null && element.open) {
      element.close()
    }
  }, [index])

  useEffect(() => {
    if (index === null) return
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = previousOverflow }
  }, [index])

  const navigate = (direction: number) => {
    if (index !== null) onChange((index + direction + screens.length) % screens.length)
  }

  return (
    <dialog
      ref={dialog}
      className="screenshot-dialog"
      aria-labelledby="screenshot-title"
      onCancel={onClose}
      onClick={(event) => { if (event.target === event.currentTarget) onClose() }}
      onKeyDown={(event) => {
        if (event.key === 'ArrowLeft') navigate(-1)
        if (event.key === 'ArrowRight') navigate(1)
      }}
    >
      {index !== null && (
        <div className="screenshot-viewer">
          <div className="viewer-heading">
            <span id="screenshot-title">{screens[index].name}</span>
            <button ref={closeButton} className="icon-button" onClick={onClose} aria-label="Close screenshot"><X size={22} /></button>
          </div>
          <div className="viewer-content">
            <button className="icon-button viewer-previous" onClick={() => navigate(-1)} aria-label="Previous screenshot"><ChevronLeft /></button>
            <img src={asset(screens[index].image)} alt={screens[index].alt} width="804" height="1748" />
            <button className="icon-button viewer-next" onClick={() => navigate(1)} aria-label="Next screenshot"><ChevronRight /></button>
          </div>
          <p className="viewer-counter">{String(index + 1).padStart(2, '0')} / 04 <span>Actual iPhone app · Demo case</span></p>
        </div>
      )}
    </dialog>
  )
}

export default function App() {
  const [mobileMenu, setMobileMenu] = useState(false)
  const [activeScreen, setActiveScreen] = useState(0)
  const [viewer, setViewer] = useState<number | null>(null)
  const reducedMotion = useReducedMotion()
  const screen = screens[activeScreen]
  const tabs = useRef<(HTMLButtonElement | null)[]>([])

  useEffect(() => {
    if (!mobileMenu) return
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMobileMenu(false)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [mobileMenu])

  function selectTab(index: number) {
    setActiveScreen(index)
    tabs.current[index]?.focus()
  }

  return (
    <>
      <a href="#main" className="skip-link">Skip to content</a>
      <header className="site-header" id="top">
        <div className="container nav-inner">
          <Brand />
          <nav className="desktop-nav" aria-label="Main navigation">
            <a href="#how-it-works">How it works</a>
            <a href="#inside-app">Inside the app</a>
            <a href={sourceUrl} target="_blank" rel="noreferrer">The project <ArrowUpRight size={15} /></a>
          </nav>
          <a className="nav-cta" href="#inside-app">Meet Co-Star <ArrowRight size={16} /></a>
          <button className="menu-toggle icon-button" aria-label={mobileMenu ? 'Close navigation' : 'Open navigation'} aria-expanded={mobileMenu} aria-controls="mobile-navigation" onClick={() => setMobileMenu(!mobileMenu)}>
            {mobileMenu ? <X size={23} /> : <Menu size={23} />}
          </button>
        </div>
        {mobileMenu && (
          <nav id="mobile-navigation" className="mobile-nav" aria-label="Mobile navigation">
            <a href="#how-it-works" onClick={() => setMobileMenu(false)}>How it works <ArrowDown size={16} /></a>
            <a href="#inside-app" onClick={() => setMobileMenu(false)}>Inside the app <ArrowDown size={16} /></a>
            <a href={sourceUrl} target="_blank" rel="noreferrer" onClick={() => setMobileMenu(false)}>The project <ArrowUpRight size={16} /></a>
          </nav>
        )}
      </header>

      <main id="main">
        <section className="hero container" aria-labelledby="hero-title">
          <Reveal className="hero-copy">
            <p className="eyebrow"><span className="little-star" aria-hidden="true">✦</span> THE ART OF THE PATIENT CONVERSATION</p>
            <h1 id="hero-title">Good medicine<br />starts with<br /><em>a conversation.</em></h1>
            <p className="hero-description">Practise the human side of medicine.<br className="desktop-break" /> With a partner or an AI patient, turn what you know into conversations that care.</p>
            <div className="hero-actions">
              <a className="button button-primary" href="#inside-app">Explore the app <ArrowRight size={18} /></a>
              <a className="text-link" href="#how-it-works">How it works <ArrowDown size={15} /></a>
            </div>
            <div className="hero-footnote"><span className="tiny-line" /> Made for medical students. Built around people.</div>
          </Reveal>
          <Reveal className="hero-art">
            <div className="art-label"><span>Co-Star / iOS</span><span>HUMAN FIRST.</span></div>
            <img className="hero-hands" src={asset('hands.webp')} alt="" width="1401" height="1048" fetchPriority="high" />
            <div className="hero-art-wash" />
            <button className="hero-phone-button" onClick={() => setViewer(0)} aria-label="Enlarge Co-Star Overview screenshot">
              <Phone image="overview.webp" alt={screens[0].alt} eager />
            </button>
            <div className="art-signature">A little practice.<br /><em>A more human doctor.</em></div>
            <span className="art-index" aria-hidden="true">01 — THE CONNECTION</span>
          </Reveal>
        </section>

        <div className="container principles" aria-label="Practice your way">
          <div><Users size={19} strokeWidth={1.4} /><span>Learn <strong>together</strong></span></div>
          <span className="principle-divider" />
          <div><MessageCircle size={19} strokeWidth={1.4} /><span>Practise with an <strong>AI patient</strong></span></div>
          <span className="principle-divider" />
          <div><Headphones size={19} strokeWidth={1.4} /><span>Stay present with <strong>live cues</strong></span></div>
        </div>

        <section className="workflow container section-space" id="how-it-works" aria-labelledby="workflow-title">
          <Reveal className="section-heading">
            <p className="eyebrow">01 / THE PRACTICE</p>
            <h2 id="workflow-title">Less rehearsing.<br /><em>More understanding.</em></h2>
            <p>Knowing the right questions is one thing.<br className="desktop-break" /> Making someone feel heard takes practice.</p>
          </Reveal>
          <div className="workflow-steps">
            {[
              { number: '01', icon: <ScanLine size={22} strokeWidth={1.5} />, title: 'Step into your role.', copy: 'Pair up as doctor and patient with a quick scan. Read your case, understand your role, and get ready to listen.' },
              { number: '02', icon: <MessageCircle size={22} strokeWidth={1.5} />, title: 'Have the conversation.', copy: 'Take a history in your own words. The patient gets quiet cues when needed. Flying solo? Talk to the AI patient.' },
              { number: '03', icon: <ArrowUpRight size={23} strokeWidth={1.5} />, title: 'Make the next one better.', copy: 'Debrief together. See what you covered, how you communicated, and one thing to take into your next session.' },
            ].map((step) => (
              <Reveal className="workflow-step" key={step.number}>
                <div className="step-top"><span>{step.number}</span>{step.icon}</div>
                <h3>{step.title}</h3>
                <p>{step.copy}</p>
              </Reveal>
            ))}
          </div>
        </section>

        <section className="app-section section-space" id="inside-app" aria-labelledby="app-title">
          <div className="container">
            <Reveal className="app-section-heading">
              <div><p className="eyebrow">02 / A CLOSER LOOK</p><h2 id="app-title">A companion for<br /><em>every conversation.</em></h2></div>
              <p>A clear role. A little guidance.<br />A moment to reflect. That’s Co-Star.</p>
            </Reveal>
            <div className="screen-tabs" role="tablist" aria-label="Explore app screens">
              {screens.map((item, index) => (
                <button
                  ref={(element) => { tabs.current[index] = element }}
                  key={item.name}
                  id={`screen-tab-${index}`}
                  role="tab"
                  aria-selected={activeScreen === index}
                  aria-controls="screen-panel"
                  tabIndex={activeScreen === index ? 0 : -1}
                  className={activeScreen === index ? 'active' : ''}
                  onClick={() => setActiveScreen(index)}
                  onKeyDown={(event) => {
                    if (event.key === 'ArrowRight') { event.preventDefault(); selectTab((index + 1) % screens.length) }
                    if (event.key === 'ArrowLeft') { event.preventDefault(); selectTab((index - 1 + screens.length) % screens.length) }
                    if (event.key === 'Home') { event.preventDefault(); selectTab(0) }
                    if (event.key === 'End') { event.preventDefault(); selectTab(screens.length - 1) }
                  }}
                >
                  <span>{String(index + 1).padStart(2, '0')}</span>{item.name}
                </button>
              ))}
            </div>
            <div className="screen-panel" role="tabpanel" id="screen-panel" aria-labelledby={`screen-tab-${activeScreen}`} tabIndex={0}>
              <AnimatePresence mode="wait" initial={false}>
                <motion.div
                  key={activeScreen}
                  className="screen-panel-inner"
                  initial={reducedMotion ? false : { opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: reducedMotion ? 0 : 0.2 }}
                >
                  <div className="screen-description">
                    <p className="eyebrow">{screen.label}</p>
                    <h3>{screen.title}</h3>
                    <p className="screen-copy">{screen.description}</p>
                    <ul>{screen.features.map((feature) => <li key={feature}><Check size={16} strokeWidth={1.7} /><span>{feature}</span></li>)}</ul>
                    <p className="screen-note">{screen.note}</p>
                  </div>
                  <div className={`screen-stage screen-stage-${activeScreen}`}>
                    <img src={asset('logo.svg')} className="stage-watermark" alt="" width="380" height="380" loading="lazy" />
                    <button onClick={() => setViewer(activeScreen)} className="screen-phone-button" aria-label={`Enlarge ${screen.name} screenshot`}>
                      <Phone image={screen.image} alt={screen.alt} />
                      <span className="stage-enlarge"><ZoomIn size={15} /> View screenshot</span>
                    </button>
                    <span className="stage-caption">ACTUAL APP / DEMO CASE</span>
                  </div>
                </motion.div>
              </AnimatePresence>
            </div>
          </div>
        </section>

        <section className="closing-section container" aria-labelledby="closing-title">
          <Reveal className="closing-inner">
            <img src={asset('logo.svg')} alt="" width="72" height="72" loading="lazy" />
            <p className="eyebrow">THE SCIENCE OF MEDICINE. THE ART OF CONNECTION.</p>
            <h2 id="closing-title">Human <em>first.</em></h2>
            <p>Because behind every case is a person.<br />And behind every good doctor is a lot of practice.</p>
            <a className="button button-primary" href={sourceUrl} target="_blank" rel="noreferrer">Explore the project <ArrowUpRight size={18} /></a>
            <span className="prototype-note">An iOS prototype, made at hackaTUM 2026.</span>
          </Reveal>
        </section>
      </main>

      <footer className="site-footer container">
        <Brand footer />
        <span>Practise medicine. Connect with people.</span>
        <a href={sourceUrl} target="_blank" rel="noreferrer">GitHub <ArrowUpRight size={14} /></a>
      </footer>
      <ScreenshotViewer index={viewer} onClose={() => setViewer(null)} onChange={setViewer} />
    </>
  )
}
