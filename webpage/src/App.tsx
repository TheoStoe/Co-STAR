import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, MotionConfig, motion, useReducedMotion, useScroll, useTransform } from 'framer-motion'
import { ArrowDown, ArrowRight, ArrowUpRight, BookOpen, Check, ChevronLeft, ChevronRight, Headphones, Menu, MessageCircle, Play, ScanLine, Users, X, ZoomIn } from 'lucide-react'
import type { ReactNode } from 'react'
const asset = (file: string) => `${import.meta.env.BASE_URL}images/${file}`
const demoVideoId = 'RHhIDyL3_A8'
const demoVideoUrl = `https://youtu.be/${demoVideoId}`
const sourceUrl = 'https://github.com/TheoStoe/Co-STAR'
const devpostUrl = 'https://devpost.com/software/rats?ref_content=user-portfolio&ref_feature=in_progress'
const references = {
  roleplay: 'https://doi.org/10.4103/1357-6283.239040',
  mtsamples: 'https://mtsamples.com/',
  pmcPatients: 'https://huggingface.co/datasets/zhengyun21/PMC-Patients',
  degam: 'https://register.awmf.org/assets/guidelines/053-065l_S1_Anamnestisches-Erstgespraech-in-der-hausaerztlichen-Praxis-Gespr%C3%A4chsfuehrung-unbekannten-Patientin-Patienten__2025-01_1.pdf',
  amboss: 'https://www.amboss.com/de/wissen/anamnese',
  heidelberg: 'https://www.egms.de/static/en/journals/zma/2006-23/zma000266.shtml',
}
const team = [
  { name: 'Simon Graeber', linkedin: 'https://www.linkedin.com/in/simongraeber/' },
  { name: 'Theo Stoecker', linkedin: 'https://www.linkedin.com/in/theodor-stoecker/' },
  { name: 'Ron Autenrieb', linkedin: 'https://www.linkedin.com/in/ron-autenrieb-4a4a16152/' },
  { name: 'Anna Friedenberger', linkedin: 'https://www.linkedin.com/in/anna-friedenberger/' },
]
const screens = [
  {
    name: 'Your progress',
    image: 'overview.webp',
    alt: 'Co-Star Overview screen with a practice heatmap, last score, category improvements, and recent sessions.',
    title: <>See how far<br />you’ve come.</>,
    description: 'Build a habit of history-taking practice. Revisit your sessions, reflect on feedback, and see how your communication develops over time.',
    features: ['Practice history and daily activity', 'Scores across history and communication', 'Two-week and six-month progress views'],
    note: 'Your next conversation starts here.',
  },
  {
    name: 'Painted personas',
    image: 'personas.webp',
    alt: 'Co-Star persona picker with six fictional patients, each shown in a framed Renaissance-style painted portrait.',
    title: <>A person.<br />Not just a case.</>,
    description: 'Choose a case, then get to know the patient’s symptoms, background, and personality. The painted portraits keep the person at the centre of the clinical story.',
    features: ['Six selectable patient personas', 'A story and acting guidance for each role', 'Your choice remembered for next time'],
    note: 'See the person behind the symptoms.',
  },
  {
    name: 'Your role',
    image: 'role-brief.webp',
    alt: 'Co-Star patient role brief for Claudia Seidl, showing her symptoms, background, acting guidance, and Ready button.',
    title: <>Know the story.<br />Play the person.</>,
    description: 'The student playing the patient reads the case brief and wears AirPods for quiet coaching. The doctor learns the history through conversation, without seeing the patient’s brief.',
    features: ['Symptoms and background for the patient role', 'Guidance on how the patient speaks and feels', 'Quiet AI-generated and prepared audio cues'],
    note: 'Read your brief, tap Ready, and begin together.',
  },
  {
    name: 'Practise together',
    image: 'pairing.webp',
    alt: 'Co-Star pairing screen showing a QR code and a six-digit code for a partner to join the practice session.',
    title: <>Find your<br />practice partner.</>,
    description: 'One of you plays the doctor, the other the patient. Connect your phones with a scan or a code, then give the conversation your full attention.',
    features: ['QR code or six-digit pairing', 'A different view for each role', 'Live cues for the patient, without breaking character'],
    note: 'Two phones. Two roles. One shared conversation.',
  },
  {
    name: 'Meaningful feedback',
    image: 'feedback.webp',
    alt: 'Co-Star Feedback screen showing a session score, strengths, advice for next time, and communication categories.',
    title: <>Know what worked.<br />Know what’s next.</>,
    description: 'Debrief together, then review what you asked and how you communicated. Clinical checklists and OSCE assessment frameworks inform the feedback, so you can take a clear next step into practice.',
    features: ['History-taking checklist and communication scores', 'Strengths and a concrete next step', 'Session transcript to revisit the conversation'],
    note: 'Progress you can put into practice.',
  },
]
function Reveal({ children, className = '', delay = 0, lift = false }: { children: ReactNode; className?: string; delay?: number; lift?: boolean }) {
  const reducedMotion = useReducedMotion()
  return (
    <motion.div
      className={className}
      initial={reducedMotion ? false : { opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 'some' }}
      whileHover={lift && !reducedMotion ? { y: -5, transition: { duration: 0.25 } } : undefined}
      transition={{ duration: reducedMotion ? 0 : 0.6, delay: reducedMotion ? 0 : delay, ease: [0.22, 1, 0.36, 1] }}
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
function HeroArtwork({ onOpen }: { onOpen: () => void }) {
  const scene = useRef<HTMLDivElement>(null)
  const reducedMotion = useReducedMotion()
  const { scrollYProgress } = useScroll({ target: scene, offset: ['start start', 'end start'] })
  const paintingY = useTransform(scrollYProgress, [0, 1], [0, 36])
  const phoneY = useTransform(scrollYProgress, [0, 1], [0, -30])
  return (
    <Reveal className="hero-art" delay={0.12}>
      <div ref={scene} className="hero-art-scene">
        <motion.img className="hero-hands" style={{ y: reducedMotion ? 0 : paintingY, scale: reducedMotion ? 1 : 1.06 }} src={asset('hands.webp')} alt="" width="1401" height="1048" fetchPriority="high" />
        <div className="hero-art-wash" />
        <motion.div className="hero-phone-drift" style={{ y: reducedMotion ? 0 : phoneY }}>
          <button className="hero-phone-button" onClick={onOpen} aria-label="Enlarge patient role brief screenshot">
            <Phone image="role-brief.webp" alt={screens[2].alt} eager />
          </button>
        </motion.div>
        <div className="art-signature">A little practice.<br /><em>A more human doctor.</em></div>
      </div>
    </Reveal>
  )
}
function DemoSection() {
  const [playing, setPlaying] = useState(false)
  const player = useRef<HTMLIFrameElement>(null)
  useEffect(() => {
    if (playing) player.current?.focus()
  }, [playing])
  return (
    <section className="demo-section container" id="demo" aria-labelledby="demo-title">
      <Reveal className="section-heading">
        <h2 id="demo-title">See Co-Star<br /><em>in action.</em></h2>
        <p>Watch our app demo and see how a practice conversation comes together.</p>
      </Reveal>
      <Reveal className="demo-card">
        <div className="demo-frame">
          {playing ? (
            <iframe
              ref={player}
              src={`https://www.youtube-nocookie.com/embed/${demoVideoId}?autoplay=1&rel=0&playsinline=1`}
              title="Co-Star app demo on YouTube"
              allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
              referrerPolicy="strict-origin-when-cross-origin"
              allowFullScreen
            />
          ) : (
            <button className="demo-play" type="button" onClick={() => setPlaying(true)} aria-label="Play Co-Star demo" aria-describedby="demo-privacy">
              <img src={asset('demo-poster.webp')} alt="" width="1280" height="720" loading="lazy" />
              <span className="demo-play-control"><span className="demo-play-icon"><Play size={25} fill="currentColor" aria-hidden="true" /></span><span>Play demo</span></span>
            </button>
          )}
        </div>
        <div className="demo-caption">
          <p id="demo-privacy">YouTube loads only when you press Play. Playback connects to YouTube. <a href="https://policies.google.com/privacy" target="_blank" rel="noreferrer">Privacy</a> · <a href="https://www.youtube.com/t/terms" target="_blank" rel="noreferrer">Terms</a></p>
          <a className="demo-external" href={demoVideoUrl} target="_blank" rel="noreferrer">Watch on YouTube <ArrowUpRight size={14} aria-hidden="true" /></a>
        </div>
      </Reveal>
    </section>
  )
}
function CoachingSection() {
  return (
    <section className="coaching-section container" id="coaching" aria-labelledby="coaching-title">
      <Reveal className="section-heading">
        <h2 id="coaching-title">A quiet cue.<br /><em>A natural conversation.</em></h2>
        <p>AI supports the student playing the patient. Likely questions and answer audio are prepared ahead of time, so a useful cue can arrive without breaking character.</p>
      </Reveal>
      <Reveal className="cue-panel">
        <div className="cue-intro">
          <Headphones size={28} strokeWidth={1.4} aria-hidden="true" />
          <h3>Listen. Match. Coach.</h3>
          <p>The conversation is transcribed live. As a question takes shape, Co-Star matches it to a prepared answer or creates a new cue for an unexpected question.</p>
        </div>
        <div className="cue-routes">
          <div className="cue-route">
            <div><h3>Prepared question</h3><p>Match the question. Play the cached clip.</p></div>
            <p className="cue-timing"><strong>0.25<span> s</span></strong><span>after turn end</span></p>
          </div>
          <div className="cue-route">
            <div><h3>Off-script question</h3><p>Cerebras writes a new cue. Live voice speaks it.</p></div>
            <p className="cue-timing"><strong>0.6<span> s</span></strong><span>after turn end</span></p>
          </div>
          <p className="cue-benchmark">Prototype timings from our hackaTUM presentation, measured after the turn ends. Turn detection allows roughly 0.5 s of silence.</p>
        </div>
      </Reveal>
    </section>
  )
}
function EvidenceSection() {
  return (
    <section className="evidence-section container" id="clinical-foundation" aria-labelledby="evidence-title">
      <Reveal className="section-heading">
        <h2 id="evidence-title">Clinical stories.<br /><em>A clear foundation.</em></h2>
        <p>Practice starts with a believable patient. Our case material and evaluation design draw on clinical examples, GP guidance, and medical communication assessment.</p>
      </Reveal>
      <div className="evidence-grid">
        <Reveal className="evidence-card" lift>
          <h3>Cases grounded in clinical material.</h3>
          <p>Alongside the original demo case, five adapted practice cases draw on published clinical material. Stories and identities are rewritten for student role-play.</p>
          <div className="reference-list">
            <a href={references.mtsamples} target="_blank" rel="noreferrer"><span><strong>MTSamples</strong><span>Three source-based practice cases</span></span><ArrowUpRight size={17} aria-hidden="true" /></a>
            <a href={references.pmcPatients} target="_blank" rel="noreferrer"><span><strong>PMC-Patients</strong><span>Two cases adapted from patient summaries</span></span><ArrowUpRight size={17} aria-hidden="true" /></a>
          </div>
        </Reveal>
        <Reveal className="evidence-card" delay={0.07} lift>
          <h3>Feedback with a framework.</h3>
          <p>Our evaluation design brings together history-taking structure, patient-centred conversation, and communication assessment.</p>
          <div className="reference-list">
            <a href={references.degam} target="_blank" rel="noreferrer"><span><strong>DEGAM</strong><span>German GP guideline · 2024 · AWMF 053-065</span></span><ArrowUpRight size={17} aria-hidden="true" /></a>
            <a href={references.amboss} target="_blank" rel="noreferrer"><span><strong>AMBOSS</strong><span>History-taking checklist · 2026</span></span><ArrowUpRight size={17} aria-hidden="true" /></a>
            <a href={references.heidelberg} target="_blank" rel="noreferrer"><span><strong>Heidelberg OSCE</strong><span>Medical assessment framework · 2006</span></span><ArrowUpRight size={17} aria-hidden="true" /></a>
          </div>
        </Reveal>
      </div>
      <Reveal className="roleplay-research">
        <p>More practice, with the people around you. Student role-play keeps repeated training accessible, with research such as <a href={references.roleplay} target="_blank" rel="noreferrer">Taylor et al. (2018) <ArrowUpRight size={13} aria-hidden="true" /></a> informing the approach.</p>
      </Reveal>
    </section>
  )
}
function TeamSection() {
  return (
    <section className="team-section container section-space" id="team" aria-labelledby="team-title">
      <Reveal className="team-heading">
        <div><h2 id="team-title">The people behind<br /><em>the practice.</em></h2></div>
        <p>Four teammates. One shared idea: help future doctors<br className="desktop-break" /> practise the human side of medicine.</p>
      </Reveal>
      <figure className="team-figure">
        <Reveal className="team-photo">
          <img src={asset('team.webp')} width="1844" height="1240" loading="lazy" alt="The Co-Star team at hackaTUM 2026. From left to right: Simon Graeber, Theo Stoecker, Ron Autenrieb, and Anna Friedenberger." />
        </Reveal>
        <figcaption>
          <div className="team-grid">
            {team.map((member, index) => (
              <Reveal key={member.linkedin} delay={index * 0.07} className="team-member">
                <a href={member.linkedin} target="_blank" rel="noreferrer" aria-label={`${member.name} on LinkedIn (opens in a new tab)`}>
                  <h3>{member.name}</h3>
                  <span className="team-link-label">LinkedIn <ArrowUpRight size={13} /></span>
                </a>
              </Reveal>
            ))}
          </div>
        </figcaption>
      </figure>
    </section>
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
          <p className="viewer-counter">{String(index + 1).padStart(2, '0')} / {String(screens.length).padStart(2, '0')} <span>Actual iPhone app · Demo case</span></p>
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
  const heroItem = {
    hidden: reducedMotion ? { opacity: 1, y: 0 } : { opacity: 0, y: 22 },
    visible: { opacity: 1, y: 0, transition: { duration: reducedMotion ? 0 : 0.5, ease: [0.22, 1, 0.36, 1] as const } },
  }
  function selectTab(index: number) {
    setActiveScreen(index)
    tabs.current[index]?.focus()
  }
  return (
    <MotionConfig reducedMotion="user">
      <a href="#main" className="skip-link">Skip to content</a>
      <header className="site-header" id="top">
        <div className="container nav-inner">
          <Brand />
          <nav className="desktop-nav" aria-label="Main navigation">
            <a href="#how-it-works">How it works</a>
            <a href="#inside-app">Inside the app</a>
            <a href="#team">The team</a>
          </nav>
          <a className="nav-cta" href={devpostUrl} target="_blank" rel="noreferrer">View on Devpost <ArrowUpRight size={16} /></a>
          <button className="menu-toggle icon-button" aria-label={mobileMenu ? 'Close navigation' : 'Open navigation'} aria-expanded={mobileMenu} aria-controls="mobile-navigation" onClick={() => setMobileMenu(!mobileMenu)}>
            {mobileMenu ? <X size={23} /> : <Menu size={23} />}
          </button>
        </div>
        {mobileMenu && (
          <nav id="mobile-navigation" className="mobile-nav" aria-label="Mobile navigation">
            <a href="#how-it-works" onClick={() => setMobileMenu(false)}>How it works <ArrowDown size={16} /></a>
            <a href="#inside-app" onClick={() => setMobileMenu(false)}>Inside the app <ArrowDown size={16} /></a>
            <a href="#team" onClick={() => setMobileMenu(false)}>The team <ArrowDown size={16} /></a>
          </nav>
        )}
      </header>
      <main id="main">
        <section className="hero container" aria-labelledby="hero-title">
          <motion.div className="hero-copy" initial="hidden" animate="visible" variants={{ hidden: {}, visible: { transition: { staggerChildren: reducedMotion ? 0 : 0.09 } } }}>
            <motion.h1 variants={heroItem} id="hero-title">Good medicine<br />starts with<br /><em>a conversation.</em></motion.h1>
            <motion.p variants={heroItem} className="hero-description">AI-assisted history-taking practice.<br className="desktop-break" /> Two students, one consultation: learn together with quiet coaching and structured feedback.</motion.p>
            <motion.div variants={heroItem} className="hero-actions">
              <a className="button button-primary" href="#inside-app">Explore the app <ArrowRight size={18} /></a>
              <a className="text-link" href="#demo">Watch the demo <ArrowDown size={15} /></a>
            </motion.div>
            <motion.a variants={heroItem} className="hero-footnote" href={devpostUrl} target="_blank" rel="noreferrer"><span className="tiny-line" /> Developed for hackaTUM 2026 <ArrowUpRight size={12} /></motion.a>
          </motion.div>
          <HeroArtwork onOpen={() => setViewer(2)} />
        </section>
        <div className="container principles" aria-label="Practice your way">
          <Reveal lift><Users size={19} strokeWidth={1.4} /><span>Human <strong>first</strong></span></Reveal>
          <Reveal delay={0.07} lift><Headphones size={19} strokeWidth={1.4} /><span>Quiet <strong>AI coaching</strong></span></Reveal>
          <Reveal delay={0.14} lift><BookOpen size={19} strokeWidth={1.4} /><span>Grounded in <strong>clinical practice</strong></span></Reveal>
        </div>
        <DemoSection />
        <section className="workflow container section-space" id="how-it-works" aria-labelledby="workflow-title">
          <Reveal className="section-heading">
            <h2 id="workflow-title">How practice<br /><em>works.</em></h2>
            <p>Choose a case, take a role, and practise a medical conversation. Then reflect on what went well and what to try next.</p>
          </Reveal>
          <div className="workflow-steps">
            {[
              { number: '01', icon: <ScanLine size={22} strokeWidth={1.5} />, title: 'Choose a patient. Take a role.', copy: 'Pick a patient persona. One student plays the patient and reads the case brief; the other joins as the doctor using a QR code or six-digit code.' },
              { number: '02', icon: <MessageCircle size={22} strokeWidth={1.5} />, title: 'Ask, listen, and respond.', copy: 'The doctor asks about symptoms and medical history. The patient answers in character, supported by quiet AirPods cues. Both students stay in the conversation.' },
              { number: '03', icon: <ArrowUpRight size={23} strokeWidth={1.5} />, title: 'Debrief. See your feedback.', copy: 'After the conversation, reflect together. Review your history-taking and communication scores, strengths, and advice for next time. Your overview tracks progress across sessions.' },
            ].map((step, index) => (
              <Reveal className="workflow-step" key={step.number} delay={index * 0.09} lift>
                <div className="step-top" aria-hidden="true">{step.icon}</div>
                <h3>{step.title}</h3>
                <p>{step.copy}</p>
              </Reveal>
            ))}
          </div>
        </section>
        <CoachingSection />
        <section className="app-section section-space" id="inside-app" aria-labelledby="app-title">
          <div className="container">
            <Reveal className="app-section-heading">
              <div><h2 id="app-title">A companion for<br /><em>every conversation.</em></h2></div>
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
                  {item.name}
                  {activeScreen === index && <motion.span className="active-tab-line" layoutId="active-tab-line" transition={{ duration: reducedMotion ? 0 : 0.35, ease: [0.22, 1, 0.36, 1] }} />}
                </button>
              ))}
            </div>
            <div className="screen-panel" role="tabpanel" id="screen-panel" aria-labelledby={`screen-tab-${activeScreen}`} tabIndex={0}>
              <AnimatePresence mode="wait" initial={false}>
                <motion.div
                  key={activeScreen}
                  className="screen-panel-inner"
                  initial={reducedMotion ? false : { opacity: 0, x: 14, y: 6 }}
                  animate={{ opacity: 1, x: 0, y: 0 }}
                  exit={{ opacity: 0, transition: { duration: reducedMotion ? 0 : 0.1 } }}
                  transition={{ duration: reducedMotion ? 0 : 0.28, ease: [0.22, 1, 0.36, 1] }}
                >
                  <div className="screen-description">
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
                  </div>
                </motion.div>
              </AnimatePresence>
            </div>
          </div>
        </section>
        <EvidenceSection />
        <section className="project-section container" id="project" aria-labelledby="project-title">
          <Reveal className="project-mark">
            <img src={asset('logo.svg')} alt="" width="64" height="64" loading="lazy" />
            <p>hackaTUM <span>2026</span></p>
            <span className="project-location">A project about human connection.</span>
          </Reveal>
          <Reveal className="project-copy" delay={0.08}>
            <h2 id="project-title">Built at<br /><em>hackaTUM 2026.</em></h2>
            <p>Co-Star means Coached Student Training in Anamnesis through Role-play. We developed it for hackaTUM 2026 to give medical students more opportunities to practise the human side of medicine.</p>
            <a href={devpostUrl} target="_blank" rel="noreferrer" className="button button-primary">See our project on Devpost <ArrowUpRight size={18} /></a>
          </Reveal>
        </section>
        <TeamSection />
        <section className="closing-section container" aria-labelledby="closing-title">
          <Reveal className="closing-inner">
            <h2 id="closing-title">Human <em>first.</em></h2>
            <p>Behind every case is a person.<br />Behind every good doctor is a lot of practice.</p>
            <a className="text-link" href="#inside-app">Take another look <ArrowRight size={16} /></a>
          </Reveal>
        </section>
      </main>
      <footer className="site-footer container">
        <Brand footer />
        <span>Practise medicine. Connect with people.</span>
        <div className="footer-links"><a href={devpostUrl} target="_blank" rel="noreferrer">Devpost <ArrowUpRight size={14} /></a><a href={sourceUrl} target="_blank" rel="noreferrer">GitHub <ArrowUpRight size={14} /></a></div>
      </footer>
      <div className="container imprint-container">
        <details className="imprint" id="imprint">
          <summary>Imprint</summary>
          <address>
            <span>Simon Graeber</span>
            <span>Mitthenheimer Str. 6</span>
            <span>85764 Oberschleißheim, Germany</span>
            <a href="mailto:80-read-crewel@icloud.com">80-read-crewel@icloud.com</a>
          </address>
        </details>
      </div>
      <ScreenshotViewer index={viewer} onClose={() => setViewer(null)} onChange={setViewer} />
    </MotionConfig>
  )
}
