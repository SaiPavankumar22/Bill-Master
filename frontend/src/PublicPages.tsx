import React, { useState } from 'react';
import './PublicPages.css';

export type PublicRoute = 'landing' | 'login' | 'signup';
type Navigate = (route: PublicRoute) => void;
type Theme = 'dark' | 'light';

function ThemeToggle({ theme, onToggle }: { theme: Theme; onToggle: () => void }) {
  const label = theme === 'dark' ? 'Light theme' : 'Dark theme';
  return <button type="button" className="public-theme" aria-label={label} title={label} onClick={onToggle}><span aria-hidden="true">{theme === 'dark' ? '☀' : '☾'}</span></button>;
}

function LanguageToggle({ en, onToggle }: { en: boolean; onToggle: () => void }) {
  const label = en ? 'తెలుగుకు మారండి' : 'Switch to English';
  return <button type="button" className="public-language" aria-label={label} title={label} onClick={onToggle}>{en ? 'తెలుగు' : 'EN'}</button>;
}

function Brand({ onClick }: { onClick: () => void }) {
  return <button className="public-brand" onClick={onClick} aria-label="బిల్ మాస్టర్ హోమ్"><span className="public-brandmark">బి</span><span>బిల్ మాస్టర్<small>Bill Master</small></span></button>;
}

export function LandingPage({ authed, en, theme, onToggleLanguage, onToggleTheme, onNavigate, onOpenApp }: { authed: boolean; en: boolean; theme: Theme; onToggleLanguage: () => void; onToggleTheme: () => void; onNavigate: Navigate; onOpenApp: () => void }) {
  return <div className="public-site">
    <header className="public-header"><Brand onClick={() => onNavigate('landing')} /><nav><ThemeToggle theme={theme} onToggle={onToggleTheme} /><LanguageToggle en={en} onToggle={onToggleLanguage} /><button className="public-text-button" onClick={() => onNavigate('login')}>లాగిన్</button><button className="public-button small" onClick={() => onNavigate('signup')}>ప్రారంభించండి</button></nav></header>
    <main>
      <section className="landing-hero">
        <div className="landing-copy">
          <p className="landing-kicker"><span>తె</span> మీ దుకాణం కోసం, తెలుగులో</p>
          <h1>మీ మాటే<br />మీ బిల్లు.</h1>
          <p className="landing-lede">మాట్లాడి బిల్లు వేయండి. కస్టమర్ బాకీ మర్చిపోకుండా చూడండి. రోజు అమ్మకాలు, పన్ను రికార్డులు ఒకే చోట ఉంచండి.</p>
          <div className="landing-actions"><button className="public-button" onClick={authed ? onOpenApp : () => onNavigate('signup')}>{authed ? 'దుకాణం తెరవండి' : 'మీ దుకాణం సెటప్ చేయండి'}</button>{!authed && <button className="public-button quiet" onClick={onOpenApp}>బిల్ మాస్టర్ చూడండి</button>}</div>
          <p className="landing-note">ఫోన్ & డెస్క్‌టాప్ · తెలుగు & English · అందరికీ సైన్ అప్</p>
        </div>
        <div className="counter-demo" aria-label="ఉదాహరణ బిల్లు ప్రివ్యూ">
          <div className="voice-note"><span className="voice-dot" />“రమేష్ గారికి రెండు కిలోల చక్కెర బాకీలో వేయండి”</div>
          <div className="demo-receipt">
            <div className="receipt-head"><div><small>ఉదాహరణ బిల్లు</small><strong>{en ? 'Lakshmi Kirana' : 'లక్ష్మి కిరాణా'}</strong></div><span>#0048</span></div>
            <div className="receipt-customer"><span>రమేష్ గారు</span><small>బాకీ బిల్లు</small></div>
            <div className="receipt-line"><span>చక్కెర · 2 kg</span><b>₹96</b></div>
            <div className="receipt-line"><span>సోనా మసూరి బియ్యం · 1 kg</span><b>₹72</b></div>
            <div className="receipt-total"><span>మొత్తం<small>పన్ను కలిపి</small></span><strong>₹168</strong></div>
            <div className="receipt-status"><span>✓</span> బిల్లు సేవ్ చేయడానికి సిద్ధం</div>
          </div>
          <div className="demo-balance"><small>రమేష్ గారి కొత్త బాకీ</small><strong>₹668</strong><span>పాత బాకీ ₹500 + ₹168</span></div>
        </div>
      </section>

      <section className="ledger-strip" aria-label="బిల్ మాస్టర్ ప్రయోజనాలు">
        <article><span className="feature-symbol">మ</span><div><h2>మాట్లాడి బిల్లు</h2><p>తెలుగు, English కలిపి చెప్పినా వస్తువులు, పరిమాణం, బాకీ వివరాలు సిద్ధమవుతాయి.</p></div></article>
        <article><span className="feature-symbol">బా</span><div><h2>ప్రతి బాకీ లెక్క</h2><p>కస్టమర్ వారీగా పాత బాకీ, కొత్త బిల్లు, చెల్లింపు ఒకే స్పష్టమైన లెడ్జర్‌లో.</p></div></article>
        <article><span className="feature-symbol">రో</span><div><h2>రోజు లెక్కలు</h2><p>నగదు, బాకీ, వసూళ్లు, కొనుగోళ్లు మరియు నెలవారీ పన్ను రికార్డులు చేతిలో.</p></div></article>
      </section>

      <section className="landing-workflow"><div><p className="section-label">బిల్లు వేయడం అంత సులభం</p><h2>మాట్లాడండి. సరిచూడండి.<br />అప్పుడే సేవ్ చేయండి.</h2></div><ol><li><span>1</span><div><b>చెప్పండి</b><p>“సూరజ్‌కి ఒక పప్పు బాకీ” అన్నంత సులభం.</p></div></li><li><span>2</span><div><b>నిర్ధారించండి</b><p>వస్తువు, ధర, మొత్తం మీరే సరిచూస్తారు.</p></div></li><li><span>3</span><div><b>లెక్క ఉంచండి</b><p>మీ నిర్ధారణ తర్వాతే బిల్లు, బాకీ నమోదవుతాయి.</p></div></li></ol></section>

      <section className="landing-final"><div><p>కాగితం బదులు, ఒక స్పష్టమైన ఖాతా.</p><h2>ఈరోజు బిల్లు నుంచి<br />మీ దుకాణం లెక్కలు ప్రారంభించండి.</h2></div><button className="public-button light" onClick={() => onNavigate('signup')}>యజమాని సెటప్ చేయండి</button></section>
    </main>
    <footer className="public-footer"><span>బిల్ మాస్టర్ · మీ దుకాణం, మీ రికార్డులు</span><button onClick={() => onNavigate('login')}>యజమాని లాగిన్</button></footer>
  </div>;
}

function PasswordField({ id, label, value, onChange, autoComplete, placeholder, minLength, en }: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete: string;
  placeholder: string;
  minLength?: number;
  en: boolean;
}) {
  const [visible, setVisible] = useState(false);
  const toggleLabel = visible ? (en ? 'Hide password' : 'పాస్‌వర్డ్ దాచండి') : (en ? 'Show password' : 'పాస్‌వర్డ్ చూపండి');
  return <div className="auth-field"><label htmlFor={id}>{label}</label><span className="password-input">
    <input id={id} type={visible ? 'text' : 'password'} autoComplete={autoComplete} value={value} onChange={event => onChange(event.target.value)} placeholder={placeholder} minLength={minLength} required />
    <button type="button" className="password-toggle" aria-label={toggleLabel} title={toggleLabel} aria-pressed={visible} onClick={() => setVisible(current => !current)}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6Z" /><circle cx="12" cy="12" r="2.5" />{visible && <path d="m4 4 16 16" />}</svg>
    </button>
  </span></div>;
}

export function AuthScreen({ mode, checking, legacyLoginAvailable, en, theme, onToggleLanguage, onToggleTheme, onAuthenticate, onNavigate }: {
  mode: 'login' | 'signup';
  checking: boolean;
  legacyLoginAvailable: boolean;
  en: boolean;
  theme: Theme;
  onToggleLanguage: () => void;
  onToggleTheme: () => void;
  onAuthenticate: (email: string, password: string) => Promise<void>;
  onNavigate: Navigate;
}) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const signup = mode === 'signup';
  const needsEmail = signup || !legacyLoginAvailable;
  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy) return;
    if (signup && password !== confirm) { setError('రెండు పాస్‌వర్డ్‌లు ఒకేలా లేవు'); return; }
    setBusy(true); setError('');
    try { await onAuthenticate(email, password); } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  };
  return <div className="auth-page">
    <section className="auth-story"><Brand onClick={() => onNavigate('landing')} /><div className="auth-story-copy"><p>మీ దుకాణం ఖాతా</p><h1>{signup ? 'ఒక్కసారి సెటప్.\nప్రతి రోజు సులభం.' : 'మళ్లీ స్వాగతం.\nమీ లెక్కలు ఇక్కడే.'}</h1><span>బిల్లులు, బాకీ, వసూళ్లు మరియు పన్ను రికార్డులు — ఒకే భద్రమైన యజమాని ఖాతాలో.</span></div><div className="auth-promise"><span>✓</span><p><b>మీ నిర్ధారణ లేకుండా ఏ బిల్లు సేవ్ కాదు.</b><br />మీ రికార్డులు మీ దుకాణానికి మాత్రమే.</p></div></section>
    <section className="auth-panel"><div className="auth-tools"><button className="auth-back" onClick={() => onNavigate('landing')}>← హోమ్‌కి</button><div className="auth-preferences"><ThemeToggle theme={theme} onToggle={onToggleTheme} /><LanguageToggle en={en} onToggle={onToggleLanguage} /></div></div><div className="auth-card">
      <p className="auth-step">{signup ? 'మీ యజమాని ఖాతా సెటప్' : 'యజమాని లాగిన్'}</p>
      <h2>{signup ? 'మీ దుకాణాన్ని ప్రారంభించండి' : 'లెక్కల్లోకి వెళ్దాం'}</h2>
      <p className="auth-subtitle">{signup ? 'ఇమెయిల్, పాస్‌వర్డ్‌తో మీ సొంత దుకాణం ఖాతాను సృష్టించండి.' : 'కొత్త బిల్లు, బాకీ, ఈరోజు అమ్మకాలు మీ కోసం వేచి ఉన్నాయి.'}</p>
      {checking ? <p className="auth-state" role="status">ఖాతా స్థితిని తనిఖీ చేస్తోంది…</p> : <form onSubmit={submit}>
        <label htmlFor="owner-email">{!signup && legacyLoginAvailable ? 'ఇమెయిల్ (పాత CLI ఖాతాకు ఖాళీగా ఉంచవచ్చు)' : 'ఇమెయిల్'}<input id="owner-email" type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" required={needsEmail} /></label>
        <PasswordField id="owner-password" label="పాస్‌వర్డ్" value={password} onChange={setPassword} autoComplete={signup ? 'new-password' : 'current-password'} placeholder={signup ? 'కనీసం 8 అక్షరాలు' : 'మీ పాస్‌వర్డ్'} minLength={signup ? 8 : undefined} en={en} />
        {signup && <PasswordField id="confirm-password" label="పాస్‌వర్డ్ మళ్లీ రాయండి" value={confirm} onChange={setConfirm} autoComplete="new-password" placeholder="అదే పాస్‌వర్డ్" minLength={8} en={en} />}
        {error && <p className="auth-error" role="alert">{error}</p>}
        <button className="public-button full" type="submit" disabled={busy || !password || (needsEmail && !email) || (signup && !confirm)}>{busy ? 'తనిఖీ చేస్తోంది…' : signup ? 'ఖాతా సృష్టించి ప్రారంభించండి' : 'లాగిన్ చేయండి'}</button>
      </form>}
      {!checking && <p className="auth-switch">{signup ? 'ఖాతా ఇప్పటికే ఉందా?' : 'దుకాణాన్ని మొదటిసారి సెటప్ చేస్తున్నారా?'} <button onClick={() => onNavigate(signup ? 'login' : 'signup')}>{signup ? 'లాగిన్' : 'యజమాని సైన్ అప్'}</button></p>}
    </div><p className="auth-footnote">మీ పాస్‌వర్డ్ నేరుగా నిల్వ చేయబడదు.</p></section>
  </div>;
}
